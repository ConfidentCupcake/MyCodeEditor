# CHAPTER 10: pytest-qt tests and the final checkpoint

## LESSON 10: Let a robot play the lesson

**Behavior:** One command, `python -m pytest`, checks the whole game, including the GUI:

- A complete lesson is played **with keyboard events only**: Enter in the menu, Enter on the topic, typed answers, number keys for choices, and Enter on Continue. At the end all questions count as first-try, the topic list shows ✓, and the XP is saved to disk.
- A wrong answer shows **Show answer**, and clicking it completes the question as revealed.
- Esc goes back from the lesson to the topics and from the topics to the menu.
- The code view marks blanks at the right *characters*, even after `ö` and `ß`.

**Baseline:** Chapters 1–9 are done, and the game is playable. 26 core tests pass.

### 1. From the behavior to the API

"Send key presses and clicks to widgets in a test" → Qt has **QTest** (`QTest::keyClick`, …). **pytest-qt** wraps it in the `qtbot` fixture and adds waiting helpers and automatic cleanup. Search *pytest-qt tutorial*.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| A `QApplication` and a bot per test | `qtbot` fixture | Created by pytest-qt | [pytest-qt tutorial](https://pytest-qt.readthedocs.io/en/latest/tutorial.html) |
| Close widgets after the test | `qtbot.addWidget(widget)` | Registers the widget for closing | [reference](https://pytest-qt.readthedocs.io/en/latest/reference.html) |
| Wait until the window is shown | `with qtbot.waitExposed(widget):` | Context manager | [reference](https://pytest-qt.readthedocs.io/en/latest/reference.html) |
| One key | `qtbot.keyClick(widget, key)` | Press and release | [reference](https://pytest-qt.readthedocs.io/en/latest/reference.html), [QTest::keyClick](https://doc.qt.io/qt-5/qtest.html#keyClick) |
| A text | `qtbot.keyClicks(widget, "text")` | One key per character | [tutorial](https://pytest-qt.readthedocs.io/en/latest/tutorial.html) |
| A mouse click | `qtbot.mouseClick(widget, Qt.LeftButton)` | | [reference](https://pytest-qt.readthedocs.io/en/latest/reference.html) |
| Wait for something asynchronous | `qtbot.waitUntil(callback, timeout=...)` | Processes events until the callback is true | [waitUntil](https://pytest-qt.readthedocs.io/en/latest/wait_until.html) |
| Which indicators are at a position | `SendScintilla(SCI_INDICATORALLONFOR, pos)` | Bit mask | [SCI_INDICATORALLONFOR](https://www.scintilla.org/ScintillaDoc.html#Indicators) |
| Your own setup per test | `@pytest.fixture` | A function whose return value is injected by name | [How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html) |

**Original declarations (pytest-qt 4.5.0, read with `inspect.signature`)**

```text
QtBot.addWidget(self, widget, *, before_close_func=None) -> None
QtBot.waitExposed(self, widget, *, timeout: int = 5000) -> _WaitWidgetContextManager
QtBot.waitUntil(self, callback, *, timeout: int = 5000) -> None
QtBot.keyClick(widget, key[, modifier=Qt.KeyboardModifier.NoModifier[, delay=-1]])
```

**Documentation:** [pytest-qt reference](https://pytest-qt.readthedocs.io/en/latest/reference.html), [waitUntil](https://pytest-qt.readthedocs.io/en/latest/wait_until.html).
**Use case and parameters:**
- `addWidget(widget)`: the tutorial says registered widgets "get properly closed after each test is done". `before_close_func` is not needed.
- `waitExposed(widget, timeout=5000)` **returns a context manager**. `qtbot.waitExposed(window)` on its own line creates that object and does nothing else. The waiting happens in `with qtbot.waitExposed(window): window.show()`, which waits up to 5 s for the window to be exposed on screen. The reference build's first draft had exactly this mistake, and its tests still passed, because offscreen windows are exposed at once. That is the kind of bug a passing test hides, so it is named here.
- `waitUntil(callback, timeout=5000)` calls `callback` repeatedly **while processing Qt events**, until it returns true (or stops raising `AssertionError`). After the timeout it fails the test. The number-key test needs it because of `animateClick` (Chapter 8): the click arrives about 100 ms later, from a timer. Without processing events, that timer never fires.
- `keyClick(widget, key)`: `key` is a `Qt.Key` or a one-character string such as `"2"`. The event goes to `widget` directly, but shortcuts are resolved from the focus widget of the active window.

**Original declaration: `SCI_INDICATORALLONFOR`**

```text
SCI_INDICATORALLONFOR(position pos) → int
```

**Documentation:** [Scintilla Indicators](https://www.scintilla.org/ScintillaDoc.html#Indicators): "Retrieve a bitmap value representing which indicators are non-zero at a position. Only the first 32 indicators are represented in the result."
**Use case:** For each character of the test text, ask which indicators cover it. `pos` is a **byte** position, so the test converts with `positionFromLineIndex` (Chapter 8). Bit `1 << number` is set if indicator `number` covers that position.

**Why the tests need an active window.** The Esc shortcut uses `Qt.WidgetWithChildrenShortcut`, and the choice buttons use button shortcuts. Qt resolves both through the focus of the **active** window. The fixture calls `window.activateWindow()` after showing it.

### 2. Writing the small example, from the first line

`playground/test_playground_qt.py` is the smallest possible pytest-qt test: type into a `QLineEdit`, press Return, and check that `returnPressed` fired with the text. This is exactly how `AnswerInput` is driven later.

Import `Qt` and `QLineEdit`. Write a test function that takes `qtbot`. You do not create a `QApplication`; pytest-qt does that. Create the line edit and register it with `addWidget`. Collect emitted texts in a list: connect `returnPressed` to a lambda that appends `edit.text()`. Type `hello` with `keyClicks`, send Return with `keyClick`, and assert the list.

### 3. Complete small runnable example

`playground/test_playground_qt.py`:

```python
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLineEdit


def test_enter_emits_return_pressed(qtbot):
    edit = QLineEdit()
    qtbot.addWidget(edit)
    seen = []
    edit.returnPressed.connect(lambda: seen.append(edit.text()))
    qtbot.keyClicks(edit, "hello")
    qtbot.keyClick(edit, Qt.Key_Return)
    assert seen == ["hello"]
```

**Run:**

```powershell
.\.venv\Scripts\python.exe -m pytest playground\test_playground_qt.py -q
```

**Expected (and actual, 2026-12-09, offscreen):** `1 passed`.

A file path given on the command line overrides `testpaths`, so this playground test runs only when you name it.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| One `QLineEdit` | The whole `GameWindow` | A fixture builds it with the real bank and a temporary progress file |
| `keyClicks` + Return | Each typed question | `solution(question, lesson.step)` is typed: the game's own data provides the right answers |
| — | Choice questions | Find the button whose `answer` property is the correct choice, press its number, then `waitUntil(lesson.finished)` |
| — | Navigation | Return on lists, Esc on screens |
| — | `CodeView` | Indicator bits per character |

**Why test with the real content?** The play-through takes the first topic of the first track, which is the real `python.strings`. If a content change makes a stored solution unacceptable to the checker, this test fails. Chapter 6's validator checks syntax; this test checks that the lesson is *playable*.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 10.1 | CREATE | `tests/test_ui.py` | fixture `game`, 4 tests | GUI regression tests | new |

**Source baseline:** Chapters 1–9.

---

### IMPLEMENTATION STEP 10.1 — Create `tests/test_ui.py`

**Operation:** CREATE
**File:** `tests/test_ui.py`
**Where:** New file in `tests/`.
**Why:** It protects M2's behavior list.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_progress.py
    └── test_ui.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Everything in section 1. `QApplication.instance()` ([QCoreApplication::instance](https://doc.qt.io/qt-5/qcoreapplication.html#instance)) returns the application pytest-qt created, so the theme can be applied to it. `isinstance` checks which screen is on top.

**Original method and explanation:** `@pytest.fixture` turns a function into a fixture. A test that has a parameter named `game` receives the fixture's return value. A fixture may itself request other fixtures (`qtbot`, `tmp_path`).

**Writing walkthrough:** Imports: `pytest`, `QsciScintilla` (for the message constant), `Qt`, `QApplication`, `settings as cfg`, `solution`, `load_bank`, `Progress`, `Kind`, the three screen classes, `apply_theme`, `CodeView` and `GameWindow`.

**The `game` fixture.** Apply the theme, so tests run with the real style sheet. Create the window with the real bank and a progress file in `tmp_path`; your own progress file is never touched. Register it, put the menu on the stack, show it inside `waitExposed`, and activate it.

**`open_first_lesson(game, qtbot)`** is a helper, not a test (no `test_` prefix). Return on the menu list selects row 0, Learning mode; assert that the track screen is on top. Return on its topics list starts the first topic; assert that the lesson is on top, and return it.

**`test_play_a_whole_lesson_with_the_keyboard`.** Loop at most 200 times. The bound turns a bug that would hang the test into a failure. Stop when `index` has reached the summary. In each round, look at the state:

- no question, or a finished one → Return on Continue;
- a choice question → find the number of the correct button, press it, and `waitUntil` the question is finished;
- otherwise → type the solution for the current step and press Return.

After the loop, assert that every question was first-try, press Return on "Back to topics", and assert the track screen with ✓, the completed lesson in memory, and the XP **loaded from disk again**.

**`test_wrong_answer_then_reveal`.** Skip forward with `lesson._next()` to the first non-choice question. Calling the private method directly keeps the test short; the navigation itself is covered by the first test. Type a wrong answer and Return: one mistake, not finished, Show answer visible. Click it: finished, revealed, Continue enabled.

**`test_escape_goes_back`.** Open the lesson. Esc goes to the focused widget: the answer field if a question is showing, otherwise Continue. Assert the track screen. Esc on its topics list: assert the menu.

**`test_code_view_marks_blanks_by_character`.** A `CodeView` alone. Text with `größe` before the first blank, and two spans (characters 8–12 and 17–21) with blank 1 active. For each character index, convert to a byte position and read the indicator bits. Assert exactly characters 8–11 have the yellow bit and 17–20 the green bit.

**CODE TO ADD (complete new file):**

```python
import pytest
from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

import settings as cfg
from core.checker import solution
from core.packs import load_bank
from core.progress import Progress
from core.question import Kind
from ui.screens.lesson import LessonScreen
from ui.screens.menu import MenuScreen
from ui.screens.track_select import TrackSelectScreen
from ui.theme import apply_theme
from ui.widgets.code_view import CodeView
from ui.window import GameWindow


@pytest.fixture
def game(qtbot, tmp_path):
    apply_theme(QApplication.instance())
    window = GameWindow(load_bank(cfg.PACK_DIRS), Progress.load(tmp_path / "progress.json"))
    qtbot.addWidget(window)
    window.reset(MenuScreen(window))
    with qtbot.waitExposed(window):  # a context manager: waits until the window is on screen
        window.show()
    window.activateWindow()
    return window


def open_first_lesson(game, qtbot) -> LessonScreen:
    qtbot.keyClick(game.screens[-1].modes, Qt.Key_Return)    # row 0: Learning mode
    assert isinstance(game.screens[-1], TrackSelectScreen)
    qtbot.keyClick(game.screens[-1].topics, Qt.Key_Return)   # first topic of the first track
    assert isinstance(game.screens[-1], LessonScreen)
    return game.screens[-1]


def test_play_a_whole_lesson_with_the_keyboard(game, qtbot):
    lesson = open_first_lesson(game, qtbot)
    for _ in range(200):                       # a bound, so a broken key cannot hang the test
        if lesson.index >= len(lesson.cards):
            break
        question = lesson.question
        if question is None or lesson.finished:
            qtbot.keyClick(lesson.next_button, Qt.Key_Return)
        elif question.kind is Kind.CHOICE:
            number = next(n for n, b in enumerate(lesson.choices.buttons, 1)
                          if b.property("answer") == question.choices[0])
            qtbot.keyClick(lesson.choices.buttons[0], str(number))   # the number shortcut
            # A button shortcut calls animateClick(): the click arrives about 100 ms later
            qtbot.waitUntil(lambda: lesson.finished, timeout=2000)
        else:
            qtbot.keyClicks(lesson.answer.edit, solution(question, lesson.step))
            qtbot.keyClick(lesson.answer.edit, Qt.Key_Return)
    topic = lesson.topic
    assert lesson.score.first_try == len(topic.questions)
    qtbot.keyClick(lesson.next_button, Qt.Key_Return)              # "Back to topics"
    tracks = game.screens[-1]
    assert isinstance(tracks, TrackSelectScreen)
    assert tracks.topics.item(0).text().startswith("✓")
    assert game.progress.is_complete(topic.id)
    assert Progress.load(game.progress.path).xp == lesson.score.points


def test_wrong_answer_then_reveal(game, qtbot):
    lesson = open_first_lesson(game, qtbot)
    while lesson.question is None or lesson.question.kind is Kind.CHOICE:
        lesson._next()
    qtbot.keyClicks(lesson.answer.edit, "certainly wrong")
    qtbot.keyClick(lesson.answer.edit, Qt.Key_Return)
    assert lesson.mistakes == 1 and not lesson.finished
    assert lesson.reveal_button.isVisible()
    qtbot.mouseClick(lesson.reveal_button, Qt.LeftButton)
    assert lesson.finished and lesson.score.revealed == 1
    assert lesson.next_button.isEnabled()


def test_escape_goes_back(game, qtbot):
    lesson = open_first_lesson(game, qtbot)
    qtbot.keyClick(lesson.answer.edit if lesson.answer.isVisible() else lesson.next_button, Qt.Key_Escape)
    assert isinstance(game.screens[-1], TrackSelectScreen)
    qtbot.keyClick(game.screens[-1].topics, Qt.Key_Escape)
    assert isinstance(game.screens[-1], MenuScreen)


def test_code_view_marks_blanks_by_character(qtbot):
    view = CodeView()
    qtbot.addWidget(view)
    text = "größe = ____\nx = ____"
    view.show_code(text, [(8, 12), (17, 21)], active=1)
    marked = []
    for char_index in range(len(text)):
        position = view.positionFromLineIndex(*CodeView._line_index(text, char_index))
        bits = view.SendScintilla(QsciScintilla.SCI_INDICATORALLONFOR, position)
        marked.append(bits)
    blank = 1 << view.blank_indicator
    active = 1 << view.active_indicator
    assert [i for i, bits in enumerate(marked) if bits & blank] == [8, 9, 10, 11]
    assert [i for i, bits in enumerate(marked) if bits & active] == [17, 18, 19, 20]
```

**AFTER:** `tests/test_ui.py` contains exactly the block above.

**Explanation:** The play-through asserts `lesson.score.first_try == len(topic.questions)`. Every answer the robot gives is the stored solution, so a single "wrong" means that the checker rejects its own solution, which is a content or checker bug.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `30 passed`. A window flickers briefly during the UI tests. To run them without windows, set `$env:QT_QPA_PLATFORM = "offscreen"` in that terminal first.
**Actual:** Not run on your machine. In the reference build, on 2026-12-09 with `QT_QPA_PLATFORM=offscreen`: **30 passed in 0.58 s**.
**Common failure:** `test_play_a_whole_lesson_with_the_keyboard` hangs or times out in the choice branch. `waitUntil` is missing, so the 100 ms `animateClick` never completes before the next key is sent.

### 6. Expected behavior and debugging

- To see what a UI test does, add `qtbot.wait(1000)` after an action and run it without `offscreen`. The window stays visible for a second at that point.
- `qtbot.keyClick` on a widget that is hidden or disabled does nothing. Assert visibility first, as `test_wrong_answer_then_reveal` does with `isVisible()`.
- A test that passes alone but fails in the full run usually depends on leftover state. Every test here builds its own window and uses its own `tmp_path`.

### 7. Checkpoint — end of M1 + M2

**Taught** (this guide, Chapters 1–10):

- Project setup with a venv, `pyproject.toml` and pytest configuration.
- `re` for the blank syntax; frozen dataclasses, `StrEnum` and `cached_property` for the model.
- `ast` for fair answer checking, and the comment-trick guard.
- `tomllib`, `shlex`, generators and fence-aware parsing for the topic format, with located errors.
- Atomic JSON saves; pack loading with error collection; content writing and validation.
- Qt: the screen stack with ownership and `deleteLater`, shortcut contexts, list widgets with item data, QSS with dynamic properties, the palette, fonts, and high-DPI attributes.
- QScintilla: lexer styling, indicators and the character/byte distinction.
- Custom signals, focus proxies, button shortcuts and `animateClick`, the lambda traps, autoDefault, and Markdown widgets.
- pytest fixtures, parametrization and `raises`; pytest-qt key and mouse events, `waitExposed` as a context manager, and `waitUntil`.

**Implemented:** Nothing in your `C:\Users\DaSchuhbauer\CodeQuest` folder yet. That is your part. The guide supplies every file complete:

| Area | Files |
|---|---|
| Setup | `pyproject.toml`, `settings.py`, five `__init__.py` |
| Core (M1) | `core/blanks.py`, `question.py`, `checker.py`, `pack_markdown.py`, `progress.py`, `score.py`, `packs.py` |
| Content (M1) | `packs/core/pack.toml`, six topic files, `tools/validate_bank.py` |
| UI (M2) | `ui/theme.py`, `window.py`, `screens/base.py`, `menu.py`, `track_select.py`, `lesson.py`, `widgets/code_view.py`, `answer_input.py`, `choice_bar.py`, `main.py` |
| Tests | `tests/test_blanks.py`, `test_checker.py`, `test_pack_markdown.py`, `test_progress.py`, `test_packs.py`, `test_ui.py` |

**Verified** (reference build, 2026-12-09, Python 3.14.10, PyQt 5.15.11, Qt 5.15.2, QScintilla 2.14.1, pytest 8.4.2, pytest-qt 4.5.0):

- 30 of 30 tests passed (offscreen).
- The validator reported 3 tracks, 6 topics, 40 questions and 0 errors.
- Every output answer equals real Python output, and every stored solution is accepted by the checker.
- All twelve small examples ran (eleven scripts and one pytest-qt test). The GUI examples started their event loop offscreen without errors; their windows were not looked at by a person.
- The menu, the track screen and three lesson states were rendered offscreen to PNG and inspected.
- Not verified: the guide's code blocks typed by you, a fresh venv installation, the game on a real screen with a real keyboard, and high-DPI scaling.

**Pending (next milestones from the design document):**

- **M3:** Typing mode (MonkeyType-style). Remove `"M3"` from its `GameMode` and add a branch in `MenuScreen._activate`.
- **M4:** Arcade, reusing `Kind`, `is_correct`, `Score` and the three widgets.
- Later: more question kinds (add them to `Kind`, `_problem`, `is_correct`, and the lesson's `_show_question`), user packs in `%APPDATA%\CodeQuest\packs` (append to `PACK_DIRS`), and the guide importer.

Update the progress table in [00_Overview.md](00_Overview.md#progress-record) as you implement and verify each chapter.
