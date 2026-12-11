# CHAPTER 27: Guide mode, guide typing, the Arcade filter, and the M5 + M6 checkpoint

## LESSON 27: Giving the guide content its own places in the game

**Behavior:**

- **Guide mode** is unlocked in the main menu. It lists the accepted topics of the `guides` track in file-name order, which keeps the topics of one guide together in the guide's order. A ✓ marks a completed lesson. Below the list, the selected topic's cards are counted by kind (for example *9 cards: 2 blank, 1 diff …*). Enter starts the lesson; it records progress like any lesson. Without accepted topics, the screen explains how to get some.
- **Learning mode** no longer shows the *My guides* track: your guides have their own mode, and the core tracks stay the course they were.
- **Typing** gets a mode **My guides**: one function or class from the typing texts of your accepted guide drafts (`bank.guide_snippets`, Chapter 24), start to end, like *Snippet*.
- **Arcade** keeps questions that do not work as falling panels out of its pool: recall questions (nothing to type) and questions with code of 12 or more lines (the panel would cover half the field). On your imported guides, 90 of 156 guide questions remain; all 40 core questions remain.

**Baseline:** Chapter 26 is done. 83 tests pass.

### 1. From the behavior to the API

No new library API in this chapter. Everything is composition of what you built:

- "List one track's topics in file order" → `Bank.topics_of(track_id)` (Chapter 6).
- "Mark finished lessons" → `Progress.is_complete(topic_id)` (Chapter 5).
- "Count card kinds" → `Counter`, as in `describe()` (Chapter 26).
- "Start on Enter" → `QListWidget.itemActivated` (Chapter 9).
- "Refresh when coming back or after a reload" → `entered()` (Chapters 7 and 25).
- "A typing mode with another text source" → one more field on the frozen `TypingMode` dataclass (Chapter 14), with a default so the existing modes do not change.
- "Leave some questions out of the Arcade" → a predicate function and a list comprehension in `arcade_questions` (Chapter 17).

The design question of this chapter is **where** a decision belongs:

| Decision | Where | Why there |
|---|---|---|
| Which track is the guides track | `cfg.GUIDE_TRACK` (Chapter 24) | One name, used by Guide mode and Learning mode |
| Which texts a typing mode uses | `TypingMode.source` | Data, like `time_limit`; the screen only reads it |
| Which questions suit the Arcade | `fits_arcade()` in `arena.py` | An Arcade rule; the bank stays neutral |

### 2. Writing the small example, from the first line

The small example of this chapter is the filter rule, because it is the only part with a decision in it. `playground/arcade_filter_demo.py` applies it to four questions.

Import `dataclass`, and define a tiny `Q` with a `kind` string and `code`. `MAX_CODE_LINES = 12`.

`fits(question)`: not a recall question, and fewer than 12 line breaks in the code. `str.count("\n")` counts line breaks; a 12-line block has 11.

Make four questions: a typed one without code, a blank with 11 lines, a blank with 13 lines, and a recall question. Print each kind, its line count and the result.

### 3. Complete small runnable example

`playground/arcade_filter_demo.py`:

```python
"""Which questions suit the Arcade: no recall cards, no long code."""
from dataclasses import dataclass

MAX_CODE_LINES = 12


@dataclass
class Q:
    kind: str
    code: str = ""


def fits(question: Q) -> bool:
    return question.kind != "recall" and question.code.count("\n") < MAX_CODE_LINES


questions = [Q("typed"), Q("blank", "x = 1\n" * 10 + "y = 2"), Q("blank", "x = 1\n" * 12 + "y = 2"), Q("recall")]
for question in questions:
    lines = question.code.count("\n") + 1
    print(f"{question.kind:<7} lines {lines:<3} {fits(question)}")
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\arcade_filter_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
typed   lines 1   True
blank   lines 11  True
blank   lines 13  False
recall  lines 1   False
```

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `Q` dataclass | `Question` (Chapter 2) | `kind` is a `Kind`, compared with `is` |
| `fits` | `fits_arcade()` in `ui/screens/arena.py` | Used by `arcade_questions` |
| — | `GuideSelectScreen` | New screen |
| — | `TypingMode.source`, mode `guides`, `TypingScreen.restart` | Guide texts |
| — | `TrackSelectScreen` skips the guides track | |

**`arcade_questions` with the filter.** First the playable questions, then the unlocked ones among them. Free play (no lesson completed yet) also uses only playable questions:

