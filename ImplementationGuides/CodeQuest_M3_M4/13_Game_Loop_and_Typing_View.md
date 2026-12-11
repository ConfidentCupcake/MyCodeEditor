# CHAPTER 13: The game loop and a custom-painted typing widget

## LESSON 13: Painting text yourself, reading raw keys, animating a caret

**Behavior:**

- The window gets a **game loop**: about 60 times a second, the screen on top receives `tick(dt)` with the seconds since the last tick. Typing mode uses it for the countdown and the one-second samples; Arcade (M4) moves the panels with it. A long stall (the window was dragged, the PC was busy) is capped at 0.1 s, so nothing jumps.
- `GameWindow.replace(screen)` swaps the top screen for another one: the run is replaced by its results, the results by a new run.
- `shortcut(screen, "Ctrl+R", slot)` creates a key that works anywhere inside a screen.
- The **typing view** shows three lines of code in a large monospace font, centred. Untyped characters have their syntax colour but dim; typed ones are bright; a wrong one turns red with a red underline (a red underline alone for a wrong space or newline). A yellow counter (time left or progress) sits above the text.
- A yellow **caret glides** to its new place in 80 ms instead of jumping. When you finish a line, the lines **slide** up in 150 ms; the caret stays on the middle line.
- Keys: printable characters (also **AltGr** combinations such as `{` on a German keyboard) are typed; Enter types a newline; Backspace and Ctrl+Backspace delete; **Tab does nothing and does not move the focus**; Ctrl+letter combinations are not typed. Text from an input method or dead key (`commitString`) is typed too.
- The view emits `started` on the first key and `finished` when the text is complete.

**Baseline:** Chapter 12 is done. `ui/window.py` and `ui/screens/base.py` are as created in the M1 + M2 guide.

### 1. From the behavior to the API

