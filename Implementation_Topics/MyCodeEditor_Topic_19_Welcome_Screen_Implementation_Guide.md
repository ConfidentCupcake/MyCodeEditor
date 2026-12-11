# CHAPTER 19: Welcome Screen

Implementation guide for **Markdown-PythonEditor / MyCodeEditor** · 19 November 2026.

## Source baseline and prerequisites

Inspected repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor). Exact baseline: [`main` at `19c86d5b15e2`](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332). Your local working copy may contain newer changes. Compare the quoted BEFORE blocks before editing; if they differ, stop that replacement and reconcile the source. Do not replace entire old constructors from the uploaded 63-topic guide.

This guide is **proposed, not applied to your repository**. It adapts the requested section of `MyCodeEditor_63_Topic.md` to inspected source. Recommended order for the three delivered guides: **10 → 19 → 20**. The edits use separate anchors and also apply independently to this baseline. Topic 20 can follow Topic 19 as in your original curriculum; no other unfinished topics are required.

Your reported progress is Topics 18 through 09 in the original contents order. The inspected source contains document/view tracking, snippets, folding, file watching, settings, menus and the command palette. No `AGENTS.md` or README exists in the inspected repository tree. The new module for this topic does not exist there.

Prerequisites: Python 3.11+, the project's existing PyQt5/QScintilla environment, basic classes, methods and signal connections. Run commands from your repository root with your existing virtual environment activated. No new dependency is required; `pyproject.toml` already discovers `side_bar_widgets*` and `code_settings*`.

## Feature, objectives and acceptance milestone

Show a welcome page whenever **all** tab groups are empty. Offer Open file, Open folder, recent files, recent projects and three explicit unsaved templates: Python script, Markdown note and Markdown README.

**Milestone:** Opening or creating a document switches to the same existing MultiTabView; closing the final tab returns to Welcome, while canceling a close keeps the document. Folder opening uses the existing terminal/Git/Ruff workspace lifecycle.

After the lesson you should be able to explain the ownership of the new UI, trace its signals to the existing application, and verify that closing or switching documents preserves the existing lifecycle.

## Differences from the uploaded guide

| Area | Uploaded guide | Adaptation to current source |
| --- | --- | --- |
| Refresh | A permanent 250 ms polling timer | Queued existing tab signal plus explicit startup/history refreshes. |
| New templates | A separate static catalog | Retain the requested three complete templates, with normal dirty-document tracking. |
| Tab ownership | Wrap editor area | Wrap only the existing MultiTabView, keeping all editor identities intact. |
| Recent resources | Rebuild buttons | Stable list widgets, full paths as item data, keyboard activation, and missing-project cleanup. |
| Package spelling | Older cumulative blocks use `code_inteligence` | The inspected project uses `code_intelligence`; retain it. |
| Integration style | Large cumulative replacement methods | Small exact edits preserve your newer folding and settings fixes. |

## LESSON 19.01: Understand the design

A QStackedWidget selects one child page without creating or destroying it. The existing MultiTabView becomes one page and WelcomeScreen becomes the other. This keeps editor objects, document tracking and split groups intact.

The page emits intentions using signals. MainWindow performs filesystem and document actions. A queued currentEditorChanged connection refreshes the page after the current tab operation returns, avoiding an intermediate empty state during a move or editor conversion.

A timer that checks the tab count every 250 ms is a possible alternative, as in the uploaded guide. Here the inspected MultiTabView already emits after additions, removals and moves, so a queued signal is sufficient. A final explicit refresh after session restoration handles startup even when no signal occurs.

### Small example — theory only

Do not paste this example into the project. It is a standalone Python concept demonstration:

```python
callbacks = []
for name in ("Python script", "Markdown note"):
    callbacks.append(lambda chosen=name: chosen)
print([callback() for callback in callbacks])
```

### Code walkthrough

`callbacks` stores functions. `lambda chosen=name` captures the current value as a default argument at creation time. Without it, both functions would read the loop's final name. The output is `['Python script', 'Markdown note']`.

WelcomeScreen uses `lambda checked=False, key=name` because QPushButton.clicked also supplies a boolean. `pyqtSignal(str)` carries a full path or template name to MainWindow. `Qt.UserRole` stores the full path separately from its display label. The page is scrollable so a short window does not cut off actions. `Qt.QueuedConnection` schedules the refresh for the event loop after the emitting operation has finished.

