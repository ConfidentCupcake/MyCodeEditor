from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeyEvent, QMouseEvent
from PyQt5.QtWidgets import QToolTip

from code_intelligence.completion_controller import CompletionController
from code_intelligence.definition_finder import DefinitionFinder
from code_intelligence.documentation_popup import DocumentationPopup
from code_intelligence.folding_controller import FoldingController
from code_intelligence.hover_helper import HoverHelper
from code_intelligence.indentation_helper import indentation_for_new_line
from code_intelligence.locations_panel import SourceLocation
from code_intelligence.references_finder import ReferencesFinder
from code_intelligence.snippet_controller import SnippetController
from python_editor.custompythonlexer import PyCustomLexer
from ruff_implementation.ruff_diagnostics_view import RuffDiagnosticView
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.editor_minimap import EditorMinimap

# A Unicode Python identifier or dotted identifier chain at the end of the
# text immediately before an opening parenthesis. ``[^\W\d]`` means a Unicode
# word character except digits, so digits remain legal after the first char.
CALLABLE_CHAIN_RE = re.compile(
    r"(?:[^\W\d]\w*)(?:\.(?:[^\W\d]\w*))*$",
    re.UNICODE,
)

class PythonEditor(QsciScintilla):
    """Edit Python source and connect analysis, navigation and view controls"""
    referencesReady = pyqtSignal(list)
    referencesFailed = pyqtSignal(str)
    
    goto_definition_requested = pyqtSignal(str, int, int)
    focused = pyqtSignal(object)
    shutdown_complete = pyqtSignal(object)

    def __init__(self, parent=None, path: Path = None, is_python_file: bool = True, ruff_lsp_client = None):
        super().__init__(parent)
        
        # Store the absolute logical file path. Ruff LSP uses it to form the stable
        # document UEI sent in didOpen/didChanged notifications.
        
        self.path = path
        self.full_path = self.path.absolute() if self.path else None
        self.is_python_file = is_python_file
        self.ruff_lsp = None

        self._ruff_hover_active = False
        self._loading_text = False
        self._shutting_down = False
        self.cursorPositionChanged.connect(self._cursorPositionChanged)

        self.setUtf8(True)

        # NOTE: no editor-level font anymore. The theme (via the lexer)
        # owns family, size, colors and paper — one source of truth.
        # The lexer is created below; helpers on it (editor_font(),
        # editor_color()) supply the margins/popup/caret values.
        
        # Bracket matching behavior
        self.setBraceMatching(QsciScintilla.SloppyBraceMatch)
        # Correctly matched brackets
        self.setMatchedBraceForegroundColor(QColor("#ffff00"))
        self.setMatchedBraceBackgroundColor(QColor("#0A0A0A"))
        # Unmatched brackets
        self.setUnmatchedBraceForegroundColor(QColor("#ffff00"))
        self.setUnmatchedBraceForegroundColor(QColor("#8B2028"))
        # Indentations
        self.setIndentationGuides(True)
        
        self.setTabWidth(4)
        self.setIndentationsUseTabs(False)
        self.setAutoIndent(True)
        self.setEolMode(
            QsciScintilla.EolUnix if sys.platform != "win32" else QsciScintilla.EolWindows
        )
        self.setEolVisibility(False)

        self.setAutoCompletionSource(QsciScintilla.AcsNone)
        self.setAutoCompletionThreshold(2)
        self.setAutoCompletionCaseSensitivity(False)
        self.setAutoCompletionUseSingle(QsciScintilla.AcusNever)

        # Caret styling defaults; replaced by theme values once the lexer
        # exists (see _apply_theme_editor_style below + _apply_editor_settings
        # in main.py after a lexer swap). Kept as safe fallbacks so the
        # widget is never unstyled before a theme loads.
        self.setCaretForegroundColor(QColor("#f31122"))
        self.setCaretLineVisible(True)
        self.setCaretLineBackgroundColor(QColor("#3d424d"))
        self.setCaretWidth(2)

        if self.is_python_file:
            if ruff_lsp_client is not None:
                self.ruff_lsp = RuffLspController(editor=self, client=ruff_lsp_client, parent=self)


            self._ruff_hover_timer = QTimer(self)
            self._ruff_hover_timer.setSingleShot(True)
            self._ruff_hover_timer.setInterval(150)
            self._ruff_hover_timer.timeout.connect(self._trigger_ruff_hover)

            self.hover_helper = HoverHelper()
            self.hover_helper.hover_info_ready.connect(self._on_hover_ready)
            self.hover_helper.hover_info_empty.connect(self._on_hover_empty)

            # DocumentationPopup ows only the UI. HoverHelper still performs
            # Jedi analysis is its worker thread and emits plain text results.
            # Create one popup for this editor tab. Passing self as parent means
            # Qt cleans it up automatically when this PythonEditor is destroyed.
            # The lexer loads the theme itself — font, colors and paper all
            # come from themes/theme.json (or the theme chosen in Settings).
            # Created FIRST so everything below can read its theme helpers.
            self.py_lexer = PyCustomLexer(self)

            self.documentation_popup = DocumentationPopup(self)
            self.documentation_popup.dismissed.connect(self._cancel_documentation)
            self._documentation_global_pos = None
            # Popup font follows the theme's global editor font (the old
            # self.window_font is gone — the lexer owns fonts now).
            self.documentation_popup.set_documentation_font(
                self.py_lexer.editor_font())

            self.setMouseTracking(True)
            self._apply_theme_editor_style()
            self.setLexer(self.py_lexer)
            
        else:
            # No lexer in this mode yet (tab not converted): neutral defaults.
            # Once a lexer attaches, _apply_theme_editor_style takes over.
            self.setPaper(QColor("#1e1f22"))
            self.setColor(QColor("#abb2bf"))

        self.definition_finder = DefinitionFinder()
        self.definition_finder.definition_found.connect(self._on_definition_found)
        self.definition_finder.definition_not_found.connect(self._on_definition_not_found)
        self.definition_finder.error.connect(self._on_definition_error)

        # Margin 0: source-code line numbers.
        self.setMarginType(0, QsciScintilla.NumberMargin)
        self.setMarginWidth(0, "0000")

        # Margin 1: Ruff error, warning, information and quick-fix symbols.
        self.setMarginType(1, QsciScintilla.SymbolMargin)
        self.setMarginWidth(1, "000")

        ruff_marker_mask = (
            (1 << RuffDiagnosticView.ERROR_MARKER)
            | (1 << RuffDiagnosticView.WARNING_MARKER)
            | (1 << RuffDiagnosticView.INFO_MARKER)
            | (1 << RuffDiagnosticView.FIX_MARKER)
        )
        self.setMarginMarkerMask(1, ruff_marker_mask)

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setWrapMode(QsciScintilla.WrapNone)

        # Final theme application (font, margins, caret, paper) — AFTER all
        # margin setup so nothing overrides it. The old hardcoded
        # setMarginsForegroundColor/BackgroundColor/setMarginsFont lines
        # that used to live here are replaced by this one theme-driven call.
        if getattr(self, "py_lexer", None) is not None:
            self._apply_theme_editor_style()
        
        self.minimap = EditorMinimap(self)
        self.folding_controller = FoldingController(self, "python")
        self.snippets = SnippetController(self)
            
        self.references_finder = ReferencesFinder()
        self.references_finder.references_found.connect(self._references_found)
        self.references_finder.references_empty.connect(lambda generation: self._references_found(generation, []))
        self.references_finder.error.connect(self._references_error)
        # A result computed from older buffer contents must never be displayed.
        self.textChanged.connect(self.references_finder.invalidate)
        
        if self.is_python_file:
            self.completion = CompletionController(self)
            # Preserve MainWindow's Save As/rename and shutdown access point.
            self.auto_completer = self.completion.worker
            
        
    def _apply_theme_editor_style(self):
        """
        Push the theme's editor-section styling onto this widget.

        Called once at the end of __init__ (margin setup) and again by
        main.py's _apply_editor_settings() after a lexer swap (a fresh
        lexer resets Scintilla's style table, which wipes margin colors —
        the gutter-turns-white bug, now handled in exactly one place).

        Reads everything through the lexer so the theme stays the single
        source of truth: global editor font (family+size), paper, caret,
        caret-line highlight, and the line-number margin colors.
        """
        lexer = self.py_lexer
        f = lexer.editor_font()
        self.setFont(f)                    # STYLE_DEFAULT; lexer styles inherit it
        self.setMarginsFont(f)
        self.setPaper(lexer.defaultPaper())
        self.setCaretForegroundColor(
            lexer.editor_color("caret-color", "#f31122"))
        self.setCaretLineBackgroundColor(
            lexer.editor_color("caret-line-background", "#3d424d"))
        self.setMarginsForegroundColor(
            lexer.editor_color("margin-foreground", "#ff888888"))
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        self.setMatchedBraceForegroundColor(QColor("#ffff00"))
        self.setMatchedBraceBackgroundColor(QColor("#2a2c30"))
        self.setUnmatchedBraceForegroundColor(QColor("#ffffff"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8b2028"))
        
        
        if hasattr(self, "documentation_popup") and self.documentation_popup:
            self.documentation_popup.set_documentation_font(f)
        if hasattr(self, "completion"):
            self.completion.apply_theme()

    def _cancel_documentation(self):
        """Invalidate pending Jedi documentation after an explicit dismissal."""
        self.hover_helper.invalidate()
        self._documentation_global_pos = None
        
    def _documentation_target(self, pos):
        """
        Return Jedi's line/column only whenn click lands on a identifier.
        
        Scintilla positions count UTF-8 bytes; Jedi columns count Unicode characters.
        Decode the prefix before calculating the character column.
        """
        byte_pos = self.SendScintilla(self.SCI_POSITIONFROMPOINTCLOSE, pos.x(), pos.y())
        if byte_pos < 0:
            return None
        prefix = self.text().encode("utf-8")[:byte_pos].decode("utf-8", errors="ignore")
        line = prefix.count("\n")
        column = len(prefix.rsplit("\n", 1)[-1])
        for match in re.finditer(r"[^\W\d]\w*", self.text(line), re.UNICODE):
            if match.start() <= column < match.end():
                return line + 1, column
        return None

    def _trigger_ruff_hover(self):
        """Show Ruff diagnostic tooltip after 150ms of no mouse movement."""
        if self._shutting_down:
            return
        pos = getattr(self, "_last_mouse_pos", None)
        if pos is None:
            self._ruff_hover_active = False
            return

        if self.is_python_file and self.ruff_lsp is not None:
            # True means the current mouse location lies on a Ruff diagnostic line.
            self._ruff_hover_active = self.ruff_lsp.hover(pos)
            

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        """Update diagnostic hover without requesting or hiding documentation."""
        if not self.is_python_file and not self._shutting_down:
            self._last_mouse_pos = e.pos()
            self._ruff_hover_timer.start()
        super().mouseMoveEvent(e)

    def contextMenuEvent(self, event: Any) -> None:
        """
        Request documentation for a right-clicked identifier.
        
        Blank space retains the existing diagnostic/editor context menu. 
        A keyboard menu request also keeps the normal context menu behavior.
        """
        from PyQt5.QtGui import QContextMenuEvent
        #A mirrored view routes fixes through the sole document synchronizer
        controller = self.ruff_lsp
        store = getattr(getattr(self, "_workspace_window", self.window()), "documents", None)
        
        if controller is None and store is not None and self in store.documents:
            controller = getattr(store.document(self).analysis_owner, "ruff_lsp", None)
        if (controller is not None and event.reason() == QContextMenuEvent.Mouse and controller.context_menu(event, self)):
            event.accept()
            return
        
        if (self.is_python_file and not self._shutting_down and event.reason() == QContextMenuEvent.Mouse):
            target = self._documentation_target(event.pos())
            if target is not None:
                self._ruff_hover_timer.stop()
                self._dismiss_signature()
                self._documentation_global_pos = event.globalPos()
                line, column = target
                self.hover_helper.get_hover(
                    line, column, self.text(),
                    str(self.full_path) if self.full_path else None,
                )
                event.accept()
                return
        
        super().contextMenuEvent(event)
        

    def _on_hover_ready(self, generation: int, info: str):
        """Show the tooltip with the docstring."""
        if self._shutting_down or generation != self.hover_helper.generation or self._documentation_global_pos is None:
            return
        self.documentation_popup.show_documentation(self._documentation_global_pos, info or "Documentation\nNo documentation available")


    def _on_hover_empty(self, generation: int):
        """Explain an empty result instead of leaving the previous symbol's docs."""
        self._on_hover_ready(generation, "Documentation\nNo documentation available.")

    def goto_definition(self):
        """Trigger the definition search at the current cursor position."""
        if not self.is_python_file or self._shutting_down:
            return

        pos = self.getCursorPosition()
        line, index = pos[0] + 1, pos[1]
        text = self.text()
        if not text.strip():
            return

        file_path = str(self.full_path) if self.full_path else None
        self.definition_finder.find(line, index, text, file_path)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit(self)

    def _on_definition_found(self, generation: int, module_path: str, line: int, column: int):
        """Called when Jedi finds a definition location."""
        if self._shutting_down or generation != self.definition_finder.generation:
            return
        # Emit a signal that MainWindow can connect to. We need MainWindow to open the file (it might be a different file)
        # and se the cursor position. For same-file navigation, we can do it directly
        if self.full_path and str(self.full_path) == module_path:
            # Definition is in the same file
            self.setCursorPosition(line - 1, column)
            self.ensureLineVisible(line - 1)
            self.setFocus()
        else:
            # Definition is in a different file - MainWindow needs to open it.
            # We emit a signal that MainWindow connects to (You need to add this signal to the class)
            self.goto_definition_requested.emit(module_path, line - 1, column)

    def _on_definition_not_found(self, generation: int):
        """Called when no definition is found."""
        if generation == self.definition_finder.generation and not self._shutting_down:
            pass

    def _on_definition_error(self, generation: int, err: str):
        """Called when an error occurs during definition lookup."""
        if generation == self.definition_finder.generation and not self._shutting_down:
            print("Definition error:", err)
    
    def _handle_python_return(self) -> None:
        """Insert a newline and apply the exact indentation for the new line."""

        # Capture text only to the left of the cursor. When Enter splits a line,
        # this is the only text that determines the new line's indentation.
        old_line, old_index = self.getCursorPosition()
        left_of_caret = self.text(old_line)[:old_index]

        # The helper returns:
        # - dedented indent for a terminal statement (return/raise/break/continue/pass)
        # - current indent + one level for a suite-opening colon
        # - current indent for an ordinary statement
        desired_indent = indentation_for_new_line(
            left_of_caret,
            use_tabs=self.indentationsUseTabs(),
            width=self.tabWidth(),
        )

        self.beginUndoAction()
        try:
            self.SendScintilla(2329)

            new_line, _new_index = self.getCursorPosition()

            indent_columns = 0
            for ch in desired_indent:
                indent_columns += self.tabWidth() if ch == "\t" else 1
            self.SendScintilla(2126, new_line, indent_columns)

            self.setCursorPosition(new_line, len(desired_indent))
        finally:
            self.endUndoAction()

    @staticmethod
    def _has_callable_before_parenthesis(text: str) -> bool:
        """Return true when ``text`` ends in a valid callable name chain.

        The callable may follow indentation, assignment, an operator, or a
        nested opening parenthesis. It must not start in the middle of another
        identifier/number/dotted token.
        """
        match = CALLABLE_CHAIN_RE.search(text.rstrip())
        if match is None:
            return False
        if match.start() == 0:
            return True

        previous = text[match.start() - 1]
        return not (previous.isalnum() or previous in "_.")

    def keyPressEvent(self, event: QKeyEvent) -> None:
            """Route snippets and completion before normal editor shortcut/newlines.
            
            Snippet fields retain Tab/Backspace/Escape. A visible completion consumes
            Enter; when there is no list, the existing Python indentation runs.
            Text changes schedule analysis through the controller's signal wiring.
            """
            if event.key() == Qt.Key.Key_Tab and self.snippets.handle_tab(False):
                if hasattr(self, 'completion'):
                    self.completion.dismiss()
                return
            if event.key() == Qt.Key.Key_Backtab and self.snippets.handle_tab(True):
                if hasattr(self, 'completion'):
                    self.completion.dismiss()
                return
            if event.key() == Qt.Key.Key_Escape and self.snippets.active:
                self.snippets.cancel()
                if hasattr(self, 'completion'):
                    self.completion.dismiss()
                return
            
            if hasattr(self, 'completion') and self.completion.handle_key(event):
                return
            if event.key() == Qt.Key.Key_F12:
                self.goto_definition()
                return
            if (event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key.Key_X and not self.hasSelectedText()):
                line, _column = self.getCursorPosition()
                self.setSelection(line, 0, line, self.lineLength(line))
                self.cut()
                return
            if (self.is_python_file and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() == Qt.NoModifier and not self.hasSelectedText()):
                self._handle_python_return()
                return
            super().keyPressEvent(event)
                
    
    def _dismiss_signature(self):
        """Dismiss completion/call help before right-click documentation or shutdown."""
        if hasattr(self, 'completion'):
            self.completion.dismiss()
        QToolTip.hideText()

    def setTextSafely(self, text: str):
        if hasattr(self, 'completion'):
            self.completion.dismiss()
        
        self._loading_text = True
        invalidate = getattr(getattr(self, "py_lexer", None), "_invalidate_source", None)
        if invalidate is not None:
            invalidate()
        previous_blocked = self.blockSignals(True)
        try:
            self.setText(text)
            self.setModified(False)
        finally:
            # A load supresses textChanged, do refresh the lexer explicitly.
            # Repaeat after setText in case styling was requested furing the load.
            if invalidate is not None:
                invalidate()
            self.blockSignals(previous_blocked)
            self._loading_text = False
        self.recolor()
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
        # Without this, Ruff keeps the empty didOpen buffer.
        if self.is_python_file and self.ruff_lsp is not None:
            self.ruff_lsp.sync_from_editor()


    def _cursorPositionChanged(self, line: int, index: int) -> None:
        """Invalidate navigation queries; completion has its own connection."""
        if not self.is_python_file or self._loading_text or self._shutting_down:
            return
        for helper_name in ('definition_finder', 'references_finder'):
            helper = getattr(self, helper_name, None)
            if helper is not None:
                helper.invalidate()

    def _analysis_workers(self):
        """Return every per-editor QThread that must outlive the tab."""
        names = (
            "auto_completer",
            "definition_finder",
            "hover_helper",
            "references_finder",
        )
        return [getattr(self, name) for name in names if hasattr(self, name)]

    def shutdown(self):
            """Stop producing results and emit when all workers naturally finish."""
            self.snippets.cancel()
            if self._shutting_down:
                return
            self._shutting_down = True
            self.minimap.shutdown()
            self._loading_text = True
            if hasattr(self, 'completion'):
                self.completion.shutdown()
            self.folding_controller._timer.stop()
            if self.is_python_file:
                self.documentation_popup.shutdown()
                self._dismiss_signature()
            for timer_name in ("_ruff_hover_timer",):
                timer = getattr(self, timer_name, None)
                if timer is not None:
                    timer.stop()
            
            if self.ruff_lsp is not None:
                self.ruff_lsp.shutdown()
                
            workers = self._analysis_workers()
            for worker in workers:
                worker.shutdown()
                try:
                    worker.finished.connect(self._check_shutdown_complete)
                except TypeError:
                    pass
            self._check_shutdown_complete()
    
    def _check_shutdown_complete(self):
        """Signals exactly when no owned worker is still executing."""
        if self._shutting_down and not any(worker.isRunning() for worker in self._analysis_workers()):
            self.shutdown_complete.emit(self)

    def closeEvent(self, event):
        self.shutdown()
        event.accept()
        
    def find_all_references(self) -> None:
        """Find semantic references usint the selected project's interpreter and root."""
        if self._shutting_down or not self.is_python_file:
            return
        window = getattr(self, "_workspace_window", self.window())
        self._reference_request_path = self.full_path
        line, column = self.getCursorPosition()
        self.references_finder.find_references(line + 1, column, self.text(), str(self.full_path) if self.full_path else None, str(window._workspace_root), window.python_runner.interpreter)
        
    def _references_found(self, generation: Any, rows: Any) -> None:
        """Publish plain navigation records only for the current live request."""
        if (generation == self.references_finder.generation and not self._shutting_down and self.full_path == getattr(self, "_reference_request_path", None)):
            self.referencesReady.emit([SourceLocation(Path(path), line, column, name) for path, line, column, name in rows])
            
            
    def _references_error(self, generation: Any, message: Any) -> None:
        """Report a current request failure to the owning windos's visible status area."""
        if (generation == self.references_finder.generation and not self._shutting_down and self.full_path == getattr(self, "_reference_request_path", None)):
            self.referencesFailed.emit(message)