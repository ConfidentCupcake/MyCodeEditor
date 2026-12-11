# CHAPTER 20: Focus Mode

Implementation guide for **Markdown-PythonEditor / MyCodeEditor** · 19 November 2026.

## Source baseline and prerequisites

Inspected repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor). Exact baseline: [`main` at `19c86d5b15e2`](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332). Your local working copy may contain newer changes. Compare the quoted BEFORE blocks before editing; if they differ, stop that replacement and reconcile the source. Do not replace entire old constructors from the uploaded 63-topic guide.

This guide is **proposed, not applied to your repository**. It adapts the requested section of `MyCodeEditor_63_Topic.md` to inspected source. Recommended order for the three delivered guides: **10 → 19 → 20**. The edits use separate anchors and also apply independently to this baseline. Topic 20 can follow Topic 19 as in your original curriculum; no other unfinished topics are required.

Your reported progress is Topics 18 through 09 in the original contents order. The inspected source contains document/view tracking, snippets, folding, file watching, settings, menus and the command palette. No `AGENTS.md` or README exists in the inspected repository tree. The new module for this topic does not exist there.

Prerequisites: Python 3.11+, the project's existing PyQt5/QScintilla environment, basic classes, methods and signal connections. Run commands from your repository root with your existing virtual environment activated. No new dependency is required; `pyproject.toml` already discovers `side_bar_widgets*` and `code_settings*`.

## Feature, objectives and acceptance milestone

Add a checkable View → Focus Mode command with **Ctrl+Alt+F**. Capture the explicit visibility of sidebar, side panel, preview, menu bar, status bar, find bar, docks and toolbars, then hide them. Exit restores the snapshot and central splitter sizes.

**Milestone:** Entering and leaving repeatedly preserves which panels were hidden, tab switching cannot reopen the preview while focused, and the shortcut still exits when the menu bar is hidden. Focus mode is transient and is not saved as a startup preference.

After the lesson you should be able to explain the ownership of the new UI, trace its signals to the existing application, and verify that closing or switching documents preserves the existing lifecycle.

## Differences from the uploaded guide

| Area | Uploaded guide | Adaptation to current source |
| --- | --- | --- |
| Action | Toggle handler with implicit state | Checkable QAction drives an idempotent boolean slot. |
| Escape route | Hidden menu shortcut can become unavailable | Register the same QAction on MainWindow and give it a window shortcut. |
| Hidden surfaces | Sidebar, preview, menu, docks and toolbars | Also capture status and find bars; the editor and tab groups remain usable. |
| Close behavior | No explicit transition | Exit after close prompts are accepted, before session saving and disposal. |
| Package spelling | Older cumulative blocks use `code_inteligence` | The inspected project uses `code_intelligence`; retain it. |
| Integration style | Large cumulative replacement methods | Small exact edits preserve your newer folding and settings fixes. |

## LESSON 20.01: Understand the design

Focus mode is a two-state controller: inactive has no snapshot; active owns one snapshot. Entering captures state once. Leaving restores that state once. Repeating the same request is a no-op, so a checkable QAction is a natural input.

Use `isHidden()` to capture the widget's explicit hidden state. `isVisible()` can also be false because an ancestor or another tabbed dock obscures it; treating that as an intentional hide loses layout choices.

The existing current-editor handler explicitly shows the Markdown preview. An event filter therefore suppresses show attempts for captured widgets until focus mode ends. An alternative is adding checks to every panel-opening handler; that spreads the feature across many functions and is easier to miss when adding a new action.

### Small example — theory only

Do not paste this example into the project. It is a standalone Python concept demonstration:

```python
previous = None
visible = {"sidebar": True, "console": False}
previous = visible.copy()
visible = {name: False for name in visible}
visible = previous
print(visible)  # {'sidebar': True, 'console': False}
```

### Code walkthrough

