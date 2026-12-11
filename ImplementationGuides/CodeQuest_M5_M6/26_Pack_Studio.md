# CHAPTER 26: Pack Studio

## LESSON 26: A review screen: list, preview, accept, reject, play, edit, import

**Behavior:**

- The main menu has a new mode, **Pack Studio**, directly below Guide mode.
- Pack Studio lists every draft of the guide pack (Chapter 24): first the topic drafts, then the typing drafts, each as `mark  kind: name`. The marks are **●** new, **◐** changed since your decision, **✓** accepted, **✗** rejected. A summary line above the list counts each status, and adds the number of content errors in accepted files, if there are any.
- The right side shows a preview of the selected draft. For a topic: its title, status and file name, how many cards of each kind it has, and every question with its first prompt line and first answer. For a typing draft: every typing text in a code block. A draft the topic parser rejects shows the error and the hint to press **E**.
- Keys (and buttons with the same actions):
  - **A** accept: a topic draft is validated first; a broken one is never put into play. The accepted file is copied into the pack, the game reloads at once, and the selection moves to the next draft.
  - **R** reject: removes an accepted copy, marks the draft ✗, moves on.
  - **P** play preview: plays the topic as a normal lesson with `record=False` (Chapter 25). Esc returns to Pack Studio.
  - **E** open in editor: opens the draft file with the program Windows associates with `.md` or `.py`, for example MyCodeEditor. After you save there, Pack Studio shows the draft as ◐ changed when you come back to it.
  - **I** import guides again: runs the import of Chapter 24 with a busy cursor, then reports how many topics, typing texts and errors it wrote.
  - **Esc** back to the menu.
- Without any import yet, the preview says *No drafts yet* and names the configuration file.

**Baseline:** Chapter 25 is done. 81 tests pass.

### 1. From the behavior to the API

Most of this screen uses APIs you already know: `QListWidget` with items that carry data in `Qt.UserRole` and the `currentRowChanged` signal (Chapters 7 and 9), `QTextBrowser.setMarkdown` (Chapter 9), `shortcut()` (Chapter 13), `Counter` (Chapter 6). The three new needs:

- "Open this file in the user's program for it" → Qt's **`QDesktopServices.openUrl(url)`**, the cross-platform way to hand a URL or file to the desktop. It needs a `QUrl`; **`QUrl.fromLocalFile(path)`** builds the `file:` URL from a path, including Windows drive letters and spaces.
- "Show that the program is busy for a second" → an **override cursor**: **`QApplication.setOverrideCursor(Qt.WaitCursor)`**, and afterwards **`restoreOverrideCursor()`**. `QApplication` inherits both from `QGuiApplication`, which is where the documentation lists them.
- "Restore the cursor even if the import raises" → **`try` … `finally`**.
- "Is this content error in a file of the guide pack?" → **`PurePath.parents`**, the sequence of all ancestor folders: `pack_dir in error.path.parents`.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Open with the desktop | `QDesktopServices.openUrl(url)` (`QtGui`) | `True` on success | [openUrl](https://doc.qt.io/qt-5/qdesktopservices.html#openUrl) |
| File path → URL | `QUrl.fromLocalFile(localFile)` (`QtCore`) | `file:///C:/...` | [fromLocalFile](https://doc.qt.io/qt-5/qurl.html#fromLocalFile) |
| Busy cursor | `QApplication.setOverrideCursor(cursor)` | Pushes a cursor for all widgets | [setOverrideCursor](https://doc.qt.io/qt-5/qguiapplication.html#setOverrideCursor) |
| Normal cursor | `QApplication.restoreOverrideCursor()` | Pops it | [restoreOverrideCursor](https://doc.qt.io/qt-5/qguiapplication.html#restoreOverrideCursor) |
| Clean-up that always runs | `try: … finally: …` | | [Defining clean-up actions](https://docs.python.org/3.14/tutorial/errors.html#defining-clean-up-actions) |
| Ancestor folders | `PurePath.parents` | Sequence of paths | [PurePath.parents](https://docs.python.org/3.14/library/pathlib.html#pathlib.PurePath.parents) |
| Status bar text (test) | `QStatusBar.currentMessage()` | The temporary message | [currentMessage](https://doc.qt.io/qt-5/qstatusbar.html#currentMessage) |

**Original declarations**

```text
[static] bool QDesktopServices::openUrl(const QUrl &url)
[static] QUrl QUrl::fromLocalFile(const QString &localFile)
[static] void QGuiApplication::setOverrideCursor(const QCursor &cursor)
[static] void QGuiApplication::restoreOverrideCursor()
PurePath.parents
QString QStatusBar::currentMessage() const
```

**Documentation and use, one by one:**

- **`QDesktopServices.openUrl`** ([docs](https://doc.qt.io/qt-5/qdesktopservices.html#openUrl)): "Opens the given url in the appropriate Web browser for the user's desktop environment, and returns true if successful … If the URL is a reference to a local file (i.e., the URL scheme is "file") then it will be opened with a suitable application instead of a Web browser." It is static: called on the class, no object needed. The game does not wait for the editor; it continues at once.
- **`QUrl.fromLocalFile`** ([docs](https://doc.qt.io/qt-5/qurl.html#fromLocalFile)): "Returns a QUrl representation of localFile, interpreted as a local file. This function accepts paths separated by slashes as well as the native separator for this platform." `str(path)` turns the `Path` into the string it expects. Writing `QUrl("C:\\…")` yourself would make `C:` the URL scheme.
- **`setOverrideCursor`** ([docs](https://doc.qt.io/qt-5/qguiapplication.html#setOverrideCursor)): "Application override cursors are intended for showing the user that the application is in a special state, for example during an operation that might take some time." The cursors are kept on a stack: "setOverrideCursor() pushes the cursor onto the stack, and restoreOverrideCursor() pops the active cursor off the stack." `Qt.WaitCursor` converts to a `QCursor` automatically. **`restoreOverrideCursor`** ([docs](https://doc.qt.io/qt-5/qguiapplication.html#restoreOverrideCursor)): "Undoes the last setOverrideCursor()". Every push needs exactly one pop, or the hourglass stays.
- **`try` / `finally`** ([tutorial](https://docs.python.org/3.14/tutorial/errors.html#defining-clean-up-actions)): "If a finally clause is present, the finally clause will execute as the last task before the try statement completes." If `import_guides` raises (an unreadable `guides.toml`), the cursor is restored and the exception continues to the console.
- **`PurePath.parents`** ([docs](https://docs.python.org/3.14/library/pathlib.html#pathlib.PurePath.parents)): "An immutable sequence providing access to the logical ancestors of the path". `PackError` keeps the file path (Chapter 4), so `pack_dir in error.path.parents` selects the errors of this pack.
- **`currentMessage`** ([docs](https://doc.qt.io/qt-5/qstatusbar.html#currentMessage)): "Returns the temporary message currently shown, or an empty string if there is no such message." The test uses it to see that accepting reloaded the content.

**The screen's state lives in files.** Pack Studio keeps no list of its own. `_fill()` asks `Review` (Chapter 23) for the drafts and their status every time; after a decision or an import it simply fills the list again. So the screen can never disagree with `review.json`, and returning from MyCodeEditor (the screen's `entered()` runs) shows a changed draft at once.

**The item text is for you, the item data is for the code.** Each list item stores the draft's `Path` with `setData(Qt.UserRole, path)`, as the menu stores a `GameMode` (Chapter 7). The text can change (its mark does), the path does not.

### 2. Writing the small example, from the first line

`playground/studio_demo.py` is Pack Studio in 40 lines: a list, a Markdown preview, and **A** to accept.

Import `sys`, then `Qt` and `QTimer` from `QtCore`, `QKeySequence` from `QtGui`, and from `QtWidgets` the application, a horizontal layout, the list and its items, `QShortcut`, the browser and a plain `QWidget`.

`DRAFTS` maps a name to a Markdown preview text.

Create the application, a window, the list and the browser. Put both into a horizontal layout, the browser twice as wide (`addWidget(widget, stretch)`). For every draft, create an item with `●`, store the name with `setData(Qt.UserRole, name)`, and add it.

`show(row)`: for a valid row, read the name from the item data and put its Markdown into the browser.

`accept()`: change the current item's mark to `✓`, using the stored name, not the visible text.

Connect `currentRowChanged` to `show`, create a shortcut **A** for `accept`, select row 0 (which calls `show`), and show the window.

With `--demo`, the program presses **A** itself after 200 ms, prints the item texts and the first preview line after 400 ms, and quits. Without it, try the keys yourself.

### 3. Complete small runnable example

`playground/studio_demo.py`:

```python
"""A list on the left, a Markdown preview on the right, 'A' marks the item as accepted."""
import sys

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QApplication, QHBoxLayout, QListWidget, QListWidgetItem, QShortcut,
                             QTextBrowser, QWidget)

DRAFTS = {"tokens": "## Tokens\n\n- **typed**: Which operator compares identity?",
          "parsing": "## Parsing\n\n- **recall**: Why does recursive descent need one function per rule?"}

app = QApplication(sys.argv)
window = QWidget()
items = QListWidget()
preview = QTextBrowser()
layout = QHBoxLayout(window)
layout.addWidget(items, 1)
layout.addWidget(preview, 2)
for name in DRAFTS:
    item = QListWidgetItem(f"●  {name}")
    item.setData(Qt.UserRole, name)              # the real key, independent of the shown text
    items.addItem(item)


def show(row: int) -> None:
    if row >= 0:
        preview.setMarkdown(DRAFTS[items.item(row).data(Qt.UserRole)])


def accept() -> None:
    item = items.currentItem()
    if item is not None:
        item.setText(f"✓  {item.data(Qt.UserRole)}")


items.currentRowChanged.connect(show)
QShortcut(QKeySequence("A"), window, accept)
items.setCurrentRow(0)
window.resize(600, 300)
window.show()
if "--demo" in sys.argv:                         # press A by code, print, quit
    QTimer.singleShot(200, accept)
    QTimer.singleShot(400, lambda: (print([items.item(r).text() for r in range(items.count())]),
                                    print(preview.toPlainText().splitlines()[0]), app.quit()))
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\studio_demo.py --demo
```

**Expected (and actual, 2026-12-11):**

```text
['✓  tokens', '●  parsing']
Tokens
```

Without `--demo`, the window stays open: Up/Down changes the preview, **A** marks the selected draft.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `QWidget` window | `PackStudioScreen(Screen)` | Pushed by the menu; Esc pops it (Chapter 7) |
| `DRAFTS` dict | `Review.drafts()` and `status()` | Files and `review.json` |
| Name in `UserRole` | The draft's `Path` | |
| `accept()` changes the text | `accept()` validates, `Review.accept`, `_fill`, `reload_content` | Real effect, list rebuilt |
| Fixed Markdown | `_show()`: `describe(topic, status)`, typing texts, or the error | Built from the parsed file |
| `QShortcut` | `shortcut(self, key, slot)` from `ui/screens/base.py` | Works while any child has the focus |
| — | Buttons for every action | For the mouse |
| — | `play`, `open_file`, `run_import` | Section 1 |

**Moving on after a decision.** `_after_decision()` fills the list again and selects `currentRow() + 1`. `_fill` clamps the row into the list, so after the last draft the selection stays on it.

**Why accept validates again.** The draft may have been edited in MyCodeEditor since the import. `load_topic` raises `PackError` for a broken file, and `accept()` then returns without copying it. The preview already shows the error.

**`pack_dir` and `config` parameters.** The screen uses `cfg.GUIDE_PACK` and `cfg.GUIDES_CONFIG` by default. Tests pass a pack in `tmp_path`, so they never touch `%APPDATA%`.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 26.1 | CREATE | `ui/screens/pack_studio.py` | `PackStudioScreen`, `describe` | The screen | new |
| 26.2 | INSERT | `settings.py` | `MODES` | The menu entry | existing |
| 26.3 | INSERT | `ui/screens/menu.py` | imports | `PackStudioScreen` | existing |
| 26.4 | INSERT | `ui/screens/menu.py` | `_activate()` | Open it | existing |
| 26.5 | INSERT | `tests/test_guide_screens.py` | imports | `PackStudioScreen` | existing |
| 26.6 | INSERT | `tests/test_guide_screens.py` | end of file | `accept` helper, 2 tests | existing |

**Source baseline:** `settings.py` after Step 24.4, `ui/screens/menu.py` after Step 17.7, `tests/test_guide_screens.py` after Step 25.18.

---

### IMPLEMENTATION STEP 26.1 — Create `ui/screens/pack_studio.py`

**Operation:** CREATE
**File:** `ui/screens/pack_studio.py`
**Where:** New file in `ui/screens/`.
**Why:** The review screen for guide drafts.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── menu.py
        └── pack_studio.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. From your project: `Screen` and `shortcut` (Chapters 7 and 13), `LessonScreen` with `record` (Chapter 25), `load_topic` and `PackError` (Chapter 4), `load_snippet_file` (Chapter 12), `Review` (Chapter 23), `Config` and `import_guides` (Chapter 24).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Docstring and imports: `Counter`, `Path`, `Qt` and `QUrl`, `QDesktopServices`, the widgets (`QApplication` for the cursor), `settings`, and the project names listed above.

`MARK`: status → symbol. Its order is also the order of the summary line.

**`__init__(game, pack_dir=cfg.GUIDE_PACK, config=cfg.GUIDES_CONFIG)`**: create the `Review` for the pack and remember the configuration path. Widgets: a heading, a dim summary label, the list, the browser (external links open in the web browser) and a dim key hint. Layout: list and browser side by side (2 : 3), a row of five buttons built from `(text, slot)` pairs in a loop, and everything in a vertical layout, the list row stretching. Then the five shortcuts in a loop, and `currentRowChanged` to `_show`.

`entered()`: fill the list, keeping the current row, and give the list the focus. It runs when the screen is pushed and every time it comes back to the top (after a preview, after a reload).

**`_fill(row)`**: clear the list. For each draft: its status, counted; `topic` or `typing` from the suffix; an item with mark, kind and file stem, and the path as data. Filter `game.bank.errors` to this pack. Write the summary: one `mark status count` part per status, plus the error count. Then select the clamped row, or, if there are no drafts, write the *No drafts yet* text.

`current()`: the path of the selected item, or `None`.

**`_show(row)`**: for no selection, clear the preview. Build the status line. A typing draft: load its texts and show each in a `python` code block. A topic draft: load it; on `PackError`, show the error; otherwise show `describe(topic, status)`.

**Actions.** `accept()`: validate a topic draft, then `review.accept` and `_after_decision`. `reject()`: `review.reject` and `_after_decision`. `_after_decision()`: refill at the next row, then `game.reload_content()`. `play()`: load the topic and push a `LessonScreen` with `record=False`. `open_file()`: the `openUrl` call from section 1. `run_import()`: the import between `setOverrideCursor` and `restoreOverrideCursor` in `try`/`finally`; refill from the top; put the result in front of the summary; reload.

**`describe(topic, status)`** (a module function, so it can be used without a screen): count the kinds (the question kind for questions, the card kind for explain and example cards). Title, status, counts, then one list line per question with its first prompt line and first answer.

**CODE TO ADD (complete new file):**

````python
"""Pack Studio: review the drafts the guide importer wrote. Accepting puts a draft into play."""
from collections import Counter
from pathlib import Path

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                             QTextBrowser, QVBoxLayout)

import settings as cfg
from core.pack_markdown import PackError, load_topic
from core.question import Topic
from core.typing_texts import load_snippet_file
from importers.drafts import Review
from importers.guide_import import Config, import_guides
from ui.screens.base import Screen, shortcut
from ui.screens.lesson import LessonScreen

MARK = {"new": "●", "changed": "◐", "accepted": "✓", "rejected": "✗"}


class PackStudioScreen(Screen):
    def __init__(self, game, pack_dir: Path = cfg.GUIDE_PACK, config: Path = cfg.GUIDES_CONFIG):
        super().__init__(game)
        self.review = Review(pack_dir)
        self.config = config
        heading = QLabel("Pack Studio")
        heading.setObjectName("heading")
        self.summary = QLabel()
        self.summary.setObjectName("dim")
        self.drafts = QListWidget()
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)
        hint = QLabel("A: accept    R: reject    P: play preview    E: open in editor    "
                      "I: import guides again    Esc: back")
        hint.setObjectName("dim")

        lists = QHBoxLayout()
        lists.addWidget(self.drafts, 2)
        lists.addWidget(self.preview, 3)
        buttons = QHBoxLayout()
        actions = (("Accept", self.accept), ("Reject", self.reject), ("Play preview", self.play),
                   ("Open in editor", self.open_file), ("Import guides", self.run_import))
        for text, slot in actions:
            button = QPushButton(text)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(10)
        layout.addWidget(heading)
        layout.addWidget(self.summary)
        layout.addLayout(lists, 1)
        layout.addLayout(buttons)
        layout.addWidget(hint)

        for key, slot in (("A", self.accept), ("R", self.reject), ("P", self.play),
                          ("E", self.open_file), ("I", self.run_import)):
            shortcut(self, key, slot)
        self.drafts.currentRowChanged.connect(self._show)

    def entered(self) -> None:
        self._fill(self.drafts.currentRow())
        self.drafts.setFocus()

    # --- the list ------------------------------------------------------------------
    def _fill(self, row: int) -> None:
        self.drafts.clear()
        counts = Counter()
        for path in self.review.drafts():
            status = self.review.status(path)
            counts[status] += 1
            kind = "typing" if path.suffix == ".py" else "topic"
            item = QListWidgetItem(f"{MARK[status]}  {kind}: {path.stem}")
            item.setData(Qt.UserRole, path)
            self.drafts.addItem(item)
        errors = [e for e in self.game.bank.errors if self.review.pack_dir in e.path.parents]
        self.summary.setText(
            "    ".join(f"{MARK[s]} {s} {counts[s]}" for s in MARK)
            + (f"    ·    {len(errors)} errors in accepted files" if errors else ""))
        if self.drafts.count():
            self.drafts.setCurrentRow(max(0, min(row, self.drafts.count() - 1)))
        else:
            self.preview.setMarkdown("No drafts yet. Press **I** to import your guides "
                                     f"(sources in `{self.config}`).")

    def current(self) -> Path | None:
        item = self.drafts.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _show(self, row: int) -> None:
        path = self.current()
        if row < 0 or path is None:
            self.preview.clear()
            return
        status = f"*Status: {self.review.status(path)}*  ·  `{path.name}`"
        if path.suffix == ".py":
            snippets = load_snippet_file(path)
            parts = [f"## Typing texts: {len(snippets)}", status]
            parts += [f"```python\n{text}\n```" for text in snippets]
            self.preview.setMarkdown("\n\n".join(parts))
            return
        try:
            topic = load_topic(path)
        except PackError as exc:
            self.preview.setMarkdown(f"## Error\n\n{status}\n\n`{exc}`\n\nPress **E** to fix it.")
            return
        self.preview.setMarkdown(describe(topic, status))

    # --- actions -------------------------------------------------------------------
    def accept(self) -> None:
        path = self.current()
        if path is None:
            return
        if path.suffix == ".md":
            try:
                load_topic(path)
            except PackError:
                return                                # never put a broken file into play
        self.review.accept(path)
        self._after_decision()

    def reject(self) -> None:
        if self.current() is not None:
            self.review.reject(self.current())
            self._after_decision()

    def _after_decision(self) -> None:
        self._fill(self.drafts.currentRow() + 1)
        self.game.reload_content()

    def play(self) -> None:
        path = self.current()
        if path is not None and path.suffix == ".md":
            try:
                topic = load_topic(path)
            except PackError:
                return
            self.game.push(LessonScreen(self.game, topic, record=False))

    def open_file(self) -> None:
        if self.current() is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current())))

    def run_import(self) -> None:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            report = import_guides(Config.load(self.config), self.review.pack_dir)
        finally:
            QApplication.restoreOverrideCursor()
        self._fill(0)
        done = (f"Imported {report.drafts} topics and {report.snippets} typing texts from "
                f"{report.guides} guides; {len(report.errors)} errors.")
        self.summary.setText(f"{done}    {self.summary.text()}")
        self.game.reload_content()


def describe(topic: Topic, status: str) -> str:
    """A Markdown overview of a draft topic: what the lesson will contain."""
    kinds = Counter(card.question.kind.value if card.question else card.kind for card in topic.cards)
    parts = [f"## {topic.title}", status, "  ·  ".join(f"{kind} {n}" for kind, n in sorted(kinds.items()))]
    for card in topic.cards:
        question = card.question
        if question is None:
            continue
        line = f"- **{question.kind.value}**: {question.prompt.splitlines()[0] if question.prompt else ''}"
        if question.answers:
            line += f" → `{question.answers[0]}`"
        parts.append(line)
    return "\n\n".join(parts)
````

**AFTER:** `ui/screens/pack_studio.py` contains exactly the block above.

**Explanation:** `reload_content()` after a decision is what makes an accepted topic playable at once. Its `set_bank` calls `entered()` on the top screen, which is Pack Studio itself, so the summary line also shows new content errors immediately.

**Verify:** After Step 26.6.

---

### IMPLEMENTATION STEP 26.2 — Add the Pack Studio mode

**Operation:** INSERT
**File:** `settings.py`
**Where:** `MODES`, immediately **AFTER** the `guides` line.
**Source baseline:** `settings.py` after Step 24.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses.", "M6"),
    GameMode("topic", "Topic mode", "One topic. Missed questions return until you know them.", "M7"),
```

**Sources and API choice:** `GameMode` (Chapter 7). No milestone argument: playable now.

**Original method and explanation:** No new API.

**Writing walkthrough:** One `GameMode` line with the key `studio`, the title and a one-line blurb.

**CODE TO INSERT (entire code for this step):**

```python
    GameMode("studio", "Pack Studio", "Review the drafts imported from your guides: accept or reject."),
```

**AFTER (the exact resulting surrounding code):**

```python
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses.", "M6"),
    GameMode("studio", "Pack Studio", "Review the drafts imported from your guides: accept or reject."),
    GameMode("topic", "Topic mode", "One topic. Missed questions return until you know them.", "M7"),
```

**Explanation:** Guide mode is still marked *coming in M6*; Chapter 27 unlocks it.

**Verify:** After Step 26.4.
**Do not change:** The other modes.

---

### IMPLEMENTATION STEP 26.3 — Import `PackStudioScreen` in the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** Module imports, immediately **AFTER** `from ui.screens.base import Screen`.
**Source baseline:** `ui/screens/menu.py` after Step 17.7.

**BEFORE (exact original neighboring lines copied from source):**

```python
from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen
```

**Sources and API choice:** A project import in alphabetical order.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.pack_studio import PackStudioScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen
from ui.screens.pack_studio import PackStudioScreen
from ui.screens.track_select import TrackSelectScreen
```

**Explanation:** `pack_studio` imports `lesson`, not `menu`, so there is no import cycle.

**Verify:** After Step 26.4.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 26.4 — Open Pack Studio from the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** Method `_activate()`, immediately **AFTER** the `arcade` branch.
**Source baseline:** `ui/screens/menu.py` after Step 26.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
```

**Sources and API choice:** `game.push` (Chapter 7).

**Original method and explanation:** No new API.

**Writing walkthrough:** One `elif` for the key `studio` that pushes the screen with its default pack and configuration.

**CODE TO INSERT (entire code for this step):**

```python
        elif mode.key == "studio":
            self.game.push(PackStudioScreen(self.game))
```

**AFTER (the exact resulting surrounding code):**

```python
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
        elif mode.key == "studio":
            self.game.push(PackStudioScreen(self.game))
```

**Explanation:** Without a guide pack the screen shows *No drafts yet*, and **I** creates it.

**Verify:** Run `.\.venv\Scripts\python.exe main.py`, choose **Pack Studio**.
**Expected:** If you ran the import in Step 24.7: 101 drafts (47 topics, then 54 typing drafts), all ●. Select a topic: the preview lists its questions. Press **P**: the lesson starts; Esc returns. Press **A**: the mark becomes ✓, the selection moves on, and the status bar shows *Content reloaded*. Without an import: *No drafts yet*.
**Actual:** Not run on your machine. The reference build was checked with an offscreen screenshot of Pack Studio on a scratch import of your guides.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 26.5 — Import `PackStudioScreen` in the screen tests

**Operation:** INSERT
**File:** `tests/test_guide_screens.py`
**Where:** Imports, immediately **AFTER** `from ui.screens.menu import MenuScreen`.
**Source baseline:** `tests/test_guide_screens.py` after Step 25.18.

**BEFORE (exact original neighboring lines copied from source):**

```python
from ui.screens.lesson import LessonScreen
from ui.screens.menu import MenuScreen
from ui.theme import apply_theme
```

**Sources and API choice:** A project import.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.pack_studio import PackStudioScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from ui.screens.lesson import LessonScreen
from ui.screens.menu import MenuScreen
from ui.screens.pack_studio import PackStudioScreen
from ui.theme import apply_theme
```

**Explanation:** Used by the helper and the tests of Step 26.6.

**Verify:** After Step 26.6.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 26.6 — Test accepting and previewing

**Operation:** INSERT
**File:** `tests/test_guide_screens.py`
**Where:** End of the file, **AFTER** `test_hot_reload_after_a_file_changes`.
**Source baseline:** `tests/test_guide_screens.py` after Step 26.5.

**BEFORE (exact original neighboring lines copied from source):**

```python
    game.reload_content()                                    # now the topics folder is watched
    path.write_text(RECALL_TOPIC, encoding="utf-8")
    qtbot.waitUntil(lambda: "guides.recall" in game.bank.topics, timeout=5000)
```

**Sources and API choice:** `qtbot.keyClick` (Chapter 10) sends **A** and **P** to the list, so the shortcuts are tested as you use them. `currentMessage()` from section 1.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

`accept(game, qtbot, pack, kind)` is a helper, not a test (its name does not start with `test_`), also used in Chapter 27: open Pack Studio on the test pack, find the first row whose text contains `topic:` or `typing:`, select it, press **A**, return the screen.

`test_accepting_a_draft_puts_it_into_play`: the topic is not in the bank before; after accepting, it is, without any wait (the reload ran at once), the first row starts with `✓  topic:`, and the status bar shows *Content reloaded*.

`test_preview_records_nothing`: open Pack Studio, press **P** on the first draft (a topic), and check that the new top screen is a `LessonScreen` with `record` false.

**CODE TO INSERT (entire code for this step):**

```python


def accept(game, qtbot, pack, kind: str) -> PackStudioScreen:
    """Open Pack Studio and accept the first draft of this kind ("topic" or "typing")."""
    studio = PackStudioScreen(game, pack)
    game.push(studio)
    row = next(r for r in range(studio.drafts.count()) if f"{kind}:" in studio.drafts.item(r).text())
    studio.drafts.setCurrentRow(row)
    qtbot.keyClick(studio.drafts, Qt.Key_A)
    return studio


def test_accepting_a_draft_puts_it_into_play(game, qtbot, pack):
    assert "guides.tokens" not in game.bank.topics           # drafts are not in play
    studio = accept(game, qtbot, pack, "topic")
    assert "guides.tokens" in game.bank.topics               # accepted and reloaded at once
    assert studio.drafts.item(0).text().startswith("✓  topic:")
    assert "Content reloaded" in game.statusBar().currentMessage()


def test_preview_records_nothing(game, qtbot, pack):
    studio = PackStudioScreen(game, pack)
    game.push(studio)
    qtbot.keyClick(studio.drafts, Qt.Key_P)
    preview = game.screens[-1]
    assert isinstance(preview, LessonScreen) and preview.record is False
```

**AFTER (the exact resulting surrounding code):**

```python
    game.reload_content()                                    # now the topics folder is watched
    path.write_text(RECALL_TOPIC, encoding="utf-8")
    qtbot.waitUntil(lambda: "guides.recall" in game.bank.topics, timeout=5000)


def accept(game, qtbot, pack, kind: str) -> PackStudioScreen:
    """Open Pack Studio and accept the first draft of this kind ("topic" or "typing")."""
    studio = PackStudioScreen(game, pack)
    game.push(studio)
    row = next(r for r in range(studio.drafts.count()) if f"{kind}:" in studio.drafts.item(r).text())
    studio.drafts.setCurrentRow(row)
    qtbot.keyClick(studio.drafts, Qt.Key_A)
    return studio


def test_accepting_a_draft_puts_it_into_play(game, qtbot, pack):
    assert "guides.tokens" not in game.bank.topics           # drafts are not in play
    studio = accept(game, qtbot, pack, "topic")
    assert "guides.tokens" in game.bank.topics               # accepted and reloaded at once
    assert studio.drafts.item(0).text().startswith("✓  topic:")
    assert "Content reloaded" in game.statusBar().currentMessage()


def test_preview_records_nothing(game, qtbot, pack):
    studio = PackStudioScreen(game, pack)
    game.push(studio)
    qtbot.keyClick(studio.drafts, Qt.Key_P)
    preview = game.screens[-1]
    assert isinstance(preview, LessonScreen) and preview.record is False
```

**Explanation:** The sample guide gives one topic draft and one typing draft (Chapter 24), so row 0 is the topic.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `83 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 83 tests.

### 6. Expected behavior and debugging

- **A does nothing:** the shortcut context is wrong (`shortcut()` sets `Qt.WidgetWithChildrenShortcut`, Chapter 13), or the selected draft is invalid, which `accept()` refuses silently; the preview shows the error.
- **After A the topic is not playable until restart:** `_after_decision` does not call `game.reload_content()`, or the window was created without `pack_dirs` (Chapter 25).
- **The cursor stays an hourglass after a failed import:** `restoreOverrideCursor()` is not in `finally`.
- **E opens the browser or nothing:** the URL was built with `QUrl(str(path))` instead of `QUrl.fromLocalFile`, or no program is associated with `.md`. Associate one in Windows (*Open with → Choose another app → Always*).
- **A preview lesson changed your statistics:** it was pushed without `record=False`.
- **The list jumps to the top after every decision:** `_fill` is called with 0 instead of the next row.

### 7. Checkpoint

- **Taught:** Opening files with the desktop's program; building file URLs; override cursors as a stack; `try`/`finally` for clean-up; a screen whose state is always read from files; keeping display text and item data apart.
- **Implemented:** Not yet: Steps 26.1–26.6 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 83 tests, and an offscreen screenshot of Pack Studio on your imported guides was inspected.
- **Pending:** Chapter 27 unlocks Guide mode, adds the *My guides* typing mode, keeps long guide code out of the Arcade, and closes M5 + M6.
