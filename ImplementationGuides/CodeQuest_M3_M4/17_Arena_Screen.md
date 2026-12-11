# CHAPTER 17: The Arena screen, pause, game over and high scores

## LESSON 17: Connecting a model, a scene and the keyboard

**Behavior:**

- **Menu → Arcade** (no longer "coming in M4") starts a run at once.
- **Questions:** only those from **lessons you have finished**. Until you have finished one, it is **free play** with every question, and a note says so.
- The screen: a **HUD** line at the top (score, multiplier, combo, level, hearts ♥♡), the field with the falling panels, a red floor line and a green cannon, an **answer field** at the bottom and a hint.
- The field **scales with the window** and keeps its aspect ratio. No scroll bars.
- Type an answer and press **Enter**. A hit: a green shot from the cannon, the field is cleared, the panel is filled in or bursts. A miss: the field gets a **red border** and keeps the text selected, so you can retype at once.
- A panel that lands bursts red and costs a heart.
- **Esc pauses**: a dark see-through layer with *Paused*, **Resume** and **Quit to menu**. Esc or Enter resumes. While paused nothing moves.
- When the last heart is lost: **Game over** with the score, level, destroyed panels, best combo, accuracy and XP, your rank, and the **top-10 table**. **Enter** plays again, **Esc** returns to the menu. The score is added to your XP; every question's result is recorded in the per-question statistics.

**Baseline:** Chapter 16 is done. `ui/theme.py` after Step 14.6, `settings.py` after Step 14.9, `ui/screens/menu.py` after Step 14.11.

### 1. From the behavior to the API