`copy()` captures values before hiding. Restoring from `previous` preserves the console's original false state; setting everything true would lose that choice. In the production controller a list of `(widget, visible)` pairs stores each Qt object's state, and `None` marks inactivity.

`@property` exposes `active` as a read-only state query. `set_active(bool)` is idempotent. `saveState()` captures central splitter geometry; `restoreState()` restores it after visibility. `installEventFilter` intercepts show events on captured surfaces. The QAction is also associated with the main window so its window shortcut remains available when its menu is hidden.

## Step-by-step implementation

Complete each numbered step once, in order. Every existing-file replacement includes real context from the pinned source or an earlier step in this guide. Replace the entire shown BEFORE fragment with CODE TO REPLACE WITH. The AFTER block is deliberately repeated so you can compare indentation and neighbors. Nothing outside those fragments needs deleting.

### File operation inventory

| Operation | Exact repository-relative path | Purpose |
| --- | --- | --- |
| CREATE | `code_settings/focus_mode.py` | Snapshot/restore controller with show-event enforcement. |
| MODIFY | `main.py` | Import, initialization, checkable menu action and accepted-close cleanup. |
| KEEP | `pyproject.toml` | Existing dependency and package discovery cover this feature. |
| KEEP | `code_intelligence/multi_tab_view.py` | Preserve tab, split-view, and shared-document behavior. |
| KEEP | `code_intelligence/command_registry.py` | Existing menu discovery exposes the new menu action, where present. |

Use a feature branch before editing, for example:

```powershell
git status --short
git switch -c feature-topic-20
```

If you already have a branch for these changes, keep using it. Review any existing local changes first.
### IMPLEMENTATION STEP 20.01: Create focus_mode.py

**Operation:** CREATE  
**File:** `code_settings/focus_mode.py`  
**Where:** New module in the existing `code_settings/` directory.  
**Why:** Define the controller before connecting its action.

Directory placement:

| Existing directory | New file |
| --- | --- |
| `code_settings/` | `focus_mode.py` |

**Existing code (BEFORE):** File does not exist at the baseline; create it. If it already exists locally, compare it before replacing anything.

**Code to ADD — complete new file:**

```python
"""Temporary distraction hiding with an exact visibility snapshot."""
from PyQt5.QtCore import QEvent, QObject
from PyQt5.QtWidgets import QDockWidget, QToolBar


class FocusMode(QObject):
    """Restore explicit hidden states and central splitter sizes on exit."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self._snapshot = None
        self._split_state = None

    @property
    def active(self):
        return self._snapshot is not None

    def set_active(self, enabled):
        """Idempotent slot for a checkable QAction's toggled(bool) signal."""
        if bool(enabled) == self.active:
            return
        if enabled:
            window = self.window
            self._split_state = window.hs_split.saveState()
            widgets = [window.side_bar, window.side_panel, window.preview,
                       window.menuBar(), window.statusBar(), window.find_bar]
            widgets += window.findChildren(QDockWidget)
            widgets += window.findChildren(QToolBar)
            # isVisible() can be false merely because a parent is hidden.
            self._snapshot = [(widget, not widget.isHidden()) for widget in widgets]
            for widget, _ in self._snapshot:
                widget.installEventFilter(self)
                widget.hide()
        else:
            snapshot = self._snapshot
            self._snapshot = None
            for widget, visible in snapshot:
                widget.removeEventFilter(self)
                widget.setVisible(visible)
            self.window.hs_split.restoreState(self._split_state)
            self._split_state = None

    def eventFilter(self, watched, event):
        """Suppress attempts to reopen captured panels during focus mode."""
        if self.active and event.type() == QEvent.Show:
            watched.hide()
        return super().eventFilter(watched, event)
```

**Result (AFTER):** The complete code block above is the entire new file, including all imports and method bodies.

