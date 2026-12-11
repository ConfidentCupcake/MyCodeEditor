# CHAPTER 14: Typing menu, run, results and personal bests

## LESSON 14: Screens around a widget, a chart with QPainter, fading the chrome

**Behavior:**

- **Menu → Typing** (no longer "coming in M3") opens the **typing menu**: *Time 15 s*, *30 s*, *60 s*, *120 s* and *Snippet*. Each entry shows your best WPM once you have one. Enter starts, Esc goes back.
- The **run screen** shows the mode title, the typing view and a key hint. The first key starts the clock. The title and the hint **fade out** in 300 ms, so only the code and the counter remain.
- Time modes: the counter shows the seconds left; at 0 the run ends. Snippet: the counter shows `typed / total`; the run ends with the last character. Every second a sample is taken for the chart.
- **Ctrl+R** starts a new text in the same mode. **Esc** goes back to the typing menu.
- The **results screen**: big WPM and accuracy; raw WPM, consistency, correct and wrong characters, time; a **chart** of WPM over time with red crosses where you made mistakes; "New personal best" or your best so far; the XP you earned. **Enter** or **Ctrl+R** starts the same mode again, **Esc** returns to the typing menu.
- Bests and XP are saved in `progress.json`. XP for a run is `round(wpm × accuracy / 1000)`, plus 10 for a new personal best.

**Baseline:** Chapter 13 is done. `core/progress.py`, `tests/test_progress.py`, `ui/theme.py`, `settings.py` and `ui/screens/menu.py` are as left by the M1 + M2 guide and Chapter 12.

### 1. From the behavior to the API