- "Call something 60 times a second" → **`QTimer`** with a 16 ms interval. "How much time really passed" → **`QElapsedTimer.restart()`**, which returns the milliseconds since the last restart.
- "Draw text myself, character by character" → reimplement **`QWidget.paintEvent`** and draw with **`QPainter`**. Search *Qt custom widget paintEvent*.
- "Where does character n go in a monospace font" → **`QFontMetricsF`**: `horizontalAdvance`, `lineSpacing`, `ascent`.
- "Move a value smoothly from A to B" → **`QVariantAnimation`**: it interpolates between `startValue` and `endValue` (numbers, `QPointF`, colours, …) and emits `valueChanged` for every frame.
- "Receive every key" → reimplement **`keyPressEvent`**. "Tab is eaten for focus changes" → reimplement **`focusNextPrevChild`**. "Accents and input methods" → **`inputMethodEvent`** with the **`Qt.WA_InputMethodEnabled`** attribute.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Timer | `QTimer(parent)`, `.timeout`, `.start(16)` | Calls the slot every 16 ms | [QTimer::start](https://doc.qt.io/qt-5/qtimer.html#start), [timeout](https://doc.qt.io/qt-5/qtimer.html#timeout) |
| Real elapsed time | `QElapsedTimer.start()`, `.restart()` | ms since the last (re)start | [QElapsedTimer](https://doc.qt.io/qt-5/qelapsedtimer.html), [restart (Qt 6 page)](https://doc.qt.io/qt-6/qelapsedtimer.html#restart) |
| Own painting | `paintEvent(self, event)` | Called after `update()` | [paintEvent](https://doc.qt.io/qt-5/qwidget.html#paintEvent), [update](https://doc.qt.io/qt-5/qwidget.html#update) |
| Draw | `QPainter.drawText(QPointF, str)`, `fillRect(QRectF, QColor)`, `setClipRect(QRectF)` | | [drawText](https://doc.qt.io/qt-5/qpainter.html#drawText), [fillRect](https://doc.qt.io/qt-5/qpainter.html#fillRect), [setClipRect](https://doc.qt.io/qt-5/qpainter.html#setClipRect) |
| Measure | `QFontMetricsF(font).horizontalAdvance(s)`, `.lineSpacing()`, `.ascent()` | Pixels as float | [horizontalAdvance](https://doc.qt.io/qt-5/qfontmetricsf.html#horizontalAdvance), [lineSpacing](https://doc.qt.io/qt-5/qfontmetricsf.html#lineSpacing), [ascent](https://doc.qt.io/qt-5/qfontmetricsf.html#ascent) |
| Smooth values | `QVariantAnimation`, `setDuration`, `setStartValue`, `setEndValue`, `start`, `stop`, `valueChanged` | | [duration](https://doc.qt.io/qt-5/qvariantanimation.html#duration-prop), [startValue](https://doc.qt.io/qt-5/qvariantanimation.html#startValue-prop), [endValue](https://doc.qt.io/qt-5/qvariantanimation.html#endValue-prop), [valueChanged](https://doc.qt.io/qt-5/qvariantanimation.html#valueChanged) |
| Keys | `keyPressEvent(event)`, `event.key()`, `.text()`, `.modifiers()` | | [keyPressEvent](https://doc.qt.io/qt-5/qwidget.html#keyPressEvent), [QKeyEvent::text](https://doc.qt.io/qt-5/qkeyevent.html#text), [modifiers](https://doc.qt.io/qt-5/qkeyevent.html#modifiers), [Qt::KeyboardModifier](https://doc.qt.io/qt-5/qt.html#KeyboardModifier-enum) |
| Keep Tab | `focusNextPrevChild(next) -> bool` | Return `False` | [focusNextPrevChild](https://doc.qt.io/qt-5/qwidget.html#focusNextPrevChild) |
| Input methods | `setAttribute(Qt.WA_InputMethodEnabled)`, `inputMethodEvent(event)`, `event.commitString()` | | [inputMethodEvent](https://doc.qt.io/qt-5/qwidget.html#inputMethodEvent), [WidgetAttribute](https://doc.qt.io/qt-5/qt.html#WidgetAttribute-enum), [commitString](https://doc.qt.io/qt-5/qinputmethodevent.html#commitString) |
| Take keyboard focus | `setFocusPolicy(Qt.StrongFocus)` | Tab and click | [focusPolicy](https://doc.qt.io/qt-5/qwidget.html#focusPolicy-prop), [Qt::FocusPolicy](https://doc.qt.io/qt-5/qt.html#FocusPolicy-enum) |
| Preferred size | `sizeHint() -> QSize` | Layouts ask for it | [sizeHint](https://doc.qt.io/qt-5/qwidget.html#sizeHint-prop) |

**Original declarations: the loop**

```text
[slot]   void QTimer::start(int msec)
[signal] void QTimer::timeout()
qint64   QElapsedTimer::restart()           PyQt5: restart(self) -> int
```

**Documentation:** [QTimer::start](https://doc.qt.io/qt-5/qtimer.html#start): "Starts or restarts the timer with a timeout of duration msec milliseconds." For `restart()` the **Qt 5** page has no member section (only the class overview, [QElapsedTimer](https://doc.qt.io/qt-5/qelapsedtimer.html)), so read it on the [Qt 6 page](https://doc.qt.io/qt-6/qelapsedtimer.html#restart): "Restarts the timer and returns the number of milliseconds elapsed since the previous start." The behavior in PyQt 5.15 was measured instead of assumed: after `start()`, sleeping 50 ms and calling `restart()` returned `50`; sleeping 20 ms more and calling it again returned `20`.
**Use case:** `GameWindow.__init__` starts both. `_tick()` reads `restart() / 1000` as `dt` in seconds and passes it to the top screen.
**Why both:** `QTimer` fires *about* every 16 ms. If the event loop is busy it fires late, and a slow PC never reaches 60 frames. Moving things by `speed × dt` with the measured `dt` keeps the speed the same everywhere. Counting frames would not.
**Why `tick` and not `update`:** `QWidget.update()` already exists and schedules a repaint. A screen method named `update(dt)` would hide it, and Qt's own calls to `update()` would then fail or call your game logic. The design document names this trap; `Screen.tick` avoids it.

**Original declarations: painting and measuring**

```text
[virtual protected] void QWidget::paintEvent(QPaintEvent *event)
[slot]              void QWidget::update()
void   QPainter::drawText(const QPointF &position, const QString &text)
void   QPainter::fillRect(const QRectF &rectangle, const QColor &color)
void   QPainter::setClipRect(const QRectF &rectangle, Qt::ClipOperation operation = Qt::ReplaceClip)
qreal  QFontMetricsF::horizontalAdvance(const QString &text, int length = -1) const
qreal  QFontMetricsF::lineSpacing() const
qreal  QFontMetricsF::ascent() const
```

**Documentation:** [update](https://doc.qt.io/qt-5/qwidget.html#update): "This function does not cause an immediate repaint; instead it schedules a paint event for processing when Qt returns to the main event loop." [horizontalAdvance](https://doc.qt.io/qt-5/qfontmetricsf.html#horizontalAdvance): "The advance is the distance appropriate for drawing a subsequent character after text." [lineSpacing](https://doc.qt.io/qt-5/qfontmetricsf.html#lineSpacing): "Returns the distance from one base line to the next."
**Use case and parameters:**
- `drawText(QPointF(x, y), char)`: `y` is the **baseline**, not the top of the line. Add `ascent()` to the top of a line to get its baseline.
- In a monospace font every character has the same advance, so the x position of column `c` is `left + c × advance`. The small example prints the advance of `M` and of `i`: both are `18.0`.
- `fillRect(QRectF, QColor)` draws the caret and the underline.
- `setClipRect` limits painting to the three-line band, so a line that slides in or out is cut off at the band's edge.
**Effects:** Painting only happens inside `paintEvent`. Everything else changes state and calls `update()`; several `update()` calls before the next paint result in one repaint.

**Original declarations: animation**

```text
duration   : int        (setDuration(int msecs))
startValue : QVariant   (setStartValue(const QVariant &value))
endValue   : QVariant   (setEndValue(const QVariant &value))
[signal] void QVariantAnimation::valueChanged(const QVariant &value)
[slot]   void QAbstractAnimation::start(QAbstractAnimation::DeletionPolicy policy = KeepWhenStopped)
[slot]   void QAbstractAnimation::stop()
```

**Documentation:** [QVariantAnimation](https://doc.qt.io/qt-5/qvariantanimation.html#valueChanged): "QVariantAnimation emits this signal whenever the current value changes." [start](https://doc.qt.io/qt-5/qabstractanimation.html#start), [stop](https://doc.qt.io/qt-5/qabstractanimation.html#stop).
**Use case:** One animation for the caret (a `QPointF` in *columns and lines*, not pixels) and one for the scroll position (a float: the first visible line).
**Parameters:** `msecs` 80 for the caret, 150 for the scroll. The start value is the **current animated value**, not the old target. So when you type fast and a new key arrives mid-glide, the caret continues from where it is drawn now, without a jump.
**Effects:** `valueChanged` arrives about once per frame with the interpolated `QPointF` or float. The slot stores it and calls `update()`. PyQt passes the `QVariant` as the Python value (`QPointF` or `float`).
**Why columns and lines, not pixels:** the widget can be resized at any moment. Animating grid coordinates and converting to pixels in `paintEvent` keeps the caret correct after a resize.

**Original declarations: keyboard**

```text
[virtual protected] void QWidget::keyPressEvent(QKeyEvent *event)
[virtual protected] bool QWidget::focusNextPrevChild(bool next)
[virtual protected] void QWidget::inputMethodEvent(QInputMethodEvent *event)
int                   QKeyEvent::key() const
QString               QKeyEvent::text() const
Qt::KeyboardModifiers QKeyEvent::modifiers() const
const QString &       QInputMethodEvent::commitString() const
```

**Documentation:**
- [QKeyEvent::text](https://doc.qt.io/qt-5/qkeyevent.html#text): "Returns the Unicode text that this key generated. Return values when modifier keys such as Shift, Control, Alt, and Meta are pressed differ among platforms and could return an empty string."
- [focusNextPrevChild](https://doc.qt.io/qt-5/qwidget.html#focusNextPrevChild): it "Finds a new widget to give the keyboard focus to, as appropriate for Tab and Shift+Tab, and returns true if it can find a new widget, or false if it can't."
- [inputMethodEvent](https://doc.qt.io/qt-5/qwidget.html#inputMethodEvent): "when creating custom text editing widgets, the Qt::WA_InputMethodEnabled window attribute must be set explicitly".

**Use case and decisions:**
- **Typed text comes from `event.text()`, not from `event.key()`.** `key()` is the *key* (`Qt.Key_7`); `text()` is the *character* the layout produced (`{` with AltGr+7 on a German keyboard). Only `text()` knows the layout.
- **AltGr.** On Windows, AltGr is reported as Ctrl+Alt. Microsoft's PowerToys documentation says that "AltGr behaves as (L)Ctrl + (R)Alt" ([Keyboard Manager](https://learn.microsoft.com/en-us/windows/powertoys/keyboard-manager)). So "Ctrl is pressed" cannot mean "this is a shortcut". The rule is: type the text if it is printable **and** (Alt is pressed **or** Ctrl is not). Ctrl+A is not typed; Ctrl+Alt+7 → `{` is. A UI test in Chapter 14 sends exactly these two events. A real AltGr key press on a real German keyboard was **not** tested.
- **Tab.** Qt handles Tab before `keyPressEvent` to move the focus. Returning `False` from `focusNextPrevChild` tells Qt that no other widget can get the focus, so the Tab key event reaches `keyPressEvent` (which ignores it on purpose).
- **Input methods.** Which path a dead key (`^`, `´`) or an IME takes depends on the platform and the input method. On some systems the composed character arrives as a normal key event with `text()`, on others through `inputMethodEvent`. Handling both keeps the widget correct either way. The `inputMethodEvent` path was not tested with a real dead key here.
- **Other keys** (arrows, F-keys, Esc) go to `super().keyPressEvent(event)`. Esc must reach the screen's shortcut, and the base class lets the event propagate.

**`str.isprintable()`** ([docs](https://docs.python.org/3/library/stdtypes.html#str.isprintable)) is false for control characters such as `"\x01"`, which is what `text()` returns for Ctrl+A on some platforms. So it filters them out too.

### 2. Writing the small example, from the first line

`playground/caret_demo.py` paints a short line of code character by character and glides a caret over it while you type. It also runs a 16 ms timer that measures real time with `QElapsedTimer`.

Import `sys`; from `QtCore` `QElapsedTimer`, `QPointF`, `QRectF`, `Qt`, `QTimer`, `QVariantAnimation`; from `QtGui` `QColor`, `QFont`, `QFontMetricsF`, `QPainter`; from `QtWidgets` `QApplication` and `QWidget`. Define the text as a constant.

Define `class Caret(QWidget)`. In `__init__`, set a monospace font with `setFont`; Qt passes it to every `QPainter` that paints this widget, and `self.font()` returns it for measuring. Set `StrongFocus`, so the widget receives keys. Keep `typed` (how many characters are done) and `caret` (an animated float). Create the `QVariantAnimation` with `self` as parent, so the widget owns it; set 80 ms; connect `valueChanged` to `_move`. Create and start the `QElapsedTimer`, then a `QTimer` with `self` as parent, connected to `_tick` and started with 16.

`_tick` adds `restart() / 1000` to `elapsed` and shows it in the window title, so you see real seconds.

`keyPressEvent`: if the event has printable text and the line is not finished, increase `typed`, then stop the animation, set its start value to the **current** `self.caret`, its end value to `float(self.typed)`, and start it. Other keys go to `super()`.

`_move(value)` stores the value and calls `update()`.

`paintEvent`: create a `QPainter(self)`. Measure with `QFontMetricsF(self.font())`. Draw each character at `20 + column × advance` and baseline `40 + ascent`, bright if typed, dim otherwise. Draw the caret as a 2-pixel rectangle at `20 + caret × advance`.

At module level: create the application, the widget, resize and show it, print the advance of `M` and `i`, and run the event loop.

### 3. Complete small runnable example

`playground/caret_demo.py`:

```python
import sys

from PyQt5.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PyQt5.QtWidgets import QApplication, QWidget

TEXT = "print('hi')"


class Caret(QWidget):
    def __init__(self):
        super().__init__()
        font = QFont("Consolas", 24)
        font.setStyleHint(QFont.Monospace)
        self.setFont(font)
        self.setFocusPolicy(Qt.StrongFocus)
        self.typed = 0
        self.caret = 0.0                       # in columns, animated
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(80)
        self.animation.valueChanged.connect(self._move)
        self.elapsed = 0.0
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def _tick(self) -> None:
        self.elapsed += self.clock.restart() / 1000
        self.setWindowTitle(f"{self.elapsed:.1f} s")

    def keyPressEvent(self, event) -> None:
        if event.text() and event.text().isprintable() and self.typed < len(TEXT):
            self.typed += 1
            self.animation.stop()
            self.animation.setStartValue(self.caret)
            self.animation.setEndValue(float(self.typed))
            self.animation.start()
        else:
            super().keyPressEvent(event)

    def _move(self, value: float) -> None:
        self.caret = value
        self.update()                          # schedule a paintEvent

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        metrics = QFontMetricsF(self.font())
        advance = metrics.horizontalAdvance("M")
        for column, char in enumerate(TEXT):
            colour = QColor("#e6edf3") if column < self.typed else QColor("#555b63")
            painter.setPen(colour)
            painter.drawText(QPointF(20 + column * advance, 40 + metrics.ascent()), char)
        x = 20 + self.caret * advance
        painter.fillRect(QRectF(x - 1, 40, 2, metrics.lineSpacing()), QColor("#e3b341"))


app = QApplication(sys.argv)
widget = Caret()
widget.resize(420, 120)
widget.show()
print("advance of 'M':", QFontMetricsF(widget.font()).horizontalAdvance("M"),
      "of 'i':", QFontMetricsF(widget.font()).horizontalAdvance("i"))
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\caret_demo.py
```

**Expected:** A window with `print('hi')` in grey. Each key you press turns the next character white, and the yellow caret slides to it. The title counts seconds. The terminal shows `advance of 'M': 18.0 of 'i': 18.0` (the exact number depends on the screen's DPI, but both are equal).
**Actual (2026-12-10):** Run offscreen, it printed `advance of 'M': 18.0 of 'i': 18.0` and kept running until it was stopped after 4 s. Typing into it was not tried by a person.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `QTimer` + `QElapsedTimer` in the widget | `GameWindow` | One loop for all screens; `dt` capped at 0.1 s |
| — | `Screen.tick(dt)` | Empty default; screens that need time override it |
| One line, `typed` counter | `TypingSession` from Chapter 11 | Correct/wrong per character, auto-indent, backspace |
| Two colours | `settings.SYNTAX` per `categories()` result, dimmed with alpha | Syntax colours while untyped |
| Caret as a float column | `QPointF(column, line)` | Several lines |
| — | A second animation for `scroll` | Lines slide up |
| Any printable key | AltGr rule, Enter, Backspace, Ctrl+Backspace, Tab | Code-specific keys |
| — | `started` and `finished` signals | The screen reacts; the widget doesn't know about results |
| — | `clock = time.monotonic` attribute | Tests replace it with a fake clock |

**The grid.** `start()` precomputes `self.grid`: for every text index, its `(column, line)`, including one extra position at the end of each line for the `"\n"`. After any key, `self.grid[pos]` is the caret target. The end of the text has an entry too, so the caret can sit after the last character.

**Which lines are painted.** The first visible line is `max(0, caret_line - 1)`: the caret stays on the middle line once you are past the first. `paintEvent` paints from `int(self.scroll)` to one line more than visible, because during the slide a fourth line is partly visible. To find the text index of the first painted character, it sums the lengths of the lines above it plus one for each newline.

**Why `time.monotonic` and not `QElapsedTimer` for the session.** The session needs absolute timestamps for `started`, `finished` and the samples. `time.monotonic()` "cannot go backwards" ([time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic)), and as a plain attribute it is easy to replace in tests. The window loop only needs differences, which is what `QElapsedTimer.restart()` gives.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 13.1 | INSERT | `ui/window.py` | imports | `QElapsedTimer`, `QTimer` | existing |
| 13.2 | INSERT | `ui/window.py` | end of `__init__` | Start the loop | existing |
| 13.3 | INSERT | `ui/window.py` | before `_show_top` | `replace()` and `_tick()` | existing |
| 13.4 | INSERT | `ui/screens/base.py` | before `class Screen` | `shortcut()` helper | existing |
| 13.5 | INSERT | `ui/screens/base.py` | end of `Screen` | `tick(dt)` | existing |
| 13.6 | CREATE | `ui/widgets/typing_view.py` | `TypingView` | The typing widget | new |

**Source baseline:** Chapter 12; `ui/window.py` from Step 7.2 and `ui/screens/base.py` from Step 7.3 of the M1 + M2 guide.

---

### IMPLEMENTATION STEP 13.1 — Import the timers in `ui/window.py`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** The import block, immediately **BEFORE** `from PyQt5.QtWidgets import QMainWindow, QStackedWidget`.
**Source baseline:** `ui/window.py` from Step 7.2 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
"""The main window: a stack of screens. The top screen is the one you see."""
from PyQt5.QtWidgets import QMainWindow, QStackedWidget
```

**Sources and API choice:** `QElapsedTimer` and `QTimer` are in `QtCore` (section 1).

**Original method and explanation:** See section 1.

**Writing walkthrough:** `QtCore` sorts before `QtWidgets`, so the new line goes above.

**CODE TO INSERT (entire code for this step):**

```python
from PyQt5.QtCore import QElapsedTimer, QTimer
```

**AFTER (the exact resulting surrounding code):**

```python
"""The main window: a stack of screens. The top screen is the one you see."""
from PyQt5.QtCore import QElapsedTimer, QTimer
from PyQt5.QtWidgets import QMainWindow, QStackedWidget
```

**Explanation:** No behavior yet.

**Verify:** After Step 13.3.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 13.2 — Start the game loop in `GameWindow.__init__`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** `GameWindow.__init__`, immediately **AFTER** `self.screens = []`, the last line of the method.
**Source baseline:** `ui/window.py` after Step 13.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.setCentralWidget(self.stack)
        self.screens = []

    def push(self, screen) -> None:
```

**Sources and API choice:** `QElapsedTimer.start()`, `QTimer(parent)`, `timeout.connect`, `start(16)` (section 1).

**Original method and explanation:** See section 1. `QTimer(self)` makes the window the timer's parent: the timer lives as long as the window.

**Writing walkthrough:** A comment line. Create `self.clock = QElapsedTimer()` and start it, so the first `restart()` measures from now. Create `self.timer = QTimer(self)`, connect `timeout` to `self._tick` (the method, without parentheses), and start it with 16 ms. Both are attributes, not local variables: tests stop the loop with `game.timer.stop()`.

**CODE TO INSERT (entire code for this step):**

```python
        # The game loop: about 60 times a second the top screen gets tick(dt)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
```

**AFTER (the exact resulting surrounding code):**

```python
        self.setCentralWidget(self.stack)
        self.screens = []
        # The game loop: about 60 times a second the top screen gets tick(dt)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def push(self, screen) -> None:
```

**Explanation:** The timer does not fire inside `__init__`. It fires only when the event loop runs, which starts with `app.exec_()` in `main.py`.

**Verify:** After Step 13.3.
**Do not change:** The lines above.

---

### IMPLEMENTATION STEP 13.3 — Add `replace()` and `_tick()`

**Operation:** INSERT
**File:** `ui/window.py`
**Where:** `GameWindow`, immediately **BEFORE** `def _show_top(self) -> None:` (after `reset`).
**Source baseline:** `ui/window.py` after Step 13.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
            old.deleteLater()
        self.push(screen)

    def _show_top(self) -> None:
```

**Sources and API choice:** `removeWidget` and `deleteLater` as in `pop()` (Chapter 7). `QElapsedTimer.restart()` (section 1).

**Original method and explanation:** See Chapter 7 for the stack and section 1 for the timer.

**Writing walkthrough:**

`replace(screen)`: pop the top screen from the list, remove it from the stacked widget, `deleteLater()` it, then `push(screen)`. Do not call `pop()` and then `push()`: `pop()` would show the screen below for a moment and call its `entered()`, which would, for example, refocus the typing menu in the middle of a swap.

`_tick()`: compute `dt` as `restart() / 1000`, capped with `min(..., 0.1)`. If there is a screen, call `tick(dt)` on the top one. Only the top screen ticks: a game paused under a results screen does not move.

**CODE TO INSERT (entire code for this step):**

```python
    def replace(self, screen) -> None:
        """Swap the top screen for screen; the screens below are not disturbed."""
        old = self.screens.pop()
        self.stack.removeWidget(old)
        old.deleteLater()
        self.push(screen)

    def _tick(self) -> None:
        dt = min(self.clock.restart() / 1000, 0.1)  # seconds; capped after a stall
        if self.screens:
            self.screens[-1].tick(dt)

```

**AFTER (the exact resulting surrounding code):**

```python
            old.deleteLater()
        self.push(screen)

    def replace(self, screen) -> None:
        """Swap the top screen for screen; the screens below are not disturbed."""
        old = self.screens.pop()
        self.stack.removeWidget(old)
        old.deleteLater()
        self.push(screen)

    def _tick(self) -> None:
        dt = min(self.clock.restart() / 1000, 0.1)  # seconds; capped after a stall
        if self.screens:
            self.screens[-1].tick(dt)

    def _show_top(self) -> None:
```

**Explanation:** `replace` can be called from inside a signal of the screen being replaced (the run's `finished` signal). That is safe because `deleteLater()` waits until control returns to the event loop.

**Verify:** After Step 13.5. Do not start the game between 13.3 and 13.5: the loop calls `tick` on the menu, which does not have it yet, and every frame prints `AttributeError: 'MenuScreen' object has no attribute 'tick'` in the terminal.
**Actual:** Not run on your machine. The reference `window.py` equals the M2 file plus Steps 13.1–13.3.
**Do not change:** `push`, `pop`, `reset`.

---

### IMPLEMENTATION STEP 13.4 — Add the `shortcut()` helper to `ui/screens/base.py`

**Operation:** INSERT
**File:** `ui/screens/base.py`
**Where:** Module level, immediately **BEFORE** `class Screen(QWidget):`.
**Source baseline:** `ui/screens/base.py` from Step 7.3 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
from PyQt5.QtWidgets import QShortcut, QWidget


class Screen(QWidget):
```

**Sources and API choice:** `QShortcut(QKeySequence(key), parent)` with `Qt.WidgetWithChildrenShortcut`, exactly like the Esc shortcut in `Screen.__init__` (Chapter 7). [QShortcut::context](https://doc.qt.io/qt-5/qshortcut.html#context-prop).

**Original method and explanation:** `QKeySequence("Ctrl+R")` parses a portable key string ([QKeySequence](https://doc.qt.io/qt-5/qkeysequence.html)); `"Return"` and `"Enter"` are the main Enter key and the keypad Enter.

**Writing walkthrough:** A module-level function `shortcut(screen, key, slot)`. Create the `QShortcut` with the screen as parent, set the context, connect `activated` to `slot`. It returns nothing: the parent keeps the shortcut alive. It is a function, not a method, so screens can call it for themselves and for other widgets.

**CODE TO INSERT (entire code for this step):**

```python
def shortcut(screen: QWidget, key: str, slot) -> None:
    """A key that works while screen or any of its children has the focus."""
    action = QShortcut(QKeySequence(key), screen)
    action.setContext(Qt.WidgetWithChildrenShortcut)
    action.activated.connect(slot)


```

**AFTER (the exact resulting surrounding code):**

```python
from PyQt5.QtWidgets import QShortcut, QWidget


def shortcut(screen: QWidget, key: str, slot) -> None:
    """A key that works while screen or any of its children has the focus."""
    action = QShortcut(QKeySequence(key), screen)
    action.setContext(Qt.WidgetWithChildrenShortcut)
    action.activated.connect(slot)


class Screen(QWidget):
```

**Explanation:** The existing Esc code in `Screen.__init__` is left as it is. It does the same thing, and changing working code without a reason is not part of this milestone.

**Verify:** After Step 13.5.
**Do not change:** The imports; they already contain everything the helper needs.

---

### IMPLEMENTATION STEP 13.5 — Add `Screen.tick(dt)`

**Operation:** INSERT
**File:** `ui/screens/base.py`
**Where:** `class Screen`, immediately **AFTER** the method `entered`. It is the end of the file.
**Source baseline:** `ui/screens/base.py` after Step 13.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
    def entered(self) -> None:
        """Called every time this screen becomes the visible one. Override to refresh."""
```

**Sources and API choice:** A hook method with an empty body, like `entered()`. Subclasses override it.

**Original method and explanation:** No new API.

**Writing walkthrough:** One blank line, then `def tick(self, dt: float) -> None:` with a docstring that also explains the name. A method whose body is only a docstring is valid Python and does nothing.

**CODE TO INSERT (entire code for this step):**

```python

    def tick(self, dt: float) -> None:
        """Called about 60 times a second while this screen is on top; dt in seconds.

        Not named update(): QWidget.update() already exists and schedules a repaint.
        """
```

**AFTER (the exact resulting surrounding code):**

```python
    def entered(self) -> None:
        """Called every time this screen becomes the visible one. Override to refresh."""

    def tick(self, dt: float) -> None:
        """Called about 60 times a second while this screen is on top; dt in seconds.

        Not named update(): QWidget.update() already exists and schedules a repaint.
        """
```

**Explanation:** The menu, track and lesson screens inherit this empty `tick`, so the loop calls them harmlessly.

**Verify:** `.\.venv\Scripts\python.exe main.py`, play a few cards of a lesson, close the window. Then `.\.venv\Scripts\python.exe -m pytest -q`.
**Expected:** The game behaves exactly as before, with no errors in the terminal; `51 passed`.
**Actual:** Not run on your machine. In the reference build, the tests at this stage gave `51 passed`.
**Do not change:** `back` and `entered`.

---

### IMPLEMENTATION STEP 13.6 — Create `ui/widgets/typing_view.py`

**Operation:** CREATE
**File:** `ui/widgets/typing_view.py`
**Where:** New file in `ui/widgets/`.
**Why:** The widget you type into.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── choice_bar.py
        └── typing_view.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Everything in section 1; `categories` (Chapter 12), `TypingSession` and `CharState` (Chapter 11), `code_font` (Chapter 7), `pyqtSignal` (Chapter 8).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `time`; from `QtCore` `QPointF`, `QRectF`, `QSize`, `Qt`, `QVariantAnimation`, `pyqtSignal`; from `QtGui` `QColor`, `QFontMetricsF`, `QPainter`; `QWidget`; then `settings as cfg`, `categories`, `CharState` and `TypingSession`, and `code_font`. Two constants: `VISIBLE_LINES = 3` and `UNTYPED_ALPHA = 110` (of 255).

`class TypingView(QWidget)` with two class-level signals, `started` and `finished`.

`__init__`: `super().__init__(parent)`. Set the font with `setFont(code_font(22))`; don't store it as `self.font`, because `QWidget.font()` is a method and an attribute would hide it. Set `StrongFocus` and the input-method attribute. Set `self.clock = time.monotonic` (the function, not a call). Initialize the state: `session`, `colours`, `grid`, `lines`, `counter`, `caret` and `scroll`. Create the two animations with their durations and connect their `valueChanged` to `_set_caret` and `_set_scroll`.

`start(session)`: store the session; build `colours` from `categories(session.target)` through `cfg.SYNTAX`; split the lines; build the grid with a nested comprehension (outer loop over lines, inner over `range(len(text) + 1)`). Stop both animations, reset caret and scroll, and `update()`.

`set_counter(text)`: store and repaint only if the text changed. `tick` calls it 60 times a second, and most calls change nothing.

`keyPressEvent(event)`. If there is no session or it is done, pass the event to `super()` and return. Read `control` and `alt` from `event.modifiers()` with `&` (they are bit flags) and `bool()`. Then an `if`/`elif` chain: Backspace (with or without Ctrl), Return/Enter (the keypad Enter is a different key), Tab (`pass`), printable text with the AltGr rule (each character through `_type`). In the final `else`, call `super()` and **return**, so `_moved()` does not run for keys that changed nothing. After the chain, call `_moved()`.

`inputMethodEvent(event)`: type every character of `commitString()`, call `_moved()`, and `accept()` the event.

`focusNextPrevChild(next_child)`: `return False`. The parameter is named `next_child` because `next` is a builtin.

`_type(char)`: remember whether the session had not started, call `type_char` with `self.clock()`, and emit `started` if it started just now.

`_moved()`: look up the caret target in the grid (`min` guards the end), animate the caret to `QPointF(column, line)` and the scroll to `max(0, line - 1)`, `update()`, and emit `finished` if the session is done.

`_animate(animation, start, end)` as a `@staticmethod`: stop, set start and end, start.

`_set_caret` and `_set_scroll`: store and `update()`.

`sizeHint()`: 80 columns wide, five lines high (three text lines, the counter and some space).

`paintEvent(event)`: return without a session. Create the painter and set the font. Measure `advance`, `line_height` and the widest line (+1 for the newline position). Compute `left` (centred, never negative) and `top` (vertically centred, half a line lower to leave room for the counter). Draw the counter in yellow one line above `top`, then set the clip rectangle to the three-line band. Find the first painted line and its first text index. Loop over the painted lines and over `text + "\n"`: stop at the end of the target; get the state; for `WRONG` use red and draw a 2-pixel underline, otherwise the syntax colour, with alpha for `UNTYPED`; draw the character unless it is a space or newline; increase `index`. Finally draw the caret from the animated grid position.

**CODE TO ADD (complete new file):**

```python
"""The Typing mode text: three lines of code, coloured per character, with a gliding caret."""
import time

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter
from PyQt5.QtWidgets import QWidget

import settings as cfg
from core.highlight import categories
from core.typing_session import CharState, TypingSession
from ui.theme import code_font

VISIBLE_LINES = 3
UNTYPED_ALPHA = 110   # untyped code: its syntax colour, but dim


class TypingView(QWidget):
    started = pyqtSignal()    # the first keystroke of a run
    finished = pyqtSignal()   # the last character of the text was typed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(code_font(22))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled)   # dead keys and IMEs may send inputMethodEvent
        self.clock = time.monotonic                   # tests may replace it
        self.session: TypingSession | None = None
        self.colours: list[QColor] = []
        self.grid: list[tuple[int, int]] = []         # index -> (column, line)
        self.lines: list[str] = []
        self.counter = ""                             # time left or progress, above the text
        self.caret = QPointF(0, 0)                    # in columns and lines, animated
        self.scroll = 0.0                             # first visible line, animated
        self.caret_animation = QVariantAnimation(self)
        self.caret_animation.setDuration(80)
        self.caret_animation.valueChanged.connect(self._set_caret)
        self.scroll_animation = QVariantAnimation(self)
        self.scroll_animation.setDuration(150)
        self.scroll_animation.valueChanged.connect(self._set_scroll)

    def start(self, session: TypingSession) -> None:
        self.session = session
        self.colours = [QColor(cfg.SYNTAX[category]) for category in categories(session.target)]
        self.lines = session.target.split("\n")
        self.grid = [(column, line) for line, text in enumerate(self.lines)
                     for column in range(len(text) + 1)]     # + 1: the "\n" at the end of each line
        self.caret_animation.stop()
        self.scroll_animation.stop()
        self.caret, self.scroll = QPointF(0, 0), 0.0
        self.update()

    def set_counter(self, text: str) -> None:
        if text != self.counter:
            self.counter = text
            self.update()

    # --- input -----------------------------------------------------------------
    def keyPressEvent(self, event) -> None:
        session = self.session
        if session is None or session.done:
            super().keyPressEvent(event)
            return
        control = bool(event.modifiers() & Qt.ControlModifier)
        alt = bool(event.modifiers() & Qt.AltModifier)
        text = event.text()
        if event.key() == Qt.Key_Backspace:
            if control:
                session.delete_word()
            else:
                session.backspace()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._type("\n")
        elif event.key() == Qt.Key_Tab:
            pass  # auto-indent types the indentation; Tab must not move the focus either
        elif text and text.isprintable() and (alt or not control):
            # AltGr arrives as Ctrl+Alt on Windows; plain Ctrl+letter is a shortcut, not text
            for char in text:
                self._type(char)
        else:
            super().keyPressEvent(event)
            return
        self._moved()

    def inputMethodEvent(self, event) -> None:
        text = event.commitString()
        if text and self.session is not None and not self.session.done:
            for char in text:
                self._type(char)
            self._moved()
        event.accept()

    def focusNextPrevChild(self, next_child: bool) -> bool:
        return False  # keep Tab for typing instead of moving the focus

    def _type(self, char: str) -> None:
        first = self.session.started is None
        self.session.type_char(char, self.clock())
        if first and self.session.started is not None:
            self.started.emit()

    def _moved(self) -> None:
        """Glide the caret (and the lines) to the new position, then repaint."""
        column, line = self.grid[min(self.session.pos, len(self.grid) - 1)]
        self._animate(self.caret_animation, self.caret, QPointF(column, line))
        self._animate(self.scroll_animation, self.scroll, float(max(0, line - 1)))
        self.update()
        if self.session.done:
            self.finished.emit()

    @staticmethod
    def _animate(animation: QVariantAnimation, start, end) -> None:
        animation.stop()
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.start()

    def _set_caret(self, value: QPointF) -> None:
        self.caret = value
        self.update()

    def _set_scroll(self, value: float) -> None:
        self.scroll = value
        self.update()

    # --- painting --------------------------------------------------------------
    def sizeHint(self) -> QSize:
        metrics = QFontMetricsF(self.font())
        return QSize(int(metrics.horizontalAdvance("M") * 80),
                     int(metrics.lineSpacing() * (VISIBLE_LINES + 2)))   # + the counter line

    def paintEvent(self, event) -> None:
        if self.session is None:
            return
        painter = QPainter(self)
        painter.setFont(self.font())
        metrics = QFontMetricsF(self.font())
        advance = metrics.horizontalAdvance("M")   # a monospace font: every character is this wide
        line_height = metrics.lineSpacing()
        widest = max(len(line) for line in self.lines) + 1
        left = max(0.0, (self.width() - widest * advance) / 2)
        top = (self.height() - VISIBLE_LINES * line_height) / 2 + line_height / 2
        painter.setPen(QColor(cfg.YELLOW))
        painter.drawText(QPointF(left, top - line_height + metrics.ascent()), self.counter)
        painter.setClipRect(QRectF(0, top, self.width(), VISIBLE_LINES * line_height))

        session, red = self.session, QColor(cfg.RED)
        first = int(self.scroll)
        index = sum(len(line) + 1 for line in self.lines[:first])   # index of the first visible character
        for line_number in range(first, min(first + VISIBLE_LINES + 1, len(self.lines))):
            text = self.lines[line_number]
            y = top + (line_number - self.scroll) * line_height
            for column, char in enumerate(text + "\n"):
                if index >= len(session.target):
                    break
                state = session.state(index)
                x = left + column * advance
                if state is CharState.WRONG:
                    painter.setPen(red)
                    painter.fillRect(QRectF(x, y + line_height - 3, advance, 2), red)   # underline
                else:
                    colour = QColor(self.colours[index])
                    if state is CharState.UNTYPED:
                        colour.setAlpha(UNTYPED_ALPHA)
                    painter.setPen(colour)
                if char not in " \n":
                    painter.drawText(QPointF(x, y + metrics.ascent()), char)
                index += 1

        caret_x = left + self.caret.x() * advance
        caret_y = top + (self.caret.y() - self.scroll) * line_height
        painter.fillRect(QRectF(caret_x - 1, caret_y + 2, 2, line_height - 4), QColor(cfg.YELLOW))
```

**AFTER:** `ui/widgets/typing_view.py` contains exactly the block above.

**Explanation:** `QColor(self.colours[index])` makes a **copy** before `setAlpha`. Changing the stored colour itself would make every untyped character dimmer on every repaint, until it vanished. The counter is drawn **before** `setClipRect`, because it lies outside the clip band.

**Verify:** `.\.venv\Scripts\python.exe -c "import ui.widgets.typing_view; print('typing view imports')"`
**Expected:** `typing view imports`. The widget is seen on screen in Chapter 14.
**Actual:** Not run on your machine. In the reference build the view was rendered offscreen with a typed line, a mistake and the caret, and inspected.

### 6. Expected behavior and debugging

- **Nothing is drawn:** `paintEvent` returns early because `start(session)` was never called.
- **The text is drawn half a line too high:** you passed the top of the line to `drawText`, not the baseline (`+ metrics.ascent()`).
- **The caret jumps instead of gliding:** the animation's start value is the old target instead of `self.caret`, or `valueChanged` is not connected.
- **Tab moves the focus away:** `focusNextPrevChild` is not overridden, or its name is misspelled. A misspelled override is simply a new method that Qt never calls.
- **`{` cannot be typed on a German keyboard:** the AltGr rule is missing; text with Ctrl+Alt was discarded as a shortcut.

### 7. Checkpoint

- **Taught:** A frame loop with `QTimer` + `QElapsedTimer` and capped `dt`; why `tick` must not be named `update`; `paintEvent`, `update()`, baseline-based `drawText`, `QFontMetricsF` on a monospace grid; `setClipRect`; `QVariantAnimation` with `QPointF` and float values; raw key handling with `text()` versus `key()`, modifier bit flags, the AltGr rule, Tab and `focusNextPrevChild`, input-method events.
- **Implemented:** Not yet: Steps 13.1–13.6 are ready to apply.
- **Verified:** The small example ran offscreen and printed the advances. In the reference build the tests at this stage gave 51 passed, and the typing view was rendered and inspected.
- **Pending:** Chapter 14 puts the view on a screen, adds results and enables Typing in the menu.
