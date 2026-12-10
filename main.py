from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any

import bleach
from packaging.version import InvalidVersion, Version

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu-shader-disk-cache")

import markdown
from PyQt5.Qsci import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *

import resources_rc  # noqa: F401 - register resources generated from icons/resources.qrc
from code_intelligence.breadcrumb_symbols import scope_ranges
from code_intelligence.command_palette import CommandPaletteDialog
from code_intelligence.command_registry import CommandRegistry
from code_intelligence.detachable_tabs import DetachableTabView
from code_intelligence.document_page import DocumentPage
from code_intelligence.document_state import DirtyViews, DocumentStateStore
from code_intelligence.file_watch_service import FileWatchService
from code_intelligence.find_replace import FindReplaceBar
from code_intelligence.locations_panel import LocationsPanel
from code_intelligence.performance import timed
from code_intelligence.performance_ui import PerformanceTools
from code_intelligence.snippet_catalog import SnippetCatalog
from code_settings.contrast import apply_preferences, read_preferences, write_preferences
from code_settings.design_settings import theme_qss
from con_term.console_widget import ConsoleWidget
from con_term.terminal_widget import TerminalWidget
from cozy.cat_controller import CatController
from git_implementation.git_service import GitService
from git_ui.commit_graph import CommitGraphPanel
from markdown_editor.markdowneditor import MarkdownEditor
from markdown_editor.preview_highlights import code_css, highlight_code_blocks
from markdown_editor.preview_style import build_preview_css, palette_from_theme, theme_styles
from markdown_python_editor import __version__
from markdowneditor_assets import asset_path
from markdowneditor_assets.icon_provider import themed_icon
from python_editor.python_runner import PythonRunner
from python_editor.pythoneditor import PythonEditor
from ruff_implementation.diagnostics_manager import DiagnosticsManager
from ruff_implementation.diagnostics_model import (
    Diagnostic,
    DiagnosticSeverity,
    Position,
    SourceRange,
)
from ruff_implementation.identifier_spelling import add_project_word
from ruff_implementation.provider_bridge import ProviderBridge
from ruff_implementation.ruff_diagnostics_model import RuffSeverity
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.ruff_lsp_controller import RuffLspController
from ruff_implementation.service_health import ServiceHealth
from ruff_implementation.spelling import SpellingProvider
from side_bar_widgets.breadcrumbs import Breadcrumbs
from side_bar_widgets.code_outline import CodeOutlineTree
from side_bar_widgets.empty_states import EmptyState
from side_bar_widgets.file_manager import FileManager
from side_bar_widgets.fuzzy_searcher import SearchItem, SearchWorker
from side_bar_widgets.problems_panel import ProblemsPanel
from side_bar_widgets.status_item import StatusItem
from side_bar_widgets.welcome_screen import TEMPLATES, WelcomeScreen

# Runtime display and update comparison use the same value that setuptools
# writes into wheel metadata. Prefixing "v" is presentation only.
APP_VERSION = f"v{__version__}"

# Markdown is untrusted document content. Only presentation-oriented HTML is allowed onto the JavaScript-enabled preview.
# Event attributes, script/style, iframes, object/embed, and javascript:/data: URLs are intentionally excluded.
MARKDOWN_ALLOWED_TAGS = frozenset(
    bleach.sanitizer.ALLOWED_TAGS
    | {
        "p","pre","code","h1","h2","h3","h4","h5","h6",
        "br","hr","blockquote","ul","ol","li","table","thead",
        "tbody","tr","th","td","img","del","sup","sub", "div",
    }
)

# Classes written by the admonition extension (!!! note). Any other class
# value on <div>/<p> is removed, so documents cannot borrow preview styles.
ADMONITION_CLASSES = frozenset({
    "admonition", "admonition-title", "note", "tip", "hint", "important",
    "warning", "caution", "attention", "danger", "error",
})

def _allow_admonition_class(_: str, name: str, value: str) -> bool:
    """bleach attribute filer: keep class only when every woed is an admonition class.
    
    bleach class is a (tag, name, value); the tag is not needed, so its named _.
    """
    return name == "class" and set(value.split()) <= ADMONITION_CLASSES

MARKDOWN_ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
    "code": ["class"],
    "th": ["align"],
    "td": ["align"],
    "div": _allow_admonition_class,
    "p": _allow_admonition_class,
}
MARKDOWN_ALLOWED_PROTOCOLS = frozenset({"http", "https", "mailto"})

# Path.suffix includes the leading dot and matching is case-insensitive.
PYTHON_SUFFIXES = frozenset({".py", ".pyw", ".pyi"})

UTF8_BOM = b"\xef\xbb\xbf"

def is_python_path(path: Path) -> bool:
    """Return one canonical answer for every editor-mode decision."""
    return Path(path).suffix.lower() in PYTHON_SUFFIXES

def disk_digest(path: Path) -> bytes:
    """Hash current bytes so timestamp-only changes do not cause conflicts."""
    return hashlib.sha256(path.read_bytes()).digest()


def save_target(path: Path) -> Path:
    """Preserve a symlink by atomically replacing its target, not the link."""
    path = Path(path)
    if path.is_symlink():
        # strict=True rejects broken links instead of replacing them silently.
        return path.resolve(strict=True)
    return path

def _excepthook(exc_type, exc, tb):
    try:
        log_dir = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "crash_log.txt"
        if log_path.exists() and log_path.stat().st_size > 1024 * 1024:
            rotated = log_dir / "crash_log.1.txt"
            rotated.unlink(missing_ok=True)
            log_path.replace(rotated)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}]\n")
            traceback.print_exception(exc_type, exc, tb, file=f)
    except OSError:
        pass
    traceback.print_exception(exc_type, exc, tb)  # also as stderr


sys.excepthook = _excepthook


def resource_path(relative_path: str) -> str:
    """Return an installed/source-safe path to a runtime asset.

    Runtime assets are owned by the ``markdowneditor_assets`` package. Keeping
    this wrapper preserves existing call sites while removing assumptions that
    CSS/icons/themes live beside ``main.py``.
    """
    return asset_path(relative_path)


