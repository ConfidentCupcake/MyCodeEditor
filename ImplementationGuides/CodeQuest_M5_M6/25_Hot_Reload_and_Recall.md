# CHAPTER 25: Hot reload and recall cards in lessons

## LESSON 25: `QFileSystemWatcher`, a debounce timer, and a self-graded question

**Behavior:**

- **Hot reload.** While Code Quest runs, it watches the folders and files of every loaded pack. When you save a topic file (in MyCodeEditor, after accepting it in Pack Studio, or by a new import that adds `pack.toml`), the game loads all content again, about a third of a second after the last change. The status bar shows *Content reloaded: N topics, M questions* (and the number of content errors, if any) for five seconds. The screen on top refreshes itself, so a topic list shows a new topic at once.
- One save often causes several notifications: an editor may write a temporary file, delete the old file and rename the new one. The game waits until the notifications **stop** for 300 ms, then reloads **once**.
- An editor that saves by replacing the file can end the watch on that file. After every reload the watch list is built again from the current files, so editing keeps working.
- Tests create windows without hot reload unless they ask for it, so an existing test never reloads behind your back.
- **Recall cards.** A recall question (Chapter 23) shows its prompt and *Show answer*. There is no answer field. After *Show answer*, the passage appears with two buttons: **I knew it** counts as right on the first try (10 × difficulty XP), **Not yet** counts as revealed (0 XP), exactly like the other kinds. Enter presses the focused button.
- **Preview lessons.** A lesson can be opened with `record=False`. It is played normally but writes **nothing** to `progress.json`: no question statistics, no completed lesson, no XP. Pack Studio (Chapter 26) uses this to play a draft before you accept it.

**Baseline:** Chapter 24 is done. 79 tests pass.

### 1. From the behavior to the API

Search terms: *qt watch file changes*, *qt debounce signal*. The Qt class for "tell me when a file or folder changes" is **`QFileSystemWatcher`** (module `QtCore`).

