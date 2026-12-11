# CHAPTER 9: Track selection and the lesson screen

## LESSON 9: Learning mode, card by card, entirely with the keyboard

**Behavior:**

- **Menu → Learning mode** (Enter) opens the track screen: tracks on the left, the topics of the selected track on the right. A finished topic has a ✓. Below the lists: the number of questions and "recommended first: …" if a required topic is not finished yet. Enter on a track jumps to its topics; Enter on a topic starts the lesson. Esc or **Back** returns to the menu.
- The **lesson** shows one card at a time with a progress bar and `n / total`:
  - *explain*: Markdown text; Enter continues.
  - *example*: "**Example.** …" plus the code; Enter continues.
  - *question*: the prompt, code if any (blanks boxed, the active one green), and either the `>>>` answer field or the numbered choice buttons.
- **Right answer:** "✓ Correct! +N XP", the explanation and documentation links, then **Continue** gets the focus, so Enter goes on. In a multi-blank question each right blank fills in, and the next one becomes active.
- **Wrong answer:** "✗ Not quite …" in red, a **Show answer** button appears, and the field keeps the wrong text selected (or the wrong button turns red).
- **Show answer:** fills in the solution, marks the question revealed (0 XP), and shows the explanation.
- **End:** a summary with XP and counts. Progress is saved. **Back to topics** returns, and the topic now has its ✓.

**Baseline:** Chapters 1–8 are done. The menu's `_activate` handles only Quit.

### 1. From the behavior to the API