class MainWindow(QMainWindow):
    """Manage editor, tabs, shared services, menus and application shutdown."""
    update_available = pyqtSignal(str, str)
    update_check_finished = pyqtSignal(bool, str)
    WIDTH = 1400
    HEIGHT = 900

    @staticmethod
    def _discover_workspace_root(folder: Path) -> Path:
        """Return the nearest project/config root containing ``folder``.

        Ruff configuration and Git roots commonly live above a selected
        subfolder. The nearest directory containing a Ruff configuration,
        ``pyproject.toml``, or ``.git`` wins; otherwise the selected folder is
        itself the workspace.
        """
        folder = Path(folder).expanduser().resolve()
        markers = ("pyproject.toml", "ruff.toml", ".ruff.toml", ".git")
        for candidate in (folder, *folder.parents):
            if any((candidate / marker).exists() for marker in markers):
                return candidate
        return folder

    def __init__(self) -> None:
        """Initialize this main component."""
        super().__init__()
        self.update_check_finished.connect(self._show_update_check_result)
        self.documents = DocumentStateStore(self)
        self._dirty_editors = DirtyViews(self.documents)
        self.python_runner = PythonRunner(self)
        self.settings = QSettings("CodeEditor", "CodeEditor")
        self._hacker = self.settings.value("theme", "theme.json", type=str) == "hacker.json"
        self._pre_hacker_theme = "theme.json"
        # Load the saved recent files list, default to empty list
        self.recent_files = self.settings.value("recent_files", [], type=list)
        self.ruff_save_mode = self.settings.value("ruff_save_mode", "safe_format", type=str)
        self.update_available.connect(self._show_update_dialog)
        # retirement statement of all the Python workers
        self._retired_editors = set()

        # Detect if running as a bundled exe
        if hasattr(sys, "_MEIPASS"):
            # Running as PyInstaller exe — sys.executable is the editor itself.
            # Try to find a real Python installation on the system.
            import shutil

            found_python = shutil.which("python") or shutil.which("python3")
            if found_python:
                self.python_runner.set_interpreter(found_python)
            else:
                # No Python found — load from settings or let user pick
                saved = self._load_interpreter()
                if saved != sys.executable:
                    self.python_runner.set_interpreter(saved)
                else:
                    # Prompt user to select a Python interpreter
                    QMessageBox.warning(
                        self,
                        "Python Interpreter Required",
                        "No Python installation found.\n"
                        "Please select your Python interpreter (python.exe).",
                    )
                    self.choose_interpreter()
        else:
            # Running from source — sys.executable is the real Python
            self.python_runner.set_interpreter(self._load_interpreter())

        # The initial file-manager root is cwd for source/wheel launches and
        # home for the bundled executable. Ruff must use the same project view.
        initial_folder = Path.home() if hasattr(sys, "_MEIPASS") else Path.cwd()
        self._workspace_root = self._discover_workspace_root(initial_folder)

        self.ruff_lsp_client = RuffLspClient(
            python_executable=self.python_runner.interpreter,
            workspace_root=self._workspace_root,
            parent=self,
        )
        self.ruff_lsp_client.server_error.connect(self._on_ruff_lsp_error)
        self.ruff_lsp_client.start()

        self.console = None  # will be created in set_up_console_dock
        self.terminal = None
        self.python_editor_active = False
        self.current_file = None
        self.md = markdown.Markdown(
            extensions=[
                "extra",
                "toc",
                "sane_lists",
                "nl2br",
                "admonition",
                "smarty",
                "meta",
            ]
        )
        self._preview_css = build_preview_css()
        self.init_ui()
        self.performance_tools = PerformanceTools(self)
        self._install_minimap()
        self._install_folding()
        self._install_snippets()
        self._install_file_watching()
        self._install_document_tabs()
        self._install_references()
        self._install_problems()
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self.service_health = ServiceHealth(self)
        self._install_command_palette()
        
        self.outline_empty = EmptyState(self.outline_tree, 'No outline entries.\nOpen a document with headings or declarations.')
        self.search_empty = EmptyState(self.search_list_view, 'No search result.\nEnter a query above to search this workspace.')
        
        self.encoding_status = StatusItem('UTF-8', self._choose_document_encoding, self)
        self.eol_status = StatusItem('LF', self._choose_document_eol, self)
        self.indent_status = StatusItem('Spaces: 4', self._choose_document_indent, self)
        self.interpreter_status = StatusItem('Python', self.choose_interpreter, self)
        self.document_status = QLabel(self)
        for item in (self.encoding_status, self.eol_status, self.indent_status, self.interpreter_status, self.document_status):
            self.statusBar().addPermanentWidget(item)
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_document_status)
        self._status_timer.start(250)
        
        density: str = self.settings.value('layout_density', 'comfortable', type=str)
        self._apply_density(density if density in {'compact', 'comfortable'} else 'comfortable')

        self.breadcrumbs = Breadcrumbs(self)
        self.breadcrumb_bar = QToolBar('Breadcrumbs', self)
        self.breadcrumbs.configure_toolbar(self.breadcrumb_bar)
        self.breadcrumb_bar.addWidget(self.breadcrumbs)
        # Give the path its own row if another top toolbar already exists.
        self.addToolBarBreak(Qt.TopToolBarArea)
        self.addToolBar(Qt.TopToolBarArea, self.breadcrumb_bar)
        self.breadcrumbs.directory_requested.connect(self._reveal_breadcrumb)
        self.breadcrumbs.line_requested.connect(self._jump_breadcrumb)
        self._breadcrumb_timer = QTimer(self)
        self._breadcrumb_timer.setSingleShot(True)
        self._breadcrumb_timer.setInterval(180)
        self._breadcrumb_timer.timeout.connect(self._refresh_breadcrumbs)
        self.tab_view.currentEditorChanged.connect(lambda *args: self._refresh_breadcrumbs())
        # Also catches Save As / rename without rewriting their save lifecycle.
        self._breadcrumb_path_timer = QTimer(self)
        self._breadcrumb_path_timer.timeout.connect(self._refresh_breadcrumbs)
        self._breadcrumb_path_timer.start(500)

        if hasattr(sys, "_MEIPASS"):
            # We're running as a bundled exe
            import os

            home = os.path.expanduser("~")
            self.file_manager.model.setRootPath(home)
            self.file_manager.setRootIndex(self.file_manager.model.index(home))
        # Reopen the tabs from the previous sessions (no-op when
        # the feature is disabled or nothing was saved)
        self._apply_settings(self._load_settings())
        if self._hacker:
            self._set_scanlines_visible(True)
        self._restore_session()
        self._install_welcome()

    def init_ui(self):
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(100)
        self._debounce.timeout.connect(self.render_preview)

        self.setWindowTitle("Code Editor")
        self.setWindowIcon(QIcon(resource_path("icons/app-icon-256.png")))
        self.resize(self.WIDTH, self.HEIGHT)
        self.window_font = QFont("sans-serif")
        self.window_font.setPointSize(13)
        self.setFont(self.window_font)

        qss_path = resource_path("css/style.qss")
        print(f"QSS path: {qss_path}")
        print(f"QSS exists: {os.path.exists(qss_path)}")
        try:
            with open(qss_path) as f:
                self.setStyleSheet(f.read())
        except FileNotFoundError as e:
            print(f"STYLESHEET ERROR: {e}")
            # Fallback: apply basic dark styling inline
            self.setStyleSheet("""
                QMainWindow { background-color: #1e1f22; color: #d3d3d3; }
                QMenuBar { background-color: #2d2d2d; color: floralwhite; }
                QTabWidget { background-color: #1e1f22; color: #d3d3d3; }
            """)
        
        self._base_qss = self.styleSheet()
        self.setStyleSheet(self._base_qss + "\n" + theme_qss())
        
        self._outline_debounce = QTimer(self)
        self._outline_debounce.setSingleShot(True)
        self._outline_debounce.setInterval(500)
        # BUGFIX: was connected to its own start() -> restarted itself forever
        self._outline_debounce.timeout.connect(self._update_outline)

        self.set_up_menu()
        self.set_up_body()

        self._git_refresh_timer = QTimer(self)
        self._git_refresh_timer.setInterval(15000)
        self._git_refresh_timer.timeout.connect(self._refresh_git_state)
        self._git_refresh_timer.start()

        # Find/Replace bar. Hidden by default
        self.find_bar = FindReplaceBar(show_replace=False, parent=self)
        self.find_bar.hide()

        # Connect the find bar's signals to our search methods
        self.find_bar.find_next_requested.connect(self._do_find_next)
        self.find_bar.find_prev_requested.connect(self._do_find_prev)
        self.find_bar.replace_requested.connect(self._do_replace)
        self.find_bar.replace_all_requested.connect(self._do_replace_all)

        self.set_up_console_dock()

        self.statusBar().setFont(self.window_font)
        self.statusBar().setStyleSheet("""
                color: #CCCCCC;
        """)
        self.statusBar().showMessage(f"Interpreter: {self.python_runner.interpreter}")
        self.cursor_pos_label = QLabel("Ln 1, Col 1")
        self.cursor_pos_label.setStyleSheet("color: #888; padding: 0 10px;")
        self.statusBar().addPermanentWidget(self.cursor_pos_label)

        # --- Cozy Mode: the status bar cat ---------------------------------------------------------- #
        self.cat = CatController(self)
        self.statusBar().addPermanentWidget(self.cat)

        from cozy.neko import NekoChaser

        self.neko = NekoChaser(self)
        self.neko.start()

        # C2: level-ups plat rhe Dance frames and announce themselves
        self.cat.level_up.connect(
            lambda lvl, title: self.statusBar().showMessage(
                f"Cat leveled up: {title} (level {lvl})", 3000
            )
        )

        # C1: pet milestones (achievement logic lives in the handler, NOT in the lambda
        # keep lambdas dump, they cannot be extended
        self.cat.petted.connect(self._on_cat_petted)

        from cozy.power_mode import PowerModeController

        # Honor the saved Power Mode states from the View menu dropdown.
        self.power = PowerModeController(
            self,
            enabled=self.power_mode_action.isChecked(),
            shake_intensity=1,
            particles_on=self.power_particles_action.isChecked(),
            shake_on=self.power_shake_action.isChecked(),
            glow_enabled=self.power_glow_action.isChecked(),
        )

        self.python_runner.process_started.connect(self._on_run_started)
        self.python_runner.process_finished.connect(self._on_run_finished)

        # Word count label - shows "Words: X | Chars: Y"
        self.word_count_label = QLabel("Words: 0 | Chars: 0")
        self.word_count_label.setStyleSheet("color: #888; padding: 0 10px;")
        self.statusBar().addPermanentWidget(self.word_count_label)

        self.show()

        QTimer.singleShot(2000, lambda: self.check_for_updates(manual=False))

        # --- idle choreography: sleepy -> box -> sleep ------------------ #
        # Escalation ladder: 60 s idle = yawn; 3 min = deep sleep; 10 min =
        # the cat moves into a box (and pops back out when you return).
        # Timers re-arm on activity via _connect_editor's textChanged below.
        self._cat_sleepy_timer = QTimer(self)
        self._cat_sleepy_timer.setSingleShot(True)
        self._cat_sleepy_timer.timeout.connect(lambda: self.cat.set_state("sleepy", 120000))

        self._cat_sleep_timer = QTimer(self)
        self._cat_sleep_timer.setSingleShot(True)
        self._cat_sleep_timer.timeout.connect(lambda: self.cat.set_state("sleep", 300000))

        self._cat_box_timer = QTimer(self)
        self._cat_box_timer.setSingleShot(True)
        self._cat_box_timer.timeout.connect(self._cat_moves_into_box)

        self._arm_cat_timers()

        self.git_service = GitService(self)
        self.git_branch_label = QLabel("No Git repository", self)
        self.statusBar().addPermanentWidget(self.git_branch_label)

        self.git_graph = CommitGraphPanel(self)
        self.git_graph_dock = QDockWidget("Git History", self)
        self.git_graph_dock.setObjectName("GitHistoryDock")
        self.git_graph_dock.setWidget(self.git_graph)
        self._apply_git_history_theme(self._active_theme_path())
        self.addDockWidget(Qt.BottomDockWidgetArea, self.git_graph_dock)
        self.git_graph_dock.hide()

        self.git_service.snapshotReady.connect(self._on_git_snapshot)
        self.git_service.failed.connect(self._on_git_failure)
        # GitService is created after the body and menus, so startup refresh belongs
        # here, after all widgets and signals connections exists.
        self._refresh_git_state()

    def _on_git_snapshot(self, snapshot) -> None:
        """Update branch identity and graph from the same Git snapshot."""
        identity = snapshot.branch or (
            f"detached@{snapshot.head_short}" if snapshot.head_short else "unborn"
        )
        self.git_branch_label.setText(f"Git: {identity}")
        self.git_branch_label.setToolTip(str(snapshot.root))
        self.git_graph.set_snapshot(snapshot)

    def _apply_git_history_theme(self, theme_path) -> None:
        """Theme the history content, dock title, and current-branch indicator."""
        self.git_graph.apply_theme(theme_path)
        foreground = self.git_graph.palette().color(QPalette.Text).name()
        background = self.git_graph.background
        accent = self.git_graph.lane_color(0).name()
        self.git_graph_dock.setStyleSheet(
            f"QDockWidget#GitHistoryDock {{ color:{foreground}; }}"
            f"QDockWidget#GitHistoryDock::title {{ background:{background}; padding:6px; }}"
        )
        self.git_branch_label.setStyleSheet(f"color:{accent}; padding:0 8px; font-weight:600;")

    def _on_git_failure(self, message: str) -> None:
        """Clear stale repository identity without interrupting editing."""
        self.git_branch_label.setText("No Git repository")
        self.git_branch_label.setToolTip(message)
        
        # Do not call git_branch_label.clear(); that erases the message just set.
        self.git_graph.clear()

    def _refresh_git_state(self) -> None:
        """
        Refresh file colors and history for the current project root.
        
        The file-tree status checker and history service are seperate asynchronous
        components. One coordinator prevents manus, timers, and folder changes
        from refreshing only half of the Git UI.
        """
        file_manager = getattr(self, "file_manager", None)
        if file_manager is None:
            return
        
        file_manager.check_git_status()
        if hasattr(self, "git_service"):
            self._refresh_git_history()
            
    def _refresh_git_history(self) -> None:
        """Request history for the current FileManager root, if one is open."""
        folder = self.file_manager.current_folder
        if folder:
            self.git_service.refresh(Path(folder))

    def _arm_cat_timers(self):
        """(Re)start every idle-escalation timer. Called at startup and on
        every keystroke — a 60/180/600 s ladder, all restarting together."""
        self._cat_sleepy_timer.start(60000)
        self._cat_sleep_timer.start(90000)
        self._cat_box_timer.start(240000)

    def _cat_moves_into_box(self):
        """
        10 minutes idle: the cat moves into a box (Box1 frames) and dozes
        there (box_idle). When you type again, _connect_editor's textChanged
        pops it out with box_pop (Box2: rising out of the box) — a tiny
        welcome-back animation. DeadCat/lay_down have their own triggers
        (crash log / long combo) and stay out of this ladder.
        """
        self.cat.set_state("box", 5_000)
        self._cat_boxed = True
        QTimer.singleShot(5_000, lambda: self.cat.set_state("box_idle", 120_000))
    
    @timed("gui.outline")
    def _update_outline(self):
        editor = self.current_editor()
        if isinstance(editor, PythonEditor):
            self.outline_tree.update_outline(editor.text())

    def update_word_count(self):
        """Update the word/character count in the status bar."""
        editor = self.current_editor()

        # Only show word count for Markdown files
        if editor is None or not isinstance(editor, MarkdownEditor):
            self.word_count_label.setText("")
            return

        text = editor.text()
        # Count words: split the text by whitespace and count the pieces
        # split() with no argument splits on ANY whitespace (spaces, tabs, newlines) and removes empty strings automatically.
        words = len(text.split())

        # Count characters: len(text) includes whitespace and newlines
        chars = len(text)

        self.word_count_label.setText(f"Words: {words} | Chars: {chars}")

    def _on_cat_petted(self, total_pets: int):
        """
        C1: react to pet milestones.

        Fires on EVERY pet (the sigggnal carries the total), but the checks are
        exact matches so each milestone fires exactlz one. A >= check would re-triggggger
        on every pet past the treshold.

        :param total_pets: new lifetime pet count.
        """
        if total_pets == 1000:
            self.cat.set_party_hat(True)
            self.statusBar().showMessage("Achievement unlocked: Certified Cat Person", 5000)

    def _on_run_started(self):
        """
        C4: excited typing (Excited frames) while the process is alive.
        60 s duration: the finished handler overrides by priority —
        stretch/look_away/cry are priority 6, type_excited is 4.
        """
        self.cat.set_state("type_excited", 40000)

    def _on_run_finished(self, exit_code: int):
        """
        C4: stretch + XP on success; sad (look_away) or crying on failure.

        :param exit_code: process exit code; 0 = success
        """
        if exit_code == 0:
            self.cat.set_state("stretch", 2500)
            self.cat.add_xp(10)
            r = self.tab_view.geometry()  # center of the editor area
            self.power.particles.burst(
                r.width() // 2, r.height() // 3, count=40
            )  # big celebratory burst
        else:
            # Sad frames for a normal failure, Cry frames when the console
            # shows a traceback (crash). If you don't distinguish yet, use
            # look_away for both.
            self.cat.set_state("look_away", 3000)

    def _toggle_power_mode(self, on: bool):
        """
        B1/C7: master switch for Power Mode (View -> Power Mode -> Enabled).

        Turning it off also clears any in-flight particles, stops the
        shake and the glow (the controller's set_enabled does that), so
        nothing keeps playing after the switch. The individual effect
        toggles stay as they were and take effect again when the master
        switch is back on. Persisted in QSettings so the next launch
        starts in the same mode.

        :param on: True = Power Mode enabled (subject to effect toggles)
        """
        power = getattr(self, "power", None)
        if power is not None:
            power.set_enabled(on)
        self.settings.setValue("power_mode", on)
        self.statusBar().showMessage("Power Mode ON" if on else "Power Mode OFF", 2000)

    def _toggle_power_particles(self, on: bool):
        """B1: particles-only switch (View -> Power Mode -> Particles)."""
        power = getattr(self, "power", None)
        if power is not None:
            power.set_particles(on)
        self.settings.setValue("power_particles", on)
        self.statusBar().showMessage("Particles ON" if on else "Particles OFF", 2000)

    def _toggle_power_shake(self, on: bool):
        """B1: screen-shake-only switch (View -> Power Mode -> Screen Shake)."""
        power = getattr(self, "power", None)
        if power is not None:
            power.set_shake_enabled(on)
        self.settings.setValue("power_shake", on)
        self.statusBar().showMessage("Screen Shake ON" if on else "Screen Shake OFF", 2000)

    def _toggle_power_glow(self, on: bool):
        """C7: combo-glow-only switch (View -> Power Mode -> Combo Glow)."""
        power = getattr(self, "power", None)
        if power is not None:
            power.set_glow(on)
        self.settings.setValue("power_glow", on)
        self.statusBar().showMessage("Combo Glow ON" if on else "Combo Glow OFF", 2000)

    def _on_typing_xp(self):
        """
        C2: 1 XP per 10 textChanged invocations.

        Why count invocations instead of document length:
            textChanged also fires on deletions, pastes and programmatic setText. A length-based
            rule would grant XP for OPENING a big file; a fixed 10-invocation counter
            is immune to document size and direction fo the edit.
        """
        from cozy.cat_controller import XP_RULES

        self._xp_key_counter = getattr(self, "_xp_key_counter", 0) + 1
        if self._xp_key_counter >= XP_RULES["keys_per_xp"]:
            self._xp_key_counter = 0
            self.cat.add_xp(1)
    
    @timed("gui.dirty")
    def _on_editor_text_changed(self, editor):
        """Mark the specific editor that emitted textChanged as dirty."""
        if editor is None:
            return
        if getattr(editor, "_loading_text", False):
            return
        self._dirty_editors.add(editor)
        # DirtyViews emits stateChanged, which refreshes every view title/
        if editor is self.current_editor():
            self.update_word_count()
            if isinstance(editor, MarkdownEditor):
                self._debounce.start()

    def mark_editor_clean(self, editor):
        """Remove dirty state after a sucessfull save."""
        if editor is not None:
            self._clean_document(editor)
            if editor.path is not None:
                self.file_manager.check_git_status()

    def update_cursor_position(self, line: int, index: int):
        """
        Update the Ln/Col display in the status bar.

        QScintilla uses 0-based line and column numbers.
        Users expect 1-based, so we add 1 to both.
        """
        self.cursor_pos_label.setText(f"Ln {line + 1}, Col {index + 1}")

    def set_up_console_dock(self):
        """Create the bottom console panel."""
        self.console = ConsoleWidget(self.python_runner, self)
        self.console.run_btn.clicked.connect(self.run_current_file)

        dock = QDockWidget("Python Console", self)
        dock.setWidget(self.console)
        dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)

        dock.hide()
        self.console_dock = dock
        
        terminal_directory = (self._workspace_root if hasattr(sys, "_MEIPASS") else self.file_manager.current_folder or self._workspace_root)
        
        # Terminal (new)
        self.terminal = TerminalWidget(parent=self, working_directory=terminal_directory)
        t_dock = QDockWidget("Terminal", self)
        t_dock.setWidget(self.terminal)
        t_dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.BottomDockWidgetArea, t_dock)

        t_dock.hide()
        self.terminal_dock = t_dock
        # Menu shortcuts, Run, and the dock close button must update the icons too;
        dock.visibilityChanged.connect(lambda visible: self._set_sidebar_icon("console", visible))
        t_dock.visibilityChanged.connect(lambda visible: self._set_sidebar_icon("terminal", visible))
    
    def _set_sidebar_icon(self, name: str, active: bool):
            """Synchronize checked state with the tool's actual visibility."""
            button = self.sidebar_labels.get(name)
            if button is not None:
                button.setChecked(bool(active))
                
    def get_sidebar_label(self, path, name):
            """Keep the existing factory API while providing real keyboard activation."""
            button = QToolButton(self)
            button.setIcon(themed_icon(name))
            button.setIconSize(QSize(25, 25))
            button.setCheckable(True)
            button.setChecked('-active' in str(path))
            button.setFocusPolicy(Qt.StrongFocus)
            button.setToolTip(name.title())
            button.setAccessibleName(name.title())
            button.clicked.connect(lambda checked=False, tool=name: self.show_hide_tab(None, tool))
            return button

    def get_editor(self, path: Path | None = None, is_python_file=None) -> QsciScintilla:
        """Create the correct editor using the shared extension policy."""
        if path is not None and is_python_file is None:
            path = Path(path)
            is_python_file = is_python_path(path)
        elif is_python_file is None:
            is_python_file = self.python_editor_active

        if is_python_file:
            editor = PythonEditor(
                path=path,
                is_python_file=True,
                ruff_lsp_client=self.ruff_lsp_client,
            )
        else:
            editor = MarkdownEditor(path=path, is_python_file=False)

        saved = getattr(self, "_current_settings", None)
        if saved:
            self._apply_editor_settings(editor, saved)
        return editor
    
    def _breadcrumb_changed(self, editor):
        """Invalidate parsed scopes immediately; coalesce reparsing after typing."""
        editor._breadcrumb_scopes = None
        if editor is self.current_editor():
            self._breadcrumb_timer.start()
    
    @timed("gui.breadcrumbs")
    def _refresh_breadcrumbs(self):
        """Use cached scope ranges on cursor moves; never parse every caret step."""
        if not hasattr(self, 'breadcrumbs'):
            return
        editor = self.current_editor()
        if editor is None:
            self.breadcrumbs.hide()
            return
        self.breadcrumbs.show()
        scopes = getattr(editor, '_breadcrumb_scopes', None)
        if scopes is None and not self._breadcrumb_timer.isActive():
            scopes = scope_ranges(editor.text()) if isinstance(editor, PythonEditor) and editor.length() < 2_000_000 else ()
            editor._breadcrumb_scopes = scopes
        row = editor.getCursorPosition()[0]
        chain = sorted((s for s in (scopes or ()) if s[1] <= row <= s[2]), key=lambda s: s[3])
        self.breadcrumbs.set_location(getattr(editor, 'path', None), chain)

    def _jump_breadcrumb(self, line):
        """Navigate the current document without retaining stale tab references."""
        editor = self.current_editor()
        if editor is not None:
            editor.setCursorPosition(min(line, editor.lines() - 1), 0)
            editor.ensureLineVisible(line)
            editor.setFocus()

    def _reveal_breadcrumb(self, directory):
        """Reveal a directory without replacing the project's analysis root."""
        index = self.file_manager.model.index(directory)
        if index.isValid():
            self.side_panel.setCurrentWidget(self.file_manager_frame)
            self.side_panel.show()
            self.file_manager.setRootIndex(self.file_manager.model.index(str(Path(directory).parent)))
            self.file_manager.setCurrentIndex(index)
            self.file_manager.scrollTo(index)
            
    def _apply_density(self, value):
        """Apply only supported denisty values and persist the selection."""
        value = value if value in ('compact', 'comfortable') else 'comfortable'
        self.setStyleSheet(self._base_qss + '\n' + theme_qss(value))
        for widget in self.sidebar_labels.values():
            widget.setFixedSize(38 if value == 'compact' else 48, 38 if value == 'compact' else 48)
        self.settings.setValue('layout_density', value)
        
    @timed("gui.status")
    def _refresh_document_status(self):
        """Read only metadata and the selection, not the entire document."""
        editor = self.current_editor()
        for widget in (self.encoding_status, self.eol_status, self.indent_status):
            widget.setEnabled(editor is not None and not editor.isReadOnly())
        interpreter = str(self.python_runner.interpreter)
        self.interpreter_status.setText(Path(interpreter).name)
        self.interpreter_status.setToolTip(interpreter)
        if editor is None:
            self.document_status.setText('No document')
            return
        self.encoding_status.setText('UTF-8 BOM' if getattr(editor, '_utf8_bom', False) else 'UTF-8')
        self.eol_status.setText({editor.EolWindows: 'CRLF', editor.EolUnix: 'LF', editor.EolMac: 'CR'}[editor.eolMode()])
        self.indent_status.setText(f"{'Tabs' if editor.indentationsUseTabs() else 'Spaces'}: {editor.tabWidth()}")
        selected = len(editor.selectedText()) if editor.hasSelectedText() else 0
        activity = 'Running Python' if self.python_runner.is_running() else 'Idle'
        self.document_status.setText(f"Selected {selected} | {'Modified' if editor.isModified() else 'Saved'} | {activity}")
        
    def _choose_document_encoding(self):
        """Change the UTF-8 serialization flag and participate in dirty tracking."""
        editor = self.current_editor()
        if editor is None or editor.isReadOnly():
            return
        values = ['UTF-8', 'UTF8_BOM']
        value, ok = QInputDialog.getItem(self, 'Encoding', 'Save as:', values, int(getattr(editor, '_utf8_bom', False)), False)
        if ok and (value == values[1]) != getattr(editor, '_utf8_bom', False):
            editor._utf8_bom = value == values[1]
            editor.setModified(True)
            self._on_editor_text_changed(editor) 
        self._refresh_document_status()
        
    def _choose_document_eol(self):
        """"Convert line endings in one undo group and set the insertion mode."""
        editor = self.current_editor()
        if editor is None or editor.isReadOnly():
            return
        values = {'LF': editor.EolUnix, 'CRLF': editor.EolWindows, 'CR': editor.EolMac}
        value, ok = QInputDialog.getItem(self, 'line endings', 'Convert to:', list(values), 0, False)
        if ok:
            editor.beginUndoAction()
            try:
                editor.convertEols(values[value])
                editor.setEolMode(values[value])
            finally:
                editor.endUndoAction()
        self._refresh_document_status()

        
    def _choose_document_indent(self):
        """Change future indentation for this tab without rewriting existing text"""
        editor = self.current_editor()
        if editor is None:
            return
        value, ok = QInputDialog.getItem(self, 'Indentation', 'Mode:', ['Tabs: 4', 'Spaces: 2', 'Spaces: 4', 'Spaces: 8'], 2, False)
        if ok:
            editor.setIndentationsUseTabs(value.startswith('Tabs'))
            editor.setTabWidth(int(value[-1]))
            editor.setIndentationWidth(int(value[-1]))
        self._refresh_document_status()
    
    

    def current_editor(self):
        """Return the editor focused in the active tab group."""
        return self.tab_view.current_editor()

    def _connect_editor(self, editor: Any) -> None:
        """Connect all MainWindow signals required by an editor."""
        self._attach_document_view(editor)
        self._apply_minimap(editor)
        editor.textChanged.connect(lambda ed=editor: self._on_editor_text_changed(ed))
        editor.textChanged.connect(self._debounce.start)
        editor.textChanged.connect(self._outline_debounce.start)
        editor.textChanged.connect(lambda ed=editor: self._breadcrumb_changed(ed))
        editor.cursorPositionChanged.connect(lambda *args: self._refresh_breadcrumbs())
        editor.textChanged.connect(self.update_word_count)
        editor.textChanged.connect(self._on_typing_xp)
        editor.textChanged.connect(lambda: self.power.attach_editor(editor))
        editor.textChanged.connect(self._arm_cat_timers)
        editor.textChanged.connect(self._cat_unbox)
        editor.cursorPositionChanged.connect(
            lambda line, column, ed=editor: self._on_editor_cursor_changed(ed, line, column)
        )
        editor.cursorPositionChanged.connect(lambda line, column, ed=editor: self.sync_scroll(ed))
        editor.verticalScrollBar().valueChanged.connect(
            lambda value, ed=editor: self.sync_scroll(ed)
        )
        if isinstance(editor, PythonEditor):
            editor.goto_definition_requested.connect(self._open_file_at_position)
            editor.referencesReady.connect(lambda rows, ed=editor: self._show_references(ed, rows))
            editor.referencesFailed.connect(lambda message: self.statusBar().showMessage(message, 6000))
            if editor.ruff_lsp is not None:
                editor.ruff_lsp.diagnostics_changed.connect(self._on_ruff_diagnostics)

    def _cat_unbox(self):
        """
        If the cat was boxed (10+ min idle), pop it out on the first
        keystroke - then stop reacting until it boxes again.
        """
        if getattr(self, "_cat_boxed", False):
            self._cat_boxed = False
            self.cat.set_state("box_pop", 2000)

    def _on_ruff_lsp_error(self, message: str):
        """Expose Ruff LSP startup and protocol failures to the user."""
        print(f"Ruff LSP error {message}")
        self.statusBar().showMessage(message, 8000)

    def _on_ruff_diagnostics(self, editor: Any, diagnostics: list):
        """React only when this editor enters or leaves an issue state.

        State belongs to each editor because two tabs can have independent
        diagnostics. The term ``issues`` deliberately includes Ruff warnings,
        errors, and informational diagnostics, matching the previous UI intent.
        """
        if hasattr(self, "diagnostics_manager"):
            self._publish_problems(editor, diagnostics)
            
        had_issues = getattr(editor, "_had_ruff_issues", False)
        has_issues = bool(diagnostics)

        if has_issues and not had_issues:
            self.cat.set_state("alert", 2_000)
        elif had_issues and not has_issues:
            self.cat.add_xp(5)
            self.cat.set_state("stretch", 1_500)

        editor._had_ruff_issues = has_issues

    def _restart_ruff(self, python_executable: str | None = None, workspace_root: Path | None = None) -> None:
        """
        Replace the shared Ruff server after interpreter/workspace changes.

        Every open Python controller is reconnected to the new shared client.
        The old client then performs its asynchronous LSP shutdown. No editor
        owns a separate Ruff process.
        """
        executable = python_executable or self.python_runner.interpreter
        root = Path(workspace_root or self._workspace_root).resolve()
        self._workspace_root = root
        if hasattr(self, "providers"):
            self.providers.restart(executable)
        
        self.diagnostics_manager.clear_provider("ruff")
        self.references_panel.set_locations([])
        for view in self.tab_view.all_editors():
            if isinstance(view, PythonEditor):
                view.references_finder.invalidate()
        old_client = self.ruff_lsp_client
        client = RuffLspClient(
            python_executable=executable,
            workspace_root=root,
            parent=self,
        )
        client.server_error.connect(self._on_ruff_lsp_error)
        self.ruff_lsp_client = client

        for editor in self.tab_view.all_editors():
            if isinstance(editor, PythonEditor) and editor.ruff_lsp is not None:
                editor.ruff_lsp.set_client(client)

        old_client.shutdown()
        client.start()

    def _on_editor_cursor_changed(self, editor, line: int, column: int):
        """Update the status bar only for the focused editor."""
        if editor is not self.current_editor():
            return
        self.update_cursor_position(line, column)

    def set_up_menu(self):
        """Sets up the top area menu."""
        menu_bar = self.menuBar()
        
        density_menu = menu_bar.addMenu('Layout Denisty')
        for density in ('compact', 'comfortable'):
            density_menu.addAction(density.title()).triggered.connect(lambda checked=False, value=density: self._apply_density(value))

        # File menu
        file_menu = menu_bar.addMenu("File")

        new_file = file_menu.addAction("New")
        new_file.setShortcut("Ctrl+N")
        new_file.setShortcutContext(Qt.ApplicationShortcut)
        new_file.triggered.connect(self.new_file)

        open_file = file_menu.addAction("Open File")
        open_file.setShortcut("Ctrl+O")
        open_file.setShortcutContext(Qt.ApplicationShortcut)
        open_file.triggered.connect(self.open_file)

        # Open Recent submenu
        # addMenu returns a QMenu object. We store it as an instance
        # variable so we can rebuild it when the recent files list changes.
        self.recent_menu = file_menu.addMenu("Open Recent")
        self._update_recent_menu()

        open_folder = file_menu.addAction("Open Folder")
        open_folder.setShortcut("Ctrl+K")
        open_folder.setShortcutContext(Qt.ApplicationShortcut)
        open_folder.triggered.connect(self.open_folder)

        file_menu.addSeparator()
        save_file = file_menu.addAction("Save")
        save_file.setShortcut("Ctrl+S")
        save_file.setShortcutContext(Qt.ApplicationShortcut)
        save_file.triggered.connect(self.save_file)

        save_as = file_menu.addAction("Save As")
        save_as.setShortcut("Ctrl+Shift+S")
        save_as.setShortcutContext(Qt.ApplicationShortcut)
        save_as.triggered.connect(self.save_as)

        save_all_action = file_menu.addAction("Save All")
        save_all_action.setShortcut("Ctrl+Shift+A")
        save_all_action.setShortcutContext(Qt.ApplicationShortcut)
        save_all_action.triggered.connect(self.save_all)

        close_all_action = file_menu.addAction("Close All")
        close_all_action.setShortcut("Ctrl+Shift+W")
        close_all_action.setShortcutContext(Qt.ApplicationShortcut)
        close_all_action.triggered.connect(self._close_all_tabs)

        # Edit menu
        edit_menu = menu_bar.addMenu("Edit")

        undo_action = edit_menu.addAction("Undo")
        undo_action.setShortcut("Ctrl+Z")
        undo_action.setShortcutContext(Qt.ApplicationShortcut)
        undo_action.triggered.connect(self.undo)

        redo_action = edit_menu.addAction("Redo")
        redo_action.setShortcut("Ctrl+Shift+Z")
        redo_action.setShortcutContext(Qt.ApplicationShortcut)
        redo_action.triggered.connect(self.redo)

        edit_menu.addSeparator()

        cut_action = edit_menu.addAction("Cut")
        cut_action.setShortcut("Ctrl+X")
        cut_action.setShortcutContext(Qt.ApplicationShortcut)
        cut_action.triggered.connect(self.cut)

        copy_action = edit_menu.addAction("Copy")
        copy_action.setShortcut("Ctrl+C")
        copy_action.setShortcutContext(Qt.ApplicationShortcut)
        copy_action.triggered.connect(self.copy)

        paste_action = edit_menu.addAction("Paste")
        paste_action.setShortcut("Ctrl+V")
        paste_action.setShortcutContext(Qt.ApplicationShortcut)
        paste_action.triggered.connect(self.paste)

        edit_menu.addSeparator()

        select_all_action = edit_menu.addAction("Select All")
        select_all_action.setShortcut("Ctrl+A")
        select_all_action.setShortcutContext(Qt.ApplicationShortcut)
        select_all_action.triggered.connect(self.select_all)

        delete_line_action = edit_menu.addAction("Delete Line")
        delete_line_action.setShortcut("Ctrl+Shift+K")
        delete_line_action.setShortcutContext(Qt.ApplicationShortcut)
        delete_line_action.triggered.connect(self.delete_line)

        edit_menu.addSeparator()

        find_action = edit_menu.addAction("Find")
        find_action.setShortcut("Ctrl+F")
        find_action.setShortcutContext(Qt.ApplicationShortcut)
        find_action.triggered.connect(self.show_find_bar)

        replace_action = edit_menu.addAction("Replace")
        replace_action.setShortcut("Ctrl+H")
        replace_action.setShortcutContext(Qt.ApplicationShortcut)
        replace_action.triggered.connect(self.show_replace_bar)

        edit_menu.addSeparator()

        goto_action = edit_menu.addAction("Go to Line")
        goto_action.setShortcut("Ctrl+G")
        goto_action.setShortcutContext(Qt.ApplicationShortcut)
        goto_action.triggered.connect(self.goto_line)

        edit_menu.addSeparator()

        toggle_comment_action = edit_menu.addAction("Toggle Comment")
        toggle_comment_action.setShortcut("Ctrl+1")
        toggle_comment_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_comment_action.triggered.connect(self.toggle_comment)

        edit_menu.addSeparator()
        goto_definition_action = edit_menu.addAction("Go to Definition")
        goto_definition_action.setShortcut("F12")
        goto_definition_action.setShortcutContext(Qt.ApplicationShortcut)
        goto_definition_action.triggered.connect(self._trigger_goto_definition)

        # Mode menu
        mode_menu = menu_bar.addMenu("Mode")

        # change to Python-Editor
        self.python_editor_action = mode_menu.addAction("Python Editor")
        self.python_editor_action.setShortcut(QKeySequence("Ctrl+Shift+P"))
        self.python_editor_action.setShortcutContext(Qt.ApplicationShortcut)
        self.python_editor_action.triggered.connect(self.change_editor_python)

        # change to Markdown-Editor
        self.markdown_editor_action = mode_menu.addAction("Markdown Editor")
        self.markdown_editor_action.setShortcut(QKeySequence("Ctrl+Shift+M"))
        self.markdown_editor_action.setShortcutContext(Qt.ApplicationShortcut)
        self.markdown_editor_action.triggered.connect(self.change_editor_markdown)

        run_menu = self.menuBar().addMenu("Run")

        run_file_action = run_menu.addAction("Run File")
        run_file_action.setShortcut("F5")
        run_file_action.setShortcutContext(Qt.ApplicationShortcut)
        run_file_action.triggered.connect(self.run_current_file)

        run_with_args_action = run_menu.addAction("Run with Arguments")
        run_with_args_action.setShortcut("Shift+F5")
        run_with_args_action.setShortcutContext(Qt.ApplicationShortcut)
        run_with_args_action.triggered.connect(self.run_with_arguments)

        run_selection_action = run_menu.addAction("Run Selection")
        run_selection_action.setShortcut("Ctrl+Return")
        run_selection_action.setShortcutContext(Qt.ApplicationShortcut)
        run_selection_action.triggered.connect(self.run_selection)

        stop_action = run_menu.addAction("Stop")
        stop_action.setShortcut("F6")
        stop_action.setShortcutContext(Qt.ApplicationShortcut)
        stop_action.triggered.connect(self.python_runner.stop)

        run_menu.addSeparator()

        interpreter_action = run_menu.addAction("Choose Interpreter...")
        interpreter_action.triggered.connect(self.choose_interpreter)

        # Viewmenu for toggling the Sidebar

        view_menu = self.menuBar().addMenu("View")

        toggle_sidebar_action = view_menu.addAction("Toggle Sidebar")
        toggle_sidebar_action.setShortcut("Ctrl+B")
        toggle_sidebar_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_sidebar_action.triggered.connect(self.toggle_sidebar)

        toggle_preview_action = view_menu.addAction("Toggle Preview")
        toggle_preview_action.setShortcut("Ctrl+J")
        toggle_preview_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_preview_action.triggered.connect(self.toggle_preview)

        toggle_console_action = view_menu.addAction("Toggle Console")
        toggle_console_action.setShortcut("Ctrl+Shift+-")
        toggle_console_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_console_action.triggered.connect(self.toggle_console)

        toggle_terminal_action = view_menu.addAction("Toggle Terminal")
        toggle_terminal_action.setShortcut("Ctrl+Shift+]")
        toggle_terminal_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_terminal_action.triggered.connect(self.toggle_terminal)

        view_menu.addSeparator()

        split_right_action = view_menu.addAction("Split Right")
        split_right_action.setShortcut("Ctrl+Alt+Right")
        split_right_action.setShortcutContext(Qt.ApplicationShortcut)
        split_right_action.triggered.connect(self.split_current_editor_right)

        unsplit_action = view_menu.addAction("Unsplit")
        unsplit_action.setShortcut("Ctrl+Alt+Left")
        unsplit_action.setShortcutContext(Qt.ApplicationShortcut)
        unsplit_action.triggered.connect(self.unsplit_active_group)

        view_menu.addSeparator()

        fullscreen_editor = view_menu.addAction("Fullscreen")
        fullscreen_editor.setShortcut("F11")
        fullscreen_editor.setShortcutContext(Qt.ApplicationShortcut)
        fullscreen_editor.triggered.connect(self._show_full_screen)

        starting_window_size = view_menu.addAction("Startup Window Size")
        starting_window_size.setShortcut("Shift+F11")
        starting_window_size.setShortcutContext(Qt.ApplicationShortcut)
        starting_window_size.triggered.connect(self._startup_window_size)

        view_menu.addSeparator()

        git_refresh_action = view_menu.addAction("Refresh Git Status")
        git_refresh_action.setShortcut("Ctrl+Shift+G")
        git_refresh_action.setShortcutContext(Qt.ApplicationShortcut)
        git_refresh_action.triggered.connect(self._refresh_git_state)
        
        toggle_git_history_action = view_menu.addAction("Toggle Git History")
        toggle_git_history_action.setShortcut("Ctrl+Alt+G")
        toggle_git_history_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_git_history_action.triggered.connect(self._toggle_git_history)

        settings_action = view_menu.addAction("Settings")
        settings_action.setShortcut("Ctrl+Alt+S")
        settings_action.setShortcutContext(Qt.ApplicationShortcut)
        settings_action.triggered.connect(self.open_settings)

        hacker_action = view_menu.addAction("Hacker-Mode")
        hacker_action.setShortcut("Ctrl+Shift+H")
        hacker_action.setShortcutContext(Qt.ApplicationShortcut)
        hacker_action.setCheckable(True)
        hacker_action.setChecked(self._hacker)
        hacker_action.toggled.connect(self.set_hacker_mode)
        self.hacker_action = hacker_action

        # B1/C7: Power Mode dropdown — master switch plus one toggle per
        # effect. All four states persist in QSettings (power_mode,
        # power_particles, power_shake, power_glow) like ruff_save_mode.
        # The handlers guard on self.power because the menu is built
        # before the controller is created in init_ui().
        power_menu = view_menu.addMenu("Power Mode")

        self.power_mode_action = power_menu.addAction("Enabled")
        self.power_mode_action.setCheckable(True)
        self.power_mode_action.setChecked(self.settings.value("power_mode", True, type=bool))
        self.power_mode_action.setShortcut("Ctrl+Shift+X")
        self.power_mode_action.setShortcutContext(Qt.ApplicationShortcut)
        self.power_mode_action.toggled.connect(self._toggle_power_mode)

        power_menu.addSeparator()

        self.power_particles_action = power_menu.addAction("Particles")
        self.power_particles_action.setCheckable(True)
        self.power_particles_action.setChecked(
            self.settings.value("power_particles", True, type=bool)
        )
        self.power_particles_action.toggled.connect(self._toggle_power_particles)

        self.power_shake_action = power_menu.addAction("Screen Shake")
        self.power_shake_action.setCheckable(True)
        self.power_shake_action.setChecked(self.settings.value("power_shake", True, type=bool))
        self.power_shake_action.toggled.connect(self._toggle_power_shake)

        self.power_glow_action = power_menu.addAction("Combo Glow")
        self.power_glow_action.setCheckable(True)
        self.power_glow_action.setChecked(self.settings.value("power_glow", True, type=bool))
        self.power_glow_action.toggled.connect(self._toggle_power_glow)

        help_menu = menu_bar.addMenu("Help")

        check_updates_action = help_menu.addAction("Check for Updates")
        check_updates_action.triggered.connect(lambda: self.check_for_updates(manual=True))
        
        # Stable IDs survive translated or renamed menu labels.
        new_file.setObjectName("menu.new_file")
        open_file.setObjectName("menu.open_file")
        open_folder.setObjectName("menu.open_folder")
        save_file.setObjectName("menu.save_file")
        save_as.setObjectName("menu.save_as")
        save_all_action.setObjectName("menu.save_all_action")
        close_all_action.setObjectName("menu.close_all_action")
        undo_action.setObjectName("menu.undo_action")
        redo_action.setObjectName("menu.redo_action")
        cut_action.setObjectName("menu.cut_action")
        copy_action.setObjectName("menu.copy_action")
        paste_action.setObjectName("menu.paste_action")
        select_all_action.setObjectName("menu.select_all_action")
        delete_line_action.setObjectName("menu.delete_line_action")
        find_action.setObjectName("menu.find_action")
        replace_action.setObjectName("menu.replace_action")
        goto_action.setObjectName("menu.goto_action")
        toggle_comment_action.setObjectName("menu.toggle_comment_action")
        goto_definition_action.setObjectName("menu.goto_definition_action")
        run_file_action.setObjectName("menu.run_file_action")
        run_with_args_action.setObjectName("menu.run_with_args_action")
        run_selection_action.setObjectName("menu.run_selection_action")
        stop_action.setObjectName("menu.stop_action")
        interpreter_action.setObjectName("menu.interpreter_action")
        toggle_sidebar_action.setObjectName("menu.toggle_sidebar_action")
        toggle_console_action.setObjectName("menu.toggle_console_action")
        toggle_terminal_action.setObjectName("menu.toggle_terminal_action")
        split_right_action.setObjectName("menu.split_right_action")
        unsplit_action.setObjectName("menu.unsplit_action")
        fullscreen_editor.setObjectName("menu.fullscreen_editor")
        starting_window_size.setObjectName("menu.starting_window_size")
        git_refresh_action.setObjectName("menu.git_refresh_action")
        toggle_git_history_action.setObjectName("menu.toggle_git_history_action")
        settings_action.setObjectName("menu.settings_action")
        hacker_action.setObjectName("menu.hacker_action")
        check_updates_action.setObjectName("menu.check_updates_action")


    def split_current_editor_right(self):
        editor = self.current_editor()

        if editor is None:
            return

        self.tab_view.split_right(editor)

    def unsplit_active_group(self):
        self.tab_view.unsplit_active_group()
    
    def _toggle_git_history(self) -> None:
        """Show or hide Git history dock created during startup."""
        self.git_graph_dock.setVisible(not self.git_graph_dock.isVisible())
    
    def _trigger_goto_definition(self):
        editor = self.current_editor()
        if isinstance(editor, PythonEditor):
            editor.goto_definition()

    def _open_file_at_position(self, file_path: str, line: int, column: int):
        """Open a file and jump to a specific line/column."""
        editor = self.set_new_tab(Path(file_path))
        if editor is None:
            return
        editor.setCursorPosition(line, column)
        editor.ensureLineVisible(line)
        editor.setFocus()


    def save_all(self):
        saved_count = 0
        original_editor = self.current_editor()

        for editor in list(self.tab_view.all_editors()):
            if editor not in self._dirty_editors:
                continue
            path = getattr(editor, "path", None)

            if path is None:
                self.tab_view.focus_editor(editor)
                if self.save_as():
                    saved_count += 1
                    continue
                break
            if self._save_editor_to_path(editor, Path(path)):
                saved_count += 1

        if original_editor is not None:
            self.tab_view.focus_editor(original_editor)

        self.statusBar().showMessage(
            f"Saved {saved_count} file(s)",
            3000,
        )

    def _update_recent_menu(self):
        """Rebuild the 'Open Recent' submenu from the recent_files list."""
        self.recent_menu.clear()

        if not self.recent_files:
            empty_action = self.recent_menu.addAction("(No recent files)")
            empty_action.setEnabled(False)
            return

        for path in self.recent_files:
            action = self.recent_menu.addAction(Path(path).name)
            action.setData(path)
            action.triggered.connect(lambda checked, p=path: self.open_recent_file(p))

    def open_recent_file(self, path: str):
        """Open a file from the recent files list."""
        file_path = Path(path)
        if not file_path.exists():
            QMessageBox.information(
                self, "File Not Found", f"The file '{file_path.name}' no longer exists."
            )
            self.recent_files.remove(path)
            self._save_recent_files()
            self._update_recent_menu()
            return
        self.set_new_tab(file_path)

    def _add_to_recent_files(self, path: str):
        """Add a file path to the recent files list (max 10)."""
        path = str(path)

        if path in self.recent_files:
            self.recent_files.remove(path)

        self.recent_files.insert(0, path)
        self.recent_files = self.recent_files[:10]
        self._save_recent_files()
        self._update_recent_menu()

    def _save_recent_files(self):
        """Persist the recent files list to QSettings."""
        self.settings.setValue("recent_files", self.recent_files)
        self._refresh_welcome()

    def _show_full_screen(self):
        self.setWindowState(Qt.WindowState.WindowMaximized)
        self.show()

    def _startup_window_size(self):
        self.setWindowState(Qt.WindowState.WindowNoState)
        self.resize(self.WIDTH, self.HEIGHT)
        self.show()

    def toggle_comment(self):
        """Toggle # comment on the current line or selected lines."""
        editor = self.current_editor()
        if editor is None:
            return

        if not isinstance(editor, PythonEditor):
            return

        if editor.hasSelectedText():
            self._toggle_comment_selection(editor)
        else:
            self._toggle_comment_single_line(editor)

    def _toggle_comment_single_line(self, editor):
        """Toggle comment on the line where the cursor currently is."""
        line, _ = editor.getCursorPosition()

        # Read the text of the current line
        # editor.text(line) returns the text of line `line`INCLUDING the newline
        line_text = editor.text(line)

        stripped = line_text.lstrip()
        if stripped.startswith("#"):
            # Uncomment: remove the first # we find
            hash_pos = line_text.index("#")

            # Check if there's a space after # (common fomratting: "# code")
            if hash_pos + 1 < len(line_text) and line_text[hash_pos + 1] == " ":
                # Remove just "# + space"
                editor.setSelection(line, hash_pos, line, hash_pos + 2)
            else:
                # Remove just "#"
                editor.setSelection(line, hash_pos, line, hash_pos + 1)
            editor.replace("")
        else:
            # Comment: insert "# " at the beginning of the line
            # insertAt(text, line, index) inserts text at the given position
            editor.insertAt("# ", line, 0)
        # Move cursor back to a sensible position
        editor.setCursorPosition(line, 0)
        editor.ensureLineVisible(line)

    def _toggle_comment_selection(self, editor):
        """Toggle comments on all lines in the current selection."""
        # Get the selection boundaries
        # getSelection returns (lineFrom, indexFrom, lineTo, indexTo)
        line_from, index_from, line_to, index_to = editor.getSelection()

        if line_from > line_to:
            line_from, line_to = line_to, line_from

        first_line_text = editor.text(line_from)
        is_commented = first_line_text.lstrip().startswith("#")

        # We need to modify lines from bottom to top when INSERTING text, because inserting at line N shifts all llines below it.
        # If we go top-to-bottom, line numbers would be wrong after the first insert.
        # When REMOVING text, we also go bottom-to-top to keep line numbers stable.

        if is_commented:
            # Uncomment all selected lines
            for line in range(line_to, line_from - 1, -1):
                line_text = editor.text(line)
                stripped = line_text.lstrip()
                if stripped.startswith("#"):
                    hash_pos = line_text.index("#")
                    if hash_pos + 1 < len(line_text) and line_text[hash_pos + 1] == " ":
                        editor.setSelection(line, hash_pos, line, hash_pos + 2)
                    else:
                        editor.setSelection(line, hash_pos, line, hash_pos + 1)
                    editor.replace("")
        else:
            # Comment ll selected lines
            # Go from BOTTOM to TOP so inserting "# " doesn't shift line numbers
            for line in range(line_to, line_from - 1, -1):
                editor.insertAt("# ", line, 0)
        # Restore the selection to cover all modified lines
        editor.setSelection(line_from, 0, line_to, editor.lineLength(line_to))

    def goto_line(self):
        """Open a dialog to jump to a specific line number."""
        editor = self.current_editor()
        if editor is None:
            return

        max_lines = editor.lines()
        # editor.lines () returns the total number of lines in the document.
        # We us this a sthe maximum value for the spin box so the user can't enter a line number that doesn't exitst.

        # QInputDialog.getInt shows a small dialog with a spin box.
        # Parameters: parent, title, label, default value, minimum, maximum
        # Returns: (value, ok) where ok is True if the user clicked ok
        # Docs: https://doc.qt.io/qt-5/qinputdialog.html#getInt
        line_num, ok = QInputDialog.getInt(
            self,
            "Go to Line",
            f"Line number (1-{max_lines}):",
            1,  # default value shown in the spin box
            1,  # minumum value
            max_lines,  # maximum value
        )

        if not ok:
            return

        target_line = line_num - 1
        editor.setCursorPosition(target_line, 0)
        editor.ensureLineVisible(target_line)
        editor.setFocus()

    def toggle_sidebar(self):
        """Hide/show the sidebar (side_bar + side_panel)."""
        # self.side_bar is the thin icon strip
        # self.side_panel is the wider panel with file manager / search
        currently_visible = self.side_bar.isVisible()
        self.side_bar.setVisible(not currently_visible)
        self.side_panel.setVisible(not currently_visible)

        # If showing, restore the splitter sizes so the panel has width
        if not currently_visible:
            # Give the sidebar 250px, let the editor and preview share the rest
            self.hs_split.setSizes([250, 1150])
        else:
            # Collapsing: set sidebar with to 0
            self.hs_split.setSizes([0, 1400])

    def toggle_preview(self):
        """Cycle only the active Markdown tab's source/split/preview mode."""
        page = self.tab_view.pages.get(self.current_editor())
        if page and page.web:
            index = page.MODES.index(page.mode)
            page.set_mode(page.MODES[(index + 1) % len(page.MODES)])

    def toggle_console(self):
        """Hide/show the Python console dock."""
        if self.console_dock.isVisible():
            self.console_dock.hide()
        else:
            self.console_dock.show()

    def toggle_terminal(self):
        """Show or hide the terminal dock"""
        if self.terminal_dock.isVisible():
            self.terminal_dock.hide()
        else:
            self.terminal_dock.show()

    def _current_python_editor(self):
        """Return a runnable Python editor or show one consistent message."""
        editor = self.current_editor()
        if not isinstance(editor, PythonEditor):
            self.statusBar().showMessage("Run commands are available only for Python files", 3000)
            return None
        return editor

    def run_with_arguments(self):
        editor = self._current_python_editor()
        if editor is None:
            return
        if editor.path is None:
            if not self.save_as():
                return
            editor = self.current_editor()
            if not isinstance(editor, PythonEditor) or editor.path is None:
                return
        elif not self.save_file():
            self.statusBar().showMessage("Run cancelled: save failed", 4000)
            return

        args, accepted = QInputDialog.getText(
            self,
            "Run with Arguments",
            "Command-line arguments",
            QLineEdit.Normal,
            "",
        )
        if not accepted:
            return
        self.console_dock.show()
        path = Path(editor.path)
        self.python_runner.run_file_with_args(path, args, cwd=path.parent)

    def run_current_file(self):
        editor = self._current_python_editor()
        if editor is None:
            return
        if editor.path is None:
            if not self.save_as():
                return
            editor = self.current_editor()
            if not isinstance(editor, PythonEditor) or editor.path is None:
                return
        elif not self.save_file():
            self.statusBar().showMessage("Run cancelled: save failed", 4000)
            return

        self.console_dock.show()
        path = Path(editor.path)
        self.python_runner.run_file(path, cwd=path.parent)

    def run_selection(self):
        editor = self._current_python_editor()
        if editor is None:
            return
        selected_text = editor.selectedText()
        if not selected_text:
            return
        cwd = Path(editor.path).parent if editor.path is not None else Path.cwd()
        self.console_dock.show()
        self.python_runner.run_code(selected_text, cwd=cwd)

    def choose_interpreter(self):
        """Let the user pick a Python executable."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Python Interpreter", "", "Python Executable (python.exe);;All Files (*)"
        )
        if path:
            previous = self.python_runner.interpreter
            self.python_runner.set_interpreter(path)
            self.statusBar().showMessage(f"Python Interpreter: {path}", 3000)
            self._save_interpreter(path)
            if previous != path and hasattr(self, "ruff_lsp_client"):
                self._restart_ruff(path)

    def _save_interpreter(self, path: str):
        """Persist the selected interpreter in the platform settings store."""
        self.settings.setValue("interpreter", path)
        self.settings.sync()

    def _load_interpreter(self) -> str:
        """Load a valid saved interpreter, or default to this Python."""
        path = self.settings.value("interpreter", sys.executable, type=str)
        return path if path and Path(path).is_file() else sys.executable

    def _load_settings(self) -> dict:
        """
        Load all user preferences from the platform-native QSettings store.
        """

        # --- QSettings side --- #
        # .value(key, default, type=) coerces the stored values: QSettings serialises booleans/ints as strings
        # on some platforms, and the type= argument converts them back safely.
        #
        # THEME-MANAGED values: font family/size and the paper color are NOT
        # stored in QSettings anymore — the active theme.json is their single
        # source of truth (read here, written by _write_theme_editor()).
        theme_editor = self._read_theme_editor()

        return {
            "interpreter": self.settings.value(
                "interpreter", self.python_runner.interpreter, type=str
            ),
            # BUGFIX: read/write key mismatch - this read "ruff_safe_mode"
            # while _save_settings() writes "ruff_save_mode", so the saved
            # Ruff mode never survived a restart.
            "ruff_save_mode": self.settings.value("ruff_save_mode", "safe_format", type=str),
            "font_family": theme_editor.get("font_family", "JetBrains Mono"),
            "font_size": theme_editor.get("font_size", 12),
            # paper: QSettings override (color picker) wins over the theme;
            # theme_paper is the theme's OWN value, so the dialog's
            # "Reset to theme" button can drop the override.
            "paper_color": (
                self.settings.value("paper_color", type=str)
                if self.settings.contains("paper_color")
                else None
            ),
            "theme_paper": theme_editor.get("paper_color", "#1e1f22"),
            "tab_width": self.settings.value("tab_width", 4, type=int),
            "word_wrap": self.settings.value("word_wrap", False, type=bool),
            "restore_tabs": self.settings.value("restore_tabs", True, type=bool),
            "theme": self.settings.value("theme", "theme.json", type=str),
            "line_numbers": self.settings.value("line_numbers", True, type=bool),
            "highlight_line": self.settings.value("highlight_line", True, type=bool),
            **read_preferences(self.settings),
        }

    def _save_settings(self, new_settings: dict):
        """Persist an edited settings dictionary to QSettings.
        Called only after the user clicked Save in the dialog.

        Parameters
        ----------
        new_settings : dict
            The dictionary returned by SettingsDialog.get_settings().
        """
        self.settings.setValue("interpreter", new_settings["interpreter"])

        # --- QSettings -------------------------------------------------- #
        # NOTE: font_family / font_size are NOT QSettings keys anymore —
        # they live in the active theme.json (see _write_theme_editor()).
        for key in (
            "ruff_save_mode",
            "tab_width",
            "word_wrap",
            "restore_tabs",
            "theme",
            "line_numbers",
            "highlight_line",
        ):
            self.settings.setValue(key, new_settings[key])
        if new_settings.get("paper_color") is None:
            self.settings.remove("paper_color")
        else:
            self.settings.setValue("paper_color", new_settings["paper_color"])
        write_preferences(self.settings, new_settings)
        self.settings.sync()

    def open_settings(self):
        """Open the settings dialog and apply the result if Save was hit.

        Flow: build dialog from current values → exec_() blocks until the
        dialog closes → on Accepted, persist and apply. exec_() runs a
        nested event loop, so the main window keeps painting while the
        dialog is open, but no other user code in this method runs until
        the dialog is dismissed (standard modal behaviour).
        """
        # Local import: the dialog module is only needed here, and a
        # local import keeps startup time down and avoids a hard
        # dependency if settings_dialog.py is temporarily broken.
        from code_settings.settings_dialog import SettingsDialog

        dialog = SettingsDialog(self._load_settings(), self)
        if dialog.exec_() == QDialog.Accepted:
            new_settings = dialog.get_settings()

            # Font changes are persisted INTO the active theme.json (its
            # editor.font block) — the theme is the single source of truth.
            # Everything else still goes through _save_settings/QSettings.
            if (new_settings["font_family"], new_settings["font_size"]) != (
                self._current_settings.get("font_family"),
                self._current_settings.get("font_size"),
            ):
                self._write_theme_editor(new_settings["font_family"], new_settings["font_size"])

            self._save_settings(new_settings)

            # ruff_save_mode is cached in __init__; keep the cache in
            # sync so _run_ruff_before_save() sees the new value
            # immediately (no restart needed).
            self.ruff_save_mode = new_settings["ruff_save_mode"]

            self._apply_settings(new_settings)
            self.statusBar().showMessage("Settings saved", 2000)

    def _apply_settings(self, settings: dict):
        """
        Push a settings dictionary onto every open editor.

        MultiTabView.all_editors() yields the editors of ALL tab groups
        (both halves of a split view), so one loop covers everything.
        The settings are also cached on self so new tabs opened later
        can inherit them via _apply_editor_settings().
        """
        self._current_settings = settings

        # The dock is created after startup settings; later changes retheme it.
        if hasattr(self, "git_graph"):
            self._apply_git_history_theme(self._theme_path(settings.get("theme")))

        for editor in self.tab_view.all_editors():
            self._apply_editor_settings(editor, settings)
        self._apply_preview_theme(settings)

        if settings["interpreter"]:
            previous = self.python_runner.interpreter
            self.python_runner.set_interpreter(settings["interpreter"])
            self.statusBar().showMessage(f"Interpreter: {self.python_runner.interpreter}", 3000)
            if previous != settings["interpreter"] and hasattr(self, "ruff_lsp_client"):
                self._restart_ruff(settings["interpreter"])
                
    
    def _apply_preview_theme(self, settings: dict) -> None:
        """Rebuild the preview style-sheet from the active theme and push it to every page.
        
        tab_view.pages also holds pages in detached windows. New pages read
        self._preview_css in _make_document_page(), so they start with it too.
        """
        theme_path = self._theme_path(settings.get("theme"))
        palette = palette_from_theme(theme_path, settings.get("paper-color") or None)
        self._preview_css = build_preview_css(palette) + code_css(theme_styles(theme_path))
        for page in self.tab_view.pages.values():
            page.set_css(self._preview_css)

    def set_hacker_mode(self, on: bool):
        """
        C17: the full bundle - CRT theme + sanlines in one switch.

        Reuses the settings machinery delliberately: theme switching, lexer recreation,
        thr margin color, fix and per-editor application were already built and debugged.
        Never write a second theme pipeline when one exists.

        :param on: True = hacker.json + scanlines; False = default theme
        """
        if on and not self._hacker:
            self._pre_hacker_theme = self.settings.value("theme", "theme.json", type=str)
        self._hacker = bool(on)
        self._set_scanlines_visible(self._hacker)

        settings = self._load_settings()
        settings["theme"] = "hacker.json" if self._hacker else self._pre_hacker_theme
        self._save_settings(settings)
        self._apply_settings(settings)

        self.statusBar().showMessage("HACK THE PLANET" if on else "Back to reality", 2500)

    def _set_scanlines_visible(self, visible: bool):
        from cozy.overlays import ScanlineOverlay

        if not hasattr(self, "scanlines"):
            self.scanlines = ScanlineOverlay(self)
        self.scanlines.setGeometry(self.rect())
        self.scanlines.setVisible(visible)
        if visible:
            self.scanlines.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "scanlines"):
            self.scanlines.setGeometry(self.rect())

    def _active_theme_path(self):
        """Absolute path of the theme file the settings currently name."""
        return self._theme_path(self.settings.value("theme", "theme.json", type=str))

    def _read_theme_editor(self) -> dict:
        """
        Read the editor section of the ACTIVE theme (font + paper).

        Returns a flat dict with font_family / font_size / paper_color so
        _load_settings can hand them to the Settings dialog like any other
        value. Falls back to JetBrains Mono 13 / #1e1f22 when the theme has
        no editor section (old themes keep working).

        The theme file is the single source of truth for these values —
        QSettings only stores WHICH theme is active.
        """
        # The packaged default remains available after a wheel installation.
        path = self._active_theme_path() or asset_path("themes/theme.json")
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            editor = data.get("theme", {}).get("editor", {})
            gfont = editor.get("font", {})
            return {
                "font_family": gfont.get("family", "JetBrains Mono"),
                "font_size": int(gfont.get("font-size", 13)),
                "paper_color": editor.get("paper-color", "#1e1f22"),
            }
        except (OSError, json.JSONDecodeError, ValueError):
            return {"font_family": "JetBrains Mono", "font_size": 13, "paper_color": "#1e1f22"}

    def _write_theme_editor(self, font_family: str, font_size: int) -> None:
        """
        Persist a font change INTO the active theme.json.

        This is the write side of the theme-as-source-of-truth model the
        user chose: the Settings dialog edits the theme file itself, so a
        font choice belongs to that theme and switching themes switches
        the font with it. Family and size are written to the GLOBAL
        editor.font block; per-style italic/weight in the syntax section
        are untouched.

        :param font_family: e.g. "JetBrains Mono"
        :param font_size: point size
        """
        source = self._active_theme_path()
        if not source:
            return
        theme_name = self.settings.value("theme", "theme.json", type=str)
        config_root = (
            Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)) / "themes"
        )
        config_root.mkdir(parents=True, exist_ok=True)
        path = config_root / theme_name
        if not path.exists():
            shutil.copy2(source, path)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            editor = data.setdefault("theme", {}).setdefault("editor", {})
            editor.setdefault("font", {})
            editor["font"]["family"] = font_family
            editor["font"]["font-size"] = int(font_size)
            temporary = path.with_suffix(path.suffix + ".tmp")
            with open(temporary, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, path)
        except (OSError, json.JSONDecodeError) as e:
            if "temporary" in locals():
                temporary.unlink(missing_ok=True)
            self.statusBar().showMessage(f"Could not write theme: {e}", 4000)

    def _theme_path(self, theme_name):
        """Return a user override or packaged theme path.

        User-edited themes in the platform configuration directory take
        precedence. Otherwise the immutable JSON shipped in
        ``markdowneditor_assets/themes`` is used.
        """
        if not theme_name:
            return None

        user_candidate = (
            Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
            / "themes"
            / theme_name
        )
        if user_candidate.is_file():
            return str(user_candidate)

        packaged = Path(asset_path(f"themes/{theme_name}"))
        return str(packaged) if packaged.is_file() else None

    def _apply_editor_settings(self, editor, settings: dict):
        """
        Apply font/wrap/margin/theme settings to ONE editor.

        Split out of _apply_settings() so newly opened tabs (get_editor)
        can receive the same look without duplicating this code.
        """
        from PyQt5.Qsci import QsciScintilla

        from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
        from markdown_editor.markdowneditor import MarkdownEditor
        from python_editor.custompythonlexer import PyCustomLexer
        from python_editor.pythoneditor import PythonEditor

        # THEME-MANAGED STYLING: font family/size and the paper color now
        # come from the theme's editor section (the Settings dialog writes
        # them there — see _write_theme_editor). The lexers apply them to
        # every style themselves; main.py no longer fights the lexer with
        # editor-level font overrides. That fight is exactly why the old
        # code "worked" for Markdown (setFont on ALL styles) but was
        # invisible on Python (setDefaultFont only touched style 0).

        # Paper override from the Settings color picker (QSettings key,
        # wins over the theme's own paper until reset to default).
        paper = QColor(settings["paper_color"]) if settings.get("paper_color") else None

        # QsciScintilla.WrapWord soft-wraps at the right edge;
        # WrapNone keeps the horizontal scrollbar behaviour.
        wrap = QsciScintilla.WrapWord if settings["word_wrap"] else QsciScintilla.WrapNone

        editor.setTabWidth(settings["tab_width"])
        editor.setWrapMode(wrap)
        
        editor.setCaretLineVisible(settings["highlight_line"])

        # Margin 0 is the line-number gutter. Width "0000" fits a
        # 4-digit line count; width 0 collapses it entirely.
        if settings["line_numbers"]:
            editor.setMarginWidth(0, " 0000")
        else:
            editor.setMarginWidth(0, 0)

        # Recreate the lexer so a theme switch (or font change written
        # into the theme) takes effect now. A QScintilla can only host
        # ONE lexer at a time; the old one is replaced on the C++ side
        # by setLexer().
        theme_path = self._theme_path(settings.get("theme"))
        if isinstance(editor, MarkdownEditor):
            editor.md_lexer = MarkdownCustomLexer(editor, theme=theme_path, paper=paper)
            editor.setLexer(editor.md_lexer)
            # Re-push the theme's editor-wide look (font, margins, caret,
            # paper). The editor's own method handles the reset-a-lexer-
            # wipes-margin-colors problem in exactly one place.
            editor._apply_theme_editor_style()
        elif isinstance(editor, PythonEditor):
            editor.py_lexer = PyCustomLexer(editor, theme=theme_path, paper=paper)
            editor.setLexer(editor.py_lexer)
            editor._apply_theme_editor_style()

        # BUGFIX (phantom strings after theme switches): setLexer() does NOT
        # reliably restyle the whole document - old style bytes from the
        # PREVIOUS lexer/theme survive in the buffer, so text typed after
        # switching themes inherits stale styles (everything after the caret
        # rendered as neon-green "strings" until a docstring quote "closed"
        # the phantom string). SCI_COLOURISE (4003) with (0, -1) forces the
        # NEW lexer to restyle the entire document right now.
        editor.SendScintilla(4003, 0, -1)
        # Apply explicit overrides after the theme has supplied its defaults.
        apply_preferences(editor, settings)
        
        editor.folding_controller._last_digest = b""
        editor.folding_controller.apply_theme()
        editor.folding_controller.schedule()
        self._apply_minimap(editor)

    def is_binary(self, path):
        """
        check if a file is binary
        :param path:
        :return:
        """
        with open(path, "rb") as f:
            return b"\0" in f.read(1024)

    def set_new_tab(self, path: Path, is_new_file=False, target_group=None, is_python_file=None, preview: bool=False):
        """Open one UTF-8 document without corrupting or duplicating it.

        Binary probing, symlink resolution, byte reading, and strict decoding
        are one I/O transaction. Every expected filesystem/encoding failure is
        converted to a user-visible dialog instead of escaping a Qt slot.
        """
        path = Path(path) if path is not None else None
        if is_new_file:
            return self.new_file(target_group=target_group)
        if path is None or not path.is_file():
            return None

        existing = self.tab_view.find_editor_by_path(path)
        if existing is not None:
            if not preview:
                self.documents.tab(existing).preview = False
                self._refresh_document_titles(self.documents.document(existing))
            self.tab_view.focus_editor(existing)
            return existing
        if preview:
            self._prepare_preview(path, target_group or self.tab_view.active_group())
            if target_group not in self.tab_view.groups():
                target_group = None
            

        try:
            if self.is_binary(path):
                self.statusBar().showMessage("Cannot open binary file", 2_000)
                return None

            # Keep the logical path on the tab, but read/write the target when
            # the logical path is a symlink so saving does not replace the link.
            target = save_target(path)
            raw = target.read_bytes()
            has_bom = raw.startswith(UTF8_BOM)
            text = raw.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            QMessageBox.critical(self, "Open File", f"Could not open '{path}':\n{error}")
            return None

        editor = self.get_editor(path=path, is_python_file=is_python_file)
        editor._utf8_bom = has_bom
        editor._disk_digest = hashlib.sha256(raw).digest()
        editor._save_target = target

        # Preserve the dominant existing EOL convention rather than converting
        # the entire file merely because it was opened and saved.
        crlf_count = raw.count(b"\r\n")
        lf_count = raw.count(b"\n") - crlf_count
        cr_count = raw.count(b"\r") - crlf_count
        if crlf_count >= max(lf_count, cr_count) and crlf_count:
            editor.setEolMode(QsciScintilla.EolWindows)
        elif cr_count > max(crlf_count, lf_count):
            editor.setEolMode(QsciScintilla.EolMac)
        else:
            editor.setEolMode(QsciScintilla.EolUnix)

        editor.setTextSafely(text)
        self._connect_editor(editor)
        self.tab_view.add_editor(editor, path.name, target_group)
        self.documents.tab(editor).preview = preview
        self._refresh_document_titles(self.documents.document(editor))
        self.tab_view.set_editor_tooltip(editor, str(path.absolute()))

        self.current_file = path
        self._add_to_recent_files(str(path))
        if isinstance(editor, PythonEditor):
            self.outline_tree.update_outline(editor.text())
        else:
            self.outline_tree.clear()
        return editor

    def get_frame(self) -> QFrame:
        frame = QFrame()
        frame.setFrameShape(QFrame.NoFrame)
        frame.setFrameShadow(QFrame.Plain)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setStyleSheet("""
            QFrame {
                background-color: #1e1f22;
                border-radius: 0px;
                border: none;
                padding: 5px;
                color: #D3D3D3;
            }
            QFrame::hover {
                color: white;
            }
        """)
        return frame

    def set_up_body(self):
        """Build the editor layout and sidebar navigation/action icons."""
        body_frame = QFrame()
        body_frame.setFrameShape(QFrame.Shape.NoFrame)
        body_frame.setLineWidth(0)
        body_frame.setMidLineWidth(0)
        body_frame.setContentsMargins(0, 0, 0, 0)
        body_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body_frame.setLayout(body)

        self.tab_view = DetachableTabView(self, page_factory=self._make_document_page)
        self.tab_view.setContentsMargins(0, 0, 0, 0)
        self.tab_view.currentEditorChanged.connect(self._on_current_editor_changed)
        self.tab_view.closeEditorRequested.connect(self.close_editor)
        # BUGFIX: the tab context menu was never wired up - connect it here.
        self.tab_view.tabContextMenuRequested.connect(self._show_tab_context_menu)

        # editor_container = QWidget()
        # editor_layout = QStackedWidget(editor_container)

        # --- Setup for the Sidebar
        self.side_bar = QFrame()
        self.side_bar.setFrameShape(QFrame.Shape.StyledPanel)
        self.side_bar.setFrameShadow(QFrame.Shadow.Plain)
        self.side_bar.setStyleSheet(f"""
            background-color: {"#1e1f22"};
        """)

        side_bar_layout = QVBoxLayout()
        side_bar_layout.setContentsMargins(5, 15, 5, 0)
        side_bar_layout.setSpacing(0)
        side_bar_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignCenter)

        # --- Setup for labels
        self.sidebar_labels = {}

        folder_label = self.get_sidebar_label(resource_path("icons/folder-active.png"), "folder")
        self.sidebar_labels["folder"] = folder_label
        side_bar_layout.addWidget(folder_label)

        search_label = self.get_sidebar_label(resource_path("icons/search.png"), "search")
        self.sidebar_labels["search"] = search_label
        side_bar_layout.addWidget(search_label)
        self.side_bar.setLayout(side_bar_layout)

        outline_label = self.get_sidebar_label(resource_path("icons/outline.png"), "outline")
        self.sidebar_labels["outline"] = outline_label
        side_bar_layout.addWidget(outline_label)

        terminal_label = self.get_sidebar_label(resource_path("icons/terminal.png"), "terminal")
        self.sidebar_labels["terminal"] = terminal_label
        side_bar_layout.addWidget(terminal_label)
        
        # Reuse the existing assets; these are actions, not side-panel pages.
        for name in ("console", "settings"):
            label = self.get_sidebar_label(resource_path(f"icons/{name}.png"), name)
            self.sidebar_labels[name] = label
            side_bar_layout.addWidget(label)

        self.outline_tree = CodeOutlineTree()
        self.outline_tree.symbol_clicked.connect(self._goto_symbol)

        self.outline_frame = self.get_frame()
        outline_layout = QVBoxLayout()
        outline_layout.setContentsMargins(0, 0, 0, 0)
        outline_layout.setSpacing(0)

        outline_label = QLabel("Outline")
        outline_label.setStyleSheet("color: #636d83; padding: 4px 8px; font-size: 12px;")
        outline_layout.addWidget(outline_label)
        outline_layout.addWidget(self.outline_tree)
        self.outline_frame.setLayout(outline_layout)

        # split view
        self.hs_split = QSplitter(Qt.Orientation.Horizontal)

        # --- Frame and layout to hold the tree view (FILE MANAGER)
        self.file_manager_frame = self.get_frame()

        self.file_manager_layout = QVBoxLayout()
        self.file_manager_layout.setContentsMargins(0, 0, 0, 0)
        self.file_manager_layout.setSpacing(0)
        self.file_manager = FileManager(
            set_new_tab=self.set_new_tab,
            main_window=self,
            parent=self,
        )

        # setup layout
        self.file_manager_layout.addWidget(self.file_manager)
        self.file_manager_frame.setLayout(self.file_manager_layout)

        # search manager
        self.search_frame = self.get_frame()

        search_layout = QVBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        search_layout.setContentsMargins(0, 10, 0, 0)
        search_layout.setSpacing(0)

        search_input = QLineEdit()
        search_input.setPlaceholderText("Search")
        search_input.setFont(self.window_font)

        self.search_checkbox = QCheckBox("Include hidden module folders")
        self.search_regex_checkbox = QCheckBox("Regex")
        self.search_case_checkbox = QCheckBox("Case sensitive")
        for checkbox in (
            self.search_checkbox,
            self.search_regex_checkbox,
            self.search_case_checkbox,
        ):
            checkbox.setFont(self.window_font)

        self.search_worker = SearchWorker()
        self.search_worker.results_ready.connect(self.search_finished)
        self.search_worker.search_error.connect(self.search_failed)

        def request_search():
            self.search_worker.update(
                search_input.text(),
                self.file_manager.model.rootPath(),
                self.search_checkbox.isChecked(),
                self.search_regex_checkbox.isChecked(),
                self.search_case_checkbox.isChecked(),
            )

        search_input.textChanged.connect(lambda _text: request_search())
        self.search_checkbox.toggled.connect(lambda _on: request_search())
        self.search_regex_checkbox.toggled.connect(lambda _on: request_search())
        self.search_case_checkbox.toggled.connect(lambda _on: request_search())

        self.search_list_view = QListWidget()
        self.search_list_view.setFont(QFont("sans-serif", 13))
        self.search_list_view.setStyleSheet("""
        QListWidget {
            background-color: #21252b;
            border-radius: 5px;
            border: 1px solid #D3D3D3;
            padding: 5px;
            color: #D3D3D3;
        }
        """)

        self.search_list_view.itemClicked.connect(self.search_list_view_clicked)

        search_layout.addWidget(self.search_checkbox)
        search_layout.addWidget(self.search_regex_checkbox)
        search_layout.addWidget(self.search_case_checkbox)
        search_layout.addWidget(search_input)
        search_layout.addSpacerItem(QSpacerItem(5, 5, QSizePolicy.Minimum, QSizePolicy.Minimum))

        search_layout.addWidget(self.search_list_view)
        self.search_frame.setLayout(search_layout)

        # --- Side panel: QStackedWidget so only one panel is visible at a time ---
        self.side_panel = QStackedWidget()
        self.side_panel.setMinimumWidth(280)  # was 200 — too narrow
        self.side_panel.setMaximumWidth(450)  # was 400 — give more room
        self.side_panel.addWidget(self.file_manager_frame)
        self.side_panel.addWidget(self.search_frame)
        self.side_panel.addWidget(self.outline_frame)

        body.addWidget(self.side_bar)
        self.hs_split.addWidget(self.side_panel)
        
        self.editor_stack = QStackedWidget(self)
        self.editor_stack.addWidget(self.tab_view)
        self.welcome_page = WelcomeScreen(self.editor_stack)
        self.editor_stack.addWidget(self.welcome_page)
        self.editor_stack.setCurrentWidget(self.welcome_page)
        
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.hs_split.setSizes([250, 1150])
        body.addWidget(self.hs_split)
        body_frame.setLayout(body)

        self.setCentralWidget(body_frame)

    def _goto_symbol(self, line: int, column: int):
        """Jump to a symbol in the current editor."""
        editor = self.current_editor()
        if editor is not None:
            editor.setCursorPosition(line, column)
            editor.ensureLineVisible(line)
            editor.setFocus()

    # BUGFIX: this whole block used the plain QTabWidget API (tabBar(), count(),
    # widget(index), close_tab()) which does not exist on MultiTabView, and
    # close_tab() was never defined at all -> AttributeError/NameError on every
    # menu action. Rewritten to work on editor objects via MultiTabView's real API.

    def _show_tab_context_menu(self, group, position: QPoint):
        """Use the clicked group for pin, close-right, path and duplicate operations."""
        bar = group.tabBar()
        index = bar.tabAt(bar.mapFrom(group, position))
        if index < 0:
            # User clicked somewhere that's not a tab (e.g. the empty space after tabs)
            return
        
        view = group.widget(index)
        tab = self.documents.tab(view)
        menu = QMenu(self)
        pin = menu.addAction("Unpin" if tab.pinned else "Pin")
        close = menu.addAction("Close")
        close.setEnabled(not tab.pinned)
        others = menu.addAction("Close Others")
        right = menu.addAction("Close to the Right")
        duplicate = menu.addAction("Duplicate View Right")
        detach = menu.addAction("Detach Tab")
        attach = menu.addAction("Attach to Main Window")
        attach.setEnabled(group.host is not None)
        copy = menu.addAction("Copy Path")
        reveal = menu.addAction("Reveal in File Manager")
        selected = menu.exec_(group.mapToGlobal(position))
        if selected is pin:
            tab.pinned, tab.preview = not tab.pinned, False
            self._refresh_document_titles(self.documents.document(view))
        elif selected is close:
            self.close_editor(view)
        elif selected in (others, right):
            targets = self.tab_view.all_editors() if selected is others else [group.widget(i) for i in range(index + 1, group.count())]
            for target in list(targets):
                if target is not view and not self.documents.tab(target).pinned:
                    if self.close_editor(target) is False:
                        break
        elif selected is duplicate:
            self._duplicate_view(view)
        elif selected is detach:
            self.tab_view.detach_editor(view)
        elif selected is attach:
            self.tab_view.attach_editor(view)
        elif selected is copy:
            self._copy_tab_path(view)
        elif selected is reveal:
            self._reveal_tab_in_file_manager(view)
                    
                    
    def _close_other_tabs(self, keep_editor):
        """Close all tabs except the one holding `keep_editor` (across all split groups)."""
        for editor in list(self.tab_view.all_editors()):
            if editor is not keep_editor:
                # close_editor returns False only when the user cancels the
                # save prompt - stop closing in that case.
                if self.close_editor(editor) is False:
                    break

    def _close_all_tabs(self):
        """Close every open tab (across all split groups)."""
        for editor in list(self.tab_view.all_editors()):
            if self.close_editor(editor) is False:
                break

    def _copy_tab_path(self, editor):
        """Copy the file path of the tab's editor to the clipboard."""
        path = getattr(editor, "path", None)
        if path is not None:
            QApplication.clipboard().setText(str(path))
            self.statusBar().showMessage(f"Copied: {path}", 2000)

    def _reveal_tab_in_file_manager(self, editor):
        """Open the OS file manager at the editor file's location."""
        path = getattr(editor, "path", None)
        if path is None:
            return

        # Reuse the logic from FileManager.action_open_in_file_manager
        # but with the tab's path instead of a tree view index
        import subprocess
        import sys

        if sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path.parent)])

    def _position_find_bar(self):
        """Position the find bar at the top-right of the tab view area."""
        tab_rect = self.tab_view.geometry()
        # geometry() returns a QRect with x, y, width, height
        # Docs: https://doc.qt.io/qt-5/qwidget.html#geometry

        bar_width = 450
        x = tab_rect.right() - bar_width - 20
        y = tab_rect.top() + 35

        self.find_bar.move(x, y)
        self.find_bar.resize(bar_width, self.find_bar.sizeHint().height())
        self.find_bar.raise_()  # bring to front
        # raise_() puts widget on top of siblings

    def set_cursor_pointer(self, e):
        self.setCursor(Qt.PointingHandCursor)

    def set_cursor_arrow(self, e):
        self.setCursor(Qt.ArrowCursor)

    def search_finished(self, generation, items, truncated):
        if generation != self.search_worker.generation:
            return
        self.search_list_view.clear()
        for item in items:
            self.search_list_view.addItem(item)
        if truncated:
            self.statusBar().showMessage(f"Search limited to {len(items)} results", 4000)

    def search_failed(self, generation, message):
        if generation == self.search_worker.generation:
            self.search_list_view.clear()
            self.statusBar().showMessage(f"Invalid search: {message}", 4000)

    def search_list_view_clicked(self, item: SearchItem):
        editor = self.set_new_tab(Path(item.full_path))
        if editor is None:
            return
        editor.setSelection(item.lineno, item.start, item.lineno, item.end)
        editor.setCursorPosition(item.lineno, item.start)
        editor.ensureLineVisible(item.lineno)
        editor.setFocus()

    def close_editor(self, editor):
        """Close unpinned views; prompt once only when the final view is dirty."""
        if editor is None or editor not in self.documents.documents:
            return True
        if self.documents.tab(editor).pinned:
            return True
        
        document = self.documents.document(editor)
        if document.dirty and len(document.views) == 1:
            self.tab_view.focus_editor(editor)
            name = document.path.name if document.path else "Untitled"
            answer = QMessageBox.question(self, "Unsaved Changes", f"Save changes to '{name}'?",
                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
                     
            if answer == QMessageBox.Cancel:
                return False
            if answer == QMessageBox.Save:
                if not self.save_file():
                    return False
                # Save As may replace all views with another editor class
                editor = self.current_editor()
        self._detach_document_view(editor, remember=True)
        self.tab_view.remove_editor(editor)
        self._dispose_editor(editor)
        self.render_preview()
        return True
            
            
    
    def _dispose_editor(self, editor: Any) -> None:
        """Delete now, or retain a Python editor until its workers finish."""
        # Clear rows while the editor still belongs to this MainWindow
        controller = getattr(editor, "ruff_lsp", None)
        if controller is not None:
            controller._clear_problem_rows()
        self._detach_document_view(editor, transfer=not getattr(self, "_close_prompts_complete", False))
        if isinstance(editor, PythonEditor):
            self._retired_editors.add(editor)
            editor.setParent(None)
            editor.shutdown_complete.connect(self._finalize_retired_editor)
            editor.shutdown()
            editor._check_shutdown_complete()
            return 
        editor.shutdown()
        editor.setParent(None)
        editor.deleteLater()
        
    def _finalize_retired_editor(self, editor):
        """Release a retired editor only after all QThreads stopped."""
        if editor not in self._retired_editors:
            return 
        self._retired_editors.remove(editor)
        editor.deleteLater()
    
    def on_file_rename(self, old_path: Path, new_path: Path, is_directory=False):
        """Relocate every affected tab while preserving one-path ownership."""
        old_path, new_path = Path(old_path).absolute(), Path(new_path).absolute()
        for document in list(self.documents.all()):
            if document.path is None:
                continue
            current = document.path.absolute()
            if current == old_path:
                destination = new_path
            elif is_directory and current.is_relative_to(old_path):
                destination = new_path / current.relative_to(old_path)
            else:
                continue
            
            editor = document.analysis_owner
            editor._save_target = save_target(destination)
            self._retarget_document(editor, destination)
            wanted = PythonEditor if is_python_path(destination) else MarkdownEditor
            editor = self._convert_editor(editor, wanted)
            if editor is self.current_editor():
                self.current_file = destination
            

    def editors_for_path(self, target_path: Path, is_directory=False):
        target = Path(target_path).resolve()
        result = []
        for editor in self.tab_view.all_editors():
            path = getattr(editor, "path", None)
            if path is None:
                continue
            editor_path = Path(path).resolve()
            affected = (
                editor_path == target or target in editor_path.parents
                if is_directory
                else editor_path == target
            )
            if affected:
                result.append(editor)
        return result

    def can_close_editors_for_path(self, target_path, is_directory=False):
        """Gather one save/discard decision per document before a file-manager operation."""
        seen = set()
        for editor in self.editors_for_path(target_path, is_directory):
            document = self.documents.document(editor)
            if document in seen or not document.dirty:
                continue
            seen.add(document)
            self.tab_view.focus_editor(editor)
            name = document.path.name if document.path else "Untitled"
            answer = QMessageBox.question(self, "Unsaved Changes", f"Save changes to '{name}'?",
                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
            if answer == QMessageBox.Cancel or (answer == QMessageBox.Save and not self.save_file()):
                return False
        return True

    def close_editors_for_path(self, target_path, is_directory=False, prompt=True):
        editors = self.editors_for_path(target_path, is_directory)
        if prompt and not self.can_close_editors_for_path(target_path, is_directory):
            return False
        # A save prompt can convert a view or move it to another path.
        editors = self.editors_for_path(target_path, is_directory)
        for editor in editors:
            self._detach_document_view(editor, transfer=False)
            self.tab_view.remove_editor(editor)
            self._dispose_editor(editor)
        return True

    def show_hide_tab(self, e, type_):
            """Dispatch left-clicks to tool actions or the three sidebar pages."""
            if e is not None and e.button() != Qt.LeftButton:
                return
            
            # Return before changing page icons: opening a dock is independen of 
            # the currently selected Folder/Search/Outline page.
            if type_ in ("terminal", "console"):
                dock = self.terminal_dock if type_ == "terminal" else self.console_dock
                dock.show()
                dock.raise_()
                if type_ == "terminal":
                    self.terminal.output.setFocus()
                return
            if type_ == "settings":
                self._set_sidebar_icon("settings", True)
                try:
                    self.open_settings()
                finally:
                    self._set_sidebar_icon("settings", False)
                return
                
                
            panels = {
                "folder": self.file_manager_frame,
                "search": self.search_frame,
                "outline": self.outline_frame,
            }
            for name in panels:
                self._set_sidebar_icon(name, False)

            target = panels.get(type_)
            if target is None:
                return

            # If the target panel is already showing, hide the side panel
            if self.side_panel.isVisible() and self.side_panel.currentWidget() is target:
                # Clicking the active panel hiddes is, resets to gray
                self.side_panel.hide()
                return

            # Otherwise, switch to the target panel and show it
            self.side_panel.setCurrentWidget(target)
            self.side_panel.show()

            self._set_sidebar_icon(type_, True)
            # Restore splitter sizes if the side panel was hidden (width 0)
            sizes = self.hs_split.sizes()
            if sizes and sizes[0] == 0:
                self.hs_split.setSizes([250, 1150])

    def tree_view_context_menu(self, pos): ...

    def new_file(self, target_group=None):
        """Create an untitled editor in the active group."""

        editor = self.get_editor()
        self._connect_editor(editor)

        self.tab_view.add_editor(editor, "Untitled", target_group)
        self.current_file = None
        self.statusBar().showMessage("Created new file", 3000)

        return editor

    def open_file(self):
        # open file
        ops = QFileDialog.Options()
        ops |= QFileDialog.DontUseNativeDialog
        new_file, _ = QFileDialog.getOpenFileName(
            self,
            "Pick A File",
            "",
            "All Files (*);;Text Files (*.txt);;Python Files (*.py);;Markdown Files (*.md);;C Files (*.c)",
            options=ops,
        )

        if new_file == "":
            self.statusBar().showMessage("Cancelled", 2000)
            return
        f = Path(new_file)
        self.set_new_tab(f)
        self._add_to_recent_files(str(f))

    def open_folder(self, folder=None):
        """Select a project folder and retarget project-scoped services."""
        if isinstance(folder, bool):
            folder = None
        if folder is None:      
            options = QFileDialog.Options()
            options |= QFileDialog.DontUseNativeDialog
            folder = QFileDialog.getExistingDirectory(self, "Pick A Folder", "", options=options)
 
        if not folder:
            return
        try:
            selected = Path(folder).resolve()
            if not selected.is_dir():
                raise OSError("This folder no longer exists or is not a directory.")
        except (OSError, RuntimeError, ValueError) as error:
            recent = self.settings.value("recent_projects", [], type=list)
            self.settings.setValue("recent_projects", [p for p in recent if p != str(folder)])
            self._refresh_welcome()
            QMessageBox.warning(self, "Open Folder", str(error))
            return
            
        self.file_manager.model.setRootPath(str(selected))
        self.file_manager.setRootIndex(self.file_manager.model.index(str(selected)))
        self.terminal.set_working_directory(selected, restart=True)
        self._refresh_git_state()

        new_workspace = self._discover_workspace_root(selected)
        if new_workspace != self._workspace_root:
            self._restart_ruff(
                python_executable=self.python_runner.interpreter,
                workspace_root=new_workspace,
            )
        
        recent = self.settings.value("recent_projects", [], type=list)
        chosen = str(selected)
        recent = [p for p in recent if isinstance(p, str) and p and p != chosen]
        self.settings.setvalue("recent_projects", [chosen, *recent][:10])
        self._refresh_welcome()
        self.statusBar().showMessage(f"Opened {selected}", 2_000)

    def _run_ruff_before_save(self, path: Path, text: str) -> str:
        """Apply Ruff safe fixes/formatting to every supported Python suffix."""
        if self.ruff_save_mode != "safe_format" or not is_python_path(path):
            return text

        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.stem}.",
                suffix=path.suffix,
                delete=False,
            ) as handle:
                temporary = Path(handle.name)
                handle.write(text)

            commands = (
                [self.python_runner.interpreter, "-m", "ruff", "check", "--fix", str(temporary)],
                [self.python_runner.interpreter, "-m", "ruff", "format", str(temporary)],
            )
            for index, command in enumerate(commands):
                result = subprocess.run(
                    command,
                    cwd=str(path.parent),
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
                allowed = {0, 1} if index == 0 else {0}
                if result.returncode not in allowed:
                    message = result.stderr.strip() or result.stdout.strip() or "Ruff failed"
                    raise RuntimeError(message)
            return temporary.read_text(encoding="utf-8")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _encode_editor_text(editor, text: str) -> bytes:
        """Encode the editor buffer while preserving EOL mode and UTF-8 BOM."""
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        if editor.eolMode() == QsciScintilla.EolWindows:
            normalized = normalized.replace("\n", "\r\n")
        elif editor.eolMode() == QsciScintilla.EolMac:
            normalized = normalized.replace("\n", "\r")
        data = normalized.encode("utf-8")
        return UTF8_BOM + data if getattr(editor, "_utf8_bom", False) else data

    @staticmethod
    def _apply_formatted_text(editor, formatted: str) -> None:
        """Apply formatter output as one undoable edit and retain the viewport.

        ``setTextSafely`` is appropriate when initially loading a file, but it
        replaces the Scintilla document and its undo history. Formatter output
        is an edit to an existing document, so it is applied through the normal
        replace operation inside one undo action.
        """
        line, column = editor.getCursorPosition()
        first_visible = editor.firstVisibleLine()

        editor.beginUndoAction()
        try:
            editor.selectAll()
            editor.replace(formatted)
        finally:
            editor.endUndoAction()

        # Formatting may change line lengths/counts. Clamp the old caret to the
        # nearest valid location rather than leaving it outside the document.
        target_line = min(max(line, 0), max(editor.lines() - 1, 0))
        line_text = editor.text(target_line).rstrip("\r\n")
        editor.setCursorPosition(target_line, min(max(column, 0), len(line_text)))
        editor.setFirstVisibleLine(min(first_visible, target_line))

    def _save_editor_to_path(self, editor, path: Path, *, check_external_change: bool = True) -> bool:
        """Format and atomically save without losing links or newer disk data."""
        logical_path = Path(path)
        try:
            target = save_target(logical_path)
        except OSError as error:
            QMessageBox.critical(self, "Save File", f"Broken symbolic link:\n{error}")
            return False

        if check_external_change and target.exists():
            expected = getattr(editor, "_disk_digest", None)
            try:
                external_bytes = target.read_bytes()
                actual = hashlib.sha256(external_bytes).digest() 
            except OSError as error:
                QMessageBox.critical(self, "Save File", str(error))
                return False
            if expected is not None and actual != expected:
                if not self._resolve_external(editor, external_bytes):
                    return False

        original = editor.text()
        try:
            formatted = self._run_ruff_before_save(logical_path, original)
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            reply = QMessageBox.warning(
                self,
                "Ruff on save",
                f"Ruff could not process this file:\n{error}\n\nSave without Ruff?",
                QMessageBox.Save | QMessageBox.Cancel,
                QMessageBox.Save,
            )
            if reply != QMessageBox.Save:
                return False
            formatted = original

        temporary = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            data = self._encode_editor_text(editor, formatted)
            with tempfile.NamedTemporaryFile(
                dir=target.parent,
                prefix=f".{target.name}.",
                delete=False,
            ) as handle:
                temporary = Path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            if target.exists():
                os.chmod(temporary, target.stat().st_mode)
            os.replace(temporary, target)
            temporary = None
        except OSError as error:
            QMessageBox.critical(self, "Save File", f"Could not save '{logical_path}':\n{error}")
            return False
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

        if formatted != original:
            # Retain the pre-format text as one Undo step after the save.
            self._apply_formatted_text(editor, formatted)
        editor._save_target = target
        editor._disk_digest = hashlib.sha256(data).digest()
        self._retarget_document(editor, logical_path)
        self.mark_editor_clean(editor)
        return True

    def save_file(self):
        """
        Save the currently focused editor.

        An editor opened from disk has an existing 'editor.path', so it is written
        directly to that path. Only an untitled editor has path=None and must open
        the Save As dialog.
        """
        editor = self.current_editor()
        if editor is None:
            return False

        path = getattr(editor, "path", None)

        # Only untitled editors need  a user-selected destination.
        if path is None:
            return self.save_as()

        path = Path(path)
        if not self._save_editor_to_path(editor, path):
            return False

        self.current_file = path
        self.statusBar().showMessage(f"Saved {path.name}", 3000)
        self.cat.add_xp(1)
        self.cat.set_state("stretch", 2500)
        return True

    def save_as(self):
        """Save to a user-confirmed path and update the tab's editor type.

        The native file dialog owns the intentional overwrite confirmation.
        The source tab's disk digest belongs to its old path and must never be
        compared with bytes at the new destination.
        """
        editor = self.current_editor()
        if editor is None:
            return False

        file_path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save As",
            os.getcwd(),
        )
        if not file_path:
            self.statusBar().showMessage("Cancelled", 2_000)
            return False

        path = Path(file_path)
        owner = self.tab_view.find_editor_by_path(path)
        if owner is not None and self.documents.document(owner) is not self.documents.document(editor):
            QMessageBox.warning(self, "Save As", "That file is already open in another tab.")
            self.tab_view.focus_editor(owner)
            return False
        

        # The dialog confirmed replacement. Do not compare the destination to
        # the digest of the tab's previous path.
        if not self._save_editor_to_path(editor, path, check_external_change=False):
            return False

        editor.path = path
        editor.full_path = path.absolute()
        self.current_file = path
        self.tab_view.set_editor_tooltip(editor, str(editor.full_path))

        desired_class = PythonEditor if is_python_path(path) else MarkdownEditor
        converted = not isinstance(editor, desired_class)
        if converted:
            editor = self._convert_editor(editor, desired_class)

        if isinstance(editor, PythonEditor):
            # A newly converted PythonEditor was constructed with ``path`` and
            # already owns the correct URI. Only an existing Python editor must
            # migrate its old Ruff URI after Python-to-Python Save As.
            if not converted and editor.ruff_lsp is not None and editor.ruff_lsp.uri != path.resolve().as_uri():
                editor.ruff_lsp.relocate(path)
            editor.auto_completer.file_path = str(editor.full_path)

        self.mark_editor_clean(editor)
        self._add_to_recent_files(str(path))
        self.statusBar().showMessage(f"Saved {path.name}", 2_000)
        return True
    
    def _terminal_view_has_focus(self) -> bool:
        """Return whether global Edit shortcuts belonng to the terminal view."""
        terminal = getattr(self, "terminal", None)
        output = getattr(terminal, "output", None)
        return output is not None and output.hasFocus()

    def copy(self) -> None:
        """Copy editor text or preserve Ctrl+C semantics in the terminal."""
        if self._terminal_view_has_focus():
            self.terminal.output.copy_or_interrupt()
            return

        editor = self.current_editor()
        if editor is not None:
            editor.copy()

    def undo(self):
        editor = self.current_editor()
        if editor is not None:
            editor.undo()

    def redo(self):
        editor = self.current_editor()
        if editor is not None:
            editor.redo()

    def cut(self):
        editor = self.current_editor()
        if editor is not None:
            editor.cut()

    def paste(self) -> None:
        """Paste into the focused editor or forward clipboard text to the PTY."""
        if self._terminal_view_has_focus():
            self.terminal.output.paste_clipboard()
            return

        editor = self.current_editor()
        if editor is not None:
            editor.paste()

    def select_all(self):
        editor = self.current_editor()
        if editor is not None:
            editor.selectAll()

    def delete_line(self):
        editor = self.current_editor()
        if editor is None:
            return
        # Get the current cursor position
        # Returns (line, index) both 0-based
        line, _ = editor.getCursorPosition()
        total_lines = editor.lines()
        # we need to handle two cases.
        # 1. Not the last line: select from start of current line to start of next line

        #   This includes the newline character, so th eline is fully removed
        # 2. Last line: select the entire line content (no newline after it to remove)
        if line < total_lines - 1:
            editor.setSelection(line, 0, line + 1, 0)
        else:
            line_len = editor.lineLength(line)
            editor.setSelection(line, 0, line, line_len)
        editor.removeSelectedText()

    def _on_current_editor_changed(self, editor):
        """Refresh MainWindow state when focus moved between editors."""
        if hasattr(self, "snippet_actions"):
            self._update_snippet_actions(editor)
        if editor is None:
            self.current_file = None
            self.cursor_pos_label.setText("")
            self.word_count_label.setText("")
            return

        self.current_file = getattr(editor, "path", None)

        line, column = editor.getCursorPosition()
        self.update_cursor_position(line, column)
        self.update_word_count()

        if isinstance(editor, PythonEditor):
            self.outline_tree.update_outline(editor.text())
        else:
            self.outline_tree.clear()

        if isinstance(editor, MarkdownEditor):
            self.render_preview()

    def change_editor_python(self):
        self.python_editor_active = True
        self._swap_editor(PythonEditor)
        self.statusBar().showMessage("Python-Editor applied", 2000)

    def change_editor_markdown(self):
        self.python_editor_active = False
        self._swap_editor(MarkdownEditor)
        QTimer.singleShot(0, self.render_preview)
        self.statusBar().showMessage("Markdown-Editor applied", 2000)

    def _render_markdown_safely(self, source: str) -> str:
        """
        Convert Markdown and remove active/untrusted HTML.

        Bleach applies a small, explicit allowlist before the result reaches innerHTML.
        Code blocks are colored AFTER cleaning: the highlighter escapes every piece of
        code itself, so bleach never has to allow <span> or class from the document.
        """
        self.md.reset()
        rendered = self.md.convert(source)
        cleaned=  bleach.clean(
            rendered,
            tags=MARKDOWN_ALLOWED_TAGS,
            attributes=MARKDOWN_ALLOWED_ATTRIBUTES,
            protocols=MARKDOWN_ALLOWED_PROTOCOLS,
            strip=True,
            strip_comments=True,
        )
        return highlight_code_blocks(cleaned)
    
    @timed("gui.markdown_render")
    def render_preview(self):
        """Request a render on the active document page only."""
        page = self.tab_view.pages.get(self.current_editor())
        if page:
            page.request_render()
            
        
    def _make_document_page(self, editor):
        """Keep the existing sanitizer and CSS, with one browser per Markdown view."""
        editor._workspace_window = self
        renderer = self._render_markdown_safely if isinstance(editor, MarkdownEditor) else None
        return DocumentPage(editor, renderer, self._preview_css)
        
        
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        """Scroll the preview  belonging to this editor, including detach views."""
        page = self.tab_view.pages.get(editor)
        if page:
            page.sync_scroll()

    def _convert_current_tab(self, EditorClass):
        return self._convert_editor(self.current_editor(), EditorClass)

    def _convert_editor(self, old: Any, EditorClass: Any) -> Any:
            """Convert every view of a document while preserving shared text and undo state."""
            if old is None or isinstance(old, EditorClass):
                return old
            document = self.documents.document(old)
            previous_views = list(document.views)
            source_document = old.document()
            owner = document.analysis_owner
            if isinstance(owner, PythonEditor) and owner.ruff_lsp is not None:
                owner.ruff_lsp.shutdown()
                owner.ruff_lsp = None
            current = self.current_editor()
            replacements = {}
            for index, view in enumerate(previous_views):
                group = self.tab_view.group_for_editor(view)
                position = group.indexOf(view)
                tab = self.documents.tab(view)
                if EditorClass is PythonEditor:
                    new = PythonEditor(path=document.path, is_python_file=True,
                                       ruff_lsp_client=self.ruff_lsp_client if index == 0 else None)
                else:
                    new = MarkdownEditor(path=document.path, is_python_file=False)
                new.setDocument(source_document)
                for name in ("_utf8_bom", "_disk_digest", "_save_target", "_disk_text", "_recovery_id"):
                    setattr(new, name, getattr(view, name, None))
                new.setEolMode(view.eolMode())
                new.setReadOnly(document.read_only)
                self.documents.attach(new, document=document)
                self.documents.tabs[new] = tab
                if index == 0:
                    document.analysis_owner = new
                self._apply_editor_settings(new, self._current_settings)
                self._connect_editor(new)
                self.tab_view.add_editor(new, "", group)
                self.tab_view.set_mode(new, self.tab_view.mode_for(view))
                group.tabBar().moveTab(group.indexOf(new), position)
                new.setCursorPosition(*view.getCursorPosition())
                if view.hasSelectedText():
                    new.setSelection(*view.getSelection())
                new.setFirstVisibleLine(view.firstVisibleLine())
                replacements[view] = new
            for view in previous_views:
                self.documents.detach(view)
                self.tab_view.remove_editor(view)
                self._dispose_editor(view)
            primary = document.analysis_owner
            if isinstance(primary, PythonEditor) and primary.ruff_lsp:
                primary.ruff_lsp.sync_from_editor()
            self._refresh_document_titles(document)
            if current in replacements:
                self.tab_view.focus_editor(replacements[current])
            return replacements[old]

    def _swap_editor(self, EditorClass):
        return self._convert_current_tab(EditorClass)

    def show_find_bar(self):
        """Show the find bar (Ctrl+F mode)."""
        # Pre-fill with selected text if any
        editor = self.current_editor()
        selected = editor.selectedText() if editor else ""
        self.find_bar.set_search_text(selected)
        self.find_bar.show_find()
        self._position_find_bar()

    def show_replace_bar(self):
        """Show the find+replace bar (Ctrl+H mode)."""
        editor = self.current_editor()
        selected = editor.selectedText() if editor else ""
        self.find_bar.set_search_text(selected)
        self.find_bar.show_replace()
        self._position_find_bar()

    @staticmethod
    def _compile_find_pattern(text, case_sensitive, whole_word, regex):
        """Compile one search expression using the UI option semantics."""
        expression = text if regex else re.escape(text)
        if whole_word:
            expression = rf"\b(?:{expression})\b"
        flags = 0 if case_sensitive else re.IGNORECASE
        return re.compile(expression, flags)

    @staticmethod
    def _validated_matches(pattern, source: str):
        """Return matches or reject any expression producing an empty range.

        Empty matches cannot be represented as a progressing QScintilla
        selection. Rejecting the whole operation gives Find, Replace, and
        Replace All one predictable policy and prevents repeated matches at the
        same cursor position.
        """
        matches = list(pattern.finditer(source))
        if any(match.start() == match.end() for match in matches):
            raise ValueError("Patterns that produce zero-length matches are not supported")
        return matches

    @staticmethod
    def _validate_regex_replacement(pattern, replacement: str, regex: bool) -> None:
        """Parse a regex replacement before modifying the document.

        ``Pattern.sub`` validates group references even when its subject has no
        match. Literal replacement mode intentionally skips this parsing.
        """
        if regex:
            pattern.sub(replacement, "", count=0)

    def _search_inputs(self, text, case_sensitive, whole_word, regex):
        """Compile and match once, converting input errors to a status message."""
        editor = self.current_editor()
        if editor is None:
            return None
        try:
            pattern = self._compile_find_pattern(text, case_sensitive, whole_word, regex)
            matches = self._validated_matches(pattern, editor.text())
        except (re.error, ValueError) as error:
            self.statusBar().showMessage(f"Invalid search: {error}", 4_000)
            return None
        return editor, pattern, matches

    @staticmethod
    def _offset_to_line_column(source: str, offset: int):
        """Convert a Python string offset to a zero-based line/column pair."""
        prefix = source[:offset]
        line = prefix.count("\n")
        previous_newline = prefix.rfind("\n")
        column = offset if previous_newline < 0 else offset - previous_newline - 1
        return line, column

    @staticmethod
    def _line_column_to_offset(source: str, line: int, column: int) -> int:
        """Convert a clamped zero-based line/column pair to a string offset."""
        lines = source.splitlines(True) or [""]
        line = max(0, min(line, len(lines) - 1))
        visible_length = len(lines[line].rstrip("\r\n"))
        column = max(0, min(column, visible_length))
        return sum(len(part) for part in lines[:line]) + column

    def _select_python_match(self, editor, match):
        """Select and reveal one validated non-empty regex match."""
        source = editor.text()
        start_line, start_column = self._offset_to_line_column(source, match.start())
        end_line, end_column = self._offset_to_line_column(source, match.end())
        editor.setSelection(start_line, start_column, end_line, end_column)
        editor.ensureLineVisible(start_line)

    def _do_find_next(self, text, case_sensitive, whole_word, regex):
        """Select the next match, wrapping once at the document end."""
        result = self._search_inputs(text, case_sensitive, whole_word, regex)
        if result is None:
            return
        editor, _pattern, matches = result
        if not matches:
            self.statusBar().showMessage("No matches", 2_000)
            return

        source = editor.text()
        if editor.hasSelectedText():
            _start_line, _start_column, line, column = editor.getSelection()
        else:
            line, column = editor.getCursorPosition()
        cursor_offset = self._line_column_to_offset(source, line, column)

        match = next(
            (candidate for candidate in matches if candidate.start() >= cursor_offset),
            matches[0],
        )
        self._select_python_match(editor, match)

    def _do_find_prev(self, text, case_sensitive, whole_word, regex):
        """Select the previous match, wrapping once at the document start."""
        result = self._search_inputs(text, case_sensitive, whole_word, regex)
        if result is None:
            return
        editor, _pattern, matches = result
        if not matches:
            self.statusBar().showMessage("No matches", 2_000)
            return

        source = editor.text()
        if editor.hasSelectedText():
            line, column, _end_line, _end_column = editor.getSelection()
        else:
            line, column = editor.getCursorPosition()
        cursor_offset = self._line_column_to_offset(source, line, column)
        before = [candidate for candidate in matches if candidate.end() <= cursor_offset]
        self._select_python_match(editor, before[-1] if before else matches[-1])

    def _do_replace(self, find_text, replace_text, case_sensitive, whole_word, regex):
        """Replace the selected full match, then select the next match."""
        result = self._search_inputs(
            find_text,
            case_sensitive,
            whole_word,
            regex,
        )
        if result is None:
            return
        editor, pattern, _matches = result

        try:
            self._validate_regex_replacement(pattern, replace_text, regex)
            selected = editor.selectedText() if editor.hasSelectedText() else ""
            match = pattern.fullmatch(selected) if selected else None
            if match is not None:
                replacement = match.expand(replace_text) if regex else replace_text
                editor.replace(replacement)
        except re.error as error:
            self.statusBar().showMessage(f"Invalid replacement: {error}", 4_000)
            return

        self._do_find_next(find_text, case_sensitive, whole_word, regex)

    def _do_replace_all(self, find_text, replace_text, case_sensitive, whole_word, regex):
        """Replace all validated matches as one undoable editor operation."""
        result = self._search_inputs(
            find_text,
            case_sensitive,
            whole_word,
            regex,
        )
        if result is None:
            return
        editor, pattern, matches = result

        try:
            self._validate_regex_replacement(pattern, replace_text, regex)
        except re.error as error:
            self.statusBar().showMessage(f"Invalid replacement: {error}", 4_000)
            return

        source = editor.text()
        editor.beginUndoAction()
        try:
            # Work backward so each earlier Python offset remains valid after a
            # later replacement changes the document length.
            for match in reversed(matches):
                start_line, start_column = self._offset_to_line_column(
                    source,
                    match.start(),
                )
                end_line, end_column = self._offset_to_line_column(
                    source,
                    match.end(),
                )
                editor.setSelection(start_line, start_column, end_line, end_column)
                replacement = match.expand(replace_text) if regex else replace_text
                editor.replace(replacement)
        finally:
            editor.endUndoAction()

        self.statusBar().showMessage(f"Replaced {len(matches)} occurrences", 3_000)

    def _background_work_running(self) -> bool:
        """Return whether an asynchronous component is still shutting down.

        Returns:
            True while an editor retirement, Git scan, project search, Python
            run, Ruff process, or terminal PTY worker remains active.

        The method is polled by `_finish_pending_close()` through QTimer. It
        must only inspect state and must never block the GUI thread.
        """
        if self.spelling.is_running():
            return True
        
        if self.providers.is_running():
            return True
        
        if self.file_watcher.is_running():
            return True
        
        git_worker = getattr(
            getattr(self, "file_manager", None),
            "git_checker",
            None,
        )
        search_worker = getattr(self, "search_worker", None)
        runner = getattr(self, "python_runner", None)
        ruff = getattr(self, "ruff_lsp_client", None)
        terminal = getattr(self, "terminal", None)
        git_service = getattr(self, "git_service", None)
        

        return bool(
            # Retired editors remain here until their workers are disposed.
            self._retired_editors

            # QThread-based background services use isRunning().
            or (git_worker is not None and git_worker.isRunning())
            or (search_worker is not None and search_worker.isRunning())
            or (git_service is not None and git_service.is_running())

            # PythonRunner exposes its own public running-state method.
            or (runner is not None and runner.is_running())

            # Ruff still uses QProcess, so its existing state check remains.
            or (
                ruff is not None
                and ruff.process.state() != QProcess.NotRunning
            )

            # The PTY terminal no longer owns a QProcess. Ask its public API
            # whether the _PtySession worker is still running.
            or (terminal is not None and terminal.is_running())
        )

    def _finish_pending_close(self):
        if self._background_work_running():
            QTimer.singleShot(100, self._finish_pending_close)
            return
        self._close_ready = True
        self.close()

    def closeEvent(self, event):
        if getattr(self, "_close_ready", False):
            event.accept()
            return super().closeEvent(event)

        if not getattr(self, "_close_prompts_complete", False):
            for editor in list(self._dirty_editors):
                self.tab_view.focus_editor(editor)
                path = getattr(editor, "path", None)
                name = Path(path).name if path is not None else "Untitled"
                reply = QMessageBox.question(
                    self,
                    "Unsaved Changes",
                    f"Save changes to '{name}'?",
                    QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                    QMessageBox.Save,
                )
                if reply == QMessageBox.Cancel:
                    event.ignore()
                    return
                if reply == QMessageBox.Save and not self.save_file():
                    event.ignore()
                    return
            self._close_prompts_complete = True
            self.save_session()

        for editor in list(self.tab_view.all_editors()):
            self.tab_view.remove_editor(editor)
            self._dispose_editor(editor)
        
        self.file_watcher.shutdown()
        self.terminal.stop()
        if hasattr(self.python_runner, "shutdown"):
            self.python_runner.shutdown()
        else:
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.service_health.shutdown()
        self.spelling.shutdown()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
        if hasattr(self.search_worker, "shutdown"):
            self.search_worker.shutdown()
        self.settings.setValue("recent_files", self.recent_files)
        
        self.file_manager.git_checker.shutdown()
        self.git_service.shutdown()

        if self._background_work_running():
            event.ignore()
            QTimer.singleShot(100, self._finish_pending_close)
            return

        self._close_ready = True
        event.accept()
        super().closeEvent(event)

    def save_session(self):
        """Persist one file identity with multiple independently positioned view records."""
        if not self.settings.value("restore_tabs", True, type=bool):
            return
        groups = self.tab_view.attached_groups()
        views = self.tab_view.all_editors()
        records = []
        active = None
        for view in views:
            document = self.documents.document(view)
            if document.path is None:
                continue
            if view is self.current_editor():
                active = len(records)
            line, column = view.getCursorPosition()
            records.append({"path": str(document.path.absolute()), "python": isinstance(view, PythonEditor),
                           "group": groups.index(self.tab_view.group_for_editor(view)) if self.tab_view.group_for_editor(view) in groups else 0,
                           "markdown_mode": self.tab_view.mode_for(view),
                           "line": line, "column": column, "scroll": view.firstVisibleLine(),
                           "pinned": self.documents.tab(view).pinned})
        self.settings.setValue("session", json.dumps({"tabs": records, "active_view": active, "python_mode": self.python_editor_active}))

    def _restore_session(self):
        """Restore saved files and duplicate views while retaining one Ruff owner per file."""
        if not self.settings.value("restore_tabs", True, type=bool):
            return
        try:
            session = json.loads(self.settings.value("session", "{}", type=str))
            if not isinstance(session, dict):
                return
            records = session.get("tabs", [])
            if not isinstance(records, list) or len(records) > 100:
                return
        except (ValueError, TypeError):
            return
        
        opened = {}
        active = None
        for index, item in enumerate(records): 
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                continue
            group_number = item.get("group", 0)
            if type(group_number) is not int or not 0 <= group_number < 20:
                continue
            path = Path(item["path"])
            if not path.is_file():
                continue
            while len(self.tab_view.groups()) <= group_number:
                self.tab_view._create_group()
            group = self.tab_view.groups()[group_number]
            key = path.resolve()
            if key in opened:
                view = self._duplicate_view(opened[key], group)
            else:
                view = self.set_new_tab(path, target_group=group, is_python_file=bool(item.get("python", is_python_path(path))))
                if view is not None:
                    opened[key] = view
            if view is None:
                continue
            self.documents.tab(view).pinned = item.get("pinned") is True
            self.tab_view.set_mode(view, item.get("markdown_mode", "split"))
            line, column, scroll = (item.get(name, 0) for name in ("line", "column", "scroll"))
            if all(type(value) is int and value >= 0 for value in (line, column, scroll)):
                view.setCursorPosition(min(line, view.lines() - 1), column)
                view.setFirstVisibleLine(scroll)
            self._refresh_document_titles(self.documents.document(view))
            if session.get("active_view") == index or session.get("active") == str(path):
                active = view
        self.python_editor_active = session.get("python_mode") is True
        if active is not None:
            self.tab_view.focus_editor(active)
            
        
    def check_for_updates(self, manual=False):
        """Check releases off-thread and report every manual outcome."""
        import json
        import threading
        import urllib.error
        import urllib.request

        api_url = "https://api.github.com/repos/ConfidentCupcake/MyCodeEditor/releases/latest"

        def finish(message):
            self.update_check_finished.emit(bool(manual), message)

        def check():
            try:
                request = urllib.request.Request(api_url, headers={"User-Agent": "MarkdownEditor"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    data = json.loads(response.read().decode("utf-8"))

                latest_tag = str(data.get("tag_name", ""))
                latest = Version(latest_tag.removeprefix("v"))
                current = Version(APP_VERSION.removeprefix("v"))
                if latest <= current:
                    finish(f"MyCodeEditor {APP_VERSION} is up to date.")
                    return

                assets = data.get("assets") or []
                suffixes = (
                    (".exe", ".msi")
                    if sys.platform == "win32"
                    else (".dmg", ".pkg", ".zip")
                    if sys.platform == "darwin"
                    else (".appimage", ".deb", ".rpm", ".tar.gz")
                )
                url = next(
                    (
                        str(asset.get("browser_download_url", ""))
                        for asset in assets
                        if str(asset.get("name", "")).lower().endswith(suffixes)
                    ),
                    str(data.get("html_url", "")),
                )
                if url:
                    self.update_available.emit(str(latest), url)
                else:
                    finish("An update exists, but no download URL was provided.")
            except (
                OSError,
                ValueError,
                json.JSONDecodeError,
                urllib.error.URLError,
                InvalidVersion,
            ) as error:
                finish(f"Could not check for updates: {error}")

        threading.Thread(target=check, daemon=True).start()

    def _show_update_check_result(self, manual: bool, message: str):
        if manual:
            QMessageBox.information(self, "Check for Updates", message)

    def _show_update_dialog(self, version: str, download_url: str):
        """Show a dialog telling the user about the update."""
        reply = QMessageBox.information(
            self,
            "Update Available",
            f"A new version ({version}) is available!\n\n"
            f"You are currently running {APP_VERSION}.\n\n"
            f"Click OK to open the download page in your browser.",
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Ok,
        )
        if reply == QMessageBox.Ok:
            # webbrowser.open opens the URL in the user's default browser
            # Docs: https://docs.python.org/3/library/webbrowser.html#webbrowser.open
            import webbrowser

            webbrowser.open(download_url)
            
    def _install_document_tabs(self) -> None:
        """Connect document state to tab titles and expose tab-management commands."""
        self.documents.stateChanged.connect(self._refresh_document_titles)
        menu = self.menuBar().addMenu("Tabs")
        reopen = menu.addAction("Reopen Closed Tab")
        reopen.setObjectName("tabs.reopen")
        reopen.setShortcut("Ctrl+Shift+T")
        reopen.triggered.connect(self._reopen_tab)
        search = menu.addAction("Search Open Tabs")
        search.setObjectName("tabs.search")
        search.triggered.connect(self._search_tabs)
        sort = menu.addAction("Sort Active Group")
        sort.setObjectName("tabs.sort")
        sort.triggered.connect(self._sort_tabs)
        duplicate = menu.addAction("Duplicate View Right")
        duplicate.setObjectName("tabs.duplicate")
        duplicate.triggered.connect(lambda: self._duplicate_view(self.current_editor()))
        
    def _attach_document_view(self, editor: Any) -> None:
        """Attach an editor to share metadata before connecting its editing signals."""
        document = self.documents.attach(editor, getattr(editor, "path", None))
        document.disk_digest = getattr(editor, '_disk_digest', document.disk_digest)
        if document.path is not None:
            document.read_only = not os.access(document.path, os.W_OK)
            editor.setReadOnly(document.read_only)
            self.file_watcher.watch_file(document.path)
        self._refresh_document_titles(document)
        
    def _refresh_document_titles(self, document: Any) -> None:
        """Derive every view's tab title from shared state and per-view pin/preview flags."""
        for view in list(document.views):
            tab = self.documents.tab(view)
            name = document.path.name if document.path else "Untitled"
            title = ("● " if document.dirty else "") + name
            title += " [pinned]" if tab.pinned else " [preview]" if tab.preview else ""
            title += " [RO]" if document.read_only else ""
            title += " [external]" if document.externally_changed else ""
            self.tab_view.set_editor_title(view, title)
            self.tab_view.set_editor_tooltip(view, str(document.path or "Untitled"))
            
    def _retarget_document(self, editor: Any, path: Any) -> None:
        """Update every view's path and bytes metadata after a successful save or rename."""
        document = self.documents.document(editor)
        document.path = Path(path)
        document.disk_digest = getattr(editor, "_disk_digest", None)
        document.revision += 1
        document.read_only = not os.access(path, os.W_OK)
        for view in list(document.views):
            view.path = Path(path)
            view.full_path = Path(path).absolute()
            for name in ("_disk_digest", "_save_target", "_utf8_bom"):
                setattr(view, name, getattr(editor, name, None))
            view.setEolMode(editor.eolMode())
            view.setReadOnly(document.read_only)
            if isinstance(view, PythonEditor):
                view.auto_completer.file_path = str(view.full_path)
                if hasattr(view, "references_finder"):
                    view.references_finder.invalidate()
                    
        owner = document.analysis_owner
        if isinstance(owner, PythonEditor) and owner.ruff_lsp:
            new_uri = Path(path).resolve().as_uri()
            if owner.ruff_lsp.uri != new_uri:
                owner.ruff_lsp.relocate(path)
        self.file_watcher.retain([doc.path for doc in self.documents.all() if doc.path])
        self._refresh_document_titles(document)
        
    def _clean_document(self, editor: Any) -> None:
        """Commit share clean metadata after sace and update very view title."""
        document = self.documents.document(editor)
        document.dirty = False
        document.externally_changed = False
        document.disk_digest = getattr(editor, "_disk_digest", None)
        document.revision += 1
        for view in document.views:
            view._disk_digest = document.disk_digest
            view.setModified(False)
        self.documents.stateChanged.emit(document)
        
    def _duplicate_view(self, source: Any, group: Any=None) -> Any:
        """Create an independent view over the same Scintilla document and state."""
        if source is None:
            return None
        document = self.documents.document(source)
        if isinstance(source, PythonEditor):
            view = PythonEditor(path=source.path, is_python_file=True, ruff_lsp_client=None)
        else:
            view = MarkdownEditor(path=source.path, is_python_file=False)

        # Share text and undo history; keep cursor/scroll state on each view.
        view.setDocument(source.document())
        for name in ("_utf8_bom", "_disk_digest", "_save_target", "_disk_text", "_recovery_id"):
            setattr(view, name, getattr(source, name, None))
        view.setEolMode(source.eolMode())
        view.setReadOnly(document.read_only)
        self.documents.attach(view, document=document)
        self._apply_editor_settings(view, self._current_settings)
        self._connect_editor(view)
        if group is None:
            group = self.tab_view._create_group(after=self.tab_view.group_for_editor(source))
        self.tab_view.add_editor(view, "", group)
        self.tab_view.set_mode(view, self.tab_view.mode_for(source))
        view.setCursorPosition(*source.getCursorPosition())
        self._refresh_document_titles(document)
        return view
    
    def _detach_document_view(self, view: Any, remember: bool=False, transfer: bool=True) -> None:
        """Detach a tab and transfer the sole Ruff synchronizer before retiring its owner."""
        if view not in self.documents.documents:
            return
        document = self.documents.document(view)
        if remember:
            self.documents.remember_closed(view, isinstance(view, PythonEditor))
        others = [item for item in document.views if item is not view]
        controller = getattr(view, "ruff_lsp", None)
        if controller is not None:
            controller.shutdown()
            view.ruff_lsp = None
        self.documents.detach(view)
        # Only one view owns Ruff synchronization for a shared document.
        if transfer and others and controller is not None:
            owner = others[0]
            document.analysis_owner = owner
            owner.ruff_lsp = RuffLspController(owner, self.ruff_lsp_client)
            owner.ruff_lsp.document_version = controller.document_version + 1
            owner.ruff_lsp.diagnostics_changed.connect(self._on_ruff_diagnostics)
            owner.ruff_lsp.sync_from_editor()
        self.file_watcher.retain([doc.path for doc in self.documents.all() if doc.path])
            
    def _prepare_preview(self, path: Any, group: Any) -> None:
        """Replace only an unpinned, clean preview in the requested group."""
        existing = self.tab_view.find_editor_by_path(path)
        if existing is not None:
            return
        for index in range(group.count()):
            view = group.widget(index)
            tab = self.documents.tab(view)
            if tab.preview and not tab.pinned and not self.documents.document(view).dirty:
                self.close_editor(view)
                break
    
    def _reopen_tab(self) -> None:
        """Reopen the latest available disk-backed location without restoring stale widgets."""
        while self.documents.recently_closed:
            item = self.documents.recently_closed.pop(0)
            if item.path.is_file():
                view = self.set_new_tab(item.path, is_python_file=item.python_mode)
                if view:
                    view.setCursorPosition(item.line, item.column)
                break
    
    def _search_tabs(self) -> None:
        """Select from distinct numbered entries even when filenames are duplicated."""
        views = self.tab_view.all_editors()
        labels = [f"{index + 1}: {view.path or 'Untitled'}" for index, view in enumerate(views)]
        if labels:
            selected, accepted = QInputDialog.getItem(self, "Open tabs", "Tab", labels, 0, True)
            if accepted and selected in labels:
                self.tab_view.focus_editor(views[labels.index(selected)])
                
    def _sort_tabs(self) -> None:
        """Reorder the active group's existing tabs, with pinned tabs first."""
        group = self.tab_view.active_group()
        desired = sorted([group.widget(i) for i in range(group.count())], key=lambda view: (not self.documents.tab(view).pinned, str(view.path or '').casefold()))
        for index, view in enumerate(desired):
            group.tabBar().moveTab(group.indexOf(view), index)

    
    def _install_references(self) -> None:
        """Create the references dock and its independen menu command."""
        self.references_panel = LocationsPanel(self)
        self.references_dock = QDockWidget("References", self)
        self.references_dock.setObjectName("ReferencesDock")
        self.references_dock.setWidget(self.references_panel)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.references_dock)
        self.references_dock.hide()
        self.references_panel.locationActivated.connect(self._open_reference)
        
        menu = self.menuBar().addMenu("References")
        action = menu.addAction("Find All References")
        action.setObjectName("edit.references")
        action.setShortcut("Shift+F12")
        action.triggered.connect(self._find_references)
        menu.addAction(self.references_dock.toggleViewAction())
        
    def _find_references(self) -> None:
        """Request semantic references only from the current Python editor."""
        editor = self.current_editor()
        if isinstance(editor, PythonEditor):
            self.references_panel.set_locations([])
            editor.find_all_references()
            
    def _show_references(self, editor: Any, rows: Any) -> None:
        """Show results only while their requesting view is still current."""
        if editor is self.current_editor():
            self.references_panel.set_locations(rows)
            self.references_dock.show()
            self.references_dock.raise_()
            
    def _open_reference(self, location: Any) -> None:
        """Navigate to the result's zero based line and character column."""
        self._open_file_at_position(str(location.path), location.line, location.column)
        
    
    def _install_command_palette(self) -> None:
        """Expose existing menu actions through one searchable command dialog."""
        self.command_registry = CommandRegistry(self)
        self.command_palette = CommandPaletteDialog(self.command_registry, self)
        menu = self.menuBar().addMenu("Commands")
        action = menu.addAction("Command Palette")
        action.setObjectName("workbench.command_palette")
        action.setShortcut("Ctrl+Shift+L")
        action.triggered.connect(self.command_palette.open_palette)
        # Discovery runs again when opened, so rebuilt Recent Files entries stay valid.
        self.command_registry.refresh_menus(self.menuBar())
        
    def _install_problems(self) -> None:
        """Create the provider-neutral diagnostic store and its Problems dock."""
        self.diagnostics_manager = DiagnosticsManager(self)
        self.problems_panel = ProblemsPanel(self)
        self.problems_dock = QDockWidget("Problems", self)
        self.problems_dock.setObjectName("ProblemsDock")
        self.problems_dock.setWidget(self.problems_panel)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.problems_dock)
        self.problems_dock.hide()
        self.diagnostics_manager.changed.connect(self.problems_panel.set_diagnostics)
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        self.problems_panel.dictionaryRequested.connect(self._add_spelling_word)
        menu = self.menuBar().addMenu("Diagnostics")
        menu.addAction(self.problems_dock.toggleViewAction())
        menu.addAction("Reload Spelling").triggered.connect(lambda: self.spelling.reload())
        
    def _publish_problems(self, editor: Any, rows: Any) -> None:
        """Convert Ruff records into generic diagnostics without losing their raw payload."""
        controller = editor.ruff_lsp 
        if controller is None or controller._closed:
            return
        levels = {RuffSeverity.ERROR: DiagnosticSeverity.ERROR,
                  RuffSeverity.WARNING: DiagnosticSeverity.WARNING,
                  RuffSeverity.INFO: DiagnosticSeverity.INFORMATION}
        path = Path(editor.path) if editor.path else None
        values = [Diagnostic("ruff", controller.uri, path,
                    SourceRange(Position(item.start.line, item.start.column),
                                Position(item.end.line, item.end.column)),
                    levels[item.severity], item.code, item.message, item.revision, item)
                    for item in rows]
        # Replace one provider/URI colleciton, retaining other providers' rows.
        self.diagnostics_manager.replace("ruff", controller.uri, values)
        
    def _add_spelling_word(self, diagnostic: Any) -> None:
        """Approve one current finding explicitly; never learn identifiers on typing."""
        if diagnostic.provider not in ('spelling', 'identifier-spelling'):
            return
        key = self.spelling.buffers().get(diagnostic.uri)
        if key is None or key[2] != diagnostic.revision or key[4] != self._workspace_root:
            self.statusBar().showMessage('This spelling finding is no longer current.', 4000)
            return
        data = diagnostic.provider_data
        word = data.get('word') if isinstance(data, dict) else None
        if not isinsctance(word, str):
            return
        try:
            added = add_project_word(self._workspace_root, word)
        except (OSError, UnicodeError, ValueError) as error:
            self.statusBar().showMessage(f'Could not update project directory: {error}', 8000)
            return
        self.spelling.reload()
        self.statusBar().showMessage(f'{word}: ' + ('added to project directory' if added else 'already accepted'), 4000)
    
        
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider == ("spelling", 'identifier-spelling'):
            key = self.spelling.buffers().get(diagnostic.uri)
            if key is None or key[2] != diagnostic.revision:
                self.statusBar().showMessage("This spelling result is no longer current.", 4000)
                return
            self.tab_view.focus_editor(key[1])
            key[1].setCursorPosition(point.line, point.column)
            return
        
        for editor in self.tab_view.all_editors():
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and controller.uri == diagnostic.uri:
                if (diagnostic.revision is not None
                        and diagnostic.revision != controller.document_version):
                    self.statusBar().showMessage("This problem belongs to an older document revision.", 4000)
                    return
                self.tab_view.focus_editor(editor)
                editor.setCursorPosition(point.line, point.column)
                return
        if diagnostic.path is not None:
            self._open_file_at_position(str(diagnostic.path), point.line, point.column)
            
    
    def _install_file_watching(self) -> None:
        """Watch saved document paths and receive immutable disk snapshot on the GUI thread."""
        self.file_watcher = FileWatchService(self)
        self.file_watcher.hints.connect(self._on_disk_hints)
        self.file_watcher.result.connect(self._on_disk_result)
        # This also covers any documents already attached before installation.
        self.file_watcher.retain([doc.path for doc in self.documents.all() if doc.path])
        
    def _on_disk_hints(self, paths: Any) -> None:
        """Read affected documents with revision token and refresh the existing Git service."""
        for document in self.documents.all():
            if document.path and any(p.resolve() == document.path.resolve() for p in paths):
                self.file_watcher.probe(document.path, (document, document.revision, document.disk_digest))
        self._refresh_git_state()
        
        
    def _on_disk_result(self, path: Any, token: Any, raw: Any, digest: Any, error: Any) -> None:
        """Ignore obsolete snapshots; reload clean documents and flag dirty/deleted ones."""
        document, revision, expected = token
        if document not in self.documents.all() or document.revision != revision or document.disk_digest != expected:
            return
        if digest == document.disk_digest and error is None:
            return # Delayed notification from our own successful atomic save.
        if error or document.dirty:
            document.externally_changed = True
            self.documents.stateChanged.emit(document)
            return
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            document.externally_changed = True
            self.documents.stateChanged.emit(document)
            return
        views = list(document.views) 
        positions = {view: (view.getCursorPosition(), view.firstVisibleLine()) for view in views}
        for view in views:
            view._loading_text = True
            if hasattr(view, "snippets"):
                view.snippets.cancel()
        owner = document.analysis_owner
        try:
            owner.setText(text)
            for view in views:
                view._utf8_bom = raw.startswith(b"\xef\xbb\xbf")
                view._disk_digest = digest
                view.setEolMode(QsciScintilla.EolWindows if b"\r\n" in raw else QsciScintilla.EolMac if b"\r" in raw else QsciScintilla.EolUnix)
                cursor, scroll = positions[view]
                view.setCursorPosition(*cursor)
                view.setFirstVisibleLine(scroll)
        finally:
            for view in views:
                view._loading_text = False
        if isinstance(owner, PythonEditor) and owner.ruff_lsp:
            owner.ruff_lsp.sync_from_editor()
        self._clean_document(owner)
            
            
    def _resolve_external(self, editor: Any, raw: Any) -> bool:
            """Require an explicit overwrite, reload, compare or cancel decision before saving."""
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeError as error:
                QMessageBox.warning(self, "External change", str(error))
                return False
            box = QMessageBox(self)
            box.setWindowTitle("File changed on disk")
            box.setText("The file contains changes made outside the editor.")
            reload = box.addButton("Reload disk", QMessageBox.AcceptRole)
            keep = box.addButton("Overwrite with editor", QMessageBox.DestructiveRole)
            compare = box.addButton("Compare", QMessageBox.ActionRole)
            box.addButton(QMessageBox.Cancel)
            box.exec_()
            chosen = box.clickedButton()
            if chosen is keep:
                return True
            if chosen is compare:
                from side_bar_widgets.comparison_dialog import ComparisonDialog
                ComparisonDialog(editor.text(), text, "Editor versus disk", self,
                                 accept_text="Close comparison").exec_()
            elif chosen is reload:
                document = self.documents.document(editor)
                views = list(document.views)
                for view in views:
                    view._loading_text = True
                    if hasattr(view, "snippets"):
                        view.snippets.cancel()
                try:
                    editor.setText(text)
                    for view in views:
                        view._utf8_bom = raw.startswith(b"\xef\xbb\xbf")
                        view._disk_digest = hashlib.sha256(raw).digest()
                        view.setEolMode(QsciScintilla.EolWindows if b"\r\n" in raw else QsciScintilla.EolMac if b"\r" in raw else QsciScintilla.EolUnix)
                finally:
                    for view in views:
                        view._loading_text = False
                self._clean_document(editor)
                owner = document.analysis_owner
                if isinstance(owner, PythonEditor) and owner.ruff_lsp:
                    owner.ruff_lsp.sync_from_editor()
            return False
            

    def _install_snippets(self) -> None:
        """Expose language-aware snippet insertion and new-document templates."""
        self.snippet_catalog = SnippetCatalog()
        self.snippet_actions = []
        menu = self.menuBar().addMenu("Snippets")
        insert_menu = menu.addMenu("Insert Snippet")
        template_menu = menu.addMenu("New From Template")
        for snippet in self.snippet_catalog.all():
            action = insert_menu.addAction(snippet.title)
            action.setObjectName("snippet." + snippet.identifier)
            # Bind the current item now; a bare loop variable would use the last item.
            action.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item))
            self.snippet_actions.append((action, snippet))
            template = template_menu.addAction(snippet.title)
            template.setObjectName("template." + snippet.identifier)
            template.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item, new=True))
        self._update_snippet_actions(self.current_editor())

    def _insert_snippet(self, snippet: Any, new: bool=False) -> None:
        """Insert into the active editor or create an unsaved template of the right type."""
        if new:
            previous = self.python_editor_active
            self.python_editor_active = "python" in snippet.languages
            try:
                editor = self.new_file()
            finally:
                self.python_editor_active = previous
        else:
            editor = self.current_editor()
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        if editor is not None and language in snippet.languages:
            editor.snippets.insert(snippet.body)

    def _update_snippet_actions(self, editor: Any) -> None:
        """Update language-specific command enablement for the selected view."""
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        for action, snippet in self.snippet_actions:
            action.setEnabled(editor is not None and not editor.isReadOnly() and language in snippet.languages)
    
    
    def _install_folding(self) -> None:
        """Add eplicit fold commands without requiring a command palette."""
        menu = self.menuBar().addMenu("Folding")
        toggle = menu.addAction("Toggle Folding")
        toggle.setObjectName("view.fold.toggle")
        toggle.setShortcut("Ctrl+Shift+F")
        toggle.triggered.connect(self._toggle_fold)
        collapse = menu.addAction("Fold all")
        collapse.setObjectName("view.fold.all")
        collapse.triggered.connect(lambda: self._fold_all(False))
        expand = menu.addAction("Unfold all")
        expand.setObjectName("view.fold.none")
        expand.triggered.connect(lambda: self._fold_all(True))
        
        
    def _toggle_fold(self) -> None:
        """Toggle active line using QScintilla's foldLine slot."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.recalculate()
            editor.foldLine(editor.getCursorPosition()[0])
            
            
    def _fold_all(self, expanded: Any) -> None:
        """Set every fold header to a specific expanded/collapsed state."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.set_all(expanded)
            
            
    def _apply_minimap(self, editor):
        """Apply the actual lexer colors and sace visibility prefernce to one view."""
        lexer = editor.lexer()
        background = lexer.paper(0) if lexer is not None else QColor("#1e1f22")
        foreground = lexer.color(0) if lexer is not None else QColor("#858585")
        editor.minimap.set_colors(background, foreground)
        editor.minimap.set_map_visible(self.settings.value("editor/show_minimap", False, type=bool))
        
    
    def _toggle_minimap(self, visible):
        """Persist the menu choice and applu it to every currently open editor view."""
        self.settings.setValue("editor/show_minimap", bool(visible))
        for editor in self.tab_view.all_editors():
            self._apply_minimap(editor)
            
            
    def _install_minimap(self):
        """Create the minimap menu action once during MainWindow initialization."""
        menu = self.menuBar().addMenu("Minimap")
        self.minimap_action = menu.addAction("Show Minimap")
        self.minimap_action.setObjectName("view.minimap")
        self.minimap_action.setCheckable(True)
        self.minimap_action.setChecked(
            self.settings.value("editor/show_minimap", False, type=bool)
        )
        self.minimap_action.toggled.connect(self._toggle_minimap)
        self._install_minimap_button()
        
        
    def _install_minimap_button(self):
        """Add a sidebar button that uses the existing minimap action."""
                
        if "minimap" in self.sidebar_labels:
            return
        self.minimap_action.setIcon(themed_icon("minimap"))
        self.minimap_action.setToolTip("Show or hide the document minimap")
        
        button = QToolButton(self.side_bar)
        button.setDefaultAction(self.minimap_action)
        button.setIconSize(QSize(25, 25))
        button.setFocusPolicy(Qt.StrongFocus)
        button.setAccessibleName("Toggle document minimap")
        
        layout = self.side_bar.layout()
        position = layout.indexOf(self.sidebar_labels["terminal"])
        layout.insertWidget(position, button)
        self.sidebar_labels["minimap"] = button
        
    def _refresh_welcome(self, *args):
        """Choose a page using every group, after tab operations settle."""
        if not hasattr(self, "editor_stack"):
            return
        
        empty = not self.tab_view.all_editors()
        self.editor_stack.setCurrentWidget(self.welcome_page if empty else self.tab_view)
        if empty:
            self.welcome_page.refresh(self.recent_files, self.settings.value("recent_projects", [], type=list))
    
    
    def _welcome_open_file(self, path):
        """Use the existing recent-file handling, including stale-path messages."""
        self.open_recent_file(path)
        self._refresh_welcome()
        
    
    def _welcome_template(self, name):
        """Create a language-correct, dirty, unsaved document."""
        
        template = TEMPLATES.get(name)
        if template is None:
            return
        python_mode, text = template
        previous = self.python_editor_active
        self.python_editor_active = python_mode
        try:
            editor = self.new_file()
        finally:
            self.python_editor_active = previous
        editor.setText(text)
        editor.setModified(True)
        self._on_editor_text_changed(editor)
        self._refresh_welcome()
        
        
    def _install_welcome(self):
        """Connect page intentions and queued tab synchronization exactly once."""
        page = self.welcome_page
        page.openFileRequested.connect(self.open_file)
        page.openFolderRequested.connect(self.open_folder)
        page.recentFileRequested.connect(self._welcome_open_file)
        page.recentProjectRequested.connect(self.open_folder)
        page.templateRequested.connect(self._welcome_template)
        self.tab_view.currentEditorChanged.connect(
            self._refresh_welcome, Qt.QueuedConnection
        )
        self._refresh_welcome()
    

def main() -> int:
    """Installed GUI entry point."""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