## Step-by-step implementation

Complete each numbered step once, in order. Every existing-file replacement includes real context from the pinned source or an earlier step in this guide. Replace the entire shown BEFORE fragment with CODE TO REPLACE WITH. The AFTER block is deliberately repeated so you can compare indentation and neighbors. Nothing outside those fragments needs deleting.

### File operation inventory

| Operation | Exact repository-relative path | Purpose |
| --- | --- | --- |
| CREATE | `side_bar_widgets/welcome_screen.py` | Welcome UI, recent lists, template catalog and signals. |
| MODIFY | `main.py` | Stack layout, handlers, workspace history and session/tab synchronization. |
| KEEP | `pyproject.toml` | Existing dependency and package discovery cover this feature. |
| KEEP | `code_intelligence/multi_tab_view.py` | Preserve tab, split-view, and shared-document behavior. |
| KEEP | `code_intelligence/command_registry.py` | Existing menu discovery exposes the new menu action, where present. |

Use a feature branch before editing, for example:

```powershell
git status --short
git switch -c feature-topic-19
```

If you already have a branch for these changes, keep using it. Review any existing local changes first.
### IMPLEMENTATION STEP 19.01: Create welcome_screen.py

**Operation:** CREATE  
**File:** `side_bar_widgets/welcome_screen.py`  
**Where:** New module in the existing `side_bar_widgets/` directory.  
**Why:** Define the complete welcome page and templates before wiring it.

Directory placement:

| Existing directory | New file |
| --- | --- |
| `side_bar_widgets/` | `welcome_screen.py` |

**Existing code (BEFORE):** File does not exist at the baseline; create it. If it already exists locally, compare it before replacing anything.

**Code to ADD — complete new file:**

```python
"""Welcome actions and recent resources, without a second editor stack."""
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)


TEMPLATES = {
    "Python script": (True, '"""Describe this script."""\n\n\ndef main():\n    """Run the script."""\n    print("Hello")\n\n\nif __name__ == "__main__":\n    main()\n'),
    "Markdown note": (False, "# New note\n\n## Notes\n\n"),
    "Markdown README": (False, "# Project name\n\n## Purpose\n\n## Installation\n\n## Usage\n\n"),
}


class WelcomeScreen(QScrollArea):
    """Emit user intentions; MainWindow owns opening and document creation."""

    openFileRequested = pyqtSignal()
    openFolderRequested = pyqtSignal()
    recentFileRequested = pyqtSignal(str)
    recentProjectRequested = pyqtSignal(str)
    templateRequested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        content = QWidget(self)
        content.setProperty("designPanel", True)
        self.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        title = QLabel("Welcome to MyCodeEditor", content)
        title.setTextFormat(Qt.PlainText)
        font = title.font()
        font.setPointSize(font.pointSize() + 5)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        layout.addWidget(QLabel("Open a file or folder, or start an unsaved document.", content))
        buttons = QHBoxLayout()
        for label, signal in (("Open file", self.openFileRequested),
                              ("Open folder", self.openFolderRequested)):
            button = QPushButton(label, content)
            button.clicked.connect(lambda checked=False, target=signal: target.emit())
            buttons.addWidget(button)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Start from a template", content))
        for name in TEMPLATES:
            button = QPushButton(name, content)
            button.clicked.connect(lambda checked=False, key=name: self.templateRequested.emit(key))
            layout.addWidget(button)
        self.recent_files = self._make_list(layout, "Recent files", content)
        self.recent_projects = self._make_list(layout, "Recent projects", content)
        self.recent_files.itemActivated.connect(
            lambda item: self.recentFileRequested.emit(item.data(Qt.UserRole)))
        self.recent_projects.itemActivated.connect(
            lambda item: self.recentProjectRequested.emit(item.data(Qt.UserRole)))
        layout.addStretch(1)

    @staticmethod
    def _make_list(layout, title, parent):
        layout.addWidget(QLabel(title + " — double-click or press Enter", parent))
        widget = QListWidget(parent)
        widget.setAccessibleName(title)
        widget.setMinimumHeight(100)
        widget.setMaximumHeight(180)
        layout.addWidget(widget)
        return widget

    @staticmethod
    def _fill(widget, entries):
        widget.clear()
        paths = [entry for entry in entries if isinstance(entry, str) and entry][:10]
        if not paths:
            item = QListWidgetItem("No recent entries yet", widget)
            item.setFlags(Qt.NoItemFlags)
            return
        for entry in paths:
            path = Path(entry)
            item = QListWidgetItem(f"{path.name or entry} — {path.parent}", widget)
            item.setToolTip(entry)
            item.setData(Qt.UserRole, entry)

    def refresh(self, files, projects):
        """Keep full paths as item data; display names are only labels."""
        self._fill(self.recent_files, files)
        self._fill(self.recent_projects, projects)
```