"Formatted text from Markdown" → Qt 5.14 added Markdown support: **`QTextEdit.setMarkdown`** (inherited by `QTextBrowser`) and **`Qt.MarkdownText`** for `QLabel`. Search *qt markdown qlabel* or *QTextEdit markdown*. "Clickable documentation links" → `QTextBrowser.setOpenExternalLinks(True)` and `QLabel.setOpenExternalLinks(True)` open them in the browser. "Enter presses Continue" → `QPushButton.setAutoDefault(True)`. "A thin progress line" → `QProgressBar` with its text hidden.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Markdown in the big text area | `QTextBrowser.setMarkdown(text)` | Replaces the content | [QTextEdit::markdown](https://doc.qt.io/qt-5/qtextedit.html#markdown-prop) (Qt 5.14+) |
| Links open in the browser | `setOpenExternalLinks(True)` | For `QTextBrowser` and `QLabel` | [QTextBrowser](https://doc.qt.io/qt-5/qtextbrowser.html#openExternalLinks-prop), [QLabel](https://doc.qt.io/qt-5/qlabel.html#openExternalLinks-prop) |
| Markdown in the feedback label | `QLabel.setTextFormat(Qt.MarkdownText)` | | [textFormat](https://doc.qt.io/qt-5/qlabel.html#textFormat-prop), [Qt::TextFormat](https://doc.qt.io/qt-5/qt.html#TextFormat-enum) |
| Progress | `QProgressBar.setRange(0, n)`, `setValue(i)`, `setTextVisible(False)` | | [setRange](https://doc.qt.io/qt-5/qprogressbar.html#setRange), [textVisible](https://doc.qt.io/qt-5/qprogressbar.html#textVisible-prop) |
| Enter on a focused button | `QPushButton.setAutoDefault(True)` | | [autoDefault](https://doc.qt.io/qt-5/qpushbutton.html#autoDefault-prop) |
| Push buttons to the right | `QBoxLayout.addStretch(1)` | Elastic empty space | [addStretch](https://doc.qt.io/qt-5/qboxlayout.html#addStretch) |
| Nest layouts | `QBoxLayout.addLayout(layout, stretch)` | | [addLayout](https://doc.qt.io/qt-5/qboxlayout.html#addLayout) |
| Show / hide parts | `QWidget.show()`, `hide()`, `setEnabled()` | Layouts close the gap of hidden widgets | [show](https://doc.qt.io/qt-5/qwidget.html#show), [hide](https://doc.qt.io/qt-5/qwidget.html#hide), [enabled](https://doc.qt.io/qt-5/qwidget.html#enabled-prop) |

**Original declarations: Markdown**

```text
markdown : QString                 (QTextEdit; access function: void setMarkdown(const QString &markdown))
Qt::MarkdownText  3  "The text string is interpreted as Markdown-formatted text."
                     "This enum value was added in Qt 5.14."
void QLabel::setTextFormat(Qt::TextFormat)
```

**Documentation:** [QTextEdit::markdown](https://doc.qt.io/qt-5/qtextedit.html#markdown-prop) (the property section; there is no separate `#setMarkdown` anchor on that page), [Qt::TextFormat](https://doc.qt.io/qt-5/qt.html#TextFormat-enum).
**Use case:** Explain cards, prompts and the summary go through `self.text.setMarkdown(...)`. Feedback with bold text, inline code and links goes through a `QLabel` in Markdown mode.
**Parameters:** `markdown` is the Markdown text. Tables, lists, bold, inline code and links are supported, which is what the topic files use.
**Effects:** It replaces the whole document. Your PyQt5 links against Qt 5.15.2, so both APIs are available.

**Original declaration: `autoDefault`**

```text
autoDefault : bool        bool autoDefault() const / void setAutoDefault(bool)
```

**Documentation:** [autoDefault](https://doc.qt.io/qt-5/qpushbutton.html#autoDefault-prop): "This property's default is true for buttons that have a QDialog parent; otherwise it defaults to false."
**Use case:** After a question, the lesson focuses **Continue**, and the player presses Enter.
**Effect, measured:** Outside a dialog, a focused `QPushButton` with `autoDefault` **false** ignores Return. With `autoDefault` **true** it clicks. This was checked on 2026-12-09 with PyQt 5.15.11 by sending `Qt.Key_Return` to a focused button with each setting: `False` → no click, `True` → click. Space clicks in both cases.

### 2. Writing the small example, from the first line

`playground/feedback_demo.py` contains the three mechanisms the lesson uses most: a line edit that submits, a label coloured by a dynamic property, and a Continue button that receives the focus and reacts to Enter.

Import `sys` and the five widget classes. Create the application and give it a two-rule style sheet: `QLabel[state="right"]` green, `QLabel[state="wrong"]` red.

Build the window: a `QWidget` with a `QVBoxLayout`, a `QLineEdit`, a feedback `QLabel` with an instruction, and a `QPushButton("Continue")`. Turn autoDefault on and **disable** the button; it is enabled only after a right answer. Add the three widgets.

Define `check()`, the slot. It compares the stripped text with `"42"`, sets the label text, sets the dynamic property `state`, and repolishes the label so the colour changes. If the answer is right, it enables the button and focuses it. Connect `returnPressed` to `check`, and the button's `clicked` to `app.quit`. Show the window and run.

### 3. Complete small runnable example

`playground/feedback_demo.py`:

```python
import sys

from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

app = QApplication(sys.argv)
app.setStyleSheet('QLabel[state="right"] { color: green; } QLabel[state="wrong"] { color: red; }')

window = QWidget()
box = QVBoxLayout(window)
edit = QLineEdit()
feedback = QLabel("Type 42 and press Enter")
next_button = QPushButton("Continue")
next_button.setAutoDefault(True)
next_button.setEnabled(False)
for widget in (edit, feedback, next_button):
    box.addWidget(widget)


def check() -> None:
    right = edit.text().strip() == "42"
    feedback.setText("Correct! Press Enter to continue." if right else "Try again.")
    feedback.setProperty("state", "right" if right else "wrong")
    feedback.style().unpolish(feedback)
    feedback.style().polish(feedback)
    if right:
        next_button.setEnabled(True)
        next_button.setFocus()


edit.returnPressed.connect(check)
next_button.clicked.connect(app.quit)
window.show()
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\feedback_demo.py
```

**Expected:** Type `7` and Enter → red "Try again." Type `42` and Enter → green text, and the focus moves to Continue. Enter again → the window closes.
**Actual:** On 2026-12-09 it started offscreen and ran without errors until stopped after 4 s. The interaction itself was not clicked through by a person. The Enter-on-Continue part is the autoDefault check described above.

**Trace of "42, Enter, Enter":** Enter in the line edit → `returnPressed` → `check()` → property set and repolished (green) → button enabled and focused. Second Enter → the focused auto-default button receives the key and clicks → `clicked` → `app.quit()` → `exec_()` returns 0 → `sys.exit(0)`.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `check()` with one fixed answer | `LessonScreen._submit(given)` → `core.checker.is_correct` | Works for every kind; counts mistakes |
| One line edit | `AnswerInput` **or** `ChoiceBar` | Both signals go to the same `_submit` |
| — | `CodeView` | Redrawn after every solved blank |
| `feedback` label | `self.feedback` with Markdown | `_say(text, state)` wraps text + property + repolish |
| `next_button` | the same | Also "Back to topics" on the summary |
| — | `Score`, `Progress` | Booked and saved after every question |

**The lesson as a small state machine.** All state lives in a few attributes, and every method only moves between these states:

```text
index: -1 ──_next()──► 0 … len(cards)-1 ──_next()──► len(cards) (summary) ──_next()──► back()
                         │
          card.question is None ──► _show_card()           (Continue enabled)
          card.question         ──► _show_question()       (Continue disabled, finished = False)
                                        │  _submit(given) wrong ──► mistakes += 1, Show answer visible
                                        │  _submit(given) right ──► _accept()
                                        │       blank/line with more blanks: step += 1, redraw
                                        │       otherwise ─────────────────► _complete(revealed=False)
                                        └─ _reveal() ──────────────────────► _complete(revealed=True)
                                                         _complete: finished = True, Continue enabled
```

`self.question` is `None` while an explain or example card (or the summary) is on screen. `_submit` returns immediately in that state, and it also returns when `finished` is already true. A late `chosen` signal from an `animateClick` can therefore never book a question twice.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 9.1 | CREATE | `ui/screens/lesson.py` | `LessonScreen` | Learning mode | new |
| 9.2 | CREATE | `ui/screens/track_select.py` | `TrackSelectScreen` | Track and topic choice; imports 9.1 | new |
| 9.3 | INSERT | `ui/screens/menu.py` | import block | Make `TrackSelectScreen` available | existing (Step 7.4) |
| 9.4 | INSERT | `ui/screens/menu.py` | `MenuScreen._activate` | Learning mode starts | existing (Step 7.4) |

The lesson comes first, because the track screen imports it.

**Source baseline:** Chapters 1–8. `ui/screens/menu.py` exactly as created in Step 7.4.

---

### IMPLEMENTATION STEP 9.1 — Create `ui/screens/lesson.py`

**Operation:** CREATE
**File:** `ui/screens/lesson.py`
**Where:** New file in `ui/screens/`.
**Why:** It is Learning mode itself.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── menu.py
        └── lesson.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Everything in section 1, the widgets of Chapter 8, `is_correct`/`solution` (Chapter 3), `Score` (Chapter 5), `Progress` through `self.game.progress` (Chapter 5) and `repolish` (Chapter 7).

**Original method and explanation:**

```text
void QProgressBar::setRange(int minimum, int maximum)
textVisible : bool                    (setTextVisible)
void QBoxLayout::addLayout(QLayout *layout, int stretch = 0)
void QBoxLayout::addStretch(int stretch = 0)
```

`setRange(0, len(cards))` with `setValue(index)` makes the bar fill as you move through the cards. `setTextVisible(False)` hides the "37%" text. `addLayout` nests the top row and the button row inside the main column. `addStretch(1)` before the buttons pushes them to the right edge.

**Writing walkthrough:** Imports: `Qt`; the six widget and layout classes; `is_correct` and `solution`; `Card`, `Kind`, `Question` and `Topic`; `Score`; `Screen`; `repolish`; and the three widgets.

**`__init__(self, game, topic)`.** Call `super().__init__(game)`. Store the topic, a list of its cards, `index = -1` (before the first card), and a new `Score`. Then the per-question state, with comments: `question`, `step` (the current blank), `solved` (blank → shown answer), `mistakes` and `finished`.

Create the widgets in screen order. `heading` and `counter` form the top row. Then the progress bar with range and hidden text, and the text browser with external links. Then `CodeView`, `AnswerInput` and `ChoiceBar`. Then the feedback label: word wrap, Markdown, external links. Then the two buttons, with autoDefault on for Continue.

Lay them out: a top `QHBoxLayout` with the heading stretching; a button `QHBoxLayout` with a stretch first; the main `QVBoxLayout(self)` with margins and spacing; the text browser gets stretch 1, so it takes the free height.

Connect four signals: `submitted` and `chosen` both to `_submit`; Show answer to `_reveal`; Continue to `_next`. Finally call `self._next()` to show the first card. The screen is then ready before it is pushed.

**`_next()`.** Increase `index`. Past the summary → `back()`. Exactly at the end → `_show_summary()`. Otherwise update the bar and the counter, clear the feedback, hide Show answer, and dispatch to `_show_card` or `_show_question`.

**`_show_card(card)`.** No question, so hide both answer widgets. An example shows a fixed Markdown line plus the code; an explain card shows its Markdown and hides the code view. Enable and focus Continue.

**`_show_question(question)`.** Reset the per-question state in two tuple assignments. Show the prompt; output questions may have none, so fall back to "What does this print?". Disable Continue. Show the code if there is any. Then either fill and show the choice bar, or reset and show the answer field, and focus whichever is visible.

**`_refresh_code()`.** For blank and line questions, ask the template for the display text and spans with the solved answers, and pass the active blank, `None` once finished so all boxes turn yellow. Other questions show their code as is.

**`_submit(given)`.** Guard first (no question, finished, or empty input). If `is_correct(question, given, step)`, go to `_accept`. Otherwise count the mistake, show the red message with the count, show Show answer, and mark the wrong button or select the wrong text.

**`_accept(given)`.** Mark a right choice green. For blank and line questions, store the stripped answer for this blank and advance `step`. If blanks remain, redraw the code, reset the field, say which blank was solved and **return**. Otherwise complete.

**`_reveal()`.** Fill all remaining blanks with their solutions (for other kinds the loop range is empty), mark the right choice green, and complete as revealed.

**`_complete(revealed)`.** Set `finished`. Book the score and keep the earned points. Record the answer in the progress (correct only if first try and not revealed), and save. Redraw the code with all blanks filled. Lock both inputs and hide Show answer. Build the feedback head for the three cases, then append the explanation and one Markdown link per docs URL, and show it green or red. Enable and focus Continue.

**`_show_summary()`.** Book the lesson in the progress and save, remembering whether saving worked. Clear `question`, fill the bar, set the counter to "done", and hide the question widgets. Build the Markdown summary, adding a warning if the save failed. Rename Continue to "Back to topics" and focus it. The next `_next()` then goes past the end and calls `back()`.

**`_say(text, state)`.** Text, property, repolish, in one place.

**CODE TO ADD (complete new file):**

```python
"""Learning mode, step 2: one topic, one card at a time."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout

from core.checker import is_correct, solution
from core.question import Card, Kind, Question, Topic
from core.score import Score
from ui.screens.base import Screen
from ui.theme import repolish
from ui.widgets.answer_input import AnswerInput
from ui.widgets.choice_bar import ChoiceBar
from ui.widgets.code_view import CodeView


class LessonScreen(Screen):
    def __init__(self, game, topic: Topic):
        super().__init__(game)
        self.topic = topic
        self.cards = list(topic.cards)
        self.index = -1
        self.score = Score()
        # State of the question on screen
        self.question: Question | None = None
        self.step = 0                      # current blank
        self.solved: dict[int, str] = {}   # blank -> answer shown in the code
        self.mistakes = 0
        self.finished = False

        heading = QLabel(topic.title)
        heading.setObjectName("heading")
        self.counter = QLabel()
        self.counter.setObjectName("dim")
        self.bar = QProgressBar()
        self.bar.setRange(0, len(self.cards))
        self.bar.setTextVisible(False)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.code = CodeView()
        self.answer = AnswerInput()
        self.choices = ChoiceBar()
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.MarkdownText)
        self.feedback.setOpenExternalLinks(True)
        self.reveal_button = QPushButton("Show answer")
        self.next_button = QPushButton("Continue")
        self.next_button.setAutoDefault(True)  # Enter clicks it while it has focus

        top = QHBoxLayout()
        top.addWidget(heading, 1)
        top.addWidget(self.counter)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.reveal_button)
        buttons.addWidget(self.next_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.setSpacing(10)
        layout.addLayout(top)
        layout.addWidget(self.bar)
        layout.addWidget(self.text, 1)
        layout.addWidget(self.code)
        layout.addWidget(self.answer)
        layout.addWidget(self.choices)
        layout.addWidget(self.feedback)
        layout.addLayout(buttons)

        self.answer.submitted.connect(self._submit)
        self.choices.chosen.connect(self._submit)
        self.reveal_button.clicked.connect(self._reveal)
        self.next_button.clicked.connect(self._next)
        self._next()

    # --- moving through the cards ------------------------------------------
    def _next(self) -> None:
        self.index += 1
        if self.index > len(self.cards):   # the summary was on screen
            self.back()
            return
        if self.index == len(self.cards):
            self._show_summary()
            return
        card = self.cards[self.index]
        self.bar.setValue(self.index)
        self.counter.setText(f"{self.index + 1} / {len(self.cards)}")
        self._say("", "")
        self.reveal_button.hide()
        if card.question is None:
            self._show_card(card)
        else:
            self._show_question(card.question)

    def _show_card(self, card: Card) -> None:
        self.question = None
        self.answer.hide()
        self.choices.hide()
        if card.kind == "example":
            self.text.setMarkdown("**Example.** Read it line by line, then continue.")
            self.code.show_code(card.text)
            self.code.show()
        else:
            self.text.setMarkdown(card.text)
            self.code.hide()
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _show_question(self, question: Question) -> None:
        self.question, self.step, self.solved = question, 0, {}
        self.mistakes, self.finished = 0, False
        self.text.setMarkdown(question.prompt or "What does this print?")
        self.next_button.setEnabled(False)
        if question.code:
            self._refresh_code()
            self.code.show()
        else:
            self.code.hide()
        if question.kind is Kind.CHOICE:
            self.answer.hide()
            self.choices.set_choices(question.choices)
            self.choices.show()
            self.choices.setFocus()
        else:
            self.choices.hide()
            self.answer.reset()
            self.answer.show()
            self.answer.setFocus()

    def _refresh_code(self) -> None:
        question = self.question
        if question.kind in (Kind.BLANK, Kind.LINE):
            text, spans = question.template.display(self.solved)
            self.code.show_code(text, spans, None if self.finished else self.step)
        else:
            self.code.show_code(question.code)

    # --- answering ---------------------------------------------------------
    def _submit(self, given: str) -> None:
        if self.question is None or self.finished or not given.strip():
            return
        if is_correct(self.question, given, self.step):
            self._accept(given)
            return
        self.mistakes += 1
        self._say(f"✗ Not quite. Try again, or press **Show answer**. ({self.mistakes} wrong)", "wrong")
        self.reveal_button.show()
        if self.question.kind is Kind.CHOICE:
            self.choices.mark(given, "wrong")
        else:
            self.answer.retry()

    def _accept(self, given: str) -> None:
        question = self.question
        if question.kind is Kind.CHOICE:
            self.choices.mark(given, "right")
        if question.kind in (Kind.BLANK, Kind.LINE):
            self.solved[self.step] = given.strip()
            self.step += 1
            if self.step < question.steps:
                self._refresh_code()
                self.answer.reset()
                self._say(f"✓ Blank {self.step} of {question.steps}. Next one.", "right")
                return
        self._complete(revealed=False)

    def _reveal(self) -> None:
        question = self.question
        for index in range(self.step, question.steps):
            self.solved[index] = solution(question, index)
        if question.kind is Kind.CHOICE:
            self.choices.mark(solution(question), "right")
        self._complete(revealed=True)

    def _complete(self, revealed: bool) -> None:
        question = self.question
        self.finished = True
        earned = self.score.add(question, self.mistakes, revealed)
        self.game.progress.record(question.id, correct=not revealed and self.mistakes == 0)
        self.game.progress.save()
        if question.code:
            self._refresh_code()
        self.answer.lock()
        self.choices.lock()
        self.reveal_button.hide()
        if not revealed:
            head = f"✓ **Correct!** +{earned} XP"
        elif question.kind in (Kind.BLANK, Kind.LINE):
            head = "**Solution** is filled in above."
        else:
            head = f"**Answer:** `{solution(question)}`"
        parts = [head]
        if question.explanation:
            parts.append(question.explanation)
        parts += [f"[{url}]({url})" for url in question.docs]
        self._say("\n\n".join(parts), "wrong" if revealed else "right")
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _show_summary(self) -> None:
        score, progress = self.score, self.game.progress
        progress.complete_lesson(self.topic.id, score.points)
        saved = progress.save()
        self.question = None
        self.bar.setValue(len(self.cards))
        self.counter.setText("done")
        for widget in (self.code, self.answer, self.choices, self.reveal_button):
            widget.hide()
        text = (f"## Lesson complete\n\n**+{score.points} XP**\n\n"
                f"- {score.first_try} of {score.total} questions right on the first try\n"
                f"- {score.solved} right after a mistake\n"
                f"- {score.revealed} revealed")
        if not saved:
            text += "\n\n**Your progress could not be saved.**"
        self.text.setMarkdown(text)
        self._say("", "")
        self.next_button.setText("Back to topics")
        self.next_button.setEnabled(True)
        self.next_button.setFocus()

    def _say(self, text: str, state: str) -> None:
        self.feedback.setText(text)
        self.feedback.setProperty("state", state)
        repolish(self.feedback)
```

**AFTER:** `ui/screens/lesson.py` contains exactly the block above.

**Explanation:** `progress.save()` runs after **every** question, not only at the end. If the game is closed in the middle of a lesson, the per-question statistics are kept; the lesson's XP is booked only when it is finished. The `"✓"` and `"✗"` characters are ordinary Unicode in a UTF-8 source file.

**Verify:** After Step 9.4. See section 6.
**Expected:** A whole lesson can be played.
**Actual:** Not run on your machine. In the reference build the UI tests of Chapter 10 played `python.strings` completely by keyboard and passed. Rendered screenshots of a blank question (after the first blank), the solved state with explanation and link, and a wrong choice matched the behavior list.
**Common failure:** After a right answer, Enter does nothing. `next_button.setFocus()` is missing, or autoDefault is off.

---

### IMPLEMENTATION STEP 9.2 — Create `ui/screens/track_select.py`

**Operation:** CREATE
**File:** `ui/screens/track_select.py`
**Where:** New file in `ui/screens/`.
**Why:** It is the step between the menu and a lesson.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── lesson.py
        └── track_select.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QListWidget` with `currentRowChanged`, `itemActivated` and `UserRole` from Chapter 7. [QListWidget::clear](https://doc.qt.io/qt-5/qlistwidget.html#clear), [count](https://doc.qt.io/qt-5/qlistwidget.html#count-prop), [item](https://doc.qt.io/qt-5/qlistwidget.html#item). [QBoxLayout::addWidget](https://doc.qt.io/qt-5/qboxlayout.html#addWidget) with an alignment (`Qt.AlignRight`, [AlignmentFlag](https://doc.qt.io/qt-5/qt.html#AlignmentFlag-enum)) for the Back button.

**Original method and explanation:**

```text
[slot] void QListWidget::clear()
QListWidgetItem *QListWidget::item(int row) const
```

`clear()` removes and deletes all items, and it emits `currentRowChanged(-1)`. That is why `_show_detail` handles `row < 0`.

**Writing walkthrough:** Imports: `Qt`, the six widget and layout classes, `Screen` and `LessonScreen`.

In `__init__`: the heading; two lists; the detail label (dim, wrapping); a Back button whose `clicked` goes straight to `self.back`. The tracks list gets stretch 1 and the topics list stretch 2, so topic titles have room. Fill the tracks list in track order, storing each track **id** in `UserRole`. A string id is enough here; the bank looks up the rest.

Connect the signals. Track row change → `_fill_topics`. Enter on a track → focus the topics list; the lambda's `_item` parameter takes the item that `itemActivated` sends. Topic row change → `_show_detail`. Enter on a topic → `_start`. Then `setCurrentRow(0)` on the tracks, which fills the topics through the signal.

`entered()` runs on push **and** when a lesson pops. Refill the topics of the current track, so a newly finished topic shows its ✓, and focus the topics list.

`_fill_topics(row)` remembers the topic row, clears, returns for `-1`, and adds one item per topic with a ✓ or four spaces (keeping titles aligned). It then restores the row, clamped to the new count.

`_show_detail(row)` handles `-1`, then shows the question count plus the titles of unfinished required topics. A required id without a topic (only possible with content errors) is shown as the raw id.

`_start(item)` looks up the topic and pushes a new `LessonScreen`.

**CODE TO ADD (complete new file):**

```python
"""Learning mode, step 1: pick a track on the left and a topic on the right."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from ui.screens.base import Screen
from ui.screens.lesson import LessonScreen


class TrackSelectScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        heading = QLabel("Learning mode")
        heading.setObjectName("heading")
        self.tracks = QListWidget()
        self.topics = QListWidget()
        self.detail = QLabel()
        self.detail.setObjectName("dim")
        self.detail.setWordWrap(True)
        back = QPushButton("Back (Esc)")
        back.clicked.connect(self.back)

        lists = QHBoxLayout()
        lists.addWidget(self.tracks, 1)
        lists.addWidget(self.topics, 2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 40, 60, 30)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addLayout(lists, 1)
        layout.addWidget(self.detail)
        layout.addWidget(back, 0, Qt.AlignRight)

        for track in game.bank.sorted_tracks():
            item = QListWidgetItem(track.title)
            item.setData(Qt.UserRole, track.id)
            self.tracks.addItem(item)

        self.tracks.currentRowChanged.connect(self._fill_topics)
        self.tracks.itemActivated.connect(lambda _item: self.topics.setFocus())
        self.topics.currentRowChanged.connect(self._show_detail)
        self.topics.itemActivated.connect(self._start)
        self.tracks.setCurrentRow(0)

    def entered(self) -> None:
        # Coming back from a lesson: refresh the ticks, keep the selection
        self._fill_topics(self.tracks.currentRow())
        self.topics.setFocus()

    def _fill_topics(self, row: int) -> None:
        keep = self.topics.currentRow()
        self.topics.clear()
        if row < 0:
            return
        track_id = self.tracks.item(row).data(Qt.UserRole)
        for topic in self.game.bank.topics_of(track_id):
            mark = "✓ " if self.game.progress.is_complete(topic.id) else "    "
            item = QListWidgetItem(mark + topic.title)
            item.setData(Qt.UserRole, topic.id)
            self.topics.addItem(item)
        self.topics.setCurrentRow(max(0, min(keep, self.topics.count() - 1)))

    def _show_detail(self, row: int) -> None:
        if row < 0:
            self.detail.clear()
            return
        bank = self.game.bank
        topic = bank.topics[self.topics.item(row).data(Qt.UserRole)]
        missing = [bank.topics[r].title if r in bank.topics else r
                   for r in topic.requires if not self.game.progress.is_complete(r)]
        text = f"{len(topic.questions)} questions"
        if missing:
            text += "    ·    recommended first: " + ", ".join(missing)
        self.detail.setText(text)

    def _start(self, item: QListWidgetItem) -> None:
        topic = self.game.bank.topics[item.data(Qt.UserRole)]
        self.game.push(LessonScreen(self.game, topic))
```

**AFTER:** `ui/screens/track_select.py` contains exactly the block above.

**Explanation:** Requirements are *recommendations*: every topic can be started. Locking would frustrate someone who already knows the basics.

**Verify:** After Step 9.4.
**Expected:** Python basics is selected; its two topics are listed; the detail says `7 questions`.
**Actual:** Not run on your machine. In the reference build the track screen was rendered, and the UI tests navigated it by keyboard.
**Common failure:** After finishing a lesson the ✓ is missing. `entered()` does not refill the list.

---

### IMPLEMENTATION STEP 9.3 — Import `TrackSelectScreen` in the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** The import block at the top, immediately **AFTER** `from ui.screens.base import Screen`, at the end of the import block **BEFORE** the two empty lines above `class MenuScreen(Screen):`.
**Source baseline:** `ui/screens/menu.py` from Step 7.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
import settings as cfg
from ui.screens.base import Screen


class MenuScreen(Screen):
```

**Sources and API choice:** A normal import. It is added only now because `track_select.py` did not exist in Chapter 7. An import of a missing module would have stopped `main.py` from starting.

**Original method and explanation:** No new API.

**Writing walkthrough:** Place the new line directly under `from ui.screens.base import Screen`. Both are imports from the project's `ui.screens` package and stay alphabetically sorted (`base` < `track_select`).

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.track_select import TrackSelectScreen
```

**AFTER (the exact resulting surrounding code):**

```python
import settings as cfg
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen


class MenuScreen(Screen):
```

**Explanation:** Importing `track_select` also imports `lesson` and the three widgets. If any of them has an error, the game now fails at start with a traceback that names it.

**Verify:** `.\.venv\Scripts\python.exe -c "import ui.screens.menu; print('menu imports')"`
**Expected:** `menu imports`
**Actual:** Not run on your machine. The reference `menu.py` has exactly this import block.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 9.4 — Start Learning mode from the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** `MenuScreen._activate`, immediately **AFTER** `self.game.close()`. It is the end of the method and of the file.
**Source baseline:** `ui/screens/menu.py` after Step 9.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
    def _activate(self, item: QListWidgetItem) -> None:
        mode = item.data(Qt.UserRole)
        if mode is None:
            self.game.close()
```

**Sources and API choice:** `GameWindow.push` (Chapter 7) with a new `TrackSelectScreen`.

**Original method and explanation:** No new API.

**Writing walkthrough:** Add an `elif` branch at the same indentation as `if mode is None:`. It compares `mode.key` with `"learn"`, the key from `settings.MODES`, and pushes a new track screen created with `self.game`. Comparing the key, not the title, keeps the code working if you rename the menu text. Later milestones add one `elif` per mode here.

**CODE TO INSERT (entire code for this step):**

```python
        elif mode.key == "learn":
            self.game.push(TrackSelectScreen(self.game))
```

**AFTER (the exact resulting surrounding code):**

```python
    def _activate(self, item: QListWidgetItem) -> None:
        mode = item.data(Qt.UserRole)
        if mode is None:
            self.game.close()
        elif mode.key == "learn":
            self.game.push(TrackSelectScreen(self.game))
```

**Explanation:** A new `TrackSelectScreen` is created each time. Popping deletes it, so its selection is not remembered across visits from the menu. Within one visit, lessons return to it with its selection intact.

**Verify:** `.\.venv\Scripts\python.exe main.py`, then follow section 6.
**Expected:** Enter on Learning mode opens the track screen.
**Actual:** Not run on your machine. The reference `menu.py` equals Step 7.4 plus these two insertions. In the reference build the UI tests opened the track screen this way.
**Do not change:** The `if mode is None:` branch.

### 6. Expected behavior and debugging

Run `.\.venv\Scripts\python.exe main.py` and play **Python basics → Strings, slices and bytes** with the keyboard only:

1. Enter (Learning mode) → the track screen; the topics list has the focus.
2. Enter → the lesson's explain card, `1 / 9`. Enter → the example card. Enter → the first question.
3. Type `exe`, Enter → "✓ Correct! +10 XP" with the explanation and a link. Enter → the next card.
4. Give a wrong answer once → a red message and **Show answer**. Click **Show answer** (or reach it with Tab and press Space) → the solution appears.
5. In the choice question press the number of the right choice → the button flashes and turns green.
6. After the last question: the summary with XP. Enter → back to the topics, now with ✓. Esc → the menu, whose status line shows the new XP.
7. Open `%APPDATA%\CodeQuest\progress.json`: the lesson is listed.

If something does not react to Enter, check which widget has the focus. Temporarily add `print(QApplication.focusWidget())` in the slot you expect to run.

### 7. Checkpoint

- **Taught:** Markdown in `QTextBrowser`/`QLabel`, external links, `QProgressBar`, autoDefault and Enter, nested layouts with stretch, the lesson as a state machine, and guarding slots against late signals.
- **Implemented:** Not yet: Steps 9.1–9.4 are ready to apply.
- **Verified:** The small example started offscreen without errors. The autoDefault behavior was measured. The reference build's lesson passed the keyboard play-through test, and its screens were inspected in rendered screenshots.
- **Pending:** Chapter 10 adds the UI tests and closes M2.
