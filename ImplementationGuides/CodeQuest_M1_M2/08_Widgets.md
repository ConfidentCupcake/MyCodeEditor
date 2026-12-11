# CHAPTER 8: Code view, answer input and choice buttons

## LESSON 8: Three reusable widgets with clear signals

**Behavior:**

- **CodeView** shows Python code read-only, syntax-highlighted, with line numbers. Open blanks are covered by a translucent yellow box. The blank the player is answering now is green. The view never takes keyboard focus, and its height fits the code (at most 16 lines).
- **AnswerInput** is a `>>>` prompt with a monospace text field. Enter emits `submitted(text)`. After a wrong answer the text stays selected, so typing replaces it.
- **ChoiceBar** shows the choices as buttons in random order, numbered 1–n. A click **or** the number key emits `chosen(text)`. A chosen button can be marked green or red.

The lesson screen (Chapter 9) only connects to `submitted` and `chosen`. It never reads key events itself.

**Baseline:** Chapter 7 is done: the theme, the window, the base screen, the menu and `main.py`. `ui/widgets/` contains only `__init__.py`.

### 1. From the behavior to the API

"Highlighted Python code" → MyCodeEditor already uses **QScintilla** with **`QsciLexerPython`**. "Draw a box over a range of text" → in Scintilla terms that is an **indicator**. Search *QScintilla indicator range* and you reach `indicatorDefine` and `fillIndicatorRange` in the `QsciScintilla` class reference. "A widget that reports an event" → a custom **signal** declared with **`pyqtSignal`**, which you met in the pyqt.signals topic. "Number keys press buttons" → **`QAbstractButton.setShortcut`**.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Python highlighting | `QsciLexerPython(parent)`, `QsciScintilla.setLexer(lexer)` | Lexer styles the text | [QsciLexerPython](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciLexerPython.html), [QsciScintilla](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciScintilla.html) |
| Colours and font per style | `QsciLexer.setColor(c, style=-1)`, `setPaper`, `setFont`, `setDefaultFont`, `setDefaultPaper` | `-1` = all styles | [QsciLexer](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciLexer.html) |
| A box over text | `indicatorDefine(style, number=-1)`, `setIndicatorForegroundColor(col, number)`, `fillIndicatorRange(lineFrom, indexFrom, lineTo, indexTo, number)` | Line + character index | [QsciScintilla](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciScintilla.html) |
| Translucent colour | `QColor.setAlpha(a)` | 0 = invisible … 255 = opaque | [QColor::setAlpha](https://doc.qt.io/qt-5/qcolor.html#setAlpha) |
| No focus | `setFocusPolicy(Qt.NoFocus)` | "the widget does not accept focus" | [Qt::FocusPolicy](https://doc.qt.io/qt-5/qt.html#FocusPolicy-enum) |
| Raw Scintilla messages | `SendScintilla(msg, wParam)` | For features without a QScintilla method | [SCI_SETSCROLLWIDTHTRACKING](https://www.scintilla.org/ScintillaDoc.html#SCI_SETSCROLLWIDTHTRACKING) |
| Own signal | `pyqtSignal(str)` as a class attribute, `.emit(text)` | | [Defining new signals](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#defining-new-signals-with-pyqtsignal) |
| Focus the inner line edit | `QWidget.setFocusProxy(w)` | `setFocus()` on the container focuses `w` | [setFocusProxy](https://doc.qt.io/qt-5/qwidget.html#setFocusProxy) |
| Enter in a line edit | `QLineEdit.returnPressed` | Signal | [returnPressed](https://doc.qt.io/qt-5/qlineedit.html#returnPressed) |
| Number key presses a button | `QAbstractButton.setShortcut(QKeySequence("1"))` | Triggers `animateClick()` | [shortcut](https://doc.qt.io/qt-5/qabstractbutton.html#shortcut-prop), [animateClick](https://doc.qt.io/qt-5/qabstractbutton.html#animateClick) |
| Shuffle | `random.sample(population, k)` | New shuffled list | [random.sample](https://docs.python.org/3/library/random.html#random.sample) |

**Original declarations: indicators (QScintilla 2.14.1)**

```text
int  QsciScintilla::indicatorDefine(IndicatorStyle style, int indicatorNumber = -1)
void QsciScintilla::setIndicatorForegroundColor(const QColor &col, int indicatorNumber = -1)
void QsciScintilla::fillIndicatorRange(int lineFrom, int indexFrom, int lineTo, int indexTo,
                                       int indicatorNumber)
```

PyQt5: `indicatorDefine(self, style: QsciScintilla.IndicatorStyle, indicatorNumber: int = -1) -> int`, `fillIndicatorRange(self, lineFrom: int, indexFrom: int, lineTo: int, indexTo: int, indicatorNumber: int)`.

**Documentation:** [QsciScintilla class reference](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciScintilla.html). Search the page for each name. Scintilla's own description is in [Indicators](https://www.scintilla.org/ScintillaDoc.html#Indicators).
**Use case:** Two indicator types, "open blank" (yellow) and "active blank" (green), painted over the `____` ranges that `Template.display()` returned.
**Parameters:**
- `style` is `QsciScintilla.StraightBoxIndicator`, a filled rectangle.
- `indicatorNumber=-1`: "If indicatorNumber is -1 then the indicator number is automatically allocated." Scintilla reserves numbers 0–7 for lexers and 8–31 for applications ("containers"), so the first allocated number is 8, which the small example prints.
- `col` is the colour. `setIndicatorForegroundColor` with `-1` would colour *all* indicators, so always pass the number.
- `lineFrom`, `indexFrom`, `lineTo` and `indexTo` are 0-based lines and **character** indexes within the line.

**Return value / effects:** `indicatorDefine` returns the number to use later, or -1 if too many are defined. `fillIndicatorRange` paints; it returns nothing.
**Connections:** `CodeView.show_code(text, spans, active)` converts each span from a character offset in the whole text to `(line, index)` with `_line_index`, then calls `fillIndicatorRange`.

**Characters versus bytes, the important detail.** Scintilla stores text as UTF-8 and counts **bytes**. QScintilla's line/index API counts **characters**. Its documentation for `positionFromLineIndex` says: "QScintilla uses the combination of a line number and a character index from the start of that line to specify the position of a character within the text. The underlying Scintilla instead uses a byte index from the start of the text." Python string offsets are characters too, so passing them through the line/index API is correct even for `größe` (5 characters, 7 bytes). If you used raw `SendScintilla(SCI_INDICATORFILLRANGE, ...)` with Python offsets, every blank after an `ö` would be shifted. The small example prints the byte position to make the difference visible, and a UI test in Chapter 10 checks it.

**Original declarations: lexer styling**

```text
virtual void QsciLexer::setColor(const QColor &c, int style = -1)
virtual void QsciLexer::setPaper(const QColor &c, int style = -1)
virtual void QsciLexer::setFont(const QFont &f, int style = -1)
void QsciLexer::setDefaultFont(const QFont &f)
void QsciLexer::setDefaultPaper(const QColor &c)
```

**Documentation:** [QsciLexer](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciLexer.html): "If style is -1 then the colour is set for all styles." The same applies to the font and the paper. The style numbers are the `QsciLexerPython` enum: `Keyword`, `ClassName`, `FunctionMethodName`, `Number`, the string variants, `Comment`, `CommentBlock`, `Decorator`, … ([QsciLexerPython](https://www.riverbankcomputing.com/static/Docs/QScintilla/classQsciLexerPython.html)).
**Use case:** First set everything (`-1`) to the panel colour, the text colour and the code font, then override the foreground of selected styles.

**Original declaration: `pyqtSignal`**

```text
pyqtSignal(*types, name: str = ..., revision: int = ..., arguments: Sequence = ...) -> PYQT_SIGNAL
```

(This is the docstring of `PyQt5.QtCore.pyqtSignal` in PyQt 5.15.11.)

**Documentation:** [Defining New Signals with pyqtSignal](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#defining-new-signals-with-pyqtsignal), [Connecting, Disconnecting and Emitting Signals](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#connecting-disconnecting-and-emitting-signals).
**Use case:** `AnswerInput.submitted` and `ChoiceBar.chosen`.
**Parameters:** `types` are the argument types, here `str`. `name`, `revision` and `arguments` are not needed.
**Effects:** It must be a **class attribute** of a `QObject` subclass. The documentation says new signals should only be defined in sub-classes of `QObject`. PyQt turns the class attribute into a bound signal on each instance, and `self.submitted.emit(text)` calls every connected slot with `text`.

**Original declaration: focus proxy**

```text
void QWidget::setFocusProxy(QWidget *w)
```

**Documentation:** [setFocusProxy](https://doc.qt.io/qt-5/qwidget.html#setFocusProxy): "Some widgets can 'have focus', but create a child widget, such as QLineEdit, to actually handle the focus. In this case, the widget can set the line edit to be its focus proxy."
**Use case:** The lesson calls `self.answer.setFocus()` without knowing about the inner `QLineEdit`.

**Original declarations: button shortcut and click**

```text
shortcut : QKeySequence                      (setShortcut)
[slot]   void QAbstractButton::animateClick(int msec = 100)
[signal] void QAbstractButton::clicked(bool checked = false)
```

**Documentation:** [shortcut](https://doc.qt.io/qt-5/qabstractbutton.html#shortcut-prop), [animateClick](https://doc.qt.io/qt-5/qabstractbutton.html#animateClick), [clicked](https://doc.qt.io/qt-5/qabstractbutton.html#clicked).
**Use case:** Key `1` presses button 1.
**Effects:** A button shortcut performs an *animated* click. `animateClick` "is pressed immediately, and released msec milliseconds later (the default is 100 ms)". So `clicked`, and therefore `chosen`, arrives about 100 ms **after** the key press, from the event loop. In the game you see the button flash. In a test you must wait for it; Chapter 10 uses `qtbot.waitUntil`. `clicked` is emitted "when the shortcut key is typed", and it carries a `bool checked` argument.

**The lambda trap, twice.**
1. `clicked` sends `checked` (a bool). A slot `lambda: ...` with no parameters works in PyQt, but the explicit `checked=False` documents what arrives and keeps the next parameter from receiving the bool.
2. A lambda created in a loop looks up loop variables **when it runs**, not when it is created. All buttons would emit the *last* choice. A default argument (`answer=text`) is evaluated when the lambda is created and so freezes the current value. The small example prints both behaviors.

### 2. Writing the small examples, from the first line

**`playground/indicator_demo.py`.** Import `sys`, `QsciLexerPython` and `QsciScintilla`, `QColor`, and `QApplication`. Create the application first. Create a `QsciScintilla` and a `QsciLexerPython` with the editor as its parent, so the editor owns it. Name the variable `python_lexer`, not `lexer` (see Step 8.1). Set the lexer, switch to UTF-8, and set a text whose first line contains `ö` and `ß` *before* the blank.

Define an indicator and keep the returned number in `box`. Make a yellow `QColor`, lower its alpha to 100, and assign it to `box`. Fill line 0 from character 8 to 12; the `____` starts at character 8 because `größe = ` has 8 characters. Print the indicator number and the byte position of character 8 (`positionFromLineIndex(0, 8)`), which is 10 because `ö` and `ß` take two bytes each. Show the editor and run the event loop.

**`playground/signal_demo.py`.** Import `pyqtSignal` and four widget classes. Define `Picker(QWidget)` with the class attribute `chosen = pyqtSignal(str)`. In `__init__`, create one button per colour name and connect each `clicked` to a lambda with **two** default arguments: `checked=False` and `answer=text`.

Before the GUI part, demonstrate the trap in plain Python. Build three lambdas in a list comprehension that use `text` directly, and call them: all return `"blue"`. Build three with `answer=text` as a default: `red`, `green`, `blue`.

Then create the application and the picker, connect `chosen` to a lambda that prints the answer, show it and run.

### 3. Complete small runnable examples

`playground/indicator_demo.py`:

```python
import sys

from PyQt5.Qsci import QsciLexerPython, QsciScintilla
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
editor = QsciScintilla()
python_lexer = QsciLexerPython(editor)
editor.setLexer(python_lexer)
editor.setUtf8(True)
editor.setText("größe = ____\nprint(größe)")

box = editor.indicatorDefine(QsciScintilla.StraightBoxIndicator)
colour = QColor("#e3b341")
colour.setAlpha(100)
editor.setIndicatorForegroundColor(colour, box)
editor.fillIndicatorRange(0, 8, 0, 12, box)   # line 0, characters 8..12: the "____"
print("indicator number:", box)
print("character index 8 is byte position", editor.positionFromLineIndex(0, 8))

editor.resize(420, 120)
editor.show()
sys.exit(app.exec_())
```

`playground/signal_demo.py`:

```python
import sys

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget


class Picker(QWidget):
    chosen = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        box = QVBoxLayout(self)
        for text in ("red", "green", "blue"):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, answer=text: self.chosen.emit(answer))
            box.addWidget(button)


late = [lambda: text for text in ("red", "green", "blue")]
print("without a default argument:", [function() for function in late])
frozen = [lambda answer=text: answer for text in ("red", "green", "blue")]
print("with a default argument:   ", [function() for function in frozen])

app = QApplication(sys.argv)
picker = Picker()
picker.chosen.connect(lambda answer: print("chosen:", answer))
picker.show()
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\indicator_demo.py
```

```powershell
.\.venv\Scripts\python.exe playground\signal_demo.py
```

**Expected and actual console output (2026-12-09, offscreen, event loop stopped after 4 s):**

```text
indicator number: 8
character index 8 is byte position 10
```

```text
without a default argument: ['blue', 'blue', 'blue']
with a default argument:    ['red', 'green', 'blue']
```

**Expected in the windows (not checked by a person):** the `____` on line 1 has a yellow box, and the code is highlighted. Clicking "green" in the picker prints `chosen: green`.

### 4. Applying the examples to the project

| Example | Project | Change |
|---|---|---|
| A bare `QsciScintilla` | `CodeView(QsciScintilla)` | Dark colours per style, line numbers, read-only, no focus, no caret, two indicators, fitted height |
| Fixed `(0, 8, 0, 12)` | `show_code(text, spans, active)` | Converts character offsets to `(line, index)` |
| — | `SCI_SETSCROLLWIDTH` / `TRACKING` | Without them a horizontal scroll bar for 2000 px wide lines always shows (measured: the default scroll width is 2000) |
| `Picker` | `ChoiceBar` | Shuffled, numbered, shortcuts, `mark()` and `lock()`, and can be refilled for the next question |
| — | `AnswerInput` | `submitted` from `returnPressed`, focus proxy, `reset/retry/lock` |

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 8.1 | CREATE | `ui/widgets/code_view.py` | `CodeView` | Code with blanks | new |
| 8.2 | CREATE | `ui/widgets/answer_input.py` | `AnswerInput` | Typed answers | new |
| 8.3 | CREATE | `ui/widgets/choice_bar.py` | `ChoiceBar` | Multiple choice | new |

**Source baseline:** Chapters 1–7.

---

### IMPLEMENTATION STEP 8.1 — Create `ui/widgets/code_view.py`

**Operation:** CREATE
**File:** `ui/widgets/code_view.py`
**Where:** New file in `ui/widgets/`.
**Why:** Examples, blank, line, output and some typed questions show code. One widget does it consistently.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── __init__.py
        └── code_view.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Everything from section 1, plus:

```text
virtual void QsciScintilla::setText(const QString &text)          "the undo/redo history is cleared"
virtual void QsciScintilla::setUtf8(bool cp)                       true: UTF8, false: Latin1
virtual void QsciScintilla::setReadOnly(bool ro)
void QsciScintilla::setCaretWidth(int width)                       "A width of 0 makes the caret invisible."
void QsciScintilla::setMarginLineNumbers(int margin, bool lnrs)
virtual void QsciScintilla::setMarginWidth(int margin, const QString &s)
int  QsciScintilla::textHeight(int linenr) const
SendScintilla(self, msg: int, wParam: object = 0, lParam: int = 0) -> int   (PyQt5 docstring; inherited from QsciScintillaBase)
```

`setMarginWidth(0, "000")` sizes margin 0 to fit the text `000`, enough for three-digit line numbers in the current font. `setMarginWidth(1, 0)` hides margin 1, the symbol margin. `textHeight(0)` is the pixel height of line 0; all lines have the same height here. [horizontalScrollBar()](https://doc.qt.io/qt-5/qabstractscrollarea.html#horizontalScrollBar) and its [sizeHint](https://doc.qt.io/qt-5/qwidget.html#sizeHint-prop) give the scroll bar's natural height.

`SCI_SETSCROLLWIDTH` sets the width Scintilla assumes for scrolling; QScintilla's page states that "The default value is 2000". `SCI_SETSCROLLWIDTHTRACKING`: "If scroll width tracking is enabled then the scroll width is adjusted to ensure that all of the lines currently displayed can be completely scrolled. This mode never adjusts the scroll width to be narrower." ([Scintilla documentation](https://www.scintilla.org/ScintillaDoc.html#SCI_SETSCROLLWIDTHTRACKING)). Setting the width to 1 and turning tracking on gives "as wide as the longest line".

**Original method and explanation:** See the indicator and lexer declarations in section 1.

**Writing walkthrough:** Imports: `QsciLexerPython` and `QsciScintilla` from `PyQt5.Qsci`, `Qt`, `QColor`, `settings as cfg`, and `code_font` from your theme.

Write the `COLOURS` dict at module level. It maps lexer style numbers to colours: keywords red, class names orange, function names blue, numbers light blue, all string kinds pale blue, comments dim and decorators purple. Every style not listed uses the default text colour.

`CodeView.__init__(self, parent=None)`: call `super().__init__(parent)` first. Get the code font. Create the lexer as `self.python_lexer`. `QsciScintilla` already has a method `lexer()` that returns the current lexer, and an attribute named `self.lexer` would hide it. Set the default font and paper, then font, paper and text colour for all styles (`-1`), then loop over `COLOURS`. Only then call `setLexer`. Set up the lexer before attaching it, so the first paint already uses the colours.

Then the editor settings, in groups: encoding and read-only; no focus and no caret, because the player types in the answer field; margins (line numbers in margin 0, no symbol margin, dark margin colours); and the scroll-width messages.

Last, the two indicators, coloured by a small static helper `_translucent(colour)` that returns the colour with alpha 100. An opaque box would hide the text inside a solved blank.

`show_code(text, spans=(), active=None)`: set the text, which also clears old indicators, because `setText` replaces the document. For each span, choose the green indicator if its number is `active`, convert both ends, and fill. Then fit the height: lines × line height + room for a possible horizontal scroll bar + 6 px padding, for at most 16 lines.

`_line_index(text, offset)` is a `@staticmethod` because it needs no instance. The line is the number of `\n` before `offset`. The index is the distance from the character after the last `\n` before `offset`. `rfind` returns -1 if there is none, so `+ 1` gives 0, the start of the text.

**CODE TO ADD (complete new file):**

```python
"""Read-only Python code with highlighted blanks, built on QScintilla."""
from PyQt5.Qsci import QsciLexerPython, QsciScintilla
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

import settings as cfg
from ui.theme import code_font

# Token colours on the dark panel
COLOURS = {
    QsciLexerPython.Keyword: "#ff7b72",
    QsciLexerPython.ClassName: "#f0883e",
    QsciLexerPython.FunctionMethodName: cfg.BLUE,
    QsciLexerPython.Number: "#79c0ff",
    QsciLexerPython.SingleQuotedString: "#a5d6ff",
    QsciLexerPython.DoubleQuotedString: "#a5d6ff",
    QsciLexerPython.TripleSingleQuotedString: "#a5d6ff",
    QsciLexerPython.TripleDoubleQuotedString: "#a5d6ff",
    QsciLexerPython.SingleQuotedFString: "#a5d6ff",
    QsciLexerPython.DoubleQuotedFString: "#a5d6ff",
    QsciLexerPython.Comment: cfg.DIM,
    QsciLexerPython.CommentBlock: cfg.DIM,
    QsciLexerPython.Decorator: "#d2a8ff",
}


class CodeView(QsciScintilla):
    def __init__(self, parent=None):
        super().__init__(parent)
        font = code_font(12)
        # Not "self.lexer": QsciScintilla already has a method lexer()
        self.python_lexer = QsciLexerPython(self)
        self.python_lexer.setDefaultFont(font)
        self.python_lexer.setFont(font)  # style -1: every style
        self.python_lexer.setDefaultPaper(QColor(cfg.PANEL))
        self.python_lexer.setPaper(QColor(cfg.PANEL))
        self.python_lexer.setColor(QColor(cfg.TEXT))
        for style, colour in COLOURS.items():
            self.python_lexer.setColor(QColor(colour), style)
        self.setLexer(self.python_lexer)

        self.setUtf8(True)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.NoFocus)  # keyboard focus stays in the answer field
        self.setCaretWidth(0)
        self.setMarginLineNumbers(0, True)
        self.setMarginWidth(0, "000")
        self.setMarginWidth(1, 0)  # no symbol margin
        self.setMarginsBackgroundColor(QColor(cfg.BG))
        self.setMarginsForegroundColor(QColor(cfg.DIM))
        # Scintilla assumes 2000 px wide lines; track the real width instead, so the
        # horizontal scroll bar only appears when a line really is too long
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTH, 1)
        self.SendScintilla(QsciScintilla.SCI_SETSCROLLWIDTHTRACKING, True)

        # Indicators paint boxes over text ranges; Scintilla hands out free numbers
        self.blank_indicator = self.indicatorDefine(QsciScintilla.StraightBoxIndicator)
        self.active_indicator = self.indicatorDefine(QsciScintilla.StraightBoxIndicator)
        self.setIndicatorForegroundColor(self._translucent(cfg.YELLOW), self.blank_indicator)
        self.setIndicatorForegroundColor(self._translucent(cfg.GREEN), self.active_indicator)

    @staticmethod
    def _translucent(colour: str) -> QColor:
        """The box colour at 40 % opacity, so the text inside stays readable."""
        result = QColor(colour)
        result.setAlpha(100)
        return result

    def show_code(self, text: str, spans=(), active: int | None = None) -> None:
        """Show text; mark each (start, end) character span, the active one in green."""
        self.setText(text)
        for number, (start, end) in enumerate(spans):
            indicator = self.active_indicator if number == active else self.blank_indicator
            line_from, index_from = self._line_index(text, start)
            line_to, index_to = self._line_index(text, end)
            self.fillIndicatorRange(line_from, index_from, line_to, index_to, indicator)
        lines = min(text.count("\n") + 1, 16)
        scroll_bar = self.horizontalScrollBar().sizeHint().height()  # room in case a line is long
        self.setFixedHeight(lines * self.textHeight(0) + scroll_bar + 6)

    @staticmethod
    def _line_index(text: str, offset: int) -> tuple[int, int]:
        """A character offset in text -> (line, character index in that line)."""
        line = text.count("\n", 0, offset)
        index = offset - (text.rfind("\n", 0, offset) + 1)
        return line, index
```

**AFTER:** `ui/widgets/code_view.py` contains exactly the block above.

**Explanation:** `text.count("\n", 0, offset)` and `text.rfind("\n", 0, offset)` search only `text[0:offset]` ([str.count](https://docs.python.org/3/library/stdtypes.html#str.count), [str.rfind](https://docs.python.org/3/library/stdtypes.html#str.rfind)). An `active` of `None` makes every blank yellow; the lesson uses that after a question is finished.

**Verify:** `.\.venv\Scripts\python.exe -c "from ui.widgets.code_view import CodeView; print(CodeView._line_index('ab\ncd', 4))"`
**Expected:** `(1, 1)`. Offset 4 is `d`, line 1, index 1.
**Actual:** Not run on your machine. In the reference build, `test_code_view_marks_blanks_by_character` (Chapter 10) passed with a `größe` line. The rendered lesson screenshots showed yellow and green translucent boxes at the right places.
**Common failure:** The blank boxes are shifted right by one character per `ö` before them. Byte positions were used somewhere instead of the line/index API.

---

### IMPLEMENTATION STEP 8.2 — Create `ui/widgets/answer_input.py`

**Operation:** CREATE
**File:** `ui/widgets/answer_input.py`
**Where:** New file in `ui/widgets/`.
**Why:** Typed, blank, line and output questions all take a one-line answer.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── code_view.py
        └── answer_input.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `pyqtSignal`, `setFocusProxy` and `returnPressed` from section 1. [placeholderText](https://doc.qt.io/qt-5/qlineedit.html#placeholderText-prop), [clear](https://doc.qt.io/qt-5/qlineedit.html#clear), [readOnly](https://doc.qt.io/qt-5/qlineedit.html#readOnly-prop), [selectAll](https://doc.qt.io/qt-5/qlineedit.html#selectAll), [text](https://doc.qt.io/qt-5/qlineedit.html#text-prop), [QHBoxLayout](https://doc.qt.io/qt-5/qhboxlayout.html).

**Original method and explanation:**

```text
[signal] void QLineEdit::returnPressed()
void QLineEdit::setReadOnly(bool)
[slot] void QLineEdit::selectAll()
```

`returnPressed` is "emitted when the Return or Enter key is pressed" and carries no argument. The widget's own signal adds the text. A read-only line edit still shows its text and keeps it selectable, which is what "locked after answering" should look like.

**Writing walkthrough:** Import `pyqtSignal`, the four widget classes, and `code_font`.

Declare `submitted = pyqtSignal(str)` directly under the `class` line.

In `__init__`: create the `>>>` label with object name `prompt` (green, monospace in the style sheet). Create the line edit as `self.edit`, which tests type into it, set its font and placeholder. Lay both out horizontally with zero margins, so the widget lines up with the code view above. Set the focus proxy. Connect `returnPressed` to `_emit_submitted`.

`_emit_submitted()` reads the text and emits it. Note what it does **not** do: decide anything. Empty answers, right and wrong are the lesson's business.

Three small methods give the lesson clear verbs. `reset()` is for a new question or the next blank: empty and editable. `retry()` is for after a wrong answer: select everything. `lock()` is for after the question is finished.

**CODE TO ADD (complete new file):**

```python
"""A ">>>" prompt with a line edit. Emits submitted(text) when Enter is pressed."""
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QWidget

from ui.theme import code_font


class AnswerInput(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        prompt = QLabel(">>>")
        prompt.setObjectName("prompt")
        self.edit = QLineEdit()
        self.edit.setFont(code_font(13))
        self.edit.setPlaceholderText("Type your answer and press Enter")
        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(prompt)
        box.addWidget(self.edit)
        self.setFocusProxy(self.edit)  # setFocus() on this widget focuses the line edit
        self.edit.returnPressed.connect(self._emit_submitted)

    def _emit_submitted(self) -> None:
        self.submitted.emit(self.edit.text())

    def reset(self) -> None:
        self.edit.clear()
        self.edit.setReadOnly(False)

    def retry(self) -> None:
        """Keep the wrong answer, selected, so typing replaces it."""
        self.edit.selectAll()

    def lock(self) -> None:
        self.edit.setReadOnly(True)
```

**AFTER:** `ui/widgets/answer_input.py` contains exactly the block above.

**Explanation:** `_emit_submitted` is a method rather than a lambda, so it can be found and tested by name.

**Verify:** Covered by the UI tests in Chapter 10 (`qtbot.keyClicks(lesson.answer.edit, ...)` then Return).
**Expected:** The lesson receives the typed text.
**Actual:** Not run on your machine. The reference UI tests passed.
**Common failure:** Typing goes nowhere after `self.answer.setFocus()`. `setFocusProxy` is missing, so the container widget (which has no focus policy) got the call.

---

### IMPLEMENTATION STEP 8.3 — Create `ui/widgets/choice_bar.py`

**Operation:** CREATE
**File:** `ui/widgets/choice_bar.py`
**Where:** New file in `ui/widgets/`.
**Why:** Choice questions.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── widgets/
        ├── answer_input.py
        └── choice_bar.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `pyqtSignal`, `setShortcut`/`animateClick`, the lambda defaults and `random.sample` from section 1. `setProperty`/`property` and `repolish` from Chapter 7. [QWidget::enabled](https://doc.qt.io/qt-5/qwidget.html#enabled-prop) via `setEnabled(False)`. Removing old buttons uses `QLayout.removeWidget` and `deleteLater` (Chapter 7).

**Original method and explanation:**

```text
random.sample(population, k, *, counts=None)
```

It returns a **new** list of `k` unique elements in random order. With `k = len(choices)` that is a shuffled copy, and the question's tuple stays unchanged, with the correct answer first. `random.shuffle` would need a list and would change it in place.

`QPushButton` text uses `&` to mark a mnemonic (`&Save` → Alt+S). Choice texts such as `a & b` must show the `&`, so it is doubled to `&&`.

**Writing walkthrough:** Imports: `random`, `pyqtSignal`, `QKeySequence`, `QPushButton`, `QVBoxLayout` and `QWidget`, and `repolish`.

Declare `chosen = pyqtSignal(str)`. In `__init__`, create the layout as `self.box` (not `self.layout`, see Chapter 7) with zero margins, and an empty `self.buttons` list.

`set_choices(choices)` is called once per choice question, so it first removes the previous question's buttons: take each out of the layout and schedule its deletion. Then loop over the shuffled choices with `enumerate(..., 1)`, so the numbers start at 1.

For each choice: build the label (no backticks, doubled `&`), create the button with `"1    label"`, give it the number key as shortcut, store the **original** text as the dynamic property `answer` (so `mark()` can find it), connect `clicked` with both lambda defaults, add it to the layout and the list. After the loop, make the first button the focus proxy, so `setFocus()` on the bar focuses a button.

`mark(answer, state)` finds the button whose `answer` property matches, sets `state` and repolishes. `lock()` disables all buttons, so no second answer can be given.

**CODE TO ADD (complete new file):**

```python
"""Buttons for a multiple-choice question. Emits chosen(text); keys 1-9 pick a button."""
import random

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ui.theme import repolish


class ChoiceBar(QWidget):
    chosen = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        # Not "self.layout": QWidget already has a method layout()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.buttons: list[QPushButton] = []

    def set_choices(self, choices: tuple[str, ...]) -> None:
        for button in self.buttons:
            self.box.removeWidget(button)
            button.deleteLater()
        self.buttons = []
        for number, text in enumerate(random.sample(choices, len(choices)), 1):
            # Show Markdown `code` without backticks; "&" would become a mnemonic, so double it
            label = text.replace("`", "").replace("&", "&&")
            button = QPushButton(f"{number}    {label}")
            button.setShortcut(QKeySequence(str(number)))
            button.setProperty("answer", text)
            # clicked sends a bool; the default argument freezes this loop's text
            button.clicked.connect(lambda checked=False, answer=text: self.chosen.emit(answer))
            self.box.addWidget(button)
            self.buttons.append(button)
        if self.buttons:
            self.setFocusProxy(self.buttons[0])

    def mark(self, answer: str, state: str) -> None:
        """Colour the button of answer: state is "right" or "wrong"."""
        for button in self.buttons:
            if button.property("answer") == answer:
                button.setProperty("state", state)
                repolish(button)

    def lock(self) -> None:
        for button in self.buttons:
            button.setEnabled(False)
```

**AFTER:** `ui/widgets/choice_bar.py` contains exactly the block above.

**Explanation:** The emitted value is the original choice text, backticks included. `check` compares it with `question.choices[0]`, which also has them. Only the button label is cleaned for display.

**Verify:** Covered by the play-through UI test in Chapter 10, which presses the number key of the correct button.
**Expected:** The right choice is accepted and turns green; a wrong one turns red.
**Actual:** Not run on your machine. In the reference build the play-through test passed, and a rendered screenshot showed the right choice green and a wrong one red.
**Common failure:** Every button reports the last choice. The `answer=text` default is missing.

### 6. Expected behavior and debugging

The widgets are only visible inside the lesson screen (Chapter 9). Two quick checks before that:

- `.\.venv\Scripts\python.exe -c "import ui.widgets.code_view, ui.widgets.answer_input, ui.widgets.choice_bar; print('widgets import')"` prints `widgets import`.
- In the indicator demo, change the alpha to 255 and watch the text inside the box disappear. This is why the project uses 100.

### 7. Checkpoint

- **Taught:** QScintilla lexer styling, indicators and the character/byte distinction, raw Scintilla messages, custom signals, focus proxies, button shortcuts with `animateClick`, the two lambda traps, and safe replacement of child widgets.
- **Implemented:** Not yet: Steps 8.1–8.3 are ready to apply.
- **Verified:** Both small examples printed the shown output on 2026-12-09; their windows were not looked at by a person. The reference widgets passed the UI tests and were visually inspected in rendered screenshots.
- **Pending:** Chapter 9 assembles them into Learning mode.