**Result (AFTER):** The complete code block above is the entire new file, including all imports and method bodies.

**Explain:** The class emits signals rather than reading/writing files. Each button binds its own name or signal in the lambda default. `_fill` accepts only nonempty strings, caps display at ten items, and shows a non-actionable empty row. Full paths remain in UserRole even when names repeat. A QScrollArea accommodates small windows and the existing designPanel property uses your design system.

**Verify:** Run `python -m py_compile side_bar_widgets/welcome_screen.py`. Expected: no syntax error. This command does not test Qt rendering or imports. Full integration verification follows after the wiring steps.

### IMPLEMENTATION STEP 19.02: Import the page and explicit template catalog.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** Module imports, after StatusItem.  
**Why:** Import the page and explicit template catalog.

**Existing code (BEFORE) — replace this exact fragment:**

```python
from side_bar_widgets.status_item import StatusItem

# Runtime display and update comparison use the same value that setuptools
```

**Code to REPLACE WITH:**

```python
from side_bar_widgets.status_item import StatusItem
from side_bar_widgets.welcome_screen import TEMPLATES, WelcomeScreen

# Runtime display and update comparison use the same value that setuptools
```

**Result (AFTER) — literal combined source:**

```python
from side_bar_widgets.status_item import StatusItem
from side_bar_widgets.welcome_screen import TEMPLATES, WelcomeScreen

# Runtime display and update comparison use the same value that setuptools
```

**Explain:** QStackedWidget and Qt already come from the existing Qt imports. This adds no duplicate Qt import.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 19.03: Define welcome handlers before connecting the page.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow`: insert the new methods immediately BEFORE `get_frame`; keep four spaces before each `def`.  
**Why:** Define welcome handlers before connecting the page.

**Existing code (BEFORE) — replace this exact fragment:**

```python
            self.outline_tree.clear()
        return editor

    def get_frame(self) -> QFrame:
```

**Code to REPLACE WITH:**

```python
            self.outline_tree.clear()
        return editor

    def _refresh_welcome(self, *args):
        """Choose a page using every group, after tab operations settle."""
        if not hasattr(self, "editor_stack"):
            return
        empty = not self.tab_view.all_editors()
        self.editor_stack.setCurrentWidget(self.welcome_page if empty else self.tab_view)
        if empty:
            self.welcome_page.refresh(
                self.recent_files,
                self.settings.value("recent_projects", [], type=list))
            self.preview.hide()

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
            self._refresh_welcome, Qt.QueuedConnection)
        self._refresh_welcome()

    def get_frame(self) -> QFrame:
```

**Result (AFTER) — literal combined source:**

```python
            self.outline_tree.clear()
        return editor

    def _refresh_welcome(self, *args):
        """Choose a page using every group, after tab operations settle."""
        if not hasattr(self, "editor_stack"):
            return
        empty = not self.tab_view.all_editors()
        self.editor_stack.setCurrentWidget(self.welcome_page if empty else self.tab_view)
        if empty:
            self.welcome_page.refresh(
                self.recent_files,
                self.settings.value("recent_projects", [], type=list))
            self.preview.hide()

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
            self._refresh_welcome, Qt.QueuedConnection)
        self._refresh_welcome()

    def get_frame(self) -> QFrame:
```

**Explain:** `all_editors()` checks every split group; an empty active group alone is not enough to show Welcome. `new_file` uses your existing editor factory and document registration. `finally` restores the previous editor-mode preference even if creation fails. `setText`, setModified and the existing dirty handler ensure template changes receive the usual Save/Discard/Cancel prompt. The catalog is separate from the snippet catalog because these are complete starter documents, not placeholder snippets.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 19.04: Place Welcome beside the existing tab view in a stack.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.set_up_body`, where the central splitter receives the tab view.  
**Why:** Place Welcome beside the existing tab view in a stack.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.hs_split.addWidget(self.side_panel)
        self.hs_split.addWidget(self.tab_view)
        self.hs_split.addWidget(self.preview)
```

**Code to REPLACE WITH:**

```python
        self.hs_split.addWidget(self.side_panel)
        self.editor_stack = QStackedWidget(self)
        self.editor_stack.addWidget(self.tab_view)
        self.welcome_page = WelcomeScreen(self.editor_stack)
        self.editor_stack.addWidget(self.welcome_page)
        self.editor_stack.setCurrentWidget(self.welcome_page)
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.addWidget(self.preview)
```

**Result (AFTER) — literal combined source:**

```python
        self.hs_split.addWidget(self.side_panel)
        self.editor_stack = QStackedWidget(self)
        self.editor_stack.addWidget(self.tab_view)
        self.welcome_page = WelcomeScreen(self.editor_stack)
        self.editor_stack.addWidget(self.welcome_page)
        self.editor_stack.setCurrentWidget(self.welcome_page)
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.addWidget(self.preview)
```

**Explain:** The splitter still has three children: side_panel, editor_stack, preview. Existing size lists keep their meaning. QStackedWidget reparents the existing tab_view; no new MultiTabView or editor is created. Do not wrap the sidebar or preview in this stack.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 19.05: Reuse workspace opening for recent projects and record history.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.open_folder`, between the end of `open_file` and `_run_ruff_before_save`.  
**Why:** Reuse workspace opening for recent projects and record history.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self._add_to_recent_files(str(f))

    def open_folder(self):
        """Select a project folder and retarget project-scoped services."""
        options = QFileDialog.Options()
        options |= QFileDialog.DontUseNativeDialog
        new_folder = QFileDialog.getExistingDirectory(
            self,
            "Pick A Folder",
            "",
            options=options,
        )
        if not new_folder:
            return

        selected = Path(new_folder).resolve()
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

        self.statusBar().showMessage(f"Opened {selected}", 2_000)

    def _run_ruff_before_save(self, path: Path, text: str) -> str:
```

**Code to REPLACE WITH:**

```python
        self._add_to_recent_files(str(f))

    def open_folder(self, folder=None):
        """Choose a folder or open a recent project through the same lifecycle."""
        # QAction.triggered may supply a boolean; it is not a folder path.
        if isinstance(folder, bool):
            folder = None
        if folder is None:
            options = QFileDialog.Options()
            options |= QFileDialog.DontUseNativeDialog
            folder = QFileDialog.getExistingDirectory(
                self, "Pick A Folder", "", options=options)
        if not folder:
            return
        try:
            selected = Path(folder).expanduser().resolve()
            if not selected.is_dir():
                raise OSError("This folder no longer exists or is not a directory.")
        except (OSError, RuntimeError, ValueError) as error:
            recent = self.settings.value("recent_projects", [], type=list)
            self.settings.setValue("recent_projects", [p for p in recent if p != str(folder)])
            self._refresh_welcome()
            QMessageBox.warning(self, "Open folder", str(error))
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
        self.settings.setValue("recent_projects", [chosen, *recent][:10])
        self._refresh_welcome()
        self.statusBar().showMessage(f"Opened {selected}", 2_000)

    def _run_ruff_before_save(self, path: Path, text: str) -> str:
```

**Result (AFTER) — literal combined source:**

```python
        self._add_to_recent_files(str(f))

    def open_folder(self, folder=None):
        """Choose a folder or open a recent project through the same lifecycle."""
        # QAction.triggered may supply a boolean; it is not a folder path.
        if isinstance(folder, bool):
            folder = None
        if folder is None:
            options = QFileDialog.Options()
            options |= QFileDialog.DontUseNativeDialog
            folder = QFileDialog.getExistingDirectory(
                self, "Pick A Folder", "", options=options)
        if not folder:
            return
        try:
            selected = Path(folder).expanduser().resolve()
            if not selected.is_dir():
                raise OSError("This folder no longer exists or is not a directory.")
        except (OSError, RuntimeError, ValueError) as error:
            recent = self.settings.value("recent_projects", [], type=list)
            self.settings.setValue("recent_projects", [p for p in recent if p != str(folder)])
            self._refresh_welcome()
            QMessageBox.warning(self, "Open folder", str(error))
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
        self.settings.setValue("recent_projects", [chosen, *recent][:10])
        self._refresh_welcome()
        self.statusBar().showMessage(f"Opened {selected}", 2_000)

    def _run_ruff_before_save(self, path: Path, text: str) -> str:
```

**Explain:** The existing terminal, file-manager, Git and Ruff calls are preserved in their original order. Only a validated folder reaches them. An QAction boolean still opens the chooser. Folder history stores canonical absolute strings, removes duplicates and keeps ten. A missing recent project is removed from history and reported; no filesystem content is deleted. Canceling the chooser changes nothing.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 19.06: Refresh the visible history when recent files change.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow._save_recent_files`, before `_show_full_screen`.  
**Why:** Refresh the visible history when recent files change.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.settings.setValue("recent_files", self.recent_files)

    def _show_full_screen(self):
```

**Code to REPLACE WITH:**

```python
        self.settings.setValue("recent_files", self.recent_files)
        self._refresh_welcome()

    def _show_full_screen(self):
```

**Result (AFTER) — literal combined source:**

```python
        self.settings.setValue("recent_files", self.recent_files)
        self._refresh_welcome()

    def _show_full_screen(self):
```

**Explain:** The helper returns early before the stack exists. It only rebuilds recent lists when all groups are empty, so ordinary typing and tab activation do not continually reconstruct Welcome.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 19.07: Initialize the welcome state after session restoration.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** End of `MainWindow.__init__`, after `_restore_session()`, immediately before `init_ui`.  
**Why:** Initialize the welcome state after session restoration.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self._restore_session()

    def init_ui(self):
```

**Code to REPLACE WITH:**

```python
        self._restore_session()
        self._install_welcome()

    def init_ui(self):
```

**Result (AFTER) — literal combined source:**

```python
        self._restore_session()
        self._install_welcome()

    def init_ui(self):
```

**Explain:** All services, status labels, menus, docks and the restored tabs now exist. Connecting at the constructor end prevents welcome callbacks from observing partially initialized application state. An explicit initial refresh works when restore_tabs is disabled or the session is empty.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.
## Expected behavior and debugging

### Verification commands

```powershell
python -m compileall -q main.py side_bar_widgets/welcome_screen.py
python main.py
```

The first command checks syntax. The second starts your existing application and services. Use disposable documents for the checks below; do not overwrite project source to test dirty-document behavior.

| Check | Action | Expected result |
| --- | --- | --- |
| Empty startup | Disable session restore or close all tabs before restart | Welcome fills the editor area; blank Markdown preview is hidden. |
| Restored startup | Save a session containing Python/Markdown tabs and restart | Existing tabs appear, not an extra Welcome tab. |
| File opening | Use Open file and cancel, then open a real file | Cancel keeps Welcome; success reveals the existing tab view. |
| Templates | Create each template, edit, close, then Cancel | Correct editor type, unsaved content, normal dirty prompt; cancel keeps the tab. |
| Final close | Close final unpinned document with Discard | Welcome returns after the event loop processes the queued signal. |
| Split views | Close one view while another group still contains a document | Welcome does not appear. |
| Conversion | Convert a tab between Python and Markdown | No permanent switch to Welcome and no lost document. |
| Recent files | Activate a path; try a recent entry whose file was moved | Existing file handler opens it or reports/removes the stale entry. |
| Projects | Open a folder from the chooser, then from history | File manager, terminal, Git and Ruff retain the existing workspace behavior. |
| Missing project | Move a disposable recent project folder elsewhere, then activate its entry | Warning; stale history item removed; existing workspace remains. |
| Keyboard/sizing | Tab to controls; press Enter on recent items; shrink window | Actions remain accessible through keyboard and scrolling. |

If Welcome stays visible after opening, check the `_install_welcome()` call and queued signal connection. If it appears when only one split group is empty, confirm the condition uses `all_editors()`. If templates never prompt on close, verify `_on_editor_text_changed(editor)` was included. If Open Folder receives `False`, the new method's boolean normalization handles it; do not treat it as a path.