```text
playable = every question that fits_arcade
unlocked = playable questions of completed topics
→ (unlocked, False) if there are any, else (playable, True)
```

**Why Guide mode is its own screen and not the track screen.** Learning mode shows tracks on the left and topics on the right. With one track, the left list would be a single line. A plain list with a kind count says more about a guide topic, whose cards are generated.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 27.1 | CREATE | `ui/screens/guide_select.py` | `GuideSelectScreen` | Guide mode | new |
| 27.2 | REPLACE | `settings.py` | `MODES`, guides line | Unlock it | existing |
| 27.3 | INSERT | `settings.py` | `TypingMode` | `source` field | existing |
| 27.4 | INSERT | `settings.py` | `TYPING_MODES` | *My guides* | existing |
| 27.5 | INSERT | `ui/screens/menu.py` | imports | `GuideSelectScreen` | existing |
| 27.6 | INSERT | `ui/screens/menu.py` | `_activate()` | Open it | existing |
| 27.7 | INSERT | `ui/screens/track_select.py` | imports | `settings` | existing |
| 27.8 | INSERT | `ui/screens/track_select.py` | `__init__`, track loop | Skip the guides track | existing |
| 27.9 | REPLACE | `ui/screens/typing_run.py` | `restart()` | Texts by source | existing |
| 27.10 | INSERT | `ui/screens/arena.py` | imports | `Kind` | existing |
| 27.11 | INSERT | `ui/screens/arena.py` | constants | `MAX_CODE_LINES` | existing |
| 27.12 | REPLACE | `ui/screens/arena.py` | `arcade_questions()` | `fits_arcade` and the filter | existing |
| 27.13 | INSERT | `tests/test_guide_screens.py` | imports | `GuideSelectScreen` | existing |
| 27.14 | INSERT | `tests/test_guide_screens.py` | imports | `TypingScreen` | existing |
| 27.15 | INSERT | `tests/test_guide_screens.py` | end of file | 3 tests | existing |

**Source baseline:** `settings.py` after Step 26.2, `ui/screens/menu.py` after Step 26.4, `ui/screens/track_select.py` after Step 9.2, `ui/screens/typing_run.py` after Step 14.7, `ui/screens/arena.py` after Step 17.3, `tests/test_guide_screens.py` after Step 26.6.

---

### IMPLEMENTATION STEP 27.1 — Create `ui/screens/guide_select.py`

**Operation:** CREATE
**File:** `ui/screens/guide_select.py`
**Where:** New file in `ui/screens/`.
**Why:** Guide mode's topic list.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── guide_select.py   <-- CREATE
        └── lesson.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. The layout follows `TrackSelectScreen` (Chapter 9).

**Original method and explanation:** No new API.

**Writing walkthrough:**

Docstring and imports: `Counter`, `Qt`, the list widgets and labels, `settings`, `Screen`, `LessonScreen`.

`__init__`: a heading, the topic list, a dim word-wrapped detail label and a key hint, in a vertical layout with the list stretching. Connect `currentRowChanged` to `_show_detail` and `itemActivated` to `_start`. The list is **not** filled here: `entered()` does that, and it runs when the screen is pushed.

`entered()`: remember the current row (at least 0), clear the list, and add one item per topic of `cfg.GUIDE_TRACK`: a ✓ or four spaces (so titles line up), the title, and the topic id as data. Select the remembered row clamped to the list, or explain how to get topics. Focus the list.

`_show_detail(row)`: for a valid row, look up the topic by its id and write the card count and the kinds.

`_start(item)`: push a `LessonScreen` for the item's topic.

**CODE TO ADD (complete new file):**

