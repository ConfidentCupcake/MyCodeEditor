# CHAPTER 18: Arcade UI tests and the M3 + M4 checkpoint

## LESSON 18: Testing a real-time screen without waiting for time

**Behavior:**

- A test plays the Arcade **through the keyboard**: it starts it from the menu, types the answer to the lowest panel 25 times, and checks the score, the combo and that no panel item is left in the scene.
- A wrong answer keeps the text selected, marks the field and counts a miss.
- Esc pauses (nothing moves), Enter on Resume continues and gives the focus back to the answer field.
- Three landings end the run; the game-over screen appears; the high score and the per-question results are on disk; Enter plays again; Esc + Quit returns to the menu.
- Free play switches to "finished lessons only" once a lesson is done.
- All of it runs in well under a second per test, **without waiting real time**.

**Baseline:** Chapter 17 is done.

### 1. From the behavior to the API

- "Time must not pass on its own in a test" → stop the game loop: `window.timer.stop()` ([QTimer::stop](https://doc.qt.io/qt-5/qtimer.html#stop)). Then call `arena.tick(dt)` directly, with any `dt` you want. The Typing tests in Chapter 14 already did this.
- "Make the random parts repeatable" → replace the run's generator: `arena.run.rng = random.Random(4)`. `ArcadeRun` reads `self.rng` every time it spawns, so replacing it before the first `tick` fixes the order of questions, choices and x positions.
- "Know the right answer to any panel" → `solution(question, index)` from Chapter 3; for choice questions, the **number** of the correct option in the enemy's shuffled order.
- "Click a button" → pytest-qt's **`qtbot.mouseClick(widget, Qt.LeftButton)`** ([pytest-qt reference](https://pytest-qt.readthedocs.io/en/latest/reference.html)); keys with `keyClick` and `keyClicks` as in Chapter 10.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Stop the loop | `QTimer.stop()` | No more `timeout` | [QTimer::stop](https://doc.qt.io/qt-5/qtimer.html#stop) |
| Let Qt process events | `qtbot.wait(ms)` | Runs the event loop for `ms` | [pytest-qt reference](https://pytest-qt.readthedocs.io/en/latest/reference.html) |
| Mouse click | `qtbot.mouseClick(widget, button)` | Press and release | [pytest-qt reference](https://pytest-qt.readthedocs.io/en/latest/reference.html), [QTest::mouseClick](https://doc.qt.io/qt-5/qtest.html#mouseClick) |
| Right answer | `solution(question, index)` | The first accepted answer | your `core/checker.py` (Chapter 3) |
| Focus check | `QApplication.focusWidget()` | The widget with keyboard focus | [focusWidget](https://doc.qt.io/qt-5/qapplication.html#focusWidget) |

**Original declarations**

```text
[slot] void QTimer::stop()
qtbot.wait(ms)
qtbot.mouseClick(widget, button, modifier=Qt.NoModifier, pos=None, delay=-1)     (pytest-qt; wraps QTest::mouseClick)
def solution(question: Question, index: int = 0) -> str                         (core/checker.py)
```

**Documentation:** [QTimer::stop](https://doc.qt.io/qt-5/qtimer.html#stop): "Stops the timer." The pytest-qt reference lists `wait(ms)` ("Waits for ms milliseconds") and the `QTest` mouse helpers as `qtbot` methods. [QTest::mouseClick](https://doc.qt.io/qt-5/qtest.html#mouseClick) simulates a click with the given button on the widget.
**Use case:** The fixture stops the loop. Each test moves time by calling `tick`. A stopped timer stays stopped while Qt processes events, so `qtbot.wait()` and key clicks do not move anything by accident. The small example proves exactly that.

### 2. Writing the small example, from the first line

`playground/test_tick_by_hand.py` is a pytest file. It shows that a stopped `QTimer` does not fire while the event loop runs, and that calling `tick` by hand is fully deterministic.

Import `QTimer` and `QLabel`. Define `class Ticker(QLabel)`: it starts with text `"0"`, keeps `total`, and starts a 16 ms timer whose `timeout` calls `self.tick(0.016)` through a `lambda` (the signal has no arguments; the lambda supplies `dt`). `tick(dt)` adds to `total` and shows it with one decimal.

The test: create the ticker and register it with `qtbot.addWidget`. Stop the timer. Run the event loop for 100 ms with `qtbot.wait(100)`: `total` must still be 0. Call `tick(0.5)` ten times: the text must be `"5.0"`.

### 3. Complete small runnable example

`playground/test_tick_by_hand.py`:

```python
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QLabel


class Ticker(QLabel):
    def __init__(self):
        super().__init__("0")
        self.total = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.tick(0.016))
        self.timer.start(16)

    def tick(self, dt: float) -> None:
        self.total += dt
        self.setText(f"{self.total:.1f}")


def test_tick_by_hand(qtbot):
    ticker = Ticker()
    qtbot.addWidget(ticker)
    ticker.timer.stop()          # from now on only the test moves time
    qtbot.wait(100)              # the event loop runs, but the stopped timer does not fire
    assert ticker.total == 0.0
    for _ in range(10):
        ticker.tick(0.5)
    assert ticker.text() == "5.0"
```

**Run:**

```powershell
.\.venv\Scripts\python.exe -m pytest playground\test_tick_by_hand.py -q
```

**Expected:** `1 passed`.
**Actual (2026-12-10):** `1 passed` (it was run together with `test_fake_clock.py`: `2 passed`).

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `Ticker` with its own timer | `GameWindow.timer` (Chapter 13) | Stopped in the `game` fixture |
| `tick(0.5)` by hand | `arena.tick(0.5)`, `arena.tick(0.1)` | Moves the model, the items and the effects |
| — | `arena.run.rng = random.Random(4)` | Repeatable questions |
| — | `answer_for(enemy)` | The right answer for the current step |

**How the "25 answers" test works.** Each round: `tick(0.5)` (enough time for at least one panel), take `run.target` (the lowest), type its answer, press Enter, and check that the field was cleared (a hit). After 25 hits without a miss: 25 hits, 3 lives, more than 25 × 10 points (the multiplier grew), multiplier 5 (25 hits in a row with `combo_step` 5 reach the maximum), and `len(arena.items) == len(run.enemies)`. That last line checks that every destroyed panel was removed from the dict as well as from the scene.

**How the "three landings" test works.** It answers nothing and ticks 0.1 s at a time until the top screen is no longer the arena (with an upper bound, so a bug cannot hang the test forever). Then it checks the game-over screen; loads `progress.json` from disk: one high score of 0 points, and exactly 3 seen questions (the three that landed); Enter → a **new** arena; Esc → paused; a mouse click on Quit → back to the menu, which is now the only screen.

**Why the free-play test needs no window.** `arcade_questions(bank, progress)` is a plain function (Chapter 17). The test uses the fixture only for its bank and progress. `complete_lesson("python.strings", 0)` finishes one lesson without XP, and then only that topic's questions are used.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 18.1 | CREATE | `tests/test_arena_ui.py` | 5 tests | Arcade by keyboard | new |

**Source baseline:** Chapter 17.

---

### IMPLEMENTATION STEP 18.1 — Create `tests/test_arena_ui.py`

**Operation:** CREATE
**File:** `tests/test_arena_ui.py`
**Where:** New file in `tests/`.
**Why:** Tests for the Arcade screens.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_arcade.py
    └── test_arena_ui.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1; the fixture pattern from `tests/test_typing_ui.py` (Chapter 14).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `random`, `pytest`, `Qt`, `QApplication`; `settings as cfg`; `solution`, `load_bank`, `Progress`, `Kind`; `ArenaScreen` and `arcade_questions`; `GameOverScreen`; `MenuScreen`; `apply_theme`; `GameWindow`.

The `game` fixture is the one from `tests/test_typing_ui.py`, including `window.timer.stop()`. It is repeated instead of moved into a shared `conftest.py`, so each test file can be read on its own; three copies are the point where a `conftest.py` fixture ([pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)) would start to pay off.

`start_arcade(game, qtbot)`: select row 2 (Arcade) in the menu, press Return, assert the arena, and replace its generator.

`answer_for(enemy)`: for choice questions the 1-based position of `question.choices[0]` in `enemy.choices`, as text; otherwise `solution(question, enemy.step)`.

Then the five tests as described in section 4 and the behavior list. The pause test stores the first enemy's `y`, presses Esc **on the answer field** (the screen's Esc shortcut works for every child), ticks a whole second, and checks that `y` did not change. It resumes with Return on the focused Resume button (`autoDefault`, Chapter 9).

**CODE TO ADD (complete new file):**

```python
import random

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

import settings as cfg
from core.checker import solution
from core.packs import load_bank
from core.progress import Progress
from core.question import Kind
from ui.screens.arena import ArenaScreen, arcade_questions
from ui.screens.game_over import GameOverScreen
from ui.screens.menu import MenuScreen
from ui.theme import apply_theme
from ui.window import GameWindow


@pytest.fixture
def game(qtbot, tmp_path):
    apply_theme(QApplication.instance())
    window = GameWindow(load_bank(cfg.PACK_DIRS), Progress.load(tmp_path / "progress.json"))
    window.timer.stop()                    # the test calls tick() itself
    qtbot.addWidget(window)
    window.reset(MenuScreen(window))
    with qtbot.waitExposed(window):
        window.show()
    window.activateWindow()
    return window


def start_arcade(game, qtbot) -> ArenaScreen:
    menu = game.screens[-1]
    menu.modes.setCurrentRow(2)                                  # Arcade
    qtbot.keyClick(menu.modes, Qt.Key_Return)
    arena = game.screens[-1]
    assert isinstance(arena, ArenaScreen)
    arena.run.rng = random.Random(4)
    return arena


def answer_for(enemy) -> str:
    question = enemy.question
    if question.kind is Kind.CHOICE:
        return str(enemy.choices.index(question.choices[0]) + 1)
    return solution(question, enemy.step)


def test_free_play_until_a_lesson_is_finished(game):
    questions, free_play = arcade_questions(game.bank, game.progress)
    assert free_play and len(questions) == 40
    game.progress.complete_lesson("python.strings", 0)
    questions, free_play = arcade_questions(game.bank, game.progress)
    assert not free_play and {q.topic for q in questions} == {"python.strings"}


def test_shoot_every_panel_down_with_the_keyboard(game, qtbot):
    arena = start_arcade(game, qtbot)
    for _ in range(25):                    # 25 answers, each to the lowest panel on the field
        arena.tick(0.5)
        target = arena.run.target
        qtbot.keyClicks(arena.answer.edit, answer_for(target))
        qtbot.keyClick(arena.answer.edit, Qt.Key_Return)
        assert arena.answer.edit.text() == ""
    run = arena.run
    assert run.hits == 25 and run.misses == 0 and run.lives == 3
    assert run.score > 25 * 10 and run.multiplier == 5
    assert len(arena.items) == len(run.enemies)       # no panel left behind in the scene


def test_wrong_answer_keeps_the_text_and_breaks_the_combo(game, qtbot):
    arena = start_arcade(game, qtbot)
    arena.tick(0.1)
    qtbot.keyClicks(arena.answer.edit, "certainly wrong")
    qtbot.keyClick(arena.answer.edit, Qt.Key_Return)
    assert arena.run.misses == 1 and arena.answer.edit.selectedText() == "certainly wrong"
    assert arena.answer.edit.property("state") == "wrong"


def test_escape_pauses_and_resumes(game, qtbot):
    arena = start_arcade(game, qtbot)
    arena.tick(0.1)
    y = arena.run.enemies[0].y
    qtbot.keyClick(arena.answer.edit, Qt.Key_Escape)
    assert arena.paused and arena.overlay.isVisible()
    arena.tick(1.0)
    assert arena.run.enemies[0].y == y                 # nothing moves while paused
    qtbot.keyClick(arena.overlay.resume_button, Qt.Key_Return)
    assert not arena.paused and not arena.overlay.isVisible()
    assert QApplication.focusWidget() is arena.answer.edit


def test_three_landings_end_the_game_and_save_a_highscore(game, qtbot):
    arena = start_arcade(game, qtbot)
    for _ in range(10_000):
        if game.screens[-1] is not arena:
            break
        arena.tick(0.1)
    over = game.screens[-1]
    assert isinstance(over, GameOverScreen)
    saved = Progress.load(game.progress.path)
    assert len(saved.highscores) == 1 and saved.highscores[0]["score"] == 0
    assert sum(entry["seen"] for entry in saved.questions.values()) == 3
    qtbot.keyClick(over, Qt.Key_Return)                # Enter: play again
    again = game.screens[-1]
    assert isinstance(again, ArenaScreen) and again is not arena
    qtbot.keyClick(again.answer.edit, Qt.Key_Escape)   # pause, then "Quit to menu"
    qtbot.mouseClick(again.overlay.quit_button, Qt.LeftButton)
    assert isinstance(game.screens[-1], MenuScreen) and len(game.screens) == 1
```

**AFTER:** `tests/test_arena_ui.py` contains exactly the block above.

**Explanation:** `assert arena.answer.edit.text() == ""` after every Enter is the cheapest proof that each answer was a hit: `reset()` clears the field only on a hit, `retry()` keeps the text.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `72 passed` (67 + 5).
**Actual:** Not run on your machine. The reference project gave `72 passed` with `QT_QPA_PLATFORM=offscreen`.

### 6. Final checkpoint for M3 + M4

Run these in your CodeQuest folder after Chapters 11–18:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe -m tools.validate_bank
```

```powershell
.\.venv\Scripts\python.exe main.py
```

**Expected:**

- pytest: `72 passed`.
- Validator: `3 tracks, 6 topics, 40 questions`, `by kind: blank 8, choice 9, line 3, output 8, typed 12`, `typing: 13 snippets`, exit code 0.
- The game starts with **Learning mode**, **Typing** and **Arcade** enabled.

If you use ruff (it is not a project dependency): `ruff check --select E,F,W,B --line-length 110 .` reported no findings on the reference build.

**Play-through checklist** (by hand; this was **not** done by a person for the reference build, only by scripts and tests):

| # | Action | Expected |
|---|---|---|
| 1 | Typing → Time 30 s, type for 30 s with a few mistakes | Countdown, red mistakes, results with a chart and red crosses |
| 2 | Enter on the results | A new 30 s run |
| 3 | Esc, Esc | Typing menu shows `best … wpm`, then the main menu |
| 4 | Typing → Snippet, type it to the end | Counter `n / total`; the run ends with the last character |
| 5 | Type `{` with AltGr on your keyboard (if the snippet has one) | It is typed. *Untested on real hardware.* |
| 6 | Press Tab in a typing run | Nothing happens; the focus stays in the text |
| 7 | Arcade, answer a few panels | Shots, bursts, the HUD score and combo grow |
| 8 | A choice question: type its number | Hit |
| 9 | Esc, resize the window, Esc | The overlay covers everything; the run continues |
| 10 | Let three panels land | Game over with rank and table; the date is today |
| 11 | Close the game, start it again, play Arcade once more | The old high score is still in the table |

### 7. Expected behavior and debugging

- **`test_shoot_every_panel_down...` fails with a miss:** `answer_for` used `question.choices` instead of `enemy.choices`, or the run's `rng` was replaced after the first `tick`.
- **The landing test runs for many seconds:** each `tick(0.1)` does very little; 10 000 is only the safety bound. If it hits the bound, the run never ends: check that `update` decrements `lives` and that `_handle` calls `_game_over` for `over`.
- **`QApplication.focusWidget()` is `None`:** the test window is not active. The fixture calls `activateWindow()`; on some systems a test run in the background cannot take the focus. Run the tests with `QT_QPA_PLATFORM=offscreen`, as the reference build did.

### 8. Checkpoint

- **Taught (Chapters 11–18):** Dataclasses with factories, IntEnum states and statistics with time passed in; `ast` and `tokenize` for texts and colours; a frame loop with `QTimer` and `QElapsedTimer`; custom painting with `QFontMetricsF`, clipping and animations; raw keyboard input with AltGr, Tab and input methods; opacity effects and property animations; a Qt-free game model with events; the Graphics View framework with custom items, caching and particles; overlays; lazy imports; fake clocks and stopped timers in tests.
- **Implemented:** Not yet in your `C:\Users\DaSchuhbauer\CodeQuest` folder. Nothing was written there.
- **Verified:** The reference build (scratch copy) passed 72 tests, the validator, ruff and a start of `main.py`; its screens were rendered and inspected. Every small example was run as stated in its chapter.
- **Pending, from the design document:**
  - **M5 and later** (design document section 15): the remaining game modes and the Build-Along milestones.
  - **Weak-spots typing and Review with Leitner boxes** (M7). The Typing blurb already mentions weak spots; the per-character data is in `TypingSession`, and the Arcade results are in `Progress.questions`, but nothing evaluates them yet.
  - **The other Typing sub-modes** of design document section 11: Tokens, Memory, Weak spots, My guides and Zen.
  - **Auto-pause** of the Arcade when the window loses focus. Not implemented: today a run keeps going if you switch to another window.
  - A real **AltGr** and dead-key test on a physical German keyboard.