### Verification actually performed while preparing this guide

- Every BEFORE block was matched exactly once against the inspected source, applying earlier steps first.
- The proposed complete Python modules and patched existing files were parsed successfully with Python's AST parser.
- All three guides were replayed in the recommended order and in every other topic order; their edits were checked for conflicts.
- PyQt5/QScintilla are unavailable in this execution environment. **GUI behavior, Windows behavior, and the full application's tests were not executed.** The checks above remain required on your machine. Syntax validation is not a claim of runtime success.

## Practice exercises

Try these before opening the solutions. They are optional learning tasks, not missing installation steps.

### Beginner

**Objective and constraints:** Predict the small callback example, then explain what removing chosen=name changes.

**Expected result / success criterion:** You can explain why each template button opens its own template.

<details>
<summary>Hint</summary>

Loop variables are looked up when a closure runs unless captured as defaults.

</details>

<details>
<summary>Solution — reveal after trying</summary>

With the default, the results are Python script and Markdown note. Without it and with a lambda that simply returns name, both return Markdown note.

</details>
### Intermediate

**Objective and constraints:** Add a fourth unsaved Markdown template called Meeting notes. Modify only TEMPLATES.

**Expected result / success criterion:** A new button produces a dirty Markdown document and prompts before discarding changes.

<details>
<summary>Hint</summary>

Each entry is a pair: Python-mode boolean, document text.

</details>

<details>
<summary>Solution — reveal after trying</summary>

Add `"Meeting notes": (False, "# Meeting notes\n\n## Attendees\n\n## Decisions\n\n"),` to the dictionary. The loop creates its button and the handler uses the same lifecycle.

</details>
### Challenge

**Objective and constraints:** Trace closing the last tab and a split-view move. Explain why queued refresh avoids rebuilding the page for temporary empty states.

**Expected result / success criterion:** Your explanation distinguishes a final empty workspace from a transient empty group.

<details>
<summary>Hint</summary>

The signal is emitted inside a tab operation, while the connected slot can run afterward.

</details>

<details>
<summary>Solution — reveal after trying</summary>

A direct callback may inspect state before a move or replacement finishes. QueuedConnection delays `_refresh_welcome` until the current operation returns, so it reads the final `all_editors()` result. Closing the last view produces an empty final result; a move does not.

</details>


## Knowledge check

1. Why not create a new MultiTabView on leaving Welcome? Existing document/view identity must survive.
2. Does opening a folder create a new document? No; Welcome remains until a tab exists.
3. Why store full paths as UserRole data? Labels can be truncated or ambiguous.
4. Why install the signal after `_restore_session`? Services and restored state are ready before callbacks run.

## Lesson checkpoint

| Status | Evidence |
| --- | --- |
| Taught | Concepts, full source-anchored implementation, practice and checks supplied. |
| Implemented in your repository | Not applied; you perform the numbered edits. |
| Verified here | Exact-anchor replay, Python AST parsing, and cross-topic edit compatibility. |
| Learner practiced | Not yet confirmed. |
| Still pending | Local GUI acceptance checks, existing regression suite, and your review. |

### Limitations and next step

Recent history is local QSettings data, capped at ten entries per list; it is not a project-session database. Template bodies are static and deliberately separate from snippet placeholders. Existing save encoding, session behavior and missing-file policy remain those of your repository. Topic 20 builds the reversible distraction-hiding mode next.

After the acceptance checks pass, review `git diff --check` and `git diff`, then commit on your feature branch when you are satisfied. No commit, push, or repository change was performed for you.

## Source references

- [Pinned main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/19c86d5b15e2a94c46452406362f44c93e2d6332/main.py)
- [Pinned editor/tab sources](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332/code_intelligence)
- User attachment: `MyCodeEditor_63_Topic.md`, Topic 19.
- [Scintilla messages: scrolling, margins and line coordinates](https://www.scintilla.org/ScintillaDoc.html)
- [Qt 5 QWidget visibility and event handling](https://doc.qt.io/archives/qt-5.15/qwidget.html)
- [Qt 5 QStackedWidget](https://doc.qt.io/archives/qt-5.15/qstackedwidget.html)

Qt reference pages use C++ signatures; the implementation above uses the project's existing PyQt5 bindings. No upgrade to Scintilla 5 or Qt 6 is required.