- "A line chart" → there is no chart widget in plain Qt Widgets (QtCharts is a separate module and package). Draw it with **`QPainter`**: a **`QPainterPath`** for each line, **`QPen`** for colour and width. Mapping values to pixels is your own small function.
- "Fade a widget out" → widgets have no opacity property, but a **`QGraphicsOpacityEffect`** has one, and **`QPropertyAnimation`** can animate any Qt property by name. Search *Qt fade out widget*.
- "Two numbers above two captions" → **`QGridLayout.addWidget(widget, row, column)`**.
- "Remember the best result" → two more fields in `Progress` (Chapter 5).
- "Test with time that does not pass by itself" → replace the view's `clock` with a callable object, a *fake clock*.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| A polyline | `QPainterPath(start)`, `.lineTo(point)`, `QPainter.drawPath(path)` | | [lineTo](https://doc.qt.io/qt-5/qpainterpath.html#lineTo), [drawPath](https://doc.qt.io/qt-5/qpainter.html#drawPath) |
| Pen | `QPen(colour, width)` | Line colour and width | [QPen](https://doc.qt.io/qt-5/qpen.html#QPen-3) |
| Smooth lines | `painter.setRenderHint(QPainter.Antialiasing)` | | [setRenderHint](https://doc.qt.io/qt-5/qpainter.html#setRenderHint) |
| Text in a rectangle | `drawText(QRectF, flags, text)` | Alignment flags | [drawText](https://doc.qt.io/qt-5/qpainter.html#drawText) |
| Lines | `drawLine(QPointF, QPointF)` | Grid and crosses | [drawLine](https://doc.qt.io/qt-5/qpainter.html#drawLine) |
| Opacity of a widget | `QGraphicsOpacityEffect(widget)`, `widget.setGraphicsEffect(effect)`, `effect.setOpacity(x)` | 0.0–1.0 | [opacity](https://doc.qt.io/qt-5/qgraphicsopacityeffect.html#opacity-prop), [setGraphicsEffect](https://doc.qt.io/qt-5/qwidget.html#setGraphicsEffect) |
| Animate a property | `QPropertyAnimation(target, b"opacity", parent)`, `setEndValue`, `start(DeleteWhenStopped)` | | [QPropertyAnimation](https://doc.qt.io/qt-5/qpropertyanimation.html#QPropertyAnimation-1), [DeletionPolicy](https://doc.qt.io/qt-5/qabstractanimation.html#DeletionPolicy-enum) |
| Grid | `QGridLayout.addWidget(w, row, column)` | | [addWidget](https://doc.qt.io/qt-5/qgridlayout.html#addWidget-1) |
| Round up | `math.ceil` | Axis maximum | [math.ceil](https://docs.python.org/3/library/math.html#math.ceil) |
| A callable object | `__call__` | `clock()` works on an instance | [object.\_\_call\_\_](https://docs.python.org/3/reference/datamodel.html#object.__call__) |

**Original declarations: chart painting**

```text
QPainterPath::QPainterPath(const QPointF &startPoint)
void QPainterPath::lineTo(const QPointF &endPoint)
void QPainter::drawPath(const QPainterPath &path)
QPen::QPen(const QBrush &brush, qreal width, Qt::PenStyle style = Qt::SolidLine, ...)
void QPainter::drawText(const QRectF &rectangle, int flags, const QString &text, QRectF *boundingRect = nullptr)
```

PyQt5: `lineTo(self, p: Union[QPointF, QPoint])`, `drawText(self, rectangle: QRectF, flags: int, text: Optional[str])`. `QPen(QColor, float)` works because a `QColor` converts to a `QBrush`.

**Documentation:** [QPainterPath::lineTo](https://doc.qt.io/qt-5/qpainterpath.html#lineTo), [QPainter::drawPath](https://doc.qt.io/qt-5/qpainter.html#drawPath), [QPen](https://doc.qt.io/qt-5/qpen.html#QPen-3), [drawText](https://doc.qt.io/qt-5/qpainter.html#drawText), [Qt::AlignmentFlag](https://doc.qt.io/qt-5/qt.html#AlignmentFlag-enum).
**Use case:** One path per line: the average WPM (green, 2.5 px) and the WPM in each second (grey, 1 px). Axis labels are drawn into small rectangles with `Qt.AlignRight | Qt.AlignVCenter`.
**The mapping:** `to_pixels(seconds, wpm)` turns data into a point inside `plot`, the chart area without its margins. x grows to the right with time. y must be **flipped**, because pixel y grows downwards while WPM grows upwards: `plot.bottom() - wpm / max_wpm * plot.height()`.

**Original declarations: fading**

```text
QGraphicsOpacityEffect::QGraphicsOpacityEffect(QObject *parent = nullptr)
opacity : qreal                                   (setOpacity(qreal opacity))
void QWidget::setGraphicsEffect(QGraphicsEffect *effect)
QPropertyAnimation::QPropertyAnimation(QObject *target, const QByteArray &propertyName, QObject *parent = nullptr)
[slot] void QAbstractAnimation::start(QAbstractAnimation::DeletionPolicy policy = KeepWhenStopped)
```

**Documentation:** [opacity](https://doc.qt.io/qt-5/qgraphicsopacityeffect.html#opacity-prop): "The value should be in the range of 0.0 to 1.0, where 0.0 is fully transparent and 1.0 is fully opaque. By default, the opacity is 0.7." [setGraphicsEffect](https://doc.qt.io/qt-5/qwidget.html#setGraphicsEffect): an effect already installed is deleted when a new one is set. [DeletionPolicy](https://doc.qt.io/qt-5/qabstractanimation.html#DeletionPolicy-enum): `DeleteWhenStopped` means "The animation will be automatically deleted when stopped."
**Use case:** One effect per faded label. On the first key, animate its `opacity` to 0.0.
**Parameters:**
- `propertyName` is **bytes**: `b"opacity"`. It names the Qt property; PyQt does not accept a `str` here.
- The start value is omitted. Then the animation starts from the property's current value.
- `DeleteWhenStopped`: the animation object deletes itself after 300 ms, so the screen does not collect a new object every run.
**Trap: the default opacity is 0.7.** A freshly created effect makes the widget 70 % opaque. `restart()` sets every effect to `1.0` explicitly, which also undoes the fade of the previous run.
**Ownership:** `setGraphicsEffect` makes the widget the effect's owner, so the Python list `self.effects` only keeps references for later use.

**Original declaration: `__call__`**

```text
object.__call__(self[, args...])
```

**Documentation:** [object.\_\_call\_\_](https://docs.python.org/3/reference/datamodel.html#object.__call__): it is called when the instance is "called" as a function.
**Use case:** `FakeClock` has `now` and a `__call__` that returns it. The view calls `self.clock()` without knowing whether it is `time.monotonic` or a test's fake clock. The test moves time with `clock.now += 0.2`.

### 2. Writing the small examples, from the first line

**`playground/chart_demo.py`** draws six WPM values as a green line and fades a label out after one second.

Import `sys`; `QAbstractAnimation`, `QPointF`, `QPropertyAnimation` and `QTimer`; `QColor`, `QPainter`, `QPainterPath` and `QPen`; and the widget classes including `QGraphicsOpacityEffect`. Define `VALUES`.

Write `class Chart(QWidget)` with only a `paintEvent`. Create the painter and turn on antialiasing. Compute the usable width and height. Define the nested function `to_pixels(index, value)` with the flipped y. Start a `QPainterPath` at the first point, `lineTo` every other point, set a green pen 2.5 wide, `drawPath`.

At module level: create the application and a window, a label, an opacity effect **with the label as parent**, and install it with `setGraphicsEffect`. Lay out the label and the chart. Write `fade()`: a property animation on `effect` with `b"opacity"` and the window as parent, 500 ms, end value 0.0, a `finished` connection that prints the final opacity, started with `DeleteWhenStopped`. Call it once after a second with `QTimer.singleShot(1000, fade)` ([singleShot](https://doc.qt.io/qt-5/qtimer.html#singleShot)). Show and run.

**`playground/test_fake_clock.py`** defines `FakeClock` with `now = 1000.0` and `__call__`, and a test that reads it, moves it by 2.5 and checks the difference.

### 3. Complete small runnable examples

`playground/chart_demo.py`:

```python
import sys

from PyQt5.QtCore import QAbstractAnimation, QPointF, QPropertyAnimation, QTimer
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QApplication, QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

VALUES = [40, 55, 48, 62, 60, 71]


class Chart(QWidget):
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width, height = self.width() - 20, self.height() - 20

        def to_pixels(index: int, value: float) -> QPointF:
            return QPointF(10 + index / (len(VALUES) - 1) * width, 10 + height - value / 80 * height)

        path = QPainterPath(to_pixels(0, VALUES[0]))
        for index, value in enumerate(VALUES[1:], 1):
            path.lineTo(to_pixels(index, value))
        painter.setPen(QPen(QColor("#3fb950"), 2.5))
        painter.drawPath(path)


app = QApplication(sys.argv)
window = QWidget()
label = QLabel("This text fades out after one second")
effect = QGraphicsOpacityEffect(label)
label.setGraphicsEffect(effect)          # the label now owns the effect
box = QVBoxLayout(window)
box.addWidget(label)
box.addWidget(Chart(), 1)


def fade() -> None:
    animation = QPropertyAnimation(effect, b"opacity", window)
    animation.setDuration(500)
    animation.setEndValue(0.0)
    animation.finished.connect(lambda: print("opacity now", effect.opacity()))
    animation.start(QAbstractAnimation.DeleteWhenStopped)


QTimer.singleShot(1000, fade)
window.resize(400, 260)
window.show()
sys.exit(app.exec_())
```

`playground/test_fake_clock.py`:

```python
class FakeClock:
    """Time that only moves when the test says so."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_fake_clock_moves_only_when_told():
    clock = FakeClock()
    start = clock()
    clock.now += 2.5
    assert clock() - start == 2.5
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\chart_demo.py
```

```powershell
.\.venv\Scripts\python.exe -m pytest playground\test_fake_clock.py -q
```

**Expected:** A window with a label and a green line rising from left to right. After one second the label fades out within half a second and the terminal prints `opacity now 0.0`. The test prints `1 passed`.
**Actual (2026-12-10):** `chart_demo.py` ran offscreen, printed `opacity now 0.0` and kept running until it was stopped after 4 s; the drawing was not looked at for this example. The test gave `1 passed`.

### 4. Applying the examples to the project

| Example | Project | Change |
|---|---|---|
| One line, fixed values | `ResultsChart(samples)` | Two lines from `chart_points(samples)`, grid, labels, legend, error crosses |
| Fixed maximum 80 | `max(20, ceil(top / 20) * 20)` | The axis fits the run |
| One faded label | Title and hint of `TypingScreen` | Faded on `view.started` |
| `QTimer.singleShot` | `Screen.tick(dt)` from the game loop | Countdown and samples |
| — | `TypingMenuScreen`, `TypingScreen`, `TypingResultsScreen` | The three screens |
| — | `Progress.record_typing`, `best_wpm` | Saved bests and XP |
| `FakeClock` | `tests/test_typing_ui.py` | Full runs in milliseconds |

**`chart_points(samples)`** is a plain function at module level, so it is easy to read and test. For each sample it returns `(seconds, average WPM so far, WPM in this second, new errors in this second)`, using the previous sample for the differences. Samples with no time difference are skipped, so there is never a division by zero.

**How a run ends.** Snippet: the view emits `finished` from `_moved()`. Time: `TypingScreen.tick` sees `elapsed >= limit`, first takes the samples up to the limit, then calls `session.finish(started + limit)`. Both paths call `_show_results()`. It books the run in `Progress`, saves, and **replaces** the run screen with the results screen. `replace` keeps the typing menu underneath, so Esc on the results goes back to it.

**Why the results screen takes the focus itself.** It has no input widget. With `setFocusPolicy(Qt.StrongFocus)` and `setFocus()` in `entered()`, the screen is the focus widget, so its `WidgetWithChildrenShortcut` shortcuts (Enter, Ctrl+R, Esc) work.

**Why the module is `typing_run.py`.** If a file named `typing.py` were in a folder that is on `sys.path` (when you run a script from that folder, its folder is the first entry), `import typing` anywhere would load *your* file instead of the standard library, with confusing errors. Inside the `ui.screens` package it would be imported as `ui.screens.typing` and would be safe, but avoiding standard-library names costs nothing. See [the module search path](https://docs.python.org/3/tutorial/modules.html#the-module-search-path).

**Rounding.** `round(4.5)` is `4` in Python, not 5: `round` rounds halves to the even neighbour ([round](https://docs.python.org/3/library/functions.html#round)). The progress test uses exactly that case: 50 WPM × 90 % / 1000 = 4.5 → 4 XP, plus 10 for the new best.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 14.1 | INSERT | `core/progress.py` | `__init__` | `typing` data | existing |
| 14.2 | INSERT | `core/progress.py` | before `is_complete` | `record_typing`, `best_wpm` | existing |
| 14.3 | REPLACE | `core/progress.py` | `save()` | Save `typing` | existing |
| 14.4 | INSERT | `tests/test_progress.py` | end of file | Test the bests | existing |
| 14.5 | CREATE | `ui/widgets/results_chart.py` | `chart_points`, `ResultsChart` | The chart | new |
| 14.6 | INSERT | `ui/theme.py` | stylesheet | `QLabel#big` | existing |
| 14.7 | CREATE | `ui/screens/typing_run.py` | `TypingScreen`, `TypingResultsScreen` | Run and results | new |
| 14.8 | CREATE | `ui/screens/typing_menu.py` | `TypingMenuScreen` | Choose the mode | new |
| 14.9 | REPLACE | `settings.py` | `MODES` | Enable Typing | existing |
| 14.10 | INSERT | `ui/screens/menu.py` | imports | | existing |
| 14.11 | INSERT | `ui/screens/menu.py` | `_activate` | Open the typing menu | existing |
| 14.12 | CREATE | `tests/test_typing_ui.py` | 4 tests | | new |

`typing_run.py` comes before `typing_menu.py` because the menu imports it.

**Source baseline:** Chapter 13. `core/progress.py` from Step 5.1, `tests/test_progress.py` from Step 5.3, `ui/theme.py` from Step 7.1, `ui/screens/menu.py` after Step 9.4 of the M1 + M2 guide; `settings.py` after Step 12.11.

---

### IMPLEMENTATION STEP 14.1 — Add the `typing` data to `Progress.__init__`

**Operation:** INSERT
**File:** `core/progress.py`
**Where:** `Progress.__init__`, immediately **AFTER** the `self.questions` line.
**Source baseline:** `core/progress.py` from Step 5.1 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.lessons: set[str] = set(data.get("lessons", []))
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))

    @classmethod
```

**Sources and API choice:** The same `data.get(key, default)` pattern as the other fields (Chapter 5).

**Original method and explanation:** No new API.

**Writing walkthrough:** One line: `self.typing` from `data.get("typing", {})`, copied with `dict()`. The key is the typing mode, the value is `{"best_wpm": float, "runs": int}`. An old `progress.json` without `"typing"` loads as an empty dict, so existing players lose nothing.

**CODE TO INSERT (entire code for this step):**

```python
        self.typing: dict[str, dict] = dict(data.get("typing", {}))   # typing mode -> best and runs
```

**AFTER (the exact resulting surrounding code):**

```python
        self.lessons: set[str] = set(data.get("lessons", []))
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))
        self.typing: dict[str, dict] = dict(data.get("typing", {}))   # typing mode -> best and runs

    @classmethod
```

**Explanation:** Without Step 14.3 the data would be read but never written.

**Verify:** After Step 14.4.
**Do not change:** The other fields.

---

### IMPLEMENTATION STEP 14.2 — Add `record_typing` and `best_wpm`

**Operation:** INSERT
**File:** `core/progress.py`
**Where:** `class Progress`, immediately **BEFORE** `def is_complete`.
**Source baseline:** `core/progress.py` after Step 14.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
    def complete_lesson(self, topic_id: str, points: int) -> None:
        self.lessons.add(topic_id)
        self.xp += points

    def is_complete(self, topic_id: str) -> bool:
```

**Sources and API choice:** `dict.setdefault` (Chapter 5, `record`), `round` (section 4).

**Original method and explanation:** `dict.setdefault(key, default)` returns the existing value, or inserts `default` and returns it ([dict.setdefault](https://docs.python.org/3/library/stdtypes.html#dict.setdefault)).

**Writing walkthrough:**

`record_typing(mode_key, wpm, accuracy)` returns a tuple `(earned XP, new best?)`. Get or create the entry. Count the run. A new best is a WPM strictly greater than the stored one; store it rounded to one decimal. Compute `earned`, add it to `self.xp`, return both values. Rounding the stored best keeps `progress.json` readable.

`best_wpm(mode_key)` reads the best with two `.get` calls, so an unknown mode returns `0.0` instead of raising.

**CODE TO INSERT (entire code for this step):**

```python
    def record_typing(self, mode_key: str, wpm: float, accuracy: float) -> tuple[int, bool]:
        """Book a typing run. Returns (XP earned, whether it is a new personal best)."""
        entry = self.typing.setdefault(mode_key, {"best_wpm": 0.0, "runs": 0})
        entry["runs"] += 1
        new_best = wpm > entry["best_wpm"]
        if new_best:
            entry["best_wpm"] = round(wpm, 1)
        earned = round(wpm * accuracy / 1000) + (10 if new_best else 0)
        self.xp += earned
        return earned, new_best

    def best_wpm(self, mode_key: str) -> float:
        return self.typing.get(mode_key, {}).get("best_wpm", 0.0)

```

**AFTER (the exact resulting surrounding code):**

```python
    def complete_lesson(self, topic_id: str, points: int) -> None:
        self.lessons.add(topic_id)
        self.xp += points

    def record_typing(self, mode_key: str, wpm: float, accuracy: float) -> tuple[int, bool]:
        """Book a typing run. Returns (XP earned, whether it is a new personal best)."""
        entry = self.typing.setdefault(mode_key, {"best_wpm": 0.0, "runs": 0})
        entry["runs"] += 1
        new_best = wpm > entry["best_wpm"]
        if new_best:
            entry["best_wpm"] = round(wpm, 1)
        earned = round(wpm * accuracy / 1000) + (10 if new_best else 0)
        self.xp += earned
        return earned, new_best

    def best_wpm(self, mode_key: str) -> float:
        return self.typing.get(mode_key, {}).get("best_wpm", 0.0)

    def is_complete(self, topic_id: str) -> bool:
```

**Explanation:** `Progress` decides the XP rule, not the screen. Arcade (Chapter 17) and later modes book their XP here too.

**Verify:** After Step 14.4.
**Do not change:** `record`, `complete_lesson`, `is_complete`.

---

### IMPLEMENTATION STEP 14.3 — Save the typing data

**Operation:** REPLACE
**File:** `core/progress.py`
**Where:** `Progress.save()`, the line that builds `data`.
**Source baseline:** `core/progress.py` after Step 14.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions}
        try:
```

**Sources and API choice:** The dict that `json.dumps` writes (Chapter 5).

**Original method and explanation:** No new API.

**Writing walkthrough:** Replace the one-line dict with a two-line dict that also contains `"typing": self.typing`. The continuation line is indented to line up inside the braces.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing}
```

**AFTER (the exact resulting surrounding code):**

```python
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing}
        try:
```

**Explanation:** `json.dumps` writes nested dicts as they are; no conversion needed.

**Verify:** After Step 14.4.
**Do not change:** The atomic write below.

---

### IMPLEMENTATION STEP 14.4 — Test the typing results in `tests/test_progress.py`

**Operation:** INSERT
**File:** `tests/test_progress.py`
**Where:** The end of the file, after `test_score_points`.
**Source baseline:** `tests/test_progress.py` from Step 5.3 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
    assert score.add(question, mistakes=1, revealed=True) == 0
    assert (score.points, score.total) == (30, 3)
```

**Sources and API choice:** `tmp_path` (Chapter 5).

**Original method and explanation:** No new API.

**Writing walkthrough:** Two blank lines and one test. Book a first run (new best, 4 + 10 XP) and a slower second run (not a best, 4 XP), save, load again, and check the best, the run count, an unknown mode and the total XP.

**CODE TO INSERT (entire code for this step):**

```python


def test_typing_results_are_saved(tmp_path):
    path = tmp_path / "progress.json"
    progress = Progress.load(path)
    assert progress.record_typing("time30", 50.0, 90.0) == (14, True)    # 50 * 90 / 1000 = 4.5 -> 4, + 10
    assert progress.record_typing("time30", 40.0, 100.0) == (4, False)
    assert progress.save()
    again = Progress.load(path)
    assert again.best_wpm("time30") == 50.0 and again.typing["time30"]["runs"] == 2
    assert again.best_wpm("snippet") == 0.0 and again.xp == 18
```

**AFTER (the exact resulting surrounding code):**

```python
    assert score.add(question, mistakes=1, revealed=True) == 0
    assert (score.points, score.total) == (30, 3)


def test_typing_results_are_saved(tmp_path):
    path = tmp_path / "progress.json"
    progress = Progress.load(path)
    assert progress.record_typing("time30", 50.0, 90.0) == (14, True)    # 50 * 90 / 1000 = 4.5 -> 4, + 10
    assert progress.record_typing("time30", 40.0, 100.0) == (4, False)
    assert progress.save()
    again = Progress.load(path)
    assert again.best_wpm("time30") == 50.0 and again.typing["time30"]["runs"] == 2
    assert again.best_wpm("snippet") == 0.0 and again.xp == 18
```

**Explanation:** Loading again from disk is the important part: it proves that Step 14.3 writes the data.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q tests\test_progress.py`
**Expected:** `4 passed`.
**Actual:** Not run on your machine. In the reference build the file had 4 passing tests at this stage.
**Do not change:** The existing tests.

---

### IMPLEMENTATION STEP 14.5 — Create `ui/widgets/results_chart.py`

**Operation:** CREATE
**File:** `ui/widgets/results_chart.py`
**Where:** New file in `ui/widgets/`.
**Why:** The WPM chart of the results screen.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── results_chart.py   <-- CREATE
        └── typing_view.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. `QFontMetricsF.horizontalAdvance` (Chapter 13) places the legend entries side by side.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `math`; `QPointF`, `QRectF`, `Qt`; `QColor`, `QFontMetricsF`, `QPainter`, `QPainterPath`, `QPen`; `QWidget`; `settings as cfg`.

`chart_points(samples)`: keep `previous = (0.0, 0, 0)`. For each sample compute `span`; skip it if `seconds` or `span` is not positive. The average is `keystrokes / 5 / (seconds / 60)`; the current value uses the differences to `previous` and `span`. Append the 4-tuple and move `previous` on.

`ResultsChart.__init__(samples, parent)`: compute the points once, set a minimum height of 200.

`paintEvent`: painter with antialiasing, fill the background with the panel colour. With fewer than two points, draw "Not enough data for a chart" centred and return. Otherwise define `plot` with `adjusted(48, 28, -16, -28)`: room for the y labels on the left and the legend on top. Compute `max_seconds` and `max_wpm`, define `to_pixels`.

Draw five horizontal grid lines in the border colour, then (in a second loop with the dim pen) the five y labels right-aligned to the left of the plot, the total time at the bottom right, and the legend: each entry in its own colour, the x position moved by the text's advance plus 24 pixels.

Draw the two lines with a loop over `(value_index, colour, width)` tuples, so the same five lines build both paths. The grey line comes first, so the green line is painted on top.

Draw a red cross (two short lines) at every point whose `new_errors` is not zero.

**CODE TO ADD (complete new file):**

```python
"""WPM over time with error marks, painted with QPainter."""
import math

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QWidget

import settings as cfg


def chart_points(samples: list[tuple[float, int, int]]):
    """(seconds, average wpm, wpm in that second, new errors in that second) per sample."""
    points, previous = [], (0.0, 0, 0)
    for seconds, keystrokes, errors in samples:
        span = seconds - previous[0]
        if seconds <= 0 or span <= 0:
            continue
        average = keystrokes / 5 / (seconds / 60)
        current = (keystrokes - previous[1]) / 5 / (span / 60)
        points.append((seconds, average, current, errors - previous[2]))
        previous = (seconds, keystrokes, errors)
    return points


class ResultsChart(QWidget):
    def __init__(self, samples: list[tuple[float, int, int]], parent=None):
        super().__init__(parent)
        self.points = chart_points(samples)
        self.setMinimumHeight(200)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(cfg.PANEL))
        dim = QColor(cfg.DIM)
        if len(self.points) < 2:
            painter.setPen(dim)
            painter.drawText(QRectF(self.rect()), Qt.AlignCenter, "Not enough data for a chart")
            return
        plot = QRectF(self.rect()).adjusted(48, 28, -16, -28)
        max_seconds = self.points[-1][0]
        top_value = max(max(average, current) for _, average, current, _ in self.points)
        max_wpm = max(20, math.ceil(top_value / 20) * 20)   # round up to a multiple of 20

        def to_pixels(seconds: float, wpm: float) -> QPointF:
            return QPointF(plot.left() + seconds / max_seconds * plot.width(),
                           plot.bottom() - wpm / max_wpm * plot.height())

        # Grid and labels
        painter.setPen(QPen(QColor(cfg.BORDER), 1))
        for step in range(5):
            wpm = max_wpm * step / 4
            y = to_pixels(0, wpm).y()
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        painter.setPen(dim)
        for step in range(5):
            wpm = max_wpm * step / 4
            y = to_pixels(0, wpm).y()
            painter.drawText(QRectF(0, y - 10, plot.left() - 8, 20), Qt.AlignRight | Qt.AlignVCenter,
                             f"{wpm:.0f}")
        painter.drawText(QRectF(plot.left(), plot.bottom() + 4, plot.width(), 20), Qt.AlignRight,
                         f"{max_seconds:.0f} s")
        # The legend: each entry in the colour of its line
        x = plot.left()
        for text, colour in (("— average wpm", QColor(cfg.GREEN)), ("— wpm per second", dim),
                             ("× mistakes", QColor(cfg.RED))):
            painter.setPen(colour)
            painter.drawText(QPointF(x, 18), text)
            x += QFontMetricsF(painter.font()).horizontalAdvance(text) + 24

        # The two lines: thin and dim for each second, thick and green for the average
        for value_index, colour, width in ((2, dim, 1.0), (1, QColor(cfg.GREEN), 2.5)):
            path = QPainterPath(to_pixels(self.points[0][0], self.points[0][value_index]))
            for point in self.points[1:]:
                path.lineTo(to_pixels(point[0], point[value_index]))
            painter.setPen(QPen(colour, width))
            painter.drawPath(path)

        # A red cross on every second that had mistakes
        painter.setPen(QPen(QColor(cfg.RED), 2))
        for seconds, _, current, new_errors in self.points:
            if new_errors:
                centre = to_pixels(seconds, current)
                painter.drawLine(centre + QPointF(-4, -4), centre + QPointF(4, 4))
                painter.drawLine(centre + QPointF(-4, 4), centre + QPointF(4, -4))
```

**AFTER:** `ui/widgets/results_chart.py` contains exactly the block above.

**Explanation:** The chart never changes after it is created, so it has no `update()` calls. Qt repaints it when the window is resized or uncovered.

**Verify:** After Step 14.11.

---

### IMPLEMENTATION STEP 14.6 — Add the `big` label style

**Operation:** INSERT
**File:** `ui/theme.py`
**Where:** Inside the string of `stylesheet()`, immediately **AFTER** the `QLabel#prompt` rule.
**Source baseline:** `ui/theme.py` from Step 7.1 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
    QLabel#prompt {{ color: {cfg.GREEN}; font-family: Consolas, monospace; font-size: 13pt; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
```

**Sources and API choice:** An object-name selector, as for `title` and `heading` (Chapter 7). Remember the doubled braces inside the f-string.

**Original method and explanation:** No new API.

**Writing walkthrough:** One rule for labels named `big`: yellow, monospace, 40 pt. Used for WPM, accuracy and (in Chapter 17) the Arcade score.

**CODE TO INSERT (entire code for this step):**

```python
    QLabel#big {{ color: {cfg.YELLOW}; font-size: 40pt; font-family: Consolas, monospace; }}
```

**AFTER (the exact resulting surrounding code):**

```python
    QLabel#prompt {{ color: {cfg.GREEN}; font-family: Consolas, monospace; font-size: 13pt; }}
    QLabel#big {{ color: {cfg.YELLOW}; font-size: 40pt; font-family: Consolas, monospace; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
```

**Explanation:** The rule goes before the `[state=...]` rules, keeping the order "by name, then by state" used so far.

**Verify:** `.\.venv\Scripts\python.exe -c "from ui.theme import stylesheet; s = stylesheet(); print(s.count('{'), s.count('}'))"`
**Expected:** `23 23` (22 before, plus this rule).
**Actual:** Not run on your machine. The reference stylesheet at this stage has 23 of each.
**Do not change:** The other rules.

---

### IMPLEMENTATION STEP 14.7 — Create `ui/screens/typing_run.py`

**Operation:** CREATE
**File:** `ui/screens/typing_run.py`
**Where:** New file in `ui/screens/`.
**Why:** A typing run and its results.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── track_select.py
        └── typing_run.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QGraphicsOpacityEffect`, `QPropertyAnimation`, `QGridLayout` (section 1); `shortcut()` and `Screen.tick` (Chapter 13); `TypingSession`, `CharState` (Chapter 11); `snippet_text`, `time_text` (Chapter 12); `TypingView` (Chapter 13); `ResultsChart` (Step 14.5).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `random`; from `QtCore` `QAbstractAnimation`, `QPropertyAnimation`, `Qt`; from `QtWidgets` `QGraphicsOpacityEffect`, `QGridLayout`, `QLabel`, `QVBoxLayout`; `settings as cfg`; the core imports; `Screen, shortcut`; the two widgets.

**`TypingScreen.__init__(game, mode, rng=None)`.** Store the mode and an `rng` (a new `random.Random()` unless a test passes one). Create the heading, the view and the hint. Lay them out with stretches above and below the view, so it sits in the middle. Create one opacity effect per label (heading and hint), install it, and keep it in `self.effects`. Register Ctrl+R with `shortcut(self, "Ctrl+R", self.restart)`. Connect `view.started` to `_started` and `view.finished` to `_show_results`. Call `self.restart()` to prepare the first run.

**`restart()`.** Choose the text by mode: `time_text` for a time limit, otherwise `snippet_text`, both from `self.game.bank.snippets`. Create a new `TypingSession`, set `next_sample = 1.0`, start the view, set every effect back to opacity 1.0, update the counter and focus the view.

**`entered()`** focuses the view, so keys arrive after the screen is pushed.

**`tick(dt)`.** Return if not started or done. Compute `elapsed` from the view's clock. Take samples in a `while` loop at exactly 1, 2, 3 … seconds after the start: a slow frame may have skipped a second, and the loop catches up. For time modes it stops at the limit. If the limit is reached, call `finish(started + limit)`, so the run is exactly as long as its limit, and show the results. Otherwise update the counter.

**`_update_counter()`.** Seconds left (never negative) for time modes, `pos / len` for snippets.

**`_started()`.** For each effect create a `QPropertyAnimation(effect, b"opacity", self)`, 300 ms, end value 0.0, started with `DeleteWhenStopped`.

**`_show_results()`.** Read `now`, book the run (`record_typing`), save, and replace this screen with a `TypingResultsScreen`.

**`TypingResultsScreen.__init__(game, mode, session, now, earned, new_best, saved=True)`.** Set `StrongFocus` on the screen. Heading. Count wrong characters at the end of the run. Build the grid: for each `(name, value)` pair, a big number in row 0 and a dim caption in row 1 of the same column. One dim details line. The message about the personal best plus the earned XP, and a warning if saving failed. The hint. Lay everything out with the chart stretching. Register Enter (both keys) and Ctrl+R for `again`.

**`entered()`** sets the focus on the screen. **`again()`** replaces the results with a new `TypingScreen` in the same mode.

**CODE TO ADD (complete new file):**

```python
"""Typing mode: one run, then its results. Not named typing.py: that would hide the stdlib module."""
import random

from PyQt5.QtCore import QAbstractAnimation, QPropertyAnimation, Qt
from PyQt5.QtWidgets import QGraphicsOpacityEffect, QGridLayout, QLabel, QVBoxLayout

import settings as cfg
from core.typing_session import CharState, TypingSession
from core.typing_texts import snippet_text, time_text
from ui.screens.base import Screen, shortcut
from ui.widgets.results_chart import ResultsChart
from ui.widgets.typing_view import TypingView


class TypingScreen(Screen):
    def __init__(self, game, mode: cfg.TypingMode, rng: random.Random | None = None):
        super().__init__(game)
        self.mode = mode
        self.rng = rng or random.Random()
        heading = QLabel(mode.title)
        heading.setObjectName("heading")
        self.view = TypingView()
        hint = QLabel("Start typing.    Enter: new line    Ctrl+Backspace: delete a word    "
                      "Ctrl+R: new text    Esc: back")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.addWidget(heading)
        layout.addStretch(1)
        layout.addWidget(self.view)
        layout.addStretch(1)
        layout.addWidget(hint)

        # Everything except the text (and its counter) fades out while you type
        self.effects = []
        for widget in (heading, hint):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            self.effects.append(effect)

        shortcut(self, "Ctrl+R", self.restart)
        self.view.started.connect(self._started)
        self.view.finished.connect(self._show_results)
        self.restart()

    def restart(self) -> None:
        if self.mode.time_limit:
            text = time_text(self.game.bank.snippets, self.rng)
        else:
            text = snippet_text(self.game.bank.snippets, self.rng)
        self.session = TypingSession(text)
        self.next_sample = 1.0                 # seconds after the first keystroke
        self.view.start(self.session)
        for effect in self.effects:
            effect.setOpacity(1.0)
        self._update_counter()
        self.view.setFocus()

    def entered(self) -> None:
        self.view.setFocus()

    def tick(self, dt: float) -> None:
        session = self.session
        if session.started is None or session.done:
            return
        elapsed = self.view.clock() - session.started
        limit = self.mode.time_limit
        while elapsed >= self.next_sample and (limit is None or self.next_sample <= limit):
            session.sample(session.started + self.next_sample)
            self.next_sample += 1.0
        if limit is not None and elapsed >= limit:
            session.finish(session.started + limit)
            self._show_results()
            return
        self._update_counter()

    def _update_counter(self) -> None:
        session = self.session
        if self.mode.time_limit:
            left = self.mode.time_limit - session.elapsed(self.view.clock())
            self.view.set_counter(f"{max(0, left):.0f}")
        else:
            self.view.set_counter(f"{session.pos} / {len(session.target)}")

    def _started(self) -> None:
        for effect in self.effects:
            animation = QPropertyAnimation(effect, b"opacity", self)
            animation.setDuration(300)
            animation.setEndValue(0.0)
            animation.start(QAbstractAnimation.DeleteWhenStopped)

    def _show_results(self) -> None:
        session, now = self.session, self.view.clock()
        earned, new_best = self.game.progress.record_typing(
            self.mode.key, session.wpm(now), session.accuracy())
        saved = self.game.progress.save()
        self.game.replace(TypingResultsScreen(self.game, self.mode, session, now, earned, new_best, saved))


class TypingResultsScreen(Screen):
    def __init__(self, game, mode, session: TypingSession, now: float, earned: int, new_best: bool,
                 saved: bool = True):
        super().__init__(game)
        self.mode = mode
        self.setFocusPolicy(Qt.StrongFocus)      # the screen itself takes the keys
        heading = QLabel(f"{mode.title} — results")
        heading.setObjectName("heading")

        wrong = sum(1 for i in range(session.pos) if session.state(i) is CharState.WRONG)
        big = QGridLayout()
        values = (("wpm", f"{session.wpm(now):.0f}"), ("accuracy", f"{session.accuracy():.0f} %"))
        for column, (name, value) in enumerate(values):
            number = QLabel(value)
            number.setObjectName("big")
            caption = QLabel(name)
            caption.setObjectName("dim")
            big.addWidget(number, 0, column)
            big.addWidget(caption, 1, column)
        details = QLabel(
            f"raw {session.raw_wpm(now):.0f} wpm    ·    consistency {session.consistency():.0f} %    ·    "
            f"characters {session.correct_chars()} correct / {wrong} wrong    ·    "
            f"time {session.elapsed(now):.1f} s")
        details.setObjectName("dim")
        details.setWordWrap(True)
        best = self.game.progress.best_wpm(mode.key)
        message = f"New personal best: {best:.0f} wpm!" if new_best else f"Personal best: {best:.0f} wpm"
        reward = QLabel(f"{message}    +{earned} XP" + ("" if saved else "    (could not save progress)"))
        reward.setObjectName("blurb")
        hint = QLabel("Enter or Ctrl+R: again    Esc: back")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addLayout(big)
        layout.addWidget(details)
        layout.addWidget(ResultsChart(session.samples), 1)
        layout.addWidget(reward)
        layout.addWidget(hint)

        for key in ("Return", "Enter", "Ctrl+R"):
            shortcut(self, key, self.again)

    def entered(self) -> None:
        self.setFocus()

    def again(self) -> None:
        self.game.replace(TypingScreen(self.game, self.mode))
```

**AFTER:** `ui/screens/typing_run.py` contains exactly the block above.

**Explanation:** Both classes are in one module because each creates the other: the run creates its results, the results create a new run. In two modules they would import each other at the top, a circular import. Chapter 17 meets that problem again and solves it differently.

**Verify:** After Step 14.11.

---

### IMPLEMENTATION STEP 14.8 — Create `ui/screens/typing_menu.py`

**Operation:** CREATE
**File:** `ui/screens/typing_menu.py`
**Where:** New file in `ui/screens/`.
**Why:** Choose Time or Snippet.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── typing_menu.py   <-- CREATE
        └── typing_run.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** The `QListWidget` pattern of the main menu (Chapter 7): `UserRole` data, `currentRowChanged`, `itemActivated`.

**Original method and explanation:** No new API.

**Writing walkthrough:** In `__init__` create the heading, an empty list, the blurb and the hint, lay them out, and connect the two signals. The list is **filled in `entered()`**, not in `__init__`: `entered()` runs after every return from a run, so a new best appears at once. Remember the current row (at least 0), `clear()`, add one item per `TYPING_MODES` entry with `f"{mode.title:<12}best {best:.0f} wpm"` when there is a best (`:<12` pads the title to 12 characters so the bests line up), restore the row and focus the list. `_show_blurb` handles `-1` (the list is being cleared). `_start` pushes a `TypingScreen` with the item's mode.

**CODE TO ADD (complete new file):**

```python
"""Typing mode, step 1: choose time or snippet."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout

import settings as cfg
from ui.screens.base import Screen
from ui.screens.typing_run import TypingScreen


class TypingMenuScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        heading = QLabel("Typing")
        heading.setObjectName("heading")
        self.modes = QListWidget()
        self.blurb = QLabel()
        self.blurb.setObjectName("blurb")
        hint = QLabel("Enter: start    Esc: back")
        hint.setObjectName("dim")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(90, 40, 90, 40)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(self.modes, 1)
        layout.addWidget(self.blurb)
        layout.addWidget(hint)
        self.modes.currentRowChanged.connect(self._show_blurb)
        self.modes.itemActivated.connect(self._start)

    def entered(self) -> None:
        """Rebuild the list each time, so a new personal best shows up after a run."""
        row = max(self.modes.currentRow(), 0)
        self.modes.clear()
        for mode in cfg.TYPING_MODES:
            best = self.game.progress.best_wpm(mode.key)
            label = f"{mode.title:<12}best {best:.0f} wpm" if best else mode.title
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, mode)
            self.modes.addItem(item)
        self.modes.setCurrentRow(row)
        self.modes.setFocus()

    def _show_blurb(self, row: int) -> None:
        self.blurb.setText(self.modes.item(row).data(Qt.UserRole).blurb if row >= 0 else "")

    def _start(self, item: QListWidgetItem) -> None:
        self.game.push(TypingScreen(self.game, item.data(Qt.UserRole)))
```

**AFTER:** `ui/screens/typing_menu.py` contains exactly the block above.

**Explanation:** `clear()` emits `currentRowChanged(-1)` (checked in Chapter 9), which is why `_show_blurb` checks the row.

**Verify:** After Step 14.11.

---

### IMPLEMENTATION STEP 14.9 — Enable Typing in `settings.MODES`

**Operation:** REPLACE
**File:** `settings.py`
**Where:** `MODES`, the `GameMode("typing", ...)` line.
**Source baseline:** `settings.py` after Step 12.11.

**BEFORE (exact original neighboring lines copied from source):**

```python
    GameMode("learn", "Learning mode", "Lessons with explanations, examples and questions. Unlocks topics."),
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots.", "M3"),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.", "M4"),
```

**Sources and API choice:** `milestone` defaults to `""`, which means "playable" (Chapter 1).

**Original method and explanation:** No new API.

**Writing walkthrough:** Delete the last argument, `"M3"`, from the typing line. The menu then shows the entry as enabled.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots."),
```

**AFTER (the exact resulting surrounding code):**

```python
    GameMode("learn", "Learning mode", "Lessons with explanations, examples and questions. Unlocks topics."),
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots."),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.", "M4"),
```

**Explanation:** The blurb still mentions weak spots, which come in M7. The design document uses this text for the finished mode, so it stays.

**Verify:** After Step 14.11.
**Do not change:** The other modes.

---

### IMPLEMENTATION STEP 14.10 — Import `TypingMenuScreen` in the menu

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** The import block, immediately **AFTER** `from ui.screens.track_select import TrackSelectScreen`.
**Source baseline:** `ui/screens/menu.py` after Step 9.4 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen


class MenuScreen(Screen):
```

**Sources and API choice:** A normal import.

**Original method and explanation:** No new API.

**Writing walkthrough:** One line, alphabetically after `track_select`.

**CODE TO INSERT (entire code for this step):**

```python
from ui.screens.typing_menu import TypingMenuScreen
```

**AFTER (the exact resulting surrounding code):**

```python
from ui.screens.base import Screen
from ui.screens.track_select import TrackSelectScreen
from ui.screens.typing_menu import TypingMenuScreen


class MenuScreen(Screen):
```

**Explanation:** This import pulls in the run screen, both new widgets and the highlighter. An error in any of them now shows up at start.

**Verify:** `.\.venv\Scripts\python.exe -c "import ui.screens.menu; print('menu imports')"`
**Expected:** `menu imports`
**Actual:** Not run on your machine; the reference menu imports.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 14.11 — Open the typing menu from `_activate`

**Operation:** INSERT
**File:** `ui/screens/menu.py`
**Where:** `MenuScreen._activate`, immediately **AFTER** the `learn` branch. It is the end of the file.
**Source baseline:** `ui/screens/menu.py` after Step 14.10.

**BEFORE (exact original neighboring lines copied from source):**

```python
        elif mode.key == "learn":
            self.game.push(TrackSelectScreen(self.game))
```

**Sources and API choice:** `GameWindow.push`, as for Learning mode.

**Original method and explanation:** No new API.

**Writing walkthrough:** One more `elif` for the key `"typing"`, as Chapter 9 announced.

**CODE TO INSERT (entire code for this step):**

```python
        elif mode.key == "typing":
            self.game.push(TypingMenuScreen(self.game))
```

**AFTER (the exact resulting surrounding code):**

```python
        elif mode.key == "learn":
            self.game.push(TrackSelectScreen(self.game))
        elif mode.key == "typing":
            self.game.push(TypingMenuScreen(self.game))
```

**Explanation:** Nothing needs to be pushed onto the typing menu's list here; its `entered()` fills it when `push` shows it.

**Verify:** `.\.venv\Scripts\python.exe main.py`, then follow section 6.
**Expected:** Typing opens the typing menu.
**Actual:** Not run on your machine. The reference build at this stage started (`main.py` kept running until it was stopped after 5 s, offscreen), and the screens were driven and rendered by a script.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 14.12 — Create `tests/test_typing_ui.py`

**Operation:** CREATE
**File:** `tests/test_typing_ui.py`
**Where:** New file in `tests/`.
**Why:** Play Typing mode by keyboard in a test, with a fake clock.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_typing_texts.py
    └── test_typing_ui.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** pytest-qt's `qtbot.keyClick`, `keyClicks` and `waitExposed` (Chapter 10). `qtbot.keyClick(widget, key, modifier)` takes the modifiers as its third argument ([pytest-qt reference](https://pytest-qt.readthedocs.io/en/latest/reference.html)).

**Original method and explanation:** The fixture is the Chapter 10 fixture plus **`window.timer.stop()`**: with the loop stopped, only the test calls `tick()`, so nothing happens between two test lines by accident. Chapter 18 shows this idea on its own.

**Writing walkthrough:**

`FakeClock` as in the small example.

The `game` fixture: the same as in `tests/test_ui.py`, plus `window.timer.stop()`.

`start_typing(game, qtbot, mode_index)`: select row 1 (Typing) in the main menu, press Return, assert the typing menu, select the mode row, press Return, assert the run screen, and replace the view's clock with a `FakeClock`. Replacing it **before** the first key matters, because `started` is read from it.

`type_target(screen, qtbot, count, step)`: for up to `count` characters, read the next target character and send it like a person: Return for `"\n"`, otherwise `keyClicks`. Auto-indent fills the spaces, so the loop never has to type them. After each key move the clock and call `tick`.

The four tests:

1. **Snippet to the results.** Type until done (the large count is just an upper bound). Assert the results screen, 100 % accuracy, WPM from the formula, the saved best on disk; Return starts a new run; Esc goes back to the typing menu, which now shows "best".
2. **Time ends after the limit.** Type 20 characters at 0.5 s each (10 s). The counter says `5`. Move the clock 5 s and tick: results, elapsed exactly 15, and samples at 1, 2, … 15 s.
3. **Wrong key, Backspace, Tab, Ctrl+R.** A wrong character counts an error; Backspace removes it; Tab keeps the focus in the view; Ctrl+R creates a new session.
4. **AltGr versus Ctrl.** `Ctrl+A` types nothing; `{` with `Ctrl+Alt` is typed.

**CODE TO ADD (complete new file):**

```python

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

import settings as cfg
from core.packs import load_bank
from core.progress import Progress
from ui.screens.menu import MenuScreen
from ui.screens.typing_menu import TypingMenuScreen
from ui.screens.typing_run import TypingResultsScreen, TypingScreen
from ui.theme import apply_theme
from ui.window import GameWindow


class FakeClock:
    """Time that only moves when the test says so."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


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


def start_typing(game, qtbot, mode_index: int) -> TypingScreen:
    menu = game.screens[-1]
    menu.modes.setCurrentRow(1)                                 # Typing
    qtbot.keyClick(menu.modes, Qt.Key_Return)
    assert isinstance(game.screens[-1], TypingMenuScreen)
    game.screens[-1].modes.setCurrentRow(mode_index)
    qtbot.keyClick(game.screens[-1].modes, Qt.Key_Return)
    screen = game.screens[-1]
    assert isinstance(screen, TypingScreen)
    screen.view.clock = FakeClock()
    return screen


def type_target(screen: TypingScreen, qtbot, count: int, step: float = 0.2) -> None:
    """Type the next count characters of the text correctly, as a person would."""
    for _ in range(count):
        session = screen.session
        if session.done:
            return
        char = session.target[session.pos]
        if char == "\n":
            qtbot.keyClick(screen.view, Qt.Key_Return)
        else:
            qtbot.keyClicks(screen.view, char)
        screen.view.clock.now += step
        screen.tick(step)


def test_snippet_run_to_the_results(game, qtbot):
    screen = start_typing(game, qtbot, mode_index=4)            # Snippet
    type_target(screen, qtbot, 10_000)
    results = game.screens[-1]
    assert isinstance(results, TypingResultsScreen)
    session = screen.session
    assert session.done and session.accuracy() == 100.0
    assert session.wpm(0) == pytest.approx(session.correct_chars() / 5 / (session.elapsed(0) / 60))
    assert Progress.load(game.progress.path).best_wpm("snippet") > 0
    qtbot.keyClick(results, Qt.Key_Return)                     # Enter: again
    assert isinstance(game.screens[-1], TypingScreen)
    qtbot.keyClick(game.screens[-1].view, Qt.Key_Escape)       # Esc: back to the typing menu
    assert isinstance(game.screens[-1], TypingMenuScreen)
    assert "best" in game.screens[-1].modes.item(4).text()


def test_time_run_ends_after_the_limit(game, qtbot):
    screen = start_typing(game, qtbot, mode_index=0)            # Time 15 s
    type_target(screen, qtbot, 20, step=0.5)                    # 10 seconds of typing
    assert isinstance(game.screens[-1], TypingScreen)
    assert screen.view.counter == "5"
    screen.view.clock.now += 5
    screen.tick(0.1)
    assert isinstance(game.screens[-1], TypingResultsScreen)
    assert screen.session.elapsed(0) == 15
    assert [round(seconds) for seconds, _, _ in screen.session.samples] == list(range(1, 16))


def test_wrong_key_backspace_and_ctrl_r(game, qtbot):
    screen = start_typing(game, qtbot, mode_index=4)
    first = screen.session.target[0]
    qtbot.keyClicks(screen.view, "#" if first != "#" else "x")
    assert screen.session.errors == 1
    qtbot.keyClick(screen.view, Qt.Key_Backspace)
    assert screen.session.pos == 0
    qtbot.keyClick(screen.view, Qt.Key_Tab)                     # Tab stays in the view
    assert QApplication.focusWidget() is screen.view
    old = screen.session
    qtbot.keyClick(screen.view, Qt.Key_R, Qt.ControlModifier)
    assert screen.session is not old and screen.session.pos == 0


def test_altgr_text_is_typed_but_ctrl_letters_are_not(game, qtbot):
    screen = start_typing(game, qtbot, mode_index=4)
    qtbot.keyClick(screen.view, Qt.Key_A, Qt.ControlModifier)               # Ctrl+A: no text
    assert screen.session.pos == 0
    qtbot.keyClick(screen.view, "{", Qt.ControlModifier | Qt.AltModifier)  # AltGr+7 on a German keyboard
    assert screen.session.typed == ["{"]
```

**AFTER:** `tests/test_typing_ui.py` contains exactly the block above.

**Explanation:** Test 4 checks the *rule* in `keyPressEvent` with synthetic events. It does not prove what a physical AltGr key sends; that depends on Windows and the keyboard layout (section 1 of Chapter 13).

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `56 passed` (51 + 1 + 4).
**Actual:** Not run on your machine. The reference project at the end of this chapter gave `56 passed` with `QT_QPA_PLATFORM=offscreen`.

### 6. Expected behavior and debugging

Run `.\.venv\Scripts\python.exe main.py`:

1. The main menu shows **Typing** enabled. Enter → the typing menu.
2. Enter on *Time 15 s* → three dim, coloured lines and a yellow `15`.
3. Type. The title and hint fade out; the counter counts down; the caret glides; finished lines slide up.
4. Make a mistake on purpose: red letter, red underline. Backspace fixes it.
5. After 15 s → the results with a chart. Enter → a new run; Esc → the typing menu with your best.

**If keys do nothing:** the view has no focus. Check that `entered()` calls `self.view.setFocus()`, and click into the window if another application has the focus.
**If the title never fades:** `started` is not emitted. `_type` must compare `started` before and after `type_char`.
**If the time run never ends:** `tick` is not called. The game loop from Chapter 13 must be running, and the screen must be on top.

### 7. Checkpoint

- **Taught:** Charts with `QPainterPath`, `QPen` and a value-to-pixel mapping; `QGraphicsOpacityEffect` with `QPropertyAnimation` and the 0.7 default; `QGridLayout`; screens that replace each other; focus on a screen without inputs; avoiding standard-library module names; banker's rounding; fake clocks with `__call__`; stopping the game loop in tests.
- **Implemented:** Not yet: Steps 14.1–14.12 are ready to apply.
- **Verified:** The small examples ran. The reference build at this stage passed 56 tests, started, and its typing screens were rendered and inspected (a run with a mistake, the results chart).
- **Pending:** M3 is complete once you have applied Chapters 11–14. Chapter 15 starts the Arcade.