```python
"""Guide mode: your implementation guides as courses, one topic per guide chapter."""
from collections import Counter

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout

import settings as cfg
from ui.screens.base import Screen
from ui.screens.lesson import LessonScreen


class GuideSelectScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        heading = QLabel("Guide mode")
        heading.setObjectName("heading")
        self.topics = QListWidget()
        self.detail = QLabel()
        self.detail.setObjectName("dim")
        self.detail.setWordWrap(True)
        hint = QLabel("Enter: start    Esc: back")
        hint.setObjectName("dim")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 40, 60, 30)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(self.topics, 1)
        layout.addWidget(self.detail)
        layout.addWidget(hint)
        self.topics.currentRowChanged.connect(self._show_detail)
        self.topics.itemActivated.connect(self._start)

    def entered(self) -> None:
        """Refill every time: new accepted drafts and finished lessons show up at once."""
        row = max(self.topics.currentRow(), 0)
        self.topics.clear()
        for topic in self.game.bank.topics_of(cfg.GUIDE_TRACK):    # file-name order
            mark = "✓ " if self.game.progress.is_complete(topic.id) else "    "
            item = QListWidgetItem(mark + topic.title)
            item.setData(Qt.UserRole, topic.id)
            self.topics.addItem(item)
        if self.topics.count():
            self.topics.setCurrentRow(min(row, self.topics.count() - 1))
        else:
            self.detail.setText("No guide topics yet. Run  python -m tools.import_guides  and accept "
                                "drafts in Pack Studio.")
        self.topics.setFocus()

    def _show_detail(self, row: int) -> None:
        if row < 0:
            return
        topic = self.game.bank.topics[self.topics.item(row).data(Qt.UserRole)]
        kinds = Counter(card.question.kind.value if card.question else card.kind for card in topic.cards)
        self.detail.setText(f"{len(topic.cards)} cards: "
                            + ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items())))

    def _start(self, item: QListWidgetItem) -> None:
        self.game.push(LessonScreen(self.game, self.game.bank.topics[item.data(Qt.UserRole)]))
```

**AFTER:** `ui/screens/guide_select.py` contains exactly the block above.

**Explanation:** The item stores the topic **id**, not the `Topic` object. After a hot reload the bank holds new `Topic` objects; looking them up by id always finds the current one.

**Verify:** After Step 27.15.

---

### IMPLEMENTATION STEP 27.2 — Unlock Guide mode

**Operation:** REPLACE
**File:** `settings.py`
**Where:** `MODES`, the `guides` line.
**Source baseline:** `settings.py` after Step 26.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses.", "M6"),
    GameMode("studio", "Pack Studio", "Review the drafts imported from your guides: accept or reject."),
```

**Sources and API choice:** `GameMode.milestone` (Chapter 7): empty means playable.

**Original method and explanation:** No new API.

**Writing walkthrough:** Remove the `"M6"` argument.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses."),
```

**AFTER (the exact resulting surrounding code):**

```python
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses."),
    GameMode("studio", "Pack Studio", "Review the drafts imported from your guides: accept or reject."),
```

**Explanation:** The menu item is now enabled and loses its *(coming in M6)* suffix.

**Verify:** After Step 27.6.
**Do not change:** The other modes.

---

### IMPLEMENTATION STEP 27.3 — Add `TypingMode.source`

**Operation:** INSERT
**File:** `settings.py`
**Where:** Class `TypingMode`, immediately **AFTER** the `time_limit` field.
**Source baseline:** `settings.py` after Step 27.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
    blurb: str
    time_limit: int | None = None   # seconds; None = until the text ends