- "Watch these paths" → **`addPaths(list)`**; "start over" → **`removePaths(files() + directories())`**.
- "Something changed" → the signals **`directoryChanged(str)`** (a file was added, removed or renamed in a watched folder) and **`fileChanged(str)`** (a watched file was modified, renamed or removed).
- "Wait until it is quiet" → a **single-shot `QTimer`** that each notification **restarts** with `start()`. Only when 300 ms pass without a new notification does `timeout` fire.
- "Hand the new bank to the window" → a custom signal **`reloaded = pyqtSignal(object)`** (Chapter 8 declared `submitted = pyqtSignal(str)` the same way). `object` lets the signal carry any Python object.
- "A short message at the bottom" → **`QMainWindow.statusBar()`** and **`QStatusBar.showMessage(text, timeout)`**.
- "Every folder and topic file below a pack" → **`Path.rglob("*")`**.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Watch paths | `QFileSystemWatcher(parent)` | A watcher owned by `parent` | [QFileSystemWatcher](https://doc.qt.io/qt-5/qfilesystemwatcher.html#details) |
| Add paths | `addPaths(paths: list[str])` | Returns the paths it could not watch | [addPaths](https://doc.qt.io/qt-5/qfilesystemwatcher.html#addPaths) |
| Remove paths | `removePaths(paths)` | Returns the paths it could not unwatch | [removePaths](https://doc.qt.io/qt-5/qfilesystemwatcher.html#removePaths) |
| What is watched | `files()`, `directories()` | Two lists of strings | [files](https://doc.qt.io/qt-5/qfilesystemwatcher.html#files), [directories](https://doc.qt.io/qt-5/qfilesystemwatcher.html#directories) |
| A folder changed | signal `directoryChanged(str)` | The folder's path | [directoryChanged](https://doc.qt.io/qt-5/qfilesystemwatcher.html#directoryChanged) |
| A file changed | signal `fileChanged(str)` | The file's path | [fileChanged](https://doc.qt.io/qt-5/qfilesystemwatcher.html#fileChanged) |
| Fire once | `QTimer.setSingleShot(True)` | Property `singleShot` | [singleShot](https://doc.qt.io/qt-5/qtimer.html#singleShot-prop) |
| Delay | `QTimer.setInterval(msec)` | Property `interval` | [interval](https://doc.qt.io/qt-5/qtimer.html#interval-prop) |
| (Re)start | `QTimer.start()` | Restarts a running timer | [start()](https://doc.qt.io/qt-5/qtimer.html#start-1) |
| Cancel | `QTimer.stop()` | | [stop()](https://doc.qt.io/qt-5/qtimer.html#stop) |
| Any object in a signal | `pyqtSignal(object)` | Python object argument | [PyQt_PyObject argument type](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#the-pyqt-pyobject-signal-argument-type) |
| Status bar | `QMainWindow.statusBar()` | Created on first use | [statusBar](https://doc.qt.io/qt-5/qmainwindow.html#statusBar) |
| Message | `QStatusBar.showMessage(message, timeout=0)` | `timeout` in ms | [showMessage](https://doc.qt.io/qt-5/qstatusbar.html#showMessage) |
| All files below | `Path.rglob(pattern)` | Recursive glob | [Path.rglob](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.rglob) |

**Original declarations**

```text
QFileSystemWatcher::QFileSystemWatcher(QObject *parent = nullptr)
QStringList QFileSystemWatcher::addPaths(const QStringList &paths)
QStringList QFileSystemWatcher::removePaths(const QStringList &paths)
QStringList QFileSystemWatcher::files() const
QStringList QFileSystemWatcher::directories() const
[signal] void QFileSystemWatcher::directoryChanged(const QString &path)
[signal] void QFileSystemWatcher::fileChanged(const QString &path)
void QTimer::setSingleShot(bool singleShot)
void QTimer::setInterval(int msec)
[slot] void QTimer::start()
[slot] void QTimer::stop()
QStatusBar *QMainWindow::statusBar() const
[slot] void QStatusBar::showMessage(const QString &message, int timeout = 0)
Path.rglob(pattern, *, case_sensitive=None, recurse_symlinks=False)
```

**Documentation and use, one by one:**

- **`QFileSystemWatcher`** ([details](https://doc.qt.io/qt-5/qfilesystemwatcher.html#details)): "The fileChanged() signal is emitted when a file has been modified, renamed or removed from disk. Similarly, the directoryChanged() signal is emitted when a directory or its contents is modified or removed. Note that QFileSystemWatcher stops monitoring files once they have been renamed or removed from disk". The last sentence is why the watch list is rebuilt after every reload. The `parent` makes the owner delete the watcher with itself.
- **`addPaths`** ([docs](https://doc.qt.io/qt-5/qfilesystemwatcher.html#addPaths)): paths that do not exist or are already watched are not added; "The return value is a list of paths that could not be watched." The paths are strings, so every `Path` is converted with `str()`. The documented system limit on the number of watched paths does not matter for one pack with a few dozen files.
- **`removePaths`**, **`files`**, **`directories`** ([removePaths](https://doc.qt.io/qt-5/qfilesystemwatcher.html#removePaths), [files](https://doc.qt.io/qt-5/qfilesystemwatcher.html#files), [directories](https://doc.qt.io/qt-5/qfilesystemwatcher.html#directories)): `files() + directories()` is everything watched now; removing it empties the list before it is built again. `removePaths([])` prints a Qt warning, so it is only called when the list is not empty.
- **`fileChanged`** ([docs](https://doc.qt.io/qt-5/qfilesystemwatcher.html#fileChanged)): the documentation warns that many applications save a file by writing a new file and deleting the old one, and suggests checking `files()` in the slot and adding the path again. Rebuilding the whole list does that for every file at once, and also picks up files that did not exist before.
- **`directoryChanged`** ([docs](https://doc.qt.io/qt-5/qfilesystemwatcher.html#directoryChanged)): "if there are several changes during a short period of time, some of the changes might not emit this signal. However, the last change in the sequence of changes will always generate this signal." Reacting after a quiet period is exactly what the debounce timer does.
- **`singleShot`**, **`interval`**, **`start()`**, **`stop()`** ([singleShot](https://doc.qt.io/qt-5/qtimer.html#singleShot-prop), [interval](https://doc.qt.io/qt-5/qtimer.html#interval-prop), [start()](https://doc.qt.io/qt-5/qtimer.html#start-1), [stop()](https://doc.qt.io/qt-5/qtimer.html#stop)): a single-shot timer fires once. `start()` "Starts or restarts the timer with the timeout specified in interval. If the timer is already running, it will be stopped and restarted." Ten notifications within 300 ms restart the timer ten times; `timeout` fires once, 300 ms after the last.
- **`pyqtSignal(object)`** ([PyQt5](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#the-pyqt-pyobject-signal-argument-type)): "It is possible to pass any Python object as a signal argument". `object` is the Python spelling of that type; the `Bank` reaches the slot unchanged.
- **`statusBar()`** ([docs](https://doc.qt.io/qt-5/qmainwindow.html#statusBar)): "This function creates and returns an empty status bar if the status bar does not exist." The status bar appears the first time content is reloaded.
- **`showMessage`** ([docs](https://doc.qt.io/qt-5/qstatusbar.html#showMessage)): shows the message for `timeout` milliseconds; with 0, until it is cleared. 5000 lets it disappear on its own.
- **`Path.rglob`** ([docs](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.rglob)): "This is like calling Path.glob() with “**/” added in front of the pattern." With `"*"` it yields every file and folder below.

**Who owns what, and when things run.** At setup time, the window creates the `PackWatcher` once and connects `reloaded` to its own method `set_bank`. At event time, the chain is: the file changes → Qt emits `fileChanged` or `directoryChanged` → `PackWatcher._changed` restarts the timer → 300 ms of quiet → `timeout` → `PackWatcher.reload()` loads the bank and rebuilds the watch list → `reloaded.emit(bank)` → `GameWindow.set_bank(bank)` stores it, shows the message and calls `entered()` on the top screen.

**Why `pack_dirs` is a function.** `PackWatcher` receives `cfg.pack_dirs` itself (no parentheses), not its result. It calls it on every reload, so the guide pack is watched and loaded from the moment its `pack.toml` exists, without restarting the game.

### 2. Writing the small example, from the first line

`playground/watch_demo.py` watches a temporary folder, changes a file three times, and reloads only twice.

Import `os`, `sys`, `tempfile`, `Path`, and `QCoreApplication`, `QFileSystemWatcher` and `QTimer` from `QtCore`. `QCoreApplication` is enough: there is no window.

Create the application. Make a temporary folder with `tempfile.mkdtemp()` and write `topic.md` into it.

Create the watcher with a list of the folder and the file. Create the debounce timer: single-shot, 300 ms. Keep a list `reloads`.

`reload()`: read the file, append its text, print the count, the text and how many files are watched. If the file is no longer watched but exists, add it again.

Connect both watcher signals to `debounce.start` through a `lambda` that ignores the path argument, and the timer's `timeout` to `reload`.

`save_like_an_editor()`: write `topic.tmp`, then `os.replace` it over `topic.md`: what many editors do.

Schedule the changes with `QTimer.singleShot`: two writes 50 ms apart, then the editor-style save after one second, then quit after two seconds. Run the event loop and print all reloads.

### 3. Complete small runnable example

`playground/watch_demo.py`:

```python
"""Watch a folder, wait until changes stop, then 'reload' once."""
import os
import sys
import tempfile
from pathlib import Path

from PyQt5.QtCore import QCoreApplication, QFileSystemWatcher, QTimer

app = QCoreApplication(sys.argv)
folder = Path(tempfile.mkdtemp())
topic = folder / "topic.md"
topic.write_text("first\n", encoding="utf-8")

watcher = QFileSystemWatcher([str(folder), str(topic)])
debounce = QTimer()
debounce.setSingleShot(True)
debounce.setInterval(300)
reloads = []


def reload():
    reloads.append(topic.read_text(encoding="utf-8").strip())
    print("reload", len(reloads), "->", reloads[-1], "| watched files:", len(watcher.files()))
    if str(topic) not in watcher.files() and topic.exists():
        watcher.addPath(str(topic))               # the atomic save below ended the old watch


watcher.directoryChanged.connect(lambda path: debounce.start())
watcher.fileChanged.connect(lambda path: debounce.start())
debounce.timeout.connect(reload)


def save_like_an_editor():
    temporary = folder / "topic.tmp"
    temporary.write_text("second\n", encoding="utf-8")
    os.replace(temporary, topic)                  # a new file takes the old one's place


QTimer.singleShot(100, lambda: topic.write_text("edited\n", encoding="utf-8"))
QTimer.singleShot(150, lambda: topic.write_text("edited again\n", encoding="utf-8"))
QTimer.singleShot(1000, save_like_an_editor)
QTimer.singleShot(2000, app.quit)
app.exec_()
print("reloads:", reloads)
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\watch_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
reload 1 -> edited again | watched files: 1
reload 2 -> second | watched files: 1
reloads: ['edited again', 'second']
```

Two writes 50 ms apart give **one** reload with the final text. The editor-style save gives one more. On Windows the watch on `topic.md` survived the `os.replace` (watched files: 1). Qt's documentation does not promise that, so the project rebuilds the list anyway. Remove `debounce.setSingleShot(True)` and the reload runs every 300 ms until the program quits.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Module-level code | `PackWatcher(QObject)` in `ui/pack_watcher.py` | Owned by the window |
| One file and folder | `_watch()`: every pack folder, `topics/`, `typing/`, their subfolders, `.md` and `.py` files, `pack.toml` | Everything the loader reads |
| Re-adds one file | Rebuilds the whole list | Covers new and replaced files |
| `reloads.append` | `reload()`: `load_bank(self.pack_dirs())` and `reloaded.emit(bank)` | The game's content |
| — | `GameWindow.set_bank`, `reload_content` | Message, refresh, reload on request |
| — | `main.py` passes `pack_dirs=cfg.pack_dirs` | Older tests pass nothing: no watcher |

**`reload_content()`** lets other code ask for a reload **now**, without waiting for the file system: Pack Studio calls it after accepting a draft, so the topic is playable the moment you leave Pack Studio. Without a watcher it does nothing.

**The lesson changes.** `LessonScreen` gets a `record` parameter and two new buttons. Every place that writes progress checks `self.record`. The recall flow uses the existing methods:

```text
_next() ─► _show_question(recall)    shows prompt, "Show answer"
             Show answer ─► _reveal() shows the passage, "I knew it" / "Not yet"
             I knew it   ─► _grade(knew=True)  ─► _complete(revealed=False)   +10 × difficulty XP
             Not yet     ─► _grade(knew=False) ─► _complete(revealed=True)    0 XP
```

`_complete` books the score and the statistics exactly as for every other kind, so recall results appear in your progress like any other question.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 25.1 | CREATE | `ui/pack_watcher.py` | `PackWatcher` | Watch and reload | new |
| 25.2 | INSERT | `ui/window.py` | imports | `PackWatcher` | existing |
| 25.3 | REPLACE | `ui/window.py` | `__init__` signature | `pack_dirs` parameter | existing |
| 25.4 | INSERT | `ui/window.py` | end of `__init__` | Create the watcher | existing |
| 25.5 | INSERT | `ui/window.py` | before `_tick` | `set_bank`, `reload_content` | existing |
| 25.6 | REPLACE | `main.py` | `main()` | Load and watch `pack_dirs()` | existing |
| 25.7 | REPLACE | `ui/screens/lesson.py` | `__init__` start | `record` | existing |
| 25.8 | INSERT | `ui/screens/lesson.py` | `__init__`, buttons | Two recall buttons | existing |
| 25.9 | INSERT | `ui/screens/lesson.py` | `__init__`, button row | Add them to the layout | existing |
| 25.10 | INSERT | `ui/screens/lesson.py` | `__init__`, connections | Connect them | existing |
| 25.11 | REPLACE | `ui/screens/lesson.py` | `_next()` | Hide all three | existing |
| 25.12 | INSERT | `ui/screens/lesson.py` | `_show_question()` | Recall layout | existing |
| 25.13 | INSERT | `ui/screens/lesson.py` | `_reveal()` | Show the passage | existing |
| 25.14 | INSERT | `ui/screens/lesson.py` | before `_complete()` | `_grade()` | existing |
| 25.15 | REPLACE | `ui/screens/lesson.py` | `_complete()` | Record only if `record` | existing |
| 25.16 | INSERT | `ui/screens/lesson.py` | `_complete()` | Text for *Not yet* | existing |
| 25.17 | REPLACE | `ui/screens/lesson.py` | `_show_summary()` | Record only if `record` | existing |
| 25.18 | CREATE | `tests/test_guide_screens.py` | fixtures, 2 tests | | new |

**Source baseline:** `ui/window.py` after Step 13.3, `main.py` after Step 7.5, `ui/screens/lesson.py` after Step 9.1, and Chapters 19–24.

---

### IMPLEMENTATION STEP 25.1 — Create `ui/pack_watcher.py`

**Operation:** CREATE
**File:** `ui/pack_watcher.py`
**Where:** New file in `ui/`, next to `window.py`.
**Why:** Watch the packs and emit a new bank after a quiet period.

**Directory placement:**

```text
CodeQuest/
└── ui/
    ├── pack_watcher.py   <-- CREATE
    └── window.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. `load_bank(pack_dirs)` from Chapter 6.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Docstring, then imports: `QFileSystemWatcher`, `QObject`, `QTimer`, `pyqtSignal` from `QtCore`, and `load_bank`.

`class PackWatcher(QObject)` with the class attribute `reloaded = pyqtSignal(object)`.

`__init__(self, pack_dirs, parent=None, delay=300)`: call the base constructor with `parent`. Store `pack_dirs` (the function) with a comment. Create the watcher with `self` as parent and connect both signals to `_changed`. Create the timer with `self` as parent, single-shot, with `delay` as interval, and connect `timeout` to `reload`. Call `_watch()` once.

`_watch()`: remove everything that is watched now (only if there is something). Build `paths`: for each pack folder, the folder itself; for `topics` and `typing`, if they exist, the folder and every subfolder and `.md`/`.py` file below it; and `pack.toml` if it exists. Add them as strings.

`_changed(_path)`: restart the timer. The parameter receives the path from the signal; the leading underscore says it is not used.

`reload()`: stop the timer (a reload on request makes a pending one unnecessary), load the bank, rebuild the watch list, emit the bank.

**CODE TO ADD (complete new file):**

```python
"""Hot reload: watch the pack folders and load the bank again after a change."""
from PyQt5.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtSignal

from core.packs import load_bank


class PackWatcher(QObject):
    reloaded = pyqtSignal(object)        # the new Bank

    def __init__(self, pack_dirs, parent: QObject | None = None, delay: int = 300):
        super().__init__(parent)
        self.pack_dirs = pack_dirs       # a function: the guide pack can appear while the game runs
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._changed)
        self.watcher.fileChanged.connect(self._changed)
        # Saving one file can cause several notifications; wait until they stop
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(delay)
        self.timer.timeout.connect(self.reload)
        self._watch()

    def _watch(self) -> None:
        """(Re)build the watch list: editors that save by replacing a file end its watch."""
        old = self.watcher.files() + self.watcher.directories()
        if old:
            self.watcher.removePaths(old)
        paths = []
        for pack in self.pack_dirs():
            paths.append(pack)
            for folder in (pack / "topics", pack / "typing"):
                if folder.is_dir():
                    paths.append(folder)
                    paths += [p for p in folder.rglob("*") if p.is_dir() or p.suffix in (".md", ".py")]
            if (pack / "pack.toml").exists():
                paths.append(pack / "pack.toml")
        if paths:
            self.watcher.addPaths([str(path) for path in paths])

    def _changed(self, _path: str) -> None:
        self.timer.start()               # restarts the countdown if it is already running

    def reload(self) -> None:
        self.timer.stop()
        bank = load_bank(self.pack_dirs())
        self._watch()
        self.reloaded.emit(bank)
```

**AFTER:** `ui/pack_watcher.py` contains exactly the block above.

**Explanation:** The watcher watches `topics/` and `typing/` but not `drafts/`. Every import rewrites all drafts; reloading the game for files that are not played would be wasted work. The pack folder itself is watched, so a `topics/` folder that appears later (the first accept) is noticed.

**Verify:** After Step 25.18.

---

### IMPLEMENTATION STEP 25.2 — Import `PackWatcher` in `ui/window.py`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** Module imports, immediately **AFTER** `from core.progress import Progress`.
**Source baseline:** `ui/window.py` after Step 13.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
import settings as cfg
from core.packs import Bank
from core.progress import Progress


class GameWindow(QMainWindow):
```

**Sources and API choice:** A project import, sorted after the `core` imports.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.pack_watcher import PackWatcher
```

**AFTER (the exact resulting surrounding code):**

```python
import settings as cfg
from core.packs import Bank
from core.progress import Progress
from ui.pack_watcher import PackWatcher


class GameWindow(QMainWindow):
```

**Explanation:** `ui/pack_watcher.py` imports nothing from `ui`, so this import cannot form a cycle.

**Verify:** After Step 25.5.
**Do not change:** The Qt imports.

---

### IMPLEMENTATION STEP 25.3 — Add the `pack_dirs` parameter

**Operation:** REPLACE
**File:** `ui/window.py`
**Where:** The `def __init__` line of `GameWindow`.
**Source baseline:** `ui/window.py` after Step 25.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
class GameWindow(QMainWindow):
    def __init__(self, bank: Bank, progress: Progress):
        super().__init__()
```

**Sources and API choice:** A keyword parameter with the default `None`.

**Original method and explanation:** No new API.

**Writing walkthrough:** Add `pack_dirs=None` at the end. `None` means "no hot reload", which keeps every existing test unchanged.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    def __init__(self, bank: Bank, progress: Progress, pack_dirs=None):
```

**AFTER (the exact resulting surrounding code):**

```python
class GameWindow(QMainWindow):
    def __init__(self, bank: Bank, progress: Progress, pack_dirs=None):
        super().__init__()
```

**Explanation:** `pack_dirs` is a function that returns the pack folders, such as `cfg.pack_dirs`.

**Verify:** After Step 25.5.
**Do not change:** The body.

---

### IMPLEMENTATION STEP 25.4 — Create the watcher in `GameWindow.__init__`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** End of `GameWindow.__init__`, immediately **AFTER** `self.timer.start(16)`.
**Source baseline:** `ui/window.py` after Step 25.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def push(self, screen) -> None:
```

**Sources and API choice:** Signal connection (Chapter 7).

**Original method and explanation:** No new API.

**Writing walkthrough:** A comment, `self.watcher = None`, and only if `pack_dirs` was given: create the `PackWatcher` with the window as parent and connect `reloaded` to `self.set_bank` (the method of Step 25.5; a reference, not a call).

**CODE TO INSERT (entire code for this step):**

```python
        # Hot reload, only when the caller says which packs to watch (tests do not)
        self.watcher = None
        if pack_dirs is not None:
            self.watcher = PackWatcher(pack_dirs, self)
            self.watcher.reloaded.connect(self.set_bank)
```

**AFTER (the exact resulting surrounding code):**

```python
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        # Hot reload, only when the caller says which packs to watch (tests do not)
        self.watcher = None
        if pack_dirs is not None:
            self.watcher = PackWatcher(pack_dirs, self)
            self.watcher.reloaded.connect(self.set_bank)

    def push(self, screen) -> None:
```

**Explanation:** `self.watcher` always exists, so `reload_content` can test it without `hasattr`.

**Verify:** After Step 25.5.
**Do not change:** The game loop lines above.

---

### IMPLEMENTATION STEP 25.5 — Add `set_bank` and `reload_content`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** Class `GameWindow`, immediately **AFTER** `replace()` and **BEFORE** `_tick()`.
**Source baseline:** `ui/window.py` after Step 25.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
        old.deleteLater()
        self.push(screen)

    def _tick(self) -> None:
```

**Sources and API choice:** `statusBar().showMessage` (section 1).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

`set_bank(bank)`: store the bank. Build the message with the topic and question counts; append the error count if there are errors. Show it for 5000 ms. If there is a screen, call its `entered()`, the same hook that runs when a screen comes back to the top (Chapter 7), so lists rebuild themselves from the new bank.

`reload_content()`: if there is a watcher, call its `reload()`.

**CODE TO INSERT (entire code for this step):**

```python
    def set_bank(self, bank) -> None:
        """New content after a reload; the screen on top refreshes itself."""
        self.bank = bank
        message = f"Content reloaded: {len(bank.topics)} topics, {len(bank.questions)} questions"
        if bank.errors:
            message += f", {len(bank.errors)} content errors"
        self.statusBar().showMessage(message, 5000)
        if self.screens:
            self.screens[-1].entered()

    def reload_content(self) -> None:
        if self.watcher is not None:
            self.watcher.reload()

```

**AFTER (the exact resulting surrounding code):**

```python
        old.deleteLater()
        self.push(screen)

    def set_bank(self, bank) -> None:
        """New content after a reload; the screen on top refreshes itself."""
        self.bank = bank
        message = f"Content reloaded: {len(bank.topics)} topics, {len(bank.questions)} questions"
        if bank.errors:
            message += f", {len(bank.errors)} content errors"
        self.statusBar().showMessage(message, 5000)
        if self.screens:
            self.screens[-1].entered()

    def reload_content(self) -> None:
        if self.watcher is not None:
            self.watcher.reload()

    def _tick(self) -> None:
```

**Explanation:** A running lesson keeps the `Topic` object it was started with; only screens that read `game.bank` again see the new content. That is deliberate: a lesson does not change under your fingers.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `79 passed`. Every existing test creates `GameWindow` without `pack_dirs`.
**Actual:** Not run on your machine. The reference build at this stage passed 79 tests.
**Do not change:** `_tick` and `_show_top`.

---

### IMPLEMENTATION STEP 25.6 — Load and watch `pack_dirs()` in `main.py`

**Operation:** REPLACE
**File:** `main.py`
**Where:** Function `main()`, from `bank = load_bank(...)` to `window = GameWindow(...)`.
**Source baseline:** `main.py` after Step 7.5.

**BEFORE (exact original neighboring lines copied from source):**

```python
    bank = load_bank(cfg.PACK_DIRS)
    for error in bank.errors:
        print(f"content error: {error}", file=sys.stderr)

    window = GameWindow(bank, Progress.load(cfg.PROGRESS_FILE))
```

**Sources and API choice:** `cfg.pack_dirs()` (Step 24.4).

**Original method and explanation:** No new API.

**Writing walkthrough:** Load from `cfg.pack_dirs()` (called: the folders now). Pass `pack_dirs=cfg.pack_dirs` to the window (not called: the function, for later reloads).

**CODE TO REPLACE WITH (entire code for this step):**

```python
    bank = load_bank(cfg.pack_dirs())
    for error in bank.errors:
        print(f"content error: {error}", file=sys.stderr)

    window = GameWindow(bank, Progress.load(cfg.PROGRESS_FILE), pack_dirs=cfg.pack_dirs)
```

**AFTER (the exact resulting surrounding code):**

```python
    bank = load_bank(cfg.pack_dirs())
    for error in bank.errors:
        print(f"content error: {error}", file=sys.stderr)

    window = GameWindow(bank, Progress.load(cfg.PROGRESS_FILE), pack_dirs=cfg.pack_dirs)
```

**Explanation:** The two uses differ only in the parentheses, and that difference is the point: one is a value, the other a function to call later.

**Verify:** Run `.\.venv\Scripts\python.exe main.py`. If you ran the import in Step 24.7, open `%APPDATA%\CodeQuest\packs\editor-guides\pack.toml` in an editor, change nothing but add an empty line at the end, and save.
**Expected:** The game starts as before. After the save, the status bar shows *Content reloaded: … topics, … questions* for 5 seconds.
**Actual:** Not run on your machine. In the reference build `main.py` started offscreen and kept running until it was stopped; the reload itself is covered by the test in Step 25.18.
**Do not change:** The rest of `main()`.

---

### IMPLEMENTATION STEP 25.7 — Add `record` to `LessonScreen`

**Operation:** REPLACE
**File:** `ui/screens/lesson.py`
**Where:** `LessonScreen.__init__`, the signature and the first lines.
**Source baseline:** `ui/screens/lesson.py` after Step 9.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
class LessonScreen(Screen):
    def __init__(self, game, topic: Topic):
        super().__init__(game)
        self.topic = topic
        self.cards = list(topic.cards)
```

**Sources and API choice:** A keyword parameter with a default, so every existing call stays valid.

**Original method and explanation:** No new API.

**Writing walkthrough:** Add `record: bool = True` to the signature and store it with a comment after `self.topic`.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    def __init__(self, game, topic: Topic, record: bool = True):
        super().__init__(game)
        self.topic = topic
        self.record = record               # False: a preview from Pack Studio, nothing is saved
```

**AFTER (the exact resulting surrounding code):**

```python
class LessonScreen(Screen):
    def __init__(self, game, topic: Topic, record: bool = True):
        super().__init__(game)
        self.topic = topic
        self.record = record               # False: a preview from Pack Studio, nothing is saved
        self.cards = list(topic.cards)
```

**Explanation:** Steps 25.15 and 25.17 use it.

**Verify:** After Step 25.18.
**Do not change:** The state fields below.

---

### IMPLEMENTATION STEP 25.8 — Create the recall buttons

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** `LessonScreen.__init__`, immediately **AFTER** `self.next_button.setAutoDefault(True)`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.7.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.next_button = QPushButton("Continue")
        self.next_button.setAutoDefault(True)  # Enter clicks it while it has focus

        top = QHBoxLayout()
```

**Sources and API choice:** `QPushButton` and `setAutoDefault` (Chapter 9).

**Original method and explanation:** No new API.

**Writing walkthrough:** A comment for the recall flow. Make *Show answer* an auto-default button too: in a recall card it receives the focus, and Enter should press it. Then the two new buttons, both auto-default.

**CODE TO INSERT (entire code for this step):**

```python
        # Recall questions: reveal the passage, then grade yourself
        self.reveal_button.setAutoDefault(True)
        self.knew_button = QPushButton("I knew it")
        self.knew_button.setAutoDefault(True)
        self.again_button = QPushButton("Not yet")
        self.again_button.setAutoDefault(True)
```

**AFTER (the exact resulting surrounding code):**

```python
        self.next_button = QPushButton("Continue")
        self.next_button.setAutoDefault(True)  # Enter clicks it while it has focus
        # Recall questions: reveal the passage, then grade yourself
        self.reveal_button.setAutoDefault(True)
        self.knew_button = QPushButton("I knew it")
        self.knew_button.setAutoDefault(True)
        self.again_button = QPushButton("Not yet")
        self.again_button.setAutoDefault(True)

        top = QHBoxLayout()
```

**Explanation:** For the other kinds *Show answer* never has the focus (the answer field has it), so `setAutoDefault` changes nothing there.

**Verify:** After Step 25.18.
**Do not change:** The widgets above.

---

### IMPLEMENTATION STEP 25.9 — Put the recall buttons into the button row

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** `LessonScreen.__init__`, immediately **AFTER** `buttons.addStretch(1)`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.8.

**BEFORE (exact original neighboring lines copied from source):**

```python
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.reveal_button)
        buttons.addWidget(self.next_button)
```

**Sources and API choice:** `QBoxLayout.addWidget` (Chapter 7).

**Original method and explanation:** No new API.

**Writing walkthrough:** Two `addWidget` calls, before *Show answer*, so the row reads *I knew it · Not yet · Show answer · Continue*, and only the visible ones take space.

**CODE TO INSERT (entire code for this step):**

```python
        buttons.addWidget(self.knew_button)
        buttons.addWidget(self.again_button)
```

**AFTER (the exact resulting surrounding code):**

```python
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.knew_button)
        buttons.addWidget(self.again_button)
        buttons.addWidget(self.reveal_button)
        buttons.addWidget(self.next_button)
```

**Explanation:** A hidden widget takes no space in a layout, so the row looks as before for every other kind.

**Verify:** After Step 25.18.
**Do not change:** The other layout lines.

---

### IMPLEMENTATION STEP 25.10 — Connect the recall buttons

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** `LessonScreen.__init__`, immediately **AFTER** `self.reveal_button.clicked.connect(self._reveal)`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.9.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.reveal_button.clicked.connect(self._reveal)
        self.next_button.clicked.connect(self._next)
        self._next()
```

**Sources and API choice:** `clicked` with a `lambda` (Chapter 8).

**Original method and explanation:** No new API.

**Writing walkthrough:** Both buttons call the same method `_grade` (Step 25.14) with a different argument. A `lambda` creates the small function that does this when the button is clicked. `clicked` also sends a `checked` argument; the `lambda` takes no parameters, and PyQt then calls it without that argument.

**CODE TO INSERT (entire code for this step):**

```python
        self.knew_button.clicked.connect(lambda: self._grade(knew=True))
        self.again_button.clicked.connect(lambda: self._grade(knew=False))
```

**AFTER (the exact resulting surrounding code):**

```python
        self.reveal_button.clicked.connect(self._reveal)
        self.knew_button.clicked.connect(lambda: self._grade(knew=True))
        self.again_button.clicked.connect(lambda: self._grade(knew=False))
        self.next_button.clicked.connect(self._next)
        self._next()
```

**Explanation:** The connections must exist before `self._next()` shows the first card.

**Verify:** After Step 25.18.
**Do not change:** The other connections.

---

### IMPLEMENTATION STEP 25.11 — Hide all three answer buttons on each new card

**Operation:** REPLACE
**File:** `ui/screens/lesson.py`
**Where:** Method `_next()`, the line `self.reveal_button.hide()`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.10.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self._say("", "")
        self.reveal_button.hide()
        if card.question is None:
```

**Sources and API choice:** `QWidget.hide()` in a loop over a tuple.

**Original method and explanation:** No new API.

**Writing walkthrough:** Replace the single call with a loop over the three buttons.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        for button in (self.reveal_button, self.knew_button, self.again_button):
            button.hide()
```

**AFTER (the exact resulting surrounding code):**

```python
        self._say("", "")
        for button in (self.reveal_button, self.knew_button, self.again_button):
            button.hide()
        if card.question is None:
```

**Explanation:** Every card starts with no answer buttons; the kind decides which appear.

**Verify:** After Step 25.18.
**Do not change:** The rest of `_next()`.

---

### IMPLEMENTATION STEP 25.12 — Show a recall question

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** Method `_show_question()`, immediately **AFTER** the `if question.code: … else: self.code.hide()` block and **BEFORE** `if question.kind is Kind.CHOICE:`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.11.

**BEFORE (exact original neighboring lines copied from source):**

```python
        else:
            self.code.hide()
        if question.kind is Kind.CHOICE:
            self.answer.hide()
```

**Sources and API choice:** Existing helpers: `_say(text, state)` (Chapter 9) writes the feedback line.

**Original method and explanation:** No new API.

**Writing walkthrough:** For `Kind.RECALL`: hide the answer field and the choices, write the instruction into the feedback line, show *Show answer* and give it the focus, and `return` so the code for the other kinds does not run.

**CODE TO INSERT (entire code for this step):**

```python
        if question.kind is Kind.RECALL:
            self.answer.hide()
            self.choices.hide()
            self._say("Answer it in your head, then press **Show answer**.", "")
            self.reveal_button.show()
            self.reveal_button.setFocus()
            return
```

**AFTER (the exact resulting surrounding code):**

```python
        else:
            self.code.hide()
        if question.kind is Kind.RECALL:
            self.answer.hide()
            self.choices.hide()
            self._say("Answer it in your head, then press **Show answer**.", "")
            self.reveal_button.show()
            self.reveal_button.setFocus()
            return
        if question.kind is Kind.CHOICE:
            self.answer.hide()
```

**Explanation:** *Continue* was already disabled a few lines above, so the card cannot be skipped without grading.

**Verify:** After Step 25.18.
**Do not change:** The choice and text branches.

---

### IMPLEMENTATION STEP 25.13 — Reveal the passage of a recall question

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** Method `_reveal()`, immediately **AFTER** `question = self.question`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.12.

**BEFORE (exact original neighboring lines copied from source):**

```python
    def _reveal(self) -> None:
        question = self.question
        for index in range(self.step, question.steps):
```

**Sources and API choice:** As in Step 25.12.

**Original method and explanation:** No new API.

**Writing walkthrough:** For `Kind.RECALL`: hide *Show answer*, write the passage into the feedback line, show the two grading buttons, focus *I knew it*, and `return` before the solution code for the other kinds.

**CODE TO INSERT (entire code for this step):**

```python
        if question.kind is Kind.RECALL:
            self.reveal_button.hide()
            self._say(question.explanation, "")
            self.knew_button.show()
            self.again_button.show()
            self.knew_button.setFocus()
            return
```

**AFTER (the exact resulting surrounding code):**

```python
    def _reveal(self) -> None:
        question = self.question
        if question.kind is Kind.RECALL:
            self.reveal_button.hide()
            self._say(question.explanation, "")
            self.knew_button.show()
            self.again_button.show()
            self.knew_button.setFocus()
            return
        for index in range(self.step, question.steps):
```

**Explanation:** For a recall card *Show answer* is not giving up; it is the normal next step. That is why it does not call `_complete` here.

**Verify:** After Step 25.18.
**Do not change:** The rest of `_reveal()`.

---

### IMPLEMENTATION STEP 25.14 — Add `_grade`

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** Class `LessonScreen`, immediately **BEFORE** `def _complete`.
**Source baseline:** `ui/screens/lesson.py` after Step 25.13.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self._complete(revealed=True)

    def _complete(self, revealed: bool) -> None:
```

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** Hide both grading buttons and finish the question: *I knew it* is "not revealed", *Not yet* is "revealed".

**CODE TO INSERT (entire code for this step):**

```python
    def _grade(self, knew: bool) -> None:
        self.knew_button.hide()
        self.again_button.hide()
        self._complete(revealed=not knew)

```

**AFTER (the exact resulting surrounding code):**

```python
        self._complete(revealed=True)

    def _grade(self, knew: bool) -> None:
        self.knew_button.hide()
        self.again_button.hide()
        self._complete(revealed=not knew)

    def _complete(self, revealed: bool) -> None:
```

**Explanation:** `self.mistakes` is still 0, so `Score.add` (Chapter 5) gives the full first-try points for *I knew it*.

**Verify:** After Step 25.18.
**Do not change:** `_complete`'s signature.

---

### IMPLEMENTATION STEP 25.15 — Record statistics only when `record` is true

**Operation:** REPLACE
**File:** `ui/screens/lesson.py`
**Where:** Method `_complete()`, the two progress lines.
**Source baseline:** `ui/screens/lesson.py` after Step 25.14.

**BEFORE (exact original neighboring lines copied from source):**

```python
        earned = self.score.add(question, self.mistakes, revealed)
        self.game.progress.record(question.id, correct=not revealed and self.mistakes == 0)
        self.game.progress.save()
        if question.code:
```

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** Indent the two lines under `if self.record:`. The score is still added: a preview shows its points on the summary card.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        if self.record:
            self.game.progress.record(question.id, correct=not revealed and self.mistakes == 0)
            self.game.progress.save()
```

**AFTER (the exact resulting surrounding code):**

```python
        earned = self.score.add(question, self.mistakes, revealed)
        if self.record:
            self.game.progress.record(question.id, correct=not revealed and self.mistakes == 0)
            self.game.progress.save()
        if question.code:
```

**Explanation:** Draft question ids look like `guides.tokens.diff-19b54f6f`. Without this check a preview would fill `progress.json` with statistics of questions you may reject.

**Verify:** After Step 25.18.
**Do not change:** The lines around.

---

### IMPLEMENTATION STEP 25.16 — The text for *Not yet*

**Operation:** INSERT
**File:** `ui/screens/lesson.py`
**Where:** Method `_complete()`, the `if not revealed: … elif …` chain, immediately **AFTER** the `Kind.BLANK, Kind.LINE` branch.
**Source baseline:** `ui/screens/lesson.py` after Step 25.15.

**BEFORE (exact original neighboring lines copied from source):**

```python
        elif question.kind in (Kind.BLANK, Kind.LINE):
            head = "**Solution** is filled in above."
        else:
            head = f"**Answer:** `{solution(question)}`"
```

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** One more `elif` for recall. Without it, the `else` branch would print the whole passage again in backticks as "Answer".

**CODE TO INSERT (entire code for this step):**

```python
        elif question.kind is Kind.RECALL:
            head = "**Not yet.** Read the passage again; it is worth a second look."
```

**AFTER (the exact resulting surrounding code):**

```python
        elif question.kind in (Kind.BLANK, Kind.LINE):
            head = "**Solution** is filled in above."
        elif question.kind is Kind.RECALL:
            head = "**Not yet.** Read the passage again; it is worth a second look."
        else:
            head = f"**Answer:** `{solution(question)}`"
```

**Explanation:** The passage follows as `question.explanation` in the next lines of `_complete`, for both buttons.

**Verify:** After Step 25.18.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 25.17 — Complete the lesson only when `record` is true

**Operation:** REPLACE
**File:** `ui/screens/lesson.py`
**Where:** Method `_show_summary()`, the first lines.
**Source baseline:** `ui/screens/lesson.py` after Step 25.16.

**BEFORE (exact original neighboring lines copied from source):**

```python
        score, progress = self.score, self.game.progress
        progress.complete_lesson(self.topic.id, score.points)
        saved = progress.save()
        self.question = None
```

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** Start with `saved = True` (nothing to save is not a failure), and complete and save only under `if self.record:`.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        saved = True
        if self.record:
            progress.complete_lesson(self.topic.id, score.points)
            saved = progress.save()
```

**AFTER (the exact resulting surrounding code):**

```python
        score, progress = self.score, self.game.progress
        saved = True
        if self.record:
            progress.complete_lesson(self.topic.id, score.points)
            saved = progress.save()
        self.question = None
```

**Explanation:** The summary card is shown for previews too, without the warning "could not be saved".

**Verify:** After Step 25.18.
**Do not change:** The summary text.

---

### IMPLEMENTATION STEP 25.18 — Create `tests/test_guide_screens.py`

**Operation:** CREATE
**File:** `tests/test_guide_screens.py`
**Where:** New file in `tests/`.
**Why:** A recall card from prompt to grade, and a reload triggered by the file system. Chapters 26 and 27 add more tests to this file.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_guide_import.py
    └── test_guide_screens.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** pytest-qt as in Chapter 10: `qtbot.addWidget`, `qtbot.waitExposed`, `qtbot.mouseClick`. New: **`qtbot.waitUntil(callback, timeout=…)`**, which runs the event loop until `callback()` is true or the timeout (ms) passes ([waitUntil](https://pytest-qt.readthedocs.io/en/latest/wait_until.html)). Hot reload happens in the event loop, so the test must let it run.

**Original method and explanation:**

```text
qtbot.waitUntil(callback, *, timeout=5000)
```

The callback is called repeatedly while Qt processes events. When it returns true, `waitUntil` returns; when the timeout passes first, the test fails with a timeout error.

**Writing walkthrough:**

`RECALL_TOPIC`: a complete topic file with one recall question, as a string.

Fixture **`pack`**: write the sample guide into `tmp_path/guides` and import it into `tmp_path/pack`. The pack then has `pack.toml` and drafts, but nothing accepted.

Fixture **`game`**: as in the earlier UI tests, but with hot reload: `dirs` is a function that returns the core pack and the test pack, used for the first bank **and** passed as `pack_dirs`. A `lambda` assigned to a name is flagged by ruff's E731; the `noqa` comment says it is intended here.

`test_recall_card_reveal_and_grade`: write the recall topic into the pack's `topics/` folder and call `reload_content()`. Open the lesson. The reveal button is visible, the answer field is not. Click it: the passage is in the feedback, and both grading buttons are visible. Click *I knew it*: one first-try question, *Continue* enabled.

`test_hot_reload_after_a_file_changes`: create `topics/` and reload, so the folder is watched. Then write the file **without** calling `reload_content`, and wait until the topic appears in `game.bank`.

**CODE TO ADD (complete new file):**

```python
"""The guide-pack screens, with a guide pack imported into tmp_path."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

import settings as cfg
from core.packs import load_bank
from core.progress import Progress
from importers.guide_import import Config, import_guides
from tests.guide_sample import GUIDE
from ui.screens.lesson import LessonScreen
from ui.screens.menu import MenuScreen
from ui.theme import apply_theme
from ui.window import GameWindow

RECALL_TOPIC = '''+++
id = "guides.recall"
title = "Recall only"
track = "guides"
+++

::: recall id=one
Why do we tokenize first?
> Because the parser can then work with whole words.
:::
'''


@pytest.fixture
def pack(tmp_path):
    guides = tmp_path / "guides"
    guides.mkdir()
    (guides / "Guide.md").write_text(GUIDE, encoding="utf-8")
    pack = tmp_path / "pack"
    import_guides(Config([guides]), pack)
    return pack


@pytest.fixture
def game(qtbot, tmp_path, pack):
    apply_theme(QApplication.instance())
    dirs = lambda: (*cfg.PACK_DIRS, pack)  # noqa: E731  (a function: hot reload calls it again)
    window = GameWindow(load_bank(dirs()), Progress.load(tmp_path / "progress.json"), pack_dirs=dirs)
    qtbot.addWidget(window)
    window.reset(MenuScreen(window))
    with qtbot.waitExposed(window):
        window.show()
    window.activateWindow()
    return window


def test_recall_card_reveal_and_grade(game, qtbot, pack):
    path = pack / "topics" / "recall.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(RECALL_TOPIC, encoding="utf-8")
    game.reload_content()
    lesson = LessonScreen(game, game.bank.topics["guides.recall"])
    game.push(lesson)
    assert lesson.reveal_button.isVisible() and not lesson.answer.isVisible()
    qtbot.mouseClick(lesson.reveal_button, Qt.LeftButton)
    assert "whole words" in lesson.feedback.text()
    assert lesson.knew_button.isVisible() and lesson.again_button.isVisible()
    qtbot.mouseClick(lesson.knew_button, Qt.LeftButton)
    assert lesson.score.first_try == 1 and lesson.next_button.isEnabled()


def test_hot_reload_after_a_file_changes(game, qtbot, pack):
    path = pack / "topics" / "recall.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    game.reload_content()                                    # now the topics folder is watched
    path.write_text(RECALL_TOPIC, encoding="utf-8")
    qtbot.waitUntil(lambda: "guides.recall" in game.bank.topics, timeout=5000)
```

**AFTER:** `tests/test_guide_screens.py` contains exactly the block above.

**Explanation:** `isVisible()` is true only for a widget that is shown and whose window is shown; the `game` fixture shows the window, as in Chapter 10.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `81 passed`. The hot-reload test takes about half a second (300 ms of debounce).
**Actual:** Not run on your machine. The reference build at this stage passed 81 tests.

### 6. Expected behavior and debugging

- **The hot-reload test times out:** `directoryChanged` is not connected (a *new* file is reported only as a folder change), or `_watch()` does not add the `topics/` folder.
- **Every keystroke-save reloads several times:** `_changed` calls `reload()` directly instead of `timer.start()`.
- **It works once, then never again after saving in your editor:** `_watch()` is not called in `reload()`.
- **`QFileSystemWatcher::removePaths: list is empty` in the console:** `removePaths` is called with an empty list.
- **The status bar never appears:** `set_bank` is not connected, or the signal was declared inside `__init__` (signals must be class attributes).
- **A recall card can be skipped with Enter:** *Continue* is enabled in `_show_question`, or *Show answer* lacks `setAutoDefault(True)`.
- **A preview lesson appears as completed in Learning mode:** Step 25.17 is missing.

### 7. Checkpoint

- **Taught:** Watching files with `QFileSystemWatcher`, including the "file replaced on save" problem; debouncing with a restarted single-shot timer; signals that carry Python objects; status-bar messages; passing a function instead of a value; extending an existing screen with a new flow without touching the others; `qtbot.waitUntil`.
- **Implemented:** Not yet: Steps 25.1–25.18 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 81 tests.
- **Pending:** Chapter 26 builds Pack Studio, where you accept and reject drafts.
