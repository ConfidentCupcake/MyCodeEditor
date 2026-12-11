# Code Quest in MyCodeEditor: the dock

Step 3 (M11 + M12) gave Code Quest `embed.create_widget(parent, host)`. This file shows the five edits
that put it into MyCodeEditor as a dock on the right, opened from **View → Toggle Code Quest**
(`Ctrl+Shift+Q`).

**Status: not applied.** MyCodeEditor was only read to write this file; nothing in it was changed.
Every *find this* block below was copied from your current `main.py` (commit `150d5c6`) and occurs
there exactly once.

**What was checked:**
- All five edits were applied to a scratch copy of `main.py`, and that copy compiles.
- The host class and the two new methods ran in a test against the real `embed.py`, inside a
  stand-in `QMainWindow`:
  - The dock starts empty and hidden.
  - The first toggle creates the game inside the window.
  - `open_file` calls `set_new_tab(Path(...))`, and XP shows in the status bar.
  - The second toggle hides the game again.
- **Not checked:** MyCodeEditor itself was not started, because a run would write its own settings
  (recent files, window state).

**Which Code Quest folder.** The code expects Code Quest in `MyCodeEditor\CodeQuest`, the folder
your repository already tracks. If you work on `C:\Users\DaSchuhbauer\CodeQuest` instead, change the
line `folder = Path(__file__).resolve().parent / "CodeQuest"` to that path.

**The MyCodeEditor exe.** This targets MyCodeEditor run from source (`python main.py`). Your
PyInstaller build of MyCodeEditor does not contain Code Quest. There, the dock says *Code Quest could
not start* in the status bar, and the editor keeps working.

## Edits in `main.py`

### E.1 Module level, right above `class MainWindow`: the host class

`CodeQuestHost` fits the `Host` protocol from `embed.py`: three plain methods, no base class. `open_file` reuses `set_new_tab(path)`, the method your *Open File* action calls.

**File (MyCodeEditor):** `main.py`

Find this:

```python
    return asset_path(relative_path)


class MainWindow(QMainWindow):
```

Replace it with:

```python
    return asset_path(relative_path)


class CodeQuestHost:
    """What Code Quest may ask of MyCodeEditor (the Host protocol in CodeQuest/embed.py)."""

    def __init__(self, window):
        self.window = window

    def open_file(self, path):
        self.window.set_new_tab(Path(path))

    def add_xp(self, amount):
        self.window.statusBar().showMessage(f"Code Quest: +{amount} XP", 4000)

    def celebrate(self):
        self.window.statusBar().showMessage("Code Quest: well done!", 4000)


class MainWindow(QMainWindow):
```

### E.2 `MainWindow.__init__`: create the dock next to the console dock

**File (MyCodeEditor):** `main.py`

Find this:

```python
        self.set_up_console_dock()
```

Replace it with:

```python
        self.set_up_console_dock()
        self.set_up_code_quest_dock()
```

### E.3 `MainWindow.set_up_console_dock`: two new methods after it

The dock is created hidden and empty: loading Code Quest's question bank only happens the first time you open it, so MyCodeEditor starts as fast as before. Code Quest's folder is *appended* to `sys.path`, so a module name both projects share would resolve to MyCodeEditor's (there is none today: Code Quest's top-level names are `core`, `ui`, `tools`, `settings`, `embed`, `cq`, `importers`). `except Exception` is deliberate here: whatever goes wrong inside the game, the editor keeps running and says why in the status bar.

**File (MyCodeEditor):** `main.py`

Find this:

```python
        t_dock.visibilityChanged.connect(lambda visible: self._set_sidebar_icon("terminal", visible))
```

Replace it with:

```python
        t_dock.visibilityChanged.connect(lambda visible: self._set_sidebar_icon("terminal", visible))

    def set_up_code_quest_dock(self):
        """A dock for Code Quest. The game itself is created the first time the dock is shown."""
        self.code_quest_dock = QDockWidget("Code Quest", self)
        self.code_quest_dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.RightDockWidgetArea, self.code_quest_dock)
        self.code_quest_dock.hide()

    def toggle_code_quest(self):
        dock = self.code_quest_dock
        if dock.widget() is None:
            folder = Path(__file__).resolve().parent / "CodeQuest"
            if str(folder) not in sys.path:
                sys.path.append(str(folder))     # appended: MyCodeEditor's own modules keep priority
            try:
                import embed
                dock.setWidget(embed.create_widget(dock, CodeQuestHost(self)))
            except Exception as error:           # a broken game must not take the editor down
                self.statusBar().showMessage(f"Code Quest could not start: {error}", 8000)
                return
        dock.setVisible(not dock.isVisible())
```

### E.4 View menu: a toggle action after *Toggle Terminal*

Same pattern as your other toggles. `Ctrl+Shift+Q` is not used in `main.py` today; check your command registry if you added shortcuts elsewhere.

**File (MyCodeEditor):** `main.py`

Find this:

```python
        toggle_terminal_action.triggered.connect(self.toggle_terminal)
```

Replace it with:

```python
        toggle_terminal_action.triggered.connect(self.toggle_terminal)

        toggle_code_quest_action = view_menu.addAction("Toggle Code Quest")
        toggle_code_quest_action.setShortcut("Ctrl+Shift+Q")
        toggle_code_quest_action.setShortcutContext(Qt.ApplicationShortcut)
        toggle_code_quest_action.triggered.connect(self.toggle_code_quest)
```

### E.5 `main()`: allow QtWebEngine to be loaded later (optional)

QtWebEngine can only be imported after the `QApplication` exists if this attribute was set before. Without this line Code Quest still works: its doc panel then shows the link with an *Open in browser* button instead of the page.

**File (MyCodeEditor):** `main.py`

Find this:

```python
    """Installed GUI entry point."""
    app = QApplication(sys.argv)
```

Replace it with:

```python
    """Installed GUI entry point."""
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)   # Code Quest's doc panel (QtWebEngine)
    app = QApplication(sys.argv)
```

## How it fits together

1. At start, `set_up_code_quest_dock()` adds an empty, hidden `QDockWidget` on the right.
2. **View → Toggle Code Quest** calls `toggle_code_quest()`. The first time, it:
   - appends `CodeQuest\` to `sys.path`
   - imports `embed`
   - calls `embed.create_widget(dock, CodeQuestHost(self))`

   That gives a Code Quest `GameWindow` turned into a child widget (`setWindowFlags(Qt.Widget)`),
   styled on itself only, with the menu open and no *Quit* entry.
3. Inside the game, `HostRelay` checks the progress twice a second:
   - New XP calls `CodeQuestHost.add_xp`.
   - A finished lesson, challenge, boss or project step calls `celebrate`.

   Both show a message in MyCodeEditor's status bar.
4. In Build-Along, **Open in MyCodeEditor** calls `CodeQuestHost.open_file`, which opens the project
   file in a normal editor tab.
5. Progress and settings are the same files the standalone game uses
   (`%APPDATA%\CodeQuest\progress.json`, `settings.ini`), so both share one save.

**Styles.** MyCodeEditor's application stylesheet still applies to Code Quest. Where both set the
same property, the widget's own stylesheet wins, so Code Quest keeps its look. Properties Code Quest
does not set come from MyCodeEditor's theme.

**Keys inside the game.** Code Quest's screen keys are `QShortcut`s on its own widgets, and the
answer keys 1–9 only work while the answer buttons have focus. Typing in your editor never answers
a question. `Esc` and `Enter` work only while the focus is inside the dock.

## Try it

First try the embedding without MyCodeEditor, from the Code Quest folder:

```powershell
python -m tools.embed_demo
```

A window opens with an editor tab and Code Quest in a dock. XP appears in its status bar, and
Build-Along's **Open in MyCodeEditor** opens the file as a new tab.

Then, with the edits above applied, from the MyCodeEditor folder:

```powershell
python main.py
```

Press `Ctrl+Shift+Q`. The dock opens on the right with the Code Quest menu. The first opening takes a
moment while the question bank loads; later toggles are instant.