TYPING_MODES = (
```

**Sources and API choice:** A dataclass field with a default (Chapter 2). Fields with defaults must come after fields without; `time_limit` already has one, so `source` goes after it.

**Original method and explanation:** No new API.

**Writing walkthrough:** One field `source: str = "core"` with a comment naming the other value.

**CODE TO INSERT (entire code for this step):**

```python
    source: str = "core"            # "guides": texts from your accepted guide drafts
```

**AFTER (the exact resulting surrounding code):**

```python
    blurb: str
    time_limit: int | None = None   # seconds; None = until the text ends
    source: str = "core"            # "guides": texts from your accepted guide drafts


TYPING_MODES = (
```

**Explanation:** The five existing modes pass no `source` and keep `"core"`.

**Verify:** After Step 27.9.
**Do not change:** The other fields.

---

### IMPLEMENTATION STEP 27.4 — Add the *My guides* typing mode

**Operation:** INSERT
**File:** `settings.py`
**Where:** `TYPING_MODES`, immediately **AFTER** the `snippet` line.
**Source baseline:** `settings.py` after Step 27.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
    TypingMode("time120", "Time 120 s", "Code against the clock: two minutes.", 120),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
)
```

**Sources and API choice:** A keyword argument skips `time_limit` (left `None`: until the text ends).

**Original method and explanation:** No new API.

**Writing walkthrough:** Key `guides`, title *My guides*, a blurb, and `source="guides"`.

**CODE TO INSERT (entire code for this step):**

```python
    TypingMode("guides", "My guides", "One function or class from your accepted guides.", source="guides"),
```

**AFTER (the exact resulting surrounding code):**

```python
    TypingMode("time120", "Time 120 s", "Code against the clock: two minutes.", 120),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
    TypingMode("guides", "My guides", "One function or class from your accepted guides.", source="guides"),
)
```

**Explanation:** The typing menu (Chapter 14) lists `TYPING_MODES`, so the mode appears there without further changes. Its best scores are stored under its key, `guides`, like every typing mode.

**Verify:** After Step 27.9.
**Do not change:** The other modes.

---

### IMPLEMENTATION STEP 27.5 — Import `GuideSelectScreen` in the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** Module imports, immediately **AFTER** `from ui.screens.base import Screen`.
**Source baseline:** `ui/screens/menu.py` after Step 26.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
from ui.screens.base import Screen
from ui.screens.pack_studio import PackStudioScreen
from ui.screens.track_select import TrackSelectScreen
```

**Sources and API choice:** A project import in alphabetical order.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.guide_select import GuideSelectScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from ui.screens.base import Screen
from ui.screens.guide_select import GuideSelectScreen
from ui.screens.pack_studio import PackStudioScreen
from ui.screens.track_select import TrackSelectScreen
```

**Explanation:** Used in Step 27.6.

**Verify:** After Step 27.6.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 27.6 — Open Guide mode from the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** Method `_activate()`, immediately **AFTER** the `arcade` branch and **BEFORE** the `studio` branch.
**Source baseline:** `ui/screens/menu.py` after Step 27.5.

**BEFORE (exact original neighboring lines copied from source):**

```python
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
        elif mode.key == "studio":
            self.game.push(PackStudioScreen(self.game))
```

**Sources and API choice:** `game.push` (Chapter 7).

**Original method and explanation:** No new API.

**Writing walkthrough:** One `elif` for the key `guides`, in the same order as `MODES`.

**CODE TO INSERT (entire code for this step):**

```python
        elif mode.key == "guides":
            self.game.push(GuideSelectScreen(self.game))
```

**AFTER (the exact resulting surrounding code):**

```python
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
        elif mode.key == "guides":
            self.game.push(GuideSelectScreen(self.game))
        elif mode.key == "studio":
            self.game.push(PackStudioScreen(self.game))
```

**Explanation:** `push` makes the new screen the top screen, and the window then calls its `entered()` (Chapter 7), which fills the list.

**Verify:** After Step 27.15.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 27.7 — Import `settings` in the track screen

**Operation:** INSERT
**File:** `ui/screens/track_select.py`
**Where:** Module imports, immediately **BEFORE** `from ui.screens.base import Screen`.
**Source baseline:** `ui/screens/track_select.py` after Step 9.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from ui.screens.base import Screen
```

**Sources and API choice:** The same `import settings as cfg` as in the other screens.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line, first in the project import group (`settings` sorts before `ui`).

**CODE TO INSERT (entire code for this step):**

```python
import settings as cfg
```

**AFTER (the exact resulting surrounding code):**

```python
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

import settings as cfg
from ui.screens.base import Screen
```

**Explanation:** Used in Step 27.8.

**Verify:** After Step 27.8.
**Do not change:** The Qt imports.

---

### IMPLEMENTATION STEP 27.8 — Skip the guides track in Learning mode

**Operation:** INSERT
**File:** `ui/screens/track_select.py`
**Where:** `TrackSelectScreen.__init__`, inside `for track in game.bank.sorted_tracks():`, as the first lines of the loop body.
**Source baseline:** `ui/screens/track_select.py` after Step 27.7.

**BEFORE (exact original neighboring lines copied from source):**

```python
        for track in game.bank.sorted_tracks():
            item = QListWidgetItem(track.title)
            item.setData(Qt.UserRole, track.id)
```

**Sources and API choice:** `continue` skips to the next loop round.

**Original method and explanation:** No new API.

**Writing walkthrough:** If the track's id is the guides track, `continue`, with a comment why.

**CODE TO INSERT (entire code for this step):**

```python
            if track.id == cfg.GUIDE_TRACK:
                continue                     # your guides have their own mode
```

**AFTER (the exact resulting surrounding code):**

```python
        for track in game.bank.sorted_tracks():
            if track.id == cfg.GUIDE_TRACK:
                continue                     # your guides have their own mode
            item = QListWidgetItem(track.title)
            item.setData(Qt.UserRole, track.id)
```

**Explanation:** Guide topics still count everywhere else: their completed lessons unlock their questions for the Arcade, and their statistics are in your progress.

**Verify:** After Step 27.15.
**Do not change:** The rest of `__init__`.

---

### IMPLEMENTATION STEP 27.9 — Choose the typing texts by the mode's source

**Operation:** REPLACE
**File:** `ui/screens/typing_run.py`
**Where:** Method `restart()`, the `if self.mode.time_limit: … else: …` block at its start.
**Source baseline:** `ui/screens/typing_run.py` after Step 14.7.

**BEFORE (exact original neighboring lines copied from source):**

```python
    def restart(self) -> None:
        if self.mode.time_limit:
            text = time_text(self.game.bank.snippets, self.rng)
        else:
            text = snippet_text(self.game.bank.snippets, self.rng)
        self.session = TypingSession(text)
```

**Sources and API choice:** A conditional expression, as in Step 24.3.

**Original method and explanation:** No new API.

**Writing walkthrough:** Read the bank once, choose `snippets` by `self.mode.source`, and pass it to both text functions.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        bank = self.game.bank
        snippets = bank.guide_snippets if self.mode.source == "guides" else bank.snippets
        if self.mode.time_limit:
            text = time_text(snippets, self.rng)
        else:
            text = snippet_text(snippets, self.rng)
```

**AFTER (the exact resulting surrounding code):**

```python
    def restart(self) -> None:
        bank = self.game.bank
        snippets = bank.guide_snippets if self.mode.source == "guides" else bank.snippets
        if self.mode.time_limit:
            text = time_text(snippets, self.rng)
        else:
            text = snippet_text(snippets, self.rng)
        self.session = TypingSession(text)
```

**Explanation:** `restart()` reads `game.bank` each time, so after a hot reload the next run uses the new texts. With no accepted guide texts the list is empty; `snippet_text` then returns its fallback text, as for an empty core pack (Chapter 12).

**Verify:** After Step 27.15.
**Do not change:** The rest of `restart()`.

---

### IMPLEMENTATION STEP 27.10 — Import `Kind` in the arena screen

**Operation:** INSERT
**File:** `ui/screens/arena.py`
**Where:** Module imports, immediately **AFTER** `from core.arcade import …`.
**Source baseline:** `ui/screens/arena.py` after Step 17.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
from core.arcade import FIELD_HEIGHT, ArcadeRun, Event, Hit
from ui.arena.effects import Effects
```

**Sources and API choice:** `Kind` from Chapter 2.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from core.question import Kind
```

**AFTER (the exact resulting surrounding code):**

```python
from core.arcade import FIELD_HEIGHT, ArcadeRun, Event, Hit
from core.question import Kind
from ui.arena.effects import Effects
```

**Explanation:** Used in Step 27.12.

**Verify:** After Step 27.12.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 27.11 — Add `MAX_CODE_LINES`

**Operation:** INSERT
**File:** `ui/screens/arena.py`
**Where:** Module constants, immediately **AFTER** `CANNON = …`.
**Source baseline:** `ui/screens/arena.py` after Step 27.10.

**BEFORE (exact original neighboring lines copied from source):**

```python
SCENE_HEIGHT = FIELD_HEIGHT + 60      # the field, the floor line and the cannon
CANNON = QPointF(SCENE_WIDTH / 2, FIELD_HEIGHT + 30)


class ArenaView(QGraphicsView):
```

**Sources and API choice:** A module constant.

**Original method and explanation:** No new API.

**Writing walkthrough:** The limit, with the reason as a comment.

**CODE TO INSERT (entire code for this step):**

```python
MAX_CODE_LINES = 12                  # a longer panel would cover half the field
```

**AFTER (the exact resulting surrounding code):**

```python
SCENE_HEIGHT = FIELD_HEIGHT + 60      # the field, the floor line and the cannon
CANNON = QPointF(SCENE_WIDTH / 2, FIELD_HEIGHT + 30)
MAX_CODE_LINES = 12                  # a longer panel would cover half the field


class ArenaView(QGraphicsView):
```

**Explanation:** The core pack's longest code has fewer lines, so all 40 core questions stay playable.

**Verify:** After Step 27.12.
**Do not change:** The other constants.

---

### IMPLEMENTATION STEP 27.12 — Filter the Arcade questions

**Operation:** REPLACE
**File:** `ui/screens/arena.py`
**Where:** Function `arcade_questions()` (module level, before `class ArenaScreen`), the whole function. The class line is shown only to mark the end.
**Source baseline:** `ui/screens/arena.py` after Step 27.11.

**BEFORE (exact original neighboring lines copied from source):**

```python
def arcade_questions(bank, progress) -> tuple[list, bool]:
    """Questions of finished lessons. Free play (every question) until one lesson is done."""
    unlocked = [q for q in bank.questions.values() if progress.is_complete(q.topic)]
    return (unlocked, False) if unlocked else (list(bank.questions.values()), True)


class ArenaScreen(Screen):
```

**Sources and API choice:** The rule from the small example.

**Original method and explanation:** No new API.

**Writing walkthrough:** Above `arcade_questions`, write `fits_arcade(question)` with a docstring. In `arcade_questions`, build `playable` first, take `unlocked` from it, and return `playable` for free play.

**CODE TO REPLACE WITH (entire code for this step):**

```python
def fits_arcade(question) -> bool:
    """Short questions with one answer to type or pick; no recall cards or long code."""
    return question.kind is not Kind.RECALL and question.code.count("\n") < MAX_CODE_LINES


def arcade_questions(bank, progress) -> tuple[list, bool]:
    """Questions of finished lessons. Free play (every question) until one lesson is done."""
    playable = [q for q in bank.questions.values() if fits_arcade(q)]
    unlocked = [q for q in playable if progress.is_complete(q.topic)]
    return (unlocked, False) if unlocked else (playable, True)
```

**AFTER (the exact resulting surrounding code):**

```python
def fits_arcade(question) -> bool:
    """Short questions with one answer to type or pick; no recall cards or long code."""
    return question.kind is not Kind.RECALL and question.code.count("\n") < MAX_CODE_LINES


def arcade_questions(bank, progress) -> tuple[list, bool]:
    """Questions of finished lessons. Free play (every question) until one lesson is done."""
    playable = [q for q in bank.questions.values() if fits_arcade(q)]
    unlocked = [q for q in playable if progress.is_complete(q.topic)]
    return (unlocked, False) if unlocked else (playable, True)


class ArenaScreen(Screen):
```

**Explanation:** A question without code has `code == ""`, which has 0 line breaks. The Arcade tests of Chapter 18 still pass: they use core questions, which all fit.

**Verify:** After Step 27.15.
**Do not change:** `ArenaScreen`.

---

### IMPLEMENTATION STEP 27.13 — Import `GuideSelectScreen` in the screen tests

**Operation:** INSERT
**File:** `tests/test_guide_screens.py`
**Where:** Imports, immediately **AFTER** `from tests.guide_sample import GUIDE`.
**Source baseline:** `tests/test_guide_screens.py` after Step 26.6.

**BEFORE (exact original neighboring lines copied from source):**

```python
from tests.guide_sample import GUIDE
from ui.screens.lesson import LessonScreen
```

**Sources and API choice:** A project import in alphabetical order.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.guide_select import GuideSelectScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from tests.guide_sample import GUIDE
from ui.screens.guide_select import GuideSelectScreen
from ui.screens.lesson import LessonScreen
```

**Explanation:** Used by the first test of Step 27.15.

**Verify:** After Step 27.15.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 27.14 — Import `TypingScreen` in the screen tests

**Operation:** INSERT
**File:** `tests/test_guide_screens.py`
**Where:** Imports, immediately **AFTER** `from ui.screens.pack_studio import PackStudioScreen`.
**Source baseline:** `tests/test_guide_screens.py` after Step 27.13.

**BEFORE (exact original neighboring lines copied from source):**

```python
from ui.screens.pack_studio import PackStudioScreen
from ui.theme import apply_theme
```

**Sources and API choice:** A project import in alphabetical order.

**Original method and explanation:** No new API.

**Writing walkthrough:** One import line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.typing_run import TypingScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from ui.screens.pack_studio import PackStudioScreen
from ui.screens.typing_run import TypingScreen
from ui.theme import apply_theme
```

**Explanation:** Used by the last test of Step 27.15.

**Verify:** After Step 27.15.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 27.15 — Test Guide mode, Learning mode and *My guides*

**Operation:** INSERT
**File:** `tests/test_guide_screens.py`
**Where:** End of the file, **AFTER** `test_preview_records_nothing`.
**Source baseline:** `tests/test_guide_screens.py` after Step 27.14.

**BEFORE (exact original neighboring lines copied from source):**

```python
    qtbot.keyClick(studio.drafts, Qt.Key_P)
    preview = game.screens[-1]
    assert isinstance(preview, LessonScreen) and preview.record is False
```

**Sources and API choice:** As in Chapter 26. `getattr(obj, name, default)` reads the key of a menu item's data, which is `None` for *Quit* ([getattr](https://docs.python.org/3.14/library/functions.html#getattr)).

**Original method and explanation:**

```text
getattr(object, name, default)
```

Returns the attribute `name` of `object`, or `default` if it does not exist.

**Writing walkthrough:**

`test_guide_mode_lists_and_starts_accepted_topics`: accept the topic draft, pop Pack Studio, and go through the real menu: collect the keys of all menu items, select the `guides` row and press Enter. The top screen is a `GuideSelectScreen` with one topic. Enter on it starts the lesson of `guides.tokens`.

`test_learning_mode_hides_the_guide_track`: press Enter on the menu's first row (Learning mode) and check that no track is titled *My guides*. The test pack's `pack.toml` declares that track, so without Step 27.8 it would be there.

`test_my_guides_typing_mode_uses_guide_texts`: accept the typing draft. The bank now has guide texts, and the first is not a core text. Find the mode with `source == "guides"`, open a `TypingScreen` for it, and check that the session's text is a guide text.

**CODE TO INSERT (entire code for this step):**

```python


def test_guide_mode_lists_and_starts_accepted_topics(game, qtbot, pack):
    accept(game, qtbot, pack, "topic")
    game.pop()                                               # back to the main menu
    menu = game.screens[-1]
    keys = [getattr(menu.modes.item(row).data(Qt.UserRole), "key", None) for row in range(menu.modes.count())]
    menu.modes.setCurrentRow(keys.index("guides"))
    qtbot.keyClick(menu.modes, Qt.Key_Return)
    screen = game.screens[-1]
    assert isinstance(screen, GuideSelectScreen)
    assert screen.topics.count() == 1
    qtbot.keyClick(screen.topics, Qt.Key_Return)
    lesson = game.screens[-1]
    assert isinstance(lesson, LessonScreen) and lesson.topic.id == "guides.tokens"


def test_learning_mode_hides_the_guide_track(game, qtbot):
    qtbot.keyClick(game.screens[-1].modes, Qt.Key_Return)    # row 0: Learning mode
    tracks = game.screens[-1].tracks
    titles = [tracks.item(row).text() for row in range(tracks.count())]
    assert "My guides" not in titles


def test_my_guides_typing_mode_uses_guide_texts(game, qtbot, pack):
    accept(game, qtbot, pack, "typing")
    assert game.bank.guide_snippets and game.bank.guide_snippets[0] not in game.bank.snippets
    mode = next(mode for mode in cfg.TYPING_MODES if mode.source == "guides")
    screen = TypingScreen(game, mode)
    game.push(screen)
    assert screen.session.target in game.bank.guide_snippets
```

**AFTER (the exact resulting surrounding code):**

```python
    qtbot.keyClick(studio.drafts, Qt.Key_P)
    preview = game.screens[-1]
    assert isinstance(preview, LessonScreen) and preview.record is False


def test_guide_mode_lists_and_starts_accepted_topics(game, qtbot, pack):
    accept(game, qtbot, pack, "topic")
    game.pop()                                               # back to the main menu
    menu = game.screens[-1]
    keys = [getattr(menu.modes.item(row).data(Qt.UserRole), "key", None) for row in range(menu.modes.count())]
    menu.modes.setCurrentRow(keys.index("guides"))
    qtbot.keyClick(menu.modes, Qt.Key_Return)
    screen = game.screens[-1]
    assert isinstance(screen, GuideSelectScreen)
    assert screen.topics.count() == 1
    qtbot.keyClick(screen.topics, Qt.Key_Return)
    lesson = game.screens[-1]
    assert isinstance(lesson, LessonScreen) and lesson.topic.id == "guides.tokens"


def test_learning_mode_hides_the_guide_track(game, qtbot):
    qtbot.keyClick(game.screens[-1].modes, Qt.Key_Return)    # row 0: Learning mode
    tracks = game.screens[-1].tracks
    titles = [tracks.item(row).text() for row in range(tracks.count())]
    assert "My guides" not in titles


def test_my_guides_typing_mode_uses_guide_texts(game, qtbot, pack):
    accept(game, qtbot, pack, "typing")
    assert game.bank.guide_snippets and game.bank.guide_snippets[0] not in game.bank.snippets
    mode = next(mode for mode in cfg.TYPING_MODES if mode.source == "guides")
    screen = TypingScreen(game, mode)
    game.push(screen)
    assert screen.session.target in game.bank.guide_snippets
```

**Explanation:** The first test goes through the menu instead of creating `GuideSelectScreen` directly, so it also proves Steps 27.2, 27.5 and 27.6: a locked menu item would not react to Enter.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe -m ruff check --select E,F,W,B --line-length 110 .
```

**Expected:** `86 passed`, and `All checks passed!`.
**Actual:** Not run on your machine. The reference build passed 86 tests and the ruff check.

### 6. Expected behavior and debugging

- **Guide mode is still greyed out:** the `"M6"` argument is still in `MODES`.
- **Guide mode is empty although you accepted topics:** the accepted files are not in `%APPDATA%\CodeQuest\packs\editor-guides\topics`, or the game was started without `pack_dirs` (Chapter 25) and before the first import; restart once.
- **Topics of different guides are mixed:** the list was sorted by title instead of using `topics_of` (file-name order).
- ***My guides* shows a core text:** `restart()` still reads `bank.snippets`.
- **The Arcade shows a recall prompt with nothing to type:** `arcade_questions` does not use `fits_arcade`.
- **Learning mode still shows *My guides*:** the comparison uses the title instead of `track.id`.

### 7. Running M5 + M6 on your own guides

Do these steps in order. Steps 2 and 3 write to `%APPDATA%\CodeQuest\packs\editor-guides\` (only there).

1. Run the tests and ruff as in Step 27.15.
2. Import:

   ```powershell
   .\.venv\Scripts\python.exe -m tools.import_guides
   ```

   Check the duplicate lines: each must keep the guide you consider best. If not, reorder `priority` in `importers/guides.toml` and run it again.
3. Start the game and open **Pack Studio**:

   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

   Go through the topic drafts. For each one: read the preview, press **P** to play it if in doubt, then **A** or **R**. Press **E** to fix a draft in MyCodeEditor (for example, a recall passage that does not answer its question); after saving, the draft shows ◐, and **A** accepts the fixed version. Then accept the typing drafts you want to type.
4. **Guide mode**: your accepted topics, in guide order. Play one; it appears with ✓ afterwards.
5. **Typing → My guides**: a function or class from your guides.
6. **Arcade**: after completing a guide lesson, its short questions join the pool.
7. Change a guide, run the import again, open Pack Studio: changed drafts show ◐, unchanged decisions are kept.

What to expect from your 33 guides (reference run on a scratch copy, 2026-12-11, all drafts accepted): 53 topics in total (6 core, 47 guide), 196 questions, 0 content errors; 180 typing texts in *My guides*; 90 of the 156 guide questions in the Arcade pool. The first topic in Guide mode is *Topic 21: Authoring tools*.

### 8. Checkpoint: M5 + M6

- **Taught:** Splitting Markdown guides into sections and topics with fence-aware scanning; extracting paragraphs, quizzes, knowledge checks and code; turning OLD/NEW pairs into diff questions with `difflib` and tokens; choosing auto-blanks with `ast` and imported API names; draft files, content hashes and a review store; a TOML configuration with priorities; hot reload with `QFileSystemWatcher` and a debounce timer; a self-graded question kind; a review screen that reads its state from files; giving generated content its own modes.
- **Implemented:** Not yet in your project: Chapters 19–27 are ready to apply.
- **Verified:** Every small example ran with the shown output. The reference build passed 86 tests and the ruff check after Chapter 27, and the staged builds after each chapter passed the expected counts (74, 75, 76, 77, 78, 79, 81, 83, 86). On a scratch copy of your 33 guides, the import wrote 47 valid topic drafts and 54 typing drafts in 1.5 s, and accepting all of them loaded with 0 errors. Offscreen screenshots of Pack Studio, Guide mode and a diff question were inspected.
- **Pending:** Not verified: the import into your real `%APPDATA%` folder, the game on your screen, and opening drafts in MyCodeEditor with **E**. Deferred by the chosen scope: running guide example code during import, documentation questions, and exercises → Workshop (M9). Next milestones: M7 (Topic mode and Exam).

"Implemented" means the files exist in *your* CodeQuest folder; "Verified" means you ran the step's check and saw the expected result.

| Chapter | Taught | Implemented | Verified | Evidence |
|---|---|---|---|---|
| 19 Guide sections and topics | Yes (this guide) | No | No | — |
| 20 Guide content | Yes | No | No | — |
| 21 Diff questions | Yes | No | No | — |
| 22 Auto-blanks | Yes | No | No | — |
| 23 Draft topics and review | Yes | No | No | — |
| 24 Import command | Yes | No | No | — |
| 25 Hot reload and recall | Yes | No | No | — |
| 26 Pack Studio | Yes | No | No | — |
| 27 Guide mode and checkpoint | Yes | No | No | — |