**Explain:** The controller is parented to MainWindow and does not own the captured widgets. Capture occurs when the user enters focus, after the UI is built, so late constructor docks and breadcrumbs are included. `_snapshot` becomes None before restoring visibility, preventing the event filter from hiding restored widgets. The splitter state is restored after panels are shown. Existing dock positions and floating state are not moved by this controller.

**Verify:** Run `python -m py_compile code_settings/focus_mode.py`. Expected: no syntax error. This command does not test Qt rendering or imports. Full integration verification follows after the wiring steps.

### IMPLEMENTATION STEP 20.02: Import the focus controller.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** Module imports, between design settings and console imports.  
**Why:** Import the focus controller.

**Existing code (BEFORE) — replace this exact fragment:**

```python
from code_settings.design_settings import theme_qss
from con_term.console_widget import ConsoleWidget
```

**Code to REPLACE WITH:**

```python
from code_settings.design_settings import theme_qss
from code_settings.focus_mode import FocusMode
from con_term.console_widget import ConsoleWidget
```

**Result (AFTER) — literal combined source:**

```python
from code_settings.design_settings import theme_qss
from code_settings.focus_mode import FocusMode
from con_term.console_widget import ConsoleWidget
```

**Explain:** QObject and event-filter imports stay in the new module. QAction and Qt already exist in main.py through the current Qt imports.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 20.03: Create the controller before set_up_menu connects its slot.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.__init__`, after creating PythonRunner and before QSettings.  
**Why:** Create the controller before set_up_menu connects its slot.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.python_runner = PythonRunner(self)
        self.settings = QSettings("CodeEditor", "CodeEditor")
```

**Code to REPLACE WITH:**

```python
        self.python_runner = PythonRunner(self)
        self.focus_mode = FocusMode(self)
        self.settings = QSettings("CodeEditor", "CodeEditor")
```

**Result (AFTER) — literal combined source:**

```python
        self.python_runner = PythonRunner(self)
        self.focus_mode = FocusMode(self)
        self.settings = QSettings("CodeEditor", "CodeEditor")
```

**Explain:** The constructor only stores the window and inactive state. It does not inspect sidebar, docks or splitter until the action is triggered after startup. This placement works with or without Topics 10 and 19.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 20.04: Create one reversible command with a reliable exit shortcut.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.set_up_menu`, immediately after creation of the View menu.  
**Why:** Create one reversible command with a reliable exit shortcut.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        view_menu = self.menuBar().addMenu("View")

        toggle_sidebar_action = view_menu.addAction("Toggle Sidebar")
```

**Code to REPLACE WITH:**

```python
        view_menu = self.menuBar().addMenu("View")

        self.focus_action = QAction("Focus Mode", self)
        self.focus_action.setObjectName("view.focus_mode")
        self.focus_action.setCheckable(True)
        self.focus_action.setShortcut("Ctrl+Alt+F")
        self.focus_action.setShortcutContext(Qt.WindowShortcut)
        self.focus_action.setStatusTip("Hide distractions; Ctrl+Alt+F restores the previous layout")
        self.focus_action.toggled.connect(self.focus_mode.set_active)
        # A second association keeps this shortcut alive while its menu is hidden.
        self.addAction(self.focus_action)
        view_menu.addAction(self.focus_action)
        view_menu.addSeparator()

        toggle_sidebar_action = view_menu.addAction("Toggle Sidebar")
```

**Result (AFTER) — literal combined source:**

```python
        view_menu = self.menuBar().addMenu("View")

        self.focus_action = QAction("Focus Mode", self)
        self.focus_action.setObjectName("view.focus_mode")
        self.focus_action.setCheckable(True)
        self.focus_action.setShortcut("Ctrl+Alt+F")
        self.focus_action.setShortcutContext(Qt.WindowShortcut)
        self.focus_action.setStatusTip("Hide distractions; Ctrl+Alt+F restores the previous layout")
        self.focus_action.toggled.connect(self.focus_mode.set_active)
        # A second association keeps this shortcut alive while its menu is hidden.
        self.addAction(self.focus_action)
        view_menu.addAction(self.focus_action)
        view_menu.addSeparator()

        toggle_sidebar_action = view_menu.addAction("Toggle Sidebar")
```