- "Show the whole scene, scaled to the window" → **`QGraphicsView.fitInView(rect, Qt.KeepAspectRatio)`**, called again whenever the view's size changes, in its **`resizeEvent`**.
- "No scroll bars, no frame, no focus" → `setHorizontalScrollBarPolicy`/`setVerticalScrollBarPolicy`, `setFrameShape(QFrame.NoFrame)`, `setFocusPolicy(Qt.NoFocus)`.
- "A layer over the screen that the layout does not manage" → a **child widget that is not in the layout**, placed with **`setGeometry(parent.rect())`** and brought to the front with **`raise_()`**. Search *Qt overlay widget*.
- "See-through dark" → its own `paintEvent` filling with a `QColor` that has an **alpha** value.
- "A triangle for the cannon" → **`QPolygonF`** with `scene.addPolygon`.
- "Today's date as text" → **`datetime.date.today().isoformat()`**.
- "The arena imports the game-over screen, and the game-over screen imports the arena" → a **lazy import** inside the method.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Fit the scene | `QGraphicsView.fitInView(QRectF, Qt.AspectRatioMode)` | Scales the view | [fitInView](https://doc.qt.io/qt-5/qgraphicsview.html#fitInView), [AspectRatioMode](https://doc.qt.io/qt-5/qt.html#AspectRatioMode-enum) |
| React to size | `resizeEvent(event)` | After every resize | [QGraphicsView::resizeEvent](https://doc.qt.io/qt-5/qgraphicsview.html#resizeEvent), [QWidget::resizeEvent](https://doc.qt.io/qt-5/qwidget.html#resizeEvent) |
| Scroll bars | `setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)` | | [horizontalScrollBarPolicy](https://doc.qt.io/qt-5/qabstractscrollarea.html#horizontalScrollBarPolicy-prop) |
| No frame | `setFrameShape(QFrame.NoFrame)` | | [frameShape](https://doc.qt.io/qt-5/qframe.html#frameShape-prop) |
| Background | `setBackgroundBrush(QColor)` | Behind the scene | [backgroundBrush](https://doc.qt.io/qt-5/qgraphicsview.html#backgroundBrush-prop) |
| Polygon | `QPolygonF([QPointF, ...])`, `scene.addPolygon(polygon, pen, brush)` | | [QPolygonF](https://doc.qt.io/qt-5/qpolygonf.html), [addPolygon](https://doc.qt.io/qt-5/qgraphicsscene.html#addPolygon) |
| Overlay | `setGeometry(QRect)`, `parentWidget().rect()`, `raise_()`, `show()`, `hide()` | Cover the parent, on top | [geometry](https://doc.qt.io/qt-5/qwidget.html#geometry-prop), [rect](https://doc.qt.io/qt-5/qwidget.html#rect-prop), [raise](https://doc.qt.io/qt-5/qwidget.html#raise) |
| Translucent colour | `QColor(r, g, b, a)` | `a` = alpha 0–255 | [QColor](https://doc.qt.io/qt-5/qcolor.html#QColor-2) |
| Stylesheet by class | `PauseOverlay QLabel { ... }` | Type and descendant selectors | [Selector types](https://doc.qt.io/qt-5/stylesheet-syntax.html#selector-types) |
| Date | `datetime.date.today()`, `.isoformat()` | `"2026-12-10"` | [date.today](https://docs.python.org/3/library/datetime.html#datetime.date.today), [isoformat](https://docs.python.org/3/library/datetime.html#datetime.date.isoformat) |
| Object key | `id(obj)` | Unique while the object lives | [id](https://docs.python.org/3/library/functions.html#id) |

**Original declarations: the view**

```text
void QGraphicsView::fitInView(const QRectF &rect, Qt::AspectRatioMode aspectRatioMode = Qt::IgnoreAspectRatio)
[override virtual protected] void QGraphicsView::resizeEvent(QResizeEvent *event)
```

**Documentation:** [fitInView](https://doc.qt.io/qt-5/qgraphicsview.html#fitInView): it "Scales the view matrix and scrolls the scroll bars to ensure that the scene rectangle rect fits inside the viewport." [Qt::KeepAspectRatio](https://doc.qt.io/qt-5/qt.html#AspectRatioMode-enum): "The size is scaled to a rectangle as large as possible inside a given rectangle, preserving the aspect ratio."
**Use case:** `ArenaView.resizeEvent` first calls `super().resizeEvent(event)` (the view updates its viewport), then `fitInView(self.sceneRect(), Qt.KeepAspectRatio)`. With the default `IgnoreAspectRatio`, panels would be stretched in a wide window.
**Why in `resizeEvent`:** the scaling is a property of the current size. Calling it once in `__init__` would fit the default size of a widget that is not shown yet; every resize of the window would then leave the field too big or too small.
**`setFocusPolicy(Qt.NoFocus)`:** a `QGraphicsView` normally takes the focus when clicked, and the keyboard would no longer reach the answer field. The arena never needs keys in the view.

**Original declarations: the overlay**

```text
geometry : QRect          (setGeometry(const QRect &))
rect : const QRect        (read-only: 0, 0, width, height)
[slot] void QWidget::raise()          PyQt5: raise_()
QColor::QColor(int r, int g, int b, int a = 255)
```

**Documentation:** [geometry](https://doc.qt.io/qt-5/qwidget.html#geometry-prop): "This property holds the geometry of the widget relative to its parent and excluding the window frame." [rect](https://doc.qt.io/qt-5/qwidget.html#rect-prop): "This property holds the internal geometry of the widget excluding any window frame." [raise](https://doc.qt.io/qt-5/qwidget.html#raise): "Raises this widget to the top of the parent widget's stack." `raise` is a Python keyword, so PyQt names the method **`raise_`**.
**Use case:** `PauseOverlay` is created with the arena screen as parent but **not added to any layout**. A layout would place it next to the other widgets. Without a layout it stays where `setGeometry` puts it: `parentWidget().rect()`, the parent's whole area in the parent's own coordinates, so it covers everything. `raise_()` puts it above its siblings, which were created earlier and would otherwise be drawn on top.
**Resizing:** the overlay does not follow the parent by itself. `ArenaScreen.resizeEvent` sets its geometry again while it is visible.

**The stylesheet traps.**
- The theme gives every `QWidget` the background colour (`QWidget { background: ... }`, Chapter 7). The title label of the overlay is a `QLabel`, so it would get an opaque box around its text. The rule `PauseOverlay QLabel { background: transparent; }` matches labels **inside** a `PauseOverlay`. The [selector documentation](https://doc.qt.io/qt-5/stylesheet-syntax.html#selector-types) describes the type selector ("Matches instances of QPushButton and of its subclasses") and the descendant selector. For a PyQt subclass the class name Qt sees is the Python class name: in the reference build `overlay.metaObject().className()` returned `'PauseOverlay'`, and a pixel inside the label had the same dark colour as the overlay around it.
- The overlay itself is not painted with the theme background, although `QWidget { ... }` matches it. The [stylesheet reference](https://doc.qt.io/qt-5/stylesheet-reference.html#list-of-stylable-widgets) explains that a QWidget subclass only draws a stylesheet background if its `paintEvent` asks the style to. `PauseOverlay.paintEvent` only fills its translucent colour, so that is what you see.

**Original declaration: the cannon**

```text
QGraphicsPolygonItem *QGraphicsScene::addPolygon(const QPolygonF &polygon, const QPen &pen = QPen(),
                                                 const QBrush &brush = QBrush())
```

**Documentation:** [addPolygon](https://doc.qt.io/qt-5/qgraphicsscene.html#addPolygon): "Creates and adds a polygon item to the scene, and returns the item pointer." [QPolygonF](https://doc.qt.io/qt-5/qpolygonf.html) can be built from a Python list of `QPointF`.
**Use case:** Three points around `CANNON`, no outline, green fill. `QPointF + QPointF` adds the coordinates.

**The lazy import.** `game_over.py` imports `ArenaScreen` ("play again"). `arena.py` needs `GameOverScreen` at the end of a run. If both imported each other at the top, Python would start executing one module, reach the import of the other, which imports the first one again, and find it half-initialised. This was tried in a copy of the reference build, with the import moved to the top of `arena.py`: `import ui.screens.menu` failed with `ImportError: cannot import name 'ArenaScreen' from partially initialized module 'ui.screens.arena' (most likely due to a circular import)`. The import inside `_game_over()` runs only when the method is called, long after both modules are loaded. The [Python FAQ](https://docs.python.org/3/faq/programming.html#what-are-the-best-practices-for-using-import-in-a-module) lists exactly this, moving an import into a function, as one way to handle circular imports. Chapter 14 solved the same problem by putting both classes into one module; here the screens are bigger, so they stay separate.

### 2. Writing the small example, from the first line

`playground/overlay_demo.py` shows the overlay technique alone: a translucent child widget that covers its parent and is toggled with Esc.

Imports: `sys`; `Qt`; `QColor`, `QKeySequence`, `QPainter`; `QApplication`, `QLabel`, `QShortcut`, `QVBoxLayout`, `QWidget`.

Define `class Overlay(QWidget)` with only a `paintEvent` that fills its rectangle with black at alpha 170.

Create the application and a window with a layout and one label. Create the overlay **with the window as parent**, but do not add it to the layout. Put a "Paused" label on it with `QLabel(text, overlay)` and `move(20, 20)`. Hide the overlay.

Write `toggle()`: if visible, hide; otherwise `setGeometry(window.rect())`, `raise_()`, `show()`. Print the new state.

Create a `QShortcut` for Esc on the window and connect it to `toggle`. Resize, show, run.

### 3. Complete small runnable example

`playground/overlay_demo.py`:

```python
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QKeySequence, QPainter
from PyQt5.QtWidgets import QApplication, QLabel, QShortcut, QVBoxLayout, QWidget


class Overlay(QWidget):
    def paintEvent(self, event) -> None:
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 170))


app = QApplication(sys.argv)
window = QWidget()
box = QVBoxLayout(window)
box.addWidget(QLabel("The game would be here. Press Esc."))
overlay = Overlay(window)                       # a child, but not in the layout
QLabel("Paused", overlay).move(20, 20)
overlay.hide()


def toggle() -> None:
    if overlay.isVisible():
        overlay.hide()
    else:
        overlay.setGeometry(window.rect())      # cover the whole parent
        overlay.raise_()                        # above the siblings
        overlay.show()
    print("paused" if overlay.isVisible() else "running")


QShortcut(QKeySequence(Qt.Key_Escape), window).activated.connect(toggle)
window.resize(360, 200)
window.show()
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\overlay_demo.py
```

**Expected:** A window with one line of text. Esc darkens the whole window and shows "Paused" in white at the top left; the text below remains visible through the dark layer. The terminal prints `paused`. Esc again: the layer disappears and `running` is printed. Resize the window while paused, and the layer does **not** follow: that is why the project re-applies the geometry in `resizeEvent`.
**Actual (2026-12-10):** Started offscreen and ran until it was stopped after 4 s, without errors. The Esc toggling was not exercised in this example; in the project it is tested by `test_escape_pauses_and_resumes` in Chapter 18.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `Overlay` with a label | `PauseOverlay` with title, Resume and Quit buttons and two signals | Buttons instead of only Esc |
| `toggle()` | `ArenaScreen.back()` (Esc) → `pause()` / `resume()` | Esc is the screen's back key (Chapter 7) |
| — | `self.paused` | `tick` and `_submit` do nothing while paused |
| — | `ArenaScreen.resizeEvent` | The overlay follows the window |

**How the arena connects the three parts.** The arena is the only place that knows the model (`ArcadeRun`), the scene items (`EnemyItem`, `Effects`) and the widgets:

```text
GameWindow._tick ──► ArenaScreen.tick(dt)
                       ├─ run.update(dt) ──► events ──► _handle(event)
                       │                                 spawned → new EnemyItem, enemy.height
                       │                                 landed  → burst, removeItem, HUD
                       │                                 over    → _game_over()
                       ├─ every enemy: item.setPos(...), item.set_targeted(...)
                       └─ effects.update(dt)
AnswerInput.submitted(text) ──► _submit(text) ──► run.answer(text)
                                                   None → red border, retry()
                                                   Hit  → reset(), _show_hit(hit)
```

**Enemies to items.** `self.items` maps `id(enemy)` to its `EnemyItem`. `id` is unique while the enemy lives, and the enemy lives as long as it is on the field. `Enemy` was made with `eq=False`, which also keeps it hashable, so the enemy itself could be the key. `id` is used because it makes the intent ("this object") explicit.

**From model units to scene units.** The scene has the same vertical scale as the model: `y` of an enemy is the panel's bottom, so the item's top-left is `y - height`. The horizontal `x` from 0 to 1 becomes `x × (SCENE_WIDTH - panel width)`, so even a panel at `x = 1.0` ends at the right edge.

**`enemy.height`.** When a panel spawns, the arena stores the panel's measured height in the model (Chapter 15 needs it for the room rule). After a hit that fills in a blank, the panel is measured again and the height is updated.

**The answer field.** `AnswerInput` from Chapter 8: `submitted(str)` on Enter, `reset()` clears it, `retry()` keeps and selects the text. The red border uses the same dynamic property and `repolish` technique as the Learning mode (Chapter 9), with a new rule `QLineEdit[state="wrong"]`.

**Which questions.** `arcade_questions(bank, progress)` returns the questions whose topic is complete, and `False`; or, if there are none, all questions and `True` (free play). It is a module-level function so a test can call it with a small bank (Chapter 18).

**The end of a run.** `_game_over()` books every `(question id, correct)` with `progress.record` (Chapter 5), adds the score to the XP, adds the high score with today's date, saves, and replaces the arena with the game-over screen. Like the typing results, the game-over screen is a screen without inputs and takes the focus itself.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 17.1 | CREATE | `ui/widgets/pause_overlay.py` | `PauseOverlay` | The pause layer | new |
| 17.2 | INSERT | `ui/theme.py` | after `QLabel#big` | 4 rules | existing |
| 17.3 | CREATE | `ui/screens/arena.py` | `ArenaView`, `arcade_questions`, `ArenaScreen` | The game screen | new |
| 17.4 | CREATE | `ui/screens/game_over.py` | `GameOverScreen` | Result and table | new |
| 17.5 | REPLACE | `settings.py` | `MODES` | Enable Arcade | existing |
| 17.6 | INSERT | `ui/screens/menu.py` | imports | | existing |
| 17.7 | INSERT | `ui/screens/menu.py` | `_activate` | Start the Arcade | existing |

**Source baseline:** Chapter 16; see the baseline line above for the edited files.

---

### IMPLEMENTATION STEP 17.1 — Create `ui/widgets/pause_overlay.py`

**Operation:** CREATE
**File:** `ui/widgets/pause_overlay.py`
**Where:** New file in `ui/widgets/`.
**Why:** The pause layer with two buttons.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── choice_bar.py
        ├── pause_overlay.py   <-- CREATE
        └── results_chart.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1; `pyqtSignal` and connecting a signal to a signal (Chapter 8); `setAutoDefault(True)` so Enter clicks a focused button (Chapter 9).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `Qt`, `pyqtSignal`; `QColor`, `QPainter`; `QLabel`, `QPushButton`, `QVBoxLayout`, `QWidget`.

Two class-level signals, `resumed` and `quit`.

`__init__(parent)`: pass the parent to `super()`; the comment says why that matters. A title label named `title`. Two buttons as **attributes** (a test clicks `quit_button`), both with `setAutoDefault(True)`. A vertical layout **on the overlay** (the overlay has a layout for its own children; it is just not in the parent's layout): stretch, the three widgets centred horizontally, stretch. Connect each button's `clicked` to the matching signal, so the arena connects to the overlay's signals and does not need to know the buttons. `hide()` at the end: child widgets are shown together with their parent, so without it the overlay would cover the arena from the start.

`open()`: geometry from the parent's rect, `raise_()`, `show()`, focus on Resume.

`paintEvent`: fill the rect with black at alpha 170.

**CODE TO ADD (complete new file):**

```python
"""A dark, see-through layer over a screen with Resume and Quit buttons."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class PauseOverlay(QWidget):
    resumed = pyqtSignal()
    quit = pyqtSignal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)          # a child widget is drawn on top of its parent's layout
        title = QLabel("Paused")
        title.setObjectName("title")
        self.resume_button = QPushButton("Resume    (Enter or Esc)")
        self.resume_button.setAutoDefault(True)
        self.quit_button = QPushButton("Quit to menu")
        self.quit_button.setAutoDefault(True)
        box = QVBoxLayout(self)
        box.addStretch(1)
        box.addWidget(title, 0, Qt.AlignHCenter)
        box.addWidget(self.resume_button, 0, Qt.AlignHCenter)
        box.addWidget(self.quit_button, 0, Qt.AlignHCenter)
        box.addStretch(1)
        self.resume_button.clicked.connect(self.resumed)
        self.quit_button.clicked.connect(self.quit)
        self.hide()

    def open(self) -> None:
        self.setGeometry(self.parentWidget().rect())   # cover the whole parent
        self.raise_()
        self.show()
        self.resume_button.setFocus()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 170))   # alpha 170 of 255: the game shows through
```

**AFTER:** `ui/widgets/pause_overlay.py` contains exactly the block above.

**Explanation:** Connecting `clicked` directly to `self.resumed` forwards the click as the overlay's own signal. `clicked` sends a `bool` (`checked`), and `resumed` takes no arguments. That is allowed: the [signals and slots overview](https://doc.qt.io/qt-5/signalsandslots.html) says a receiver "may have a shorter signature than the signal it receives because it can ignore extra arguments".

**Verify:** After Step 17.7.

---

### IMPLEMENTATION STEP 17.2 — Add the Arcade styles to the theme

**Operation:** INSERT
**File:** `ui/theme.py`
**Where:** Inside the string of `stylesheet()`, immediately **AFTER** the `QLabel#big` rule from Step 14.6.
**Source baseline:** `ui/theme.py` after Step 14.6.

**BEFORE (exact original neighboring lines copied from source):**

```python
    QLabel#big {{ color: {cfg.YELLOW}; font-size: 40pt; font-family: Consolas, monospace; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
```

**Sources and API choice:** Object-name, type/descendant and property selectors (Chapter 7, section 1 above).

**Original method and explanation:** See section 1.

**Writing walkthrough:** Four rules: the HUD (yellow monospace 14 pt), the high-score table (monospace 13 pt, so the columns line up), transparent labels inside the overlay, and a red border for a wrong answer in a line edit. Doubled braces, as always in this f-string.

**CODE TO INSERT (entire code for this step):**

```python
    QLabel#hud {{ color: {cfg.YELLOW}; font-family: Consolas, monospace; font-size: 14pt; }}
    QLabel#table {{ font-family: Consolas, monospace; font-size: 13pt; }}
    PauseOverlay QLabel {{ background: transparent; }}
    QLineEdit[state="wrong"] {{ border-color: {cfg.RED}; }}
```

**AFTER (the exact resulting surrounding code):**

```python
    QLabel#big {{ color: {cfg.YELLOW}; font-size: 40pt; font-family: Consolas, monospace; }}
    QLabel#hud {{ color: {cfg.YELLOW}; font-family: Consolas, monospace; font-size: 14pt; }}
    QLabel#table {{ font-family: Consolas, monospace; font-size: 13pt; }}
    PauseOverlay QLabel {{ background: transparent; }}
    QLineEdit[state="wrong"] {{ border-color: {cfg.RED}; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
```

**Explanation:** `QLineEdit[state="wrong"]` only changes the border colour; the border width and style come from the existing `QLineEdit` rule further down.

**Verify:** `.\.venv\Scripts\python.exe -c "from ui.theme import stylesheet; s = stylesheet(); print(s.count('{'), s.count('}'))"`
**Expected:** `27 27`.
**Actual:** Not run on your machine. The reference stylesheet has 27 of each.
**Do not change:** The other rules.

---

### IMPLEMENTATION STEP 17.3 — Create `ui/screens/arena.py`

**Operation:** CREATE
**File:** `ui/screens/arena.py`
**Where:** New file in `ui/screens/`.
**Why:** The Arcade screen.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── arena.py   <-- CREATE
        └── base.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1; `ArcadeRun`, `Event`, `Hit`, `FIELD_HEIGHT` (Chapter 15); `EnemyItem`, `Effects` (Chapter 16); `AnswerInput` (Chapter 8); `repolish` (Chapter 7); `Screen.back`, `entered`, `tick` (Chapters 7 and 13).

**Original method and explanation:** See section 1. From your own project:

```text
class AnswerInput(QWidget):  submitted = pyqtSignal(str);  edit;  reset();  retry();  lock()   (ui/widgets/answer_input.py)
def repolish(widget: QWidget) -> None                                                          (ui/theme.py)
def record(self, question_id: str, correct: bool) -> None                                      (core/progress.py)
```

**Writing walkthrough:**

Imports: `datetime`, `random`; `QPointF`, `Qt`; `QBrush`, `QColor`, `QPainter`, `QPen`, `QPolygonF`; `QFrame`, `QGraphicsScene`, `QGraphicsView`, `QHBoxLayout`, `QLabel`, `QVBoxLayout`; `settings as cfg`; the arcade names; `Effects`, `EnemyItem`, `Screen`, `repolish`, `AnswerInput`, `PauseOverlay`. Three constants: the scene size and the cannon position, centred, 30 units below the floor.

**`ArenaView(QGraphicsView)`**: in `__init__`, antialiasing, both scroll bars off, no frame, no focus, the background colour. `resizeEvent` as in section 1.

**`arcade_questions(bank, progress)`**: a list comprehension over `bank.questions.values()` with `progress.is_complete(q.topic)`, then the conditional return.

**`ArenaScreen.__init__(game, rng=None)`**: get the questions and the free-play flag; create the run; `items` and `paused`. Create the scene **with `self` as parent** (the screen owns it); add the floor line (`addLine` with four numbers) and the cannon. Create the view and the effects.

Then the widgets: the HUD label named `hud`; a notice that depends on `free_play`; the answer input with a placeholder text; the hint. A top row with the HUD (stretching) and the notice; the main column with the top row, the view (stretching), the answer field and the hint.

The overlay, created **after** the layout widgets, so it is the newest child; its two signals connected to `resume` and `_quit`. `answer.submitted` to `_submit`. Fill the HUD once.

**Screen hooks.** `entered` focuses the answer field. `back` (Esc) toggles pause. `tick(dt)`: nothing while paused; handle every event of `run.update(dt)` and stop after `over` (the screen is being replaced); place every panel and mark the target; update the effects. `resizeEvent` re-applies the overlay geometry while it is visible.

**`_x(enemy, item)`**: the horizontal mapping.

**`_handle(event)`**: `spawned`: create the item, store its height in the enemy, place it just above the field (its bottom at y 0), add it to the scene and the dict. `landed`: take the item out of the dict, burst red at the floor under its centre with 40 dots, remove it, update the HUD. `over`: `_game_over()`.

**`_submit(text)`**: ignore while paused or over. Ask the run. On `None`: set the `state` property to `"wrong"`, repolish, `retry()`. On a hit: clear the state, repolish, `reset()`, `_show_hit(hit)`. Update the HUD in both cases.

**`_show_hit(hit)`**: shoot from the cannon to the bottom centre of the panel. If destroyed: remove it from the dict, burst green at its centre, remove it from the scene. Otherwise `relayout()` and update the enemy's height.

**`_update_hud()`**: full hearts for the lives left, empty hearts for the lost ones, and the numbers.

**Pause and end.** `pause` and `resume` set the flag and open or hide the overlay; `resume` gives the focus back to the answer field. `_quit` pops the screen. `_game_over` as described in section 4, with the lazy import as its first line and a comment.

**CODE TO ADD (complete new file):**

```python
"""Arcade: code panels fall, you shoot them down by typing the answers."""
import datetime
import random

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QFrame, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QVBoxLayout

import settings as cfg
from core.arcade import FIELD_HEIGHT, ArcadeRun, Event, Hit
from ui.arena.effects import Effects
from ui.arena.enemy_item import EnemyItem
from ui.screens.base import Screen
from ui.theme import repolish
from ui.widgets.answer_input import AnswerInput
from ui.widgets.pause_overlay import PauseOverlay

SCENE_WIDTH = 1200.0
SCENE_HEIGHT = FIELD_HEIGHT + 60      # the field, the floor line and the cannon
CANNON = QPointF(SCENE_WIDTH / 2, FIELD_HEIGHT + 30)


class ArenaView(QGraphicsView):
    """Shows the whole scene, scaled to fit, whatever the window size."""

    def __init__(self, scene: QGraphicsScene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.NoFocus)   # the keyboard belongs to the answer field
        self.setBackgroundBrush(QColor(cfg.BG))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)


def arcade_questions(bank, progress) -> tuple[list, bool]:
    """Questions of finished lessons. Free play (every question) until one lesson is done."""
    unlocked = [q for q in bank.questions.values() if progress.is_complete(q.topic)]
    return (unlocked, False) if unlocked else (list(bank.questions.values()), True)


class ArenaScreen(Screen):
    def __init__(self, game, rng: random.Random | None = None):
        super().__init__(game)
        questions, free_play = arcade_questions(game.bank, game.progress)
        self.run = ArcadeRun(questions, rng)
        self.items: dict[int, EnemyItem] = {}      # id(enemy) -> its panel
        self.paused = False

        self.scene = QGraphicsScene(0, 0, SCENE_WIDTH, SCENE_HEIGHT, self)
        self.scene.addLine(0, FIELD_HEIGHT, SCENE_WIDTH, FIELD_HEIGHT, QPen(QColor(cfg.RED), 2))
        cannon = QPolygonF([CANNON + QPointF(-18, 18), CANNON + QPointF(0, -14), CANNON + QPointF(18, 18)])
        self.scene.addPolygon(cannon, QPen(Qt.NoPen), QBrush(QColor(cfg.GREEN)))
        self.view = ArenaView(self.scene)
        self.effects = Effects(self.scene, rng)

        self.hud = QLabel()
        self.hud.setObjectName("hud")
        notice = QLabel("Free play: every topic. Finish lessons to choose your Arcade topics."
                        if free_play else f"{len(questions)} questions from your finished lessons")
        notice.setObjectName("dim")
        self.answer = AnswerInput()
        self.answer.edit.setPlaceholderText("Type an answer (or a choice number) and press Enter")
        hint = QLabel("The lowest panel (green border) is checked first.    Esc: pause")
        hint.setObjectName("dim")

        top = QHBoxLayout()
        top.addWidget(self.hud, 1)
        top.addWidget(notice)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.addLayout(top)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.answer)
        layout.addWidget(hint)

        self.overlay = PauseOverlay(self)
        self.overlay.resumed.connect(self.resume)
        self.overlay.quit.connect(self._quit)
        self.answer.submitted.connect(self._submit)
        self._update_hud()

    # --- Screen hooks --------------------------------------------------------------
    def entered(self) -> None:
        self.answer.setFocus()

    def back(self) -> None:
        """Esc pauses instead of leaving; Esc again resumes."""
        if self.paused:
            self.resume()
        else:
            self.pause()

    def tick(self, dt: float) -> None:
        if self.paused:
            return
        for event in self.run.update(dt):
            self._handle(event)
            if event.kind == "over":
                return
        for enemy in self.run.enemies:
            item = self.items[id(enemy)]
            item.setPos(self._x(enemy, item), enemy.y - item.size.height())
            item.set_targeted(enemy is self.run.target)
        self.effects.update(dt)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.overlay.isVisible():
            self.overlay.setGeometry(self.rect())

    # --- the run -------------------------------------------------------------------
    def _x(self, enemy, item: EnemyItem) -> float:
        """Map the enemy's 0..1 position to a left edge that keeps the panel inside the scene."""
        return enemy.x * (SCENE_WIDTH - item.size.width())

    def _handle(self, event: Event) -> None:
        if event.kind == "spawned":
            item = EnemyItem(event.enemy)
            event.enemy.height = item.size.height()    # the model needs it to stack panels
            item.setPos(self._x(event.enemy, item), -item.size.height())
            self.scene.addItem(item)
            self.items[id(event.enemy)] = item
        elif event.kind == "landed":
            item = self.items.pop(id(event.enemy))
            self.effects.burst(QPointF(item.x() + item.size.width() / 2, FIELD_HEIGHT), cfg.RED, 40)
            self.scene.removeItem(item)
            self._update_hud()
        elif event.kind == "over":
            self._game_over()

    def _submit(self, text: str) -> None:
        if self.paused or self.run.over:
            return
        hit = self.run.answer(text)
        if hit is None:
            self.answer.edit.setProperty("state", "wrong")
            repolish(self.answer.edit)
            self.answer.retry()
        else:
            self.answer.edit.setProperty("state", "")
            repolish(self.answer.edit)
            self.answer.reset()
            self._show_hit(hit)
        self._update_hud()

    def _show_hit(self, hit: Hit) -> None:
        item = self.items[id(hit.enemy)]
        centre = item.pos() + QPointF(item.size.width() / 2, item.size.height())
        self.effects.shot(CANNON, centre, cfg.GREEN)
        if hit.destroyed:
            self.items.pop(id(hit.enemy))
            self.effects.burst(item.pos() + item.size.center(), cfg.GREEN)
            self.scene.removeItem(item)
        else:
            item.relayout()                                  # the solved blank is filled in
            hit.enemy.height = item.size.height()

    def _update_hud(self) -> None:
        run = self.run
        hearts = "♥" * run.lives + "♡" * (run.rules.lives - run.lives)
        self.hud.setText(f"Score {run.score}    ×{run.multiplier}    combo {run.combo}    "
                         f"Level {run.level}    {hearts}")

    # --- pause and end ---------------------------------------------------------------
    def pause(self) -> None:
        self.paused = True
        self.overlay.open()

    def resume(self) -> None:
        self.paused = False
        self.overlay.hide()
        self.answer.setFocus()

    def _quit(self) -> None:
        self.game.pop()

    def _game_over(self) -> None:
        from ui.screens.game_over import GameOverScreen   # imported here: game_over imports this module
        run, progress = self.run, self.game.progress
        for question_id, correct in run.results:
            progress.record(question_id, correct)
        progress.xp += run.score
        rank = progress.add_highscore(run.score, run.level, datetime.date.today().isoformat())
        saved = progress.save()
        self.game.replace(GameOverScreen(self.game, run, rank, saved))
```

**AFTER:** `ui/screens/arena.py` contains exactly the block above.

**Explanation:** `item.pos() + item.size.center()` is the centre of a panel in scene coordinates: `pos()` is its top-left corner in the scene, and `size.center()` the centre in local coordinates.

**Verify:** After Step 17.7.

---

### IMPLEMENTATION STEP 17.4 — Create `ui/screens/game_over.py`

**Operation:** CREATE
**File:** `ui/screens/game_over.py`
**Where:** New file in `ui/screens/`.
**Why:** The end of an Arcade run.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── arena.py
        ├── base.py
        └── game_over.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `shortcut()` (Chapter 13), the focus pattern of the typing results (Chapter 14), format specifications such as `{value:>7}` ([Format Specification Mini-Language](https://docs.python.org/3/library/string.html#format-specification-mini-language)).

**Original method and explanation:** `>` aligns right, `<` aligns left, the number is the field width. Right-aligned scores line up at their last digit.

**Writing walkthrough:** Imports: `Qt`, `QLabel`, `QVBoxLayout`, `ArcadeRun`, `ArenaScreen` (at the top: this direction of the cycle is fine), `Screen`, `shortcut`.

`__init__(game, run, rank, saved=True)`: `StrongFocus`. The title, the score as `big`. The accuracy as hits divided by all answers, 0 without answers. The details line. The rank message (with a warning if saving failed). The table: one formatted row per high score, numbered from 1, or "No highscores yet." as a fallback. The hint. Lay it out with the table aligned to the top and stretching. Enter (both keys) plays again; Esc is the inherited back, which pops to the menu.

`entered()` takes the focus. `again()` replaces this screen with a new arena.

**CODE TO ADD (complete new file):**

```python
"""After an Arcade run: the result and the highscore table."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QVBoxLayout

from core.arcade import ArcadeRun
from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen, shortcut


class GameOverScreen(Screen):
    def __init__(self, game, run: ArcadeRun, rank: int | None, saved: bool = True):
        super().__init__(game)
        self.setFocusPolicy(Qt.StrongFocus)
        heading = QLabel("Game over")
        heading.setObjectName("title")
        score = QLabel(f"{run.score}")
        score.setObjectName("big")
        answered = run.hits + run.misses
        accuracy = 100 * run.hits / answered if answered else 0
        details = QLabel(f"level {run.level}    ·    {run.kills} panels destroyed    ·    "
                         f"best combo {run.best_combo}    ·    accuracy {accuracy:.0f} %    ·    "
                         f"+{run.score} XP")
        details.setObjectName("dim")
        message = f"Rank {rank} in your highscores!" if rank else "Not in your top 10 this time."
        if not saved:
            message += "    (could not save progress)"
        place = QLabel(message)
        place.setObjectName("blurb")

        rows = [f"{number:>2}.  {entry['score']:>7}   level {entry['level']:<3} {entry['date']}"
                for number, entry in enumerate(game.progress.highscores, 1)]
        table = QLabel("\n".join(rows) or "No highscores yet.")
        table.setObjectName("table")
        hint = QLabel("Enter: play again    Esc: menu")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(90, 40, 90, 40)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(score)
        layout.addWidget(details)
        layout.addWidget(place)
        layout.addWidget(table, 1, Qt.AlignTop)
        layout.addWidget(hint)
        for key in ("Return", "Enter"):
            shortcut(self, key, self.again)

    def entered(self) -> None:
        self.setFocus()

    def again(self) -> None:
        self.game.replace(ArenaScreen(self.game))
```

**AFTER:** `ui/screens/game_over.py` contains exactly the block above.

**Explanation:** The arena was **replaced** by the game-over screen, so the menu is directly below it. Esc → `back()` → `pop()` → the menu.

**Verify:** After Step 17.7.

---

### IMPLEMENTATION STEP 17.5 — Enable Arcade in `settings.MODES`

**Operation:** REPLACE
**File:** `settings.py`
**Where:** `MODES`, the `GameMode("arcade", ...)` line.
**Source baseline:** `settings.py` after Step 14.9.

**BEFORE (exact original neighboring lines copied from source):**

```python
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots."),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.", "M4"),
```

**Sources and API choice:** As in Step 14.9.

**Original method and explanation:** No new API.

**Writing walkthrough:** Delete the last argument, `"M4"`.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
```

**AFTER (the exact resulting surrounding code):**

```python
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots."),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level."),
```

**Explanation:** The remaining modes still carry their milestones.

**Verify:** After Step 17.7.
**Do not change:** The other modes.

---

### IMPLEMENTATION STEP 17.6 — Import `ArenaScreen` in the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** The import block, immediately **BEFORE** `from ui.screens.base import Screen`.
**Source baseline:** `ui/screens/menu.py` after Step 14.11.

**BEFORE (exact original neighboring lines copied from source):**

```python
import settings as cfg
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen
```

**Sources and API choice:** A normal import, alphabetical (`arena` < `base`).

**Original method and explanation:** No new API.

**Writing walkthrough:** One line.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.arena import ArenaScreen
```

**AFTER (the exact resulting surrounding code):**

```python
import settings as cfg
from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen
```

**Explanation:** The menu imports only the arena. The game-over module is loaded the first time a run ends.

**Verify:** `.\.venv\Scripts\python.exe -c "import ui.screens.menu, ui.screens.game_over; print('imports ok')"`
**Expected:** `imports ok`. This also proves the cycle is broken: `game_over` imports `arena`, and `arena` does not import `game_over` at module level.
**Actual:** Not run on your machine; the reference modules import.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 17.7 — Start the Arcade from `_activate`

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** `MenuScreen._activate`, immediately **AFTER** the `typing` branch from Step 14.11. It is the end of the file.
**Source baseline:** `ui/screens/menu.py` after Step 17.6.

**BEFORE (exact original neighboring lines copied from source):**

```python
        elif mode.key == "typing":
            self.game.push(TypingMenuScreen(self.game))
```

**Sources and API choice:** `GameWindow.push`.

**Original method and explanation:** No new API.

**Writing walkthrough:** One more `elif` for `"arcade"`.

**CODE TO INSERT (entire code for this step):**

```python
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
```

**AFTER (the exact resulting surrounding code):**

```python
        elif mode.key == "typing":
            self.game.push(TypingMenuScreen(self.game))
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
```

**Explanation:** The arena is **pushed** onto the menu. Quit in the pause menu pops it; the game-over screen replaces it and pops back to the menu on Esc.

**Verify:** `.\.venv\Scripts\python.exe main.py` and follow section 6; then `.\.venv\Scripts\python.exe -m pytest -q`.
**Expected:** Arcade starts; `67 passed`.
**Actual:** Not run on your machine. The reference build at this stage gave `67 passed`, started offscreen, and was driven by a script that rendered a hit with its shot line, the pause overlay and the game-over screen with the table. Those images were inspected.

### 6. Expected behavior and debugging

Run `.\.venv\Scripts\python.exe main.py` and choose **Arcade**:

1. A panel slides in at once. The lowest panel has a green border.
2. Type a correct answer + Enter: a green line from the cannon, the panel bursts (or its next blank turns green). The score and combo grow.
3. Type nonsense + Enter: the answer field gets a red border and the text stays selected.
4. Esc: everything stops under a dark layer. Esc or Enter: it continues. Resize the window while paused: the layer still covers everything.
5. Let three panels land: the game-over screen with your rank. Enter: a new run. Esc: the menu.

**Panels are stretched or tiny:** `fitInView` is not called in `resizeEvent`, or without `Qt.KeepAspectRatio`.
**Typing does nothing after a click into the field:** the view took the focus; `setFocusPolicy(Qt.NoFocus)` is missing.
**The overlay is hidden behind the field:** `raise_()` is missing.
**`ImportError: cannot import name 'ArenaScreen' from partially initialized module`:** `arena.py` imports `game_over` at the top. Move the import into `_game_over()`.
**`KeyError` in `tick`:** an enemy has no item. Every `spawned` event must be handled; check that `_handle` is called for every event of `run.update`.

### 7. Checkpoint

- **Taught:** `fitInView` in `resizeEvent`; view settings for a game field; overlays as un-laid-out children with `setGeometry`, `raise_` and a translucent `paintEvent`; type and descendant selectors for PyQt classes; stylesheets and custom `paintEvent`; `QPolygonF`; forwarding signals; mapping model units to scene units; circular imports and lazy imports.
- **Implemented:** Not yet: Steps 17.1–17.7 are ready to apply.
- **Verified:** The small example started. In the reference build: 67 tests passed at this stage; the arena, pause and game-over screens were rendered and inspected; the overlay label's background was checked to be transparent.
- **Pending:** Chapter 18 adds the arena UI tests and closes M3 + M4.