**Explain:** There is only one QAction, associated with both the window and the menu; no separate QShortcut competes with it. Ctrl+Alt+F is unused in the inspected main.py. WindowShortcut limits activation to this window. The current command registry discovers its stable objectName before entry. Do not use Escape here because the editors already use it to cancel snippets and signature help.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 20.05: Restore normal visibility before an accepted close.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.closeEvent`, after all close prompts succeed and before save_session.  
**Why:** Restore normal visibility before an accepted close.

**Existing code (BEFORE) — replace this exact fragment:**

```python
            self._close_prompts_complete = True
            self.save_session()
```

**Code to REPLACE WITH:**

```python
            self._close_prompts_complete = True
            self.focus_action.setChecked(False)
            self.save_session()
```

**Result (AFTER) — literal combined source:**

```python
            self._close_prompts_complete = True
            self.focus_action.setChecked(False)
            self.save_session()
```

**Explain:** Cancel paths return before this line, so canceling application close preserves focus mode. Unchecking the existing action emits toggled(False), restoring the snapshot and keeping the controller and action synchronized. Repeated close events remain safe because the transition is idempotent.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.
## Expected behavior and debugging

### Verification commands

```powershell
python -m compileall -q code_settings/focus_mode.py main.py
python main.py
```

The first command checks syntax. The second starts your existing application and services. Use disposable documents for the checks below; do not overwrite project source to test dirty-document behavior.

| Check | Action | Expected result |
| --- | --- | --- |
| Basic entry | View → Focus Mode | Captured surfaces hide; editor and tabs remain available. |
| Exit shortcut | Press Ctrl+Alt+F while menu bar is hidden | Normal layout returns and action is unchecked. |
| Exact visibility | Hide console; show terminal; enter/exit | Console stays hidden; terminal returns. |
| Geometry | Resize side panel and preview, enter/exit | Central splitter sizes return, subject to normal window-size constraints. |
| Floating/tabbed docks | Float or tabify a dock, then enter/exit | Dock arrangement is not recreated; prior explicit visibility returns. |
| Tab change | Enter with Python, switch to Markdown | Preview stays hidden while focused despite the existing show call. |
| Other commands | Try panel and find shortcuts while focused | Captured surfaces remain hidden; exit restores the entry snapshot. |
| Welcome | Enter on Welcome, open a document, then exit | Existing tab stack continues working; entry visibility is restored. |
| Cancel close | Enter with a dirty document, close application, Cancel | Document and focus mode remain active. |
| Accepted close | Close and choose Discard on a disposable dirty document | Controller exits before disposal; next startup is not forced into focus mode. |
| Repetition | Repeat entry/exit ten times | No accumulating event filters, duplicate shortcuts or lost panels. |

If the exit shortcut does nothing, verify `self.addAction(self.focus_action)` is present and no other local shortcut uses Ctrl+Alt+F. If the preview reappears while focused, verify `eventFilter` and its installation loop. If hidden panels reappear after exit, check that the snapshot uses `not widget.isHidden()` and is taken before hiding anything.

### Verification actually performed while preparing this guide

- Every BEFORE block was matched exactly once against the inspected source, applying earlier steps first.
- The proposed complete Python modules and patched existing files were parsed successfully with Python's AST parser.
- All three guides were replayed in the recommended order and in every other topic order; their edits were checked for conflicts.
- PyQt5/QScintilla are unavailable in this execution environment. **GUI behavior, Windows behavior, and the full application's tests were not executed.** The checks above remain required on your machine. Syntax validation is not a claim of runtime success.

## Practice exercises

Try these before opening the solutions. They are optional learning tasks, not missing installation steps.

### Beginner

**Objective and constraints:** Predict the state of an initially hidden console after entry and exit. Explain why all panels must not be shown on exit.

**Expected result / success criterion:** You correctly preserve both initially visible and initially hidden widgets.

<details>
<summary>Hint</summary>

Restore the captured boolean, not a default.

</details>

<details>
<summary>Solution — reveal after trying</summary>

The console remains hidden. Focus mode temporarily changes visibility and should not replace the user’s prior panel choices.

</details>
### Intermediate

**Objective and constraints:** Keep the status bar visible during focus mode, without changing any MainWindow handlers.

**Expected result / success criterion:** The status bar remains visible; other captured panels still hide and restore.

<details>
<summary>Hint</summary>

The list named widgets is the capture policy.

</details>

<details>
<summary>Solution — reveal after trying</summary>

Remove `window.statusBar()` from the widgets list in FocusMode.set_active. It will no longer be hidden, filtered or restored by focus mode.

</details>
### Challenge

**Objective and constraints:** Explain why canceling a close must not clear the focus snapshot, and trace how the provided closeEvent edit enforces this.

**Expected result / success criterion:** You can identify the exact line that separates canceled close from accepted close.

<details>
<summary>Hint</summary>

Inspect the placement relative to Save/Discard/Cancel handling.

</details>

<details>
<summary>Solution — reveal after trying</summary>

Every Cancel or failed Save returns before `_close_prompts_complete = True`. Only after successful prompts is focus_action unchecked. Its toggled(False) restores state, then save_session and disposal proceed.

</details>


## Knowledge check

1. Why does the controller use None rather than an empty list for inactivity? None distinguishes inactive state from an active snapshot with no entries.
2. Why clear `_snapshot` before restoring? Show events during restoration must be allowed.
3. Why not hide the central widget? It contains the editor and the welcome stack.
4. Does focus mode equal fullscreen? No; window state is unchanged.
5. Why register the same action on the window? Its shortcut must remain usable after hiding the menu bar.

## Lesson checkpoint

| Status | Evidence |
| --- | --- |
| Taught | Concepts, full source-anchored implementation, practice and checks supplied. |
| Implemented in your repository | Not applied; you perform the numbered edits. |
| Verified here | Exact-anchor replay, Python AST parsing, and cross-topic edit compatibility. |
| Learner practiced | Not yet confirmed. |
| Still pending | Local GUI acceptance checks, existing regression suite, and your review. |

### Limitations and next step

Exit restores the **entry snapshot**, even if the active document type changed while focused. Thus a preview visible on entry can return beside a Python tab; this is the requested snapshot policy, not a recalculation of language defaults. Show commands during focus do not become new saved layout preferences. New docks created dynamically after entry are outside that snapshot; the inspected application creates its relevant docks before user interaction. The per-editor minimap and cozy editor effects are not altered by this topic. Fullscreen remains a separate command. After applying all three guides, perform their combined split-view, welcome, session and focus checks.

After the acceptance checks pass, review `git diff --check` and `git diff`, then commit on your feature branch when you are satisfied. No commit, push, or repository change was performed for you.

## Source references

- [Pinned main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/19c86d5b15e2a94c46452406362f44c93e2d6332/main.py)
- [Pinned editor/tab sources](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332/code_intelligence)
- User attachment: `MyCodeEditor_63_Topic.md`, Topic 20.
- [Scintilla messages: scrolling, margins and line coordinates](https://www.scintilla.org/ScintillaDoc.html)
- [Qt 5 QWidget visibility and event handling](https://doc.qt.io/archives/qt-5.15/qwidget.html)
- [Qt 5 QStackedWidget](https://doc.qt.io/archives/qt-5.15/qstackedwidget.html)

Qt reference pages use C++ signatures; the implementation above uses the project's existing PyQt5 bindings. No upgrade to Scintilla 5 or Qt 6 is required.
