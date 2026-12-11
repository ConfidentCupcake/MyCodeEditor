# CHAPTER 7: Theme, window, screen stack, main menu and `main.py`

## LESSON 7: One window, many screens, and Esc always means "back"

**Behavior:**

- `python main.py` opens one dark window titled **Code Quest**.
- The window shows one *screen* at a time. Opening a screen pushes it on top of a stack; Esc (or a Back button) pops it and shows the screen below **in the state it had**, with the same selection. The bottom screen (the menu) cannot be popped.
- Every time a screen becomes visible again it can refresh itself. The menu shows the current XP.
- The menu lists all modes. Modes of later milestones are grey and say "(coming in M3)". Up/Down moves, Enter or a double click starts, and **Quit** closes the game.

This is Linux-Quiz's `Game.push/pop/reset` with its `states` list, ported from pygame to Qt widgets.

**Baseline:** M1 is complete (Chapters 1–6, 26 tests). There is no Qt code yet. `settings.py` contains the colours and `MODES`.

### 1. From the behavior to the API

"Show exactly one of several widgets" is a standard Qt container: **`QStackedWidget`**. You find it in the Qt documentation's widget list under *Containers*, or by searching *qt show one widget at a time*. "Esc in any screen" is a **`QShortcut`** whose scope is limited to the screen. "A selectable vertical list" is **`QListWidget`**. "Colours and fonts for all widgets at once" is an application **style sheet** (QSS, CSS-like syntax).

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| The main window with one central area | `QMainWindow.setCentralWidget(w)` | The window takes ownership of `w` | [setCentralWidget](https://doc.qt.io/qt-5/qmainwindow.html#setCentralWidget) |
| One visible screen of many | `QStackedWidget.addWidget(w)`, `setCurrentWidget(w)`, `removeWidget(w)` | See below | [QStackedWidget](https://doc.qt.io/qt-5/qstackedwidget.html#addWidget) |
| Free a removed screen | `QObject.deleteLater()` | Deleted when control returns to the event loop | [deleteLater](https://doc.qt.io/qt-5/qobject.html#deleteLater) |
| Esc → back, only for the visible screen | `QShortcut(QKeySequence(Qt.Key_Escape), self)`, `setContext(Qt.WidgetWithChildrenShortcut)`, `activated` | | [QShortcut](https://doc.qt.io/qt-5/qshortcut.html#QShortcut-1), [ShortcutContext](https://doc.qt.io/qt-5/qt.html#ShortcutContext-enum) |
| Menu list with stored objects | `QListWidgetItem(text)`, `setData(Qt.UserRole, obj)`, `data(role)` | Any Python object per item | [setData](https://doc.qt.io/qt-5/qlistwidgetitem.html#setData), [Qt::UserRole](https://doc.qt.io/qt-5/qt.html#ItemDataRole-enum) |
| Grey out a mode | `item.setFlags(item.flags() & ~Qt.ItemIsEnabled)` | Not selectable, not activatable | [setFlags](https://doc.qt.io/qt-5/qlistwidgetitem.html#setFlags), [ItemFlag](https://doc.qt.io/qt-5/qt.html#ItemFlag-enum) |
| React to moving / starting | `currentRowChanged(int)`, `itemActivated(QListWidgetItem)` | Signals | [currentRowChanged](https://doc.qt.io/qt-5/qlistwidget.html#currentRowChanged), [itemActivated](https://doc.qt.io/qt-5/qlistwidget.html#itemActivated) |
| Layout | `QVBoxLayout(self)`, `addWidget(w, stretch)`, `setContentsMargins`, `setSpacing` | | [QBoxLayout::addWidget](https://doc.qt.io/qt-5/qboxlayout.html#addWidget), [setContentsMargins](https://doc.qt.io/qt-5/qlayout.html#setContentsMargins) |
| Style everything | `QApplication.setStyleSheet(text)` | QSS for all widgets | [styleSheet](https://doc.qt.io/qt-5/qapplication.html#styleSheet-prop), [selector types](https://doc.qt.io/qt-5/stylesheet-syntax.html#selector-types) |
| Link colour in rich text | `QPalette.setColor(QPalette.Link, colour)`, `QApplication.setPalette` | | [QPalette::setColor](https://doc.qt.io/qt-5/qpalette.html#setColor-1), [ColorRole](https://doc.qt.io/qt-5/qpalette.html#ColorRole-enum) |
| A monospace font | `QFont("Consolas", size)`, `setStyleHint(QFont.Monospace)` | Fallback when Consolas is missing | [QFont](https://doc.qt.io/qt-5/qfont.html#QFont-1), [setStyleHint](https://doc.qt.io/qt-5/qfont.html#setStyleHint) |
| Crisp on high-DPI screens | `QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)` | Must be set **before** the `QApplication` exists | [setAttribute](https://doc.qt.io/qt-5/qcoreapplication.html#setAttribute), [ApplicationAttribute](https://doc.qt.io/qt-5/qt.html#ApplicationAttribute-enum) |

**Original declarations: `QStackedWidget`**

```text
int  QStackedWidget::addWidget(QWidget *widget)
void QStackedWidget::removeWidget(QWidget *widget)
[slot] void QStackedWidget::setCurrentWidget(QWidget *widget)
```

PyQt5: `addWidget(self, w: Optional[QWidget]) -> int`, `removeWidget(self, w)`, `setCurrentWidget(self, w)`.

**Documentation:** [addWidget](https://doc.qt.io/qt-5/qstackedwidget.html#addWidget), [removeWidget](https://doc.qt.io/qt-5/qstackedwidget.html#removeWidget), [setCurrentWidget](https://doc.qt.io/qt-5/qstackedwidget.html#setCurrentWidget).
**Use case:** The screen stack. `GameWindow.screens` is the Python list (the order), and the `QStackedWidget` is the display.
**Parameters:** `widget` is a screen. For `setCurrentWidget`, it must already have been added.
**Return value / effects:** `addWidget` appends, **passes ownership to the stacked widget**, and returns the index. If the stack was empty, the new widget becomes current. `removeWidget` only removes the widget from the layout and hides it. The documentation states explicitly that the widget is **not** deleted, and that its parent stays the `QStackedWidget`. That is why `pop()` must call `deleteLater()` itself, or every closed lesson would stay in memory.
**Connections:** `push()` → `addWidget` + `setCurrentWidget` + `entered()`; `pop()` → `removeWidget` + `deleteLater` + show the new top.

**Original declaration: `QObject::deleteLater`**

```text
[slot] void QObject::deleteLater()
```

**Documentation:** [deleteLater](https://doc.qt.io/qt-5/qobject.html#deleteLater).
**Use case:** Free a popped screen. You cannot use Python's `del screen`: it only removes one Python reference, and the C++ object still has a Qt parent.
**Effects:** "Schedules this object for deletion. The object will be deleted when control returns to the event loop." It is safe to call from inside a slot of that very object. `pop()` is usually called from the screen's own Esc shortcut or button, so the screen's code is still running when `pop()` is called. An immediate deletion would destroy the object under its own feet.

**Original declaration: `QShortcut` and the context**

```text
QShortcut::QShortcut(const QKeySequence &key, QWidget *parent, const char *member = nullptr,
                     const char *ambiguousMember = nullptr,
                     Qt::ShortcutContext shortcutContext = Qt::WindowShortcut)
context : Qt::ShortcutContext        (setContext)
[signal] void QShortcut::activated()
```

**Documentation:** [QShortcut constructor](https://doc.qt.io/qt-5/qshortcut.html#QShortcut-1), [context](https://doc.qt.io/qt-5/qshortcut.html#context-prop), [activated](https://doc.qt.io/qt-5/qshortcut.html#activated), [Qt::ShortcutContext](https://doc.qt.io/qt-5/qt.html#ShortcutContext-enum).
**Use case:** Each screen owns its own Esc shortcut.
**Parameters:** `key` is `QKeySequence(Qt.Key_Escape)`. `parent` is the screen, which owns the shortcut, so it dies with the screen. `member`, `ambiguousMember` and the constructor's context argument are C++ conveniences. In PyQt you connect `activated` and call `setContext`.
**Context choice:** The default `Qt.WindowShortcut` fires whenever the shortcut's parent is in the active window. **All** screens are in the same window. `Qt.WidgetWithChildrenShortcut` is documented as "active when its parent widget, or any of its children has focus", so only the screen that holds the keyboard focus, the visible one, reacts.
**Connections:** `activated` → `Screen.back()` → `GameWindow.pop()`.

**Original declarations: `QListWidget` signals and item data**

```text
[signal] void QListWidget::currentRowChanged(int currentRow)
[signal] void QListWidget::itemActivated(QListWidgetItem *item)
QListWidgetItem::QListWidgetItem(const QString &text, QListWidget *parent = nullptr, int type = Type)
[virtual] void QListWidgetItem::setData(int role, const QVariant &value)
void QListWidgetItem::setFlags(Qt::ItemFlags flags)
```

**Documentation:** [currentRowChanged](https://doc.qt.io/qt-5/qlistwidget.html#currentRowChanged), [itemActivated](https://doc.qt.io/qt-5/qlistwidget.html#itemActivated), [QListWidgetItem](https://doc.qt.io/qt-5/qlistwidgetitem.html#QListWidgetItem-1), [setData](https://doc.qt.io/qt-5/qlistwidgetitem.html#setData), [setFlags](https://doc.qt.io/qt-5/qlistwidgetitem.html#setFlags).
**Use case:** `currentRowChanged` updates the blurb under the list while you move with the arrow keys. `itemActivated` starts the mode. The Qt documentation says an item is activated by a click or double click, depending on the system, and "when the user presses the activation key (on Windows and X11 this is the Return key...)". So one signal covers mouse and keyboard.
**Parameters:** `currentRow` is the new row, or `-1` if there is none. `role` for our own data is `Qt.UserRole` ("the first role that can be used for application-specific purposes"). `value` is the `GameMode` object; PyQt stores any Python object. `setFlags` takes the item's current flags with `ItemIsEnabled` removed by `& ~`.
**Our call:** `item.setData(Qt.UserRole, mode)`, and later `item.data(Qt.UserRole)` returns the same `GameMode`.

**Original declaration: dynamic-property selectors and repolishing**

```text
QLabel[state="wrong"] { color: #f85149; }          (QSS property selector)
bool QObject::setProperty(const char *name, const QVariant &value)
[virtual] void QStyle::unpolish(QWidget *widget)
[virtual] void QStyle::polish(QWidget *widget)
QStyle *QWidget::style() const
```

**Documentation:** [Selector types](https://doc.qt.io/qt-5/stylesheet-syntax.html#selector-types) (the *Property Selector* row also covers dynamic properties), [Customizing Using Dynamic Properties](https://doc.qt.io/qt-5/stylesheet-examples.html#customizing-using-dynamic-properties), [setProperty](https://doc.qt.io/qt-5/qobject.html#setProperty), [QStyle::polish](https://doc.qt.io/qt-5/qstyle.html#polish), [QWidget::style](https://doc.qt.io/qt-5/qwidget.html#style).
**Use case:** The feedback label and the choice buttons turn green or red. Instead of building colour strings in Python, the screen sets a property `state` to `"right"` or `"wrong"`, and the style sheet decides the colour.
**Effects:** `setProperty` with a name that is not a declared Qt property adds a *dynamic property* and returns `False`. That `False` is expected, not an error. Qt does **not** re-evaluate style sheets when a property changes, as the selector documentation warns. `style().unpolish(w)` followed by `style().polish(w)` forces it. `ui.theme.repolish()` wraps these two calls.

**Rule order in the style sheet.** QSS resolves conflicts by *specificity* first ([Conflict Resolution](https://doc.qt.io/qt-5/stylesheet-syntax.html#conflict-resolution)). `QPushButton:disabled` and `QPushButton[state="right"]` are equally specific, so the **later** rule wins. A locked (disabled) choice button that is marked right must stay green, so the `[state=...]` rules come after `:disabled`.

**Two traps in screen classes.** `QWidget` already has methods `window()` and `layout()`. An attribute `self.window = game` hides `window()` for your instance, and Qt-internal Python code or a later helper that calls `self.window()` crashes with `'GameWindow' object is not callable`. The screens therefore use `self.game`, and layouts are stored in local variables or under other names (`self.box`).

**Why `code_font()` asks for "Consolas" by name.** `QFontDatabase.systemFont(QFontDatabase.FixedFont)` looks like the right API, but on this Windows machine it returned *Courier New 9* (measured on 2026-12-09). `QFont("Consolas", size)` with `setStyleHint(QFont.Monospace)` gets Consolas on Windows and lets Qt pick another monospace family where Consolas is not installed.

### 2. Writing the small example, from the first line

`playground/stack_demo.py` is the screen stack with throw-away screens: each one has a "Push another screen" and a "Pop (back)" button.

Import `sys` and the seven widget classes from `PyQt5.QtWidgets`. Define `Window(QMainWindow)`. In `__init__`, call `super().__init__()` **first**: no Qt method may be called on the object before its C++ part exists. Create the `QStackedWidget` with `self` as parent and make it the central widget. Start an empty `screens` list and push the first screen.

`make_screen(number)` builds a plain `QWidget`. A `QVBoxLayout(screen)` installs itself on the screen immediately, because the constructor argument is the parent widget. Add a label that shows the number and the current stack size, and two buttons. Connect "Push" to a `lambda` that pushes a screen with `number + 1`. The lambda is called later, at click time; only then is the new screen built. Connect "Pop" to the bound method `self.pop`. Pass the method itself, without parentheses.

`push()` appends to the list, adds to the stacked widget and makes it current. `pop()` returns early if only one screen is left. Otherwise it removes the top screen from both the list and the stack, schedules its deletion, and shows the new top.

At module level: create the `QApplication` before any widget, create and show the window, and hand control to the event loop with `sys.exit(app.exec_())`. `exec_()` returns when the last window is closed, and its return value becomes the process exit code.

### 3. Complete small runnable example

`playground/stack_demo.py`:

```python
import sys

from PyQt5.QtWidgets import (QApplication, QLabel, QMainWindow, QPushButton, QStackedWidget,
                             QVBoxLayout, QWidget)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.screens = []
        self.push(self.make_screen(1))

    def make_screen(self, number: int) -> QWidget:
        screen = QWidget()
        box = QVBoxLayout(screen)
        box.addWidget(QLabel(f"Screen {number}   (stack size: {len(self.screens) + 1})"))
        deeper = QPushButton("Push another screen")
        deeper.clicked.connect(lambda: self.push(self.make_screen(number + 1)))
        back = QPushButton("Pop (back)")
        back.clicked.connect(self.pop)
        box.addWidget(deeper)
        box.addWidget(back)
        return screen

    def push(self, screen: QWidget) -> None:
        self.screens.append(screen)
        self.stack.addWidget(screen)
        self.stack.setCurrentWidget(screen)

    def pop(self) -> None:
        if len(self.screens) <= 1:
            return
        screen = self.screens.pop()
        self.stack.removeWidget(screen)
        screen.deleteLater()
        self.stack.setCurrentWidget(self.screens[-1])


app = QApplication(sys.argv)
window = Window()
window.resize(420, 200)
window.show()
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\stack_demo.py
```

**Expected:** A window with "Screen 1 (stack size: 1)". Push → "Screen 2 (stack size: 2)". Pop → back to Screen 1. Pop on Screen 1 does nothing.
**Actual:** On 2026-12-09 it was started with `QT_QPA_PLATFORM=offscreen` and ran its event loop without errors until stopped after 4 seconds. The clicks were not tested; you are the first to click it.

**Trace of one Pop click:** the button emits `clicked` → `Window.pop()` runs → `removeWidget` hides screen 2 → `deleteLater()` schedules it → `setCurrentWidget` shows screen 1 → `pop()` returns → the button's click handling finishes → control returns to the event loop → screen 2 and its children are deleted.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `Window(QMainWindow)` | `GameWindow(bank, progress)` in `ui/window.py` | Holds the content and the progress for all screens |
| `make_screen()` | One class per screen, derived from `Screen` | `Screen` adds the Esc shortcut, `back()` and `entered()` |
| `push()`/`pop()` | the same, plus `reset()` | `_show_top()` also calls `top.entered()` |
| Buttons | `QListWidget` in `MenuScreen` | Keyboard-first: arrows and Enter |
| No styling | `ui/theme.py` | One style sheet, a font helper and `repolish` |
| Module-level start | `main.py` with `main()` | High-DPI attributes, loading the bank, printing content errors |

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 7.1 | CREATE | `ui/theme.py` | `apply_theme`, `code_font`, `repolish`, `stylesheet` | Look and helpers | new |
| 7.2 | CREATE | `ui/window.py` | `GameWindow` | Screen stack | new |
| 7.3 | CREATE | `ui/screens/base.py` | `Screen` | Esc, `back`, `entered` | new |
| 7.4 | CREATE | `ui/screens/menu.py` | `MenuScreen` (first version) | Main menu | new; Chapter 9 changes it |
| 7.5 | CREATE | `main.py` | `main()` | Entry point | new |

**Source baseline:** M1 (Chapters 1–6).

---

### IMPLEMENTATION STEP 7.1 — Create `ui/theme.py`

**Operation:** CREATE
**File:** `ui/theme.py`
**Where:** New file in `ui/`.
**Why:** Every screen and widget imports from it. It is written first so that the next files can use `repolish` and `code_font`.

**Directory placement:**

```text
CodeQuest/
└── ui/
    ├── __init__.py
    └── theme.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** QSS selectors and properties: [selector types](https://doc.qt.io/qt-5/stylesheet-syntax.html#selector-types), [sub-controls](https://doc.qt.io/qt-5/stylesheet-syntax.html#sub-controls) such as `::item` and `::chunk`, [pseudo-states](https://doc.qt.io/qt-5/stylesheet-syntax.html#pseudo-states) such as `:selected`, `:focus`, `:hover` and `:disabled`, and the [property list](https://doc.qt.io/qt-5/stylesheet-reference.html#list-of-properties). Palette: [QPalette::Link](https://doc.qt.io/qt-5/qpalette.html#ColorRole-enum) is "a text color used for unvisited hyperlinks", blue by default. Style sheets do not style the links inside rich text, which is why the palette is set as well. Applied with [QGuiApplication::setPalette](https://doc.qt.io/qt-5/qguiapplication.html#setPalette).

**Original method and explanation:**

```text
void QPalette::setColor(QPalette::ColorRole role, const QColor &color)
QFont::QFont(const QString &family, int pointSize = -1, int weight = -1, bool italic = false)
void QFont::setStyleHint(QFont::StyleHint hint, QFont::StyleStrategy strategy = PreferDefault)
```

`setColor(role, color)` sets a role in all colour groups (active, inactive, disabled). `QFont(family, pointSize)` asks for a family. If it is missing, the *style hint* tells Qt what kind of replacement to look for. `QFont.Monospace` maps to the generic monospace family.

**Writing walkthrough:** The docstring states the module's job. Import `QColor`, `QFont` and `QPalette` from `QtGui`, `QApplication` and `QWidget` from `QtWidgets`, and `settings as cfg`.

`apply_theme(app)` comes first, because `main.py` calls it. Take the application's current palette (a copy), change the two link roles to `cfg.BLUE`, and set it back. Then set the style sheet.

`code_font(point_size=12)` builds the font as explained.

`repolish(widget)` is two lines: unpolish, polish. Name it for *what* it does, so the call sites read `repolish(self.feedback)`.

`stylesheet()` returns one f-string. In an f-string, literal QSS braces must be doubled: `{{` and `}}`. Single braces are Python expressions such as `{cfg.BG}`. Write the rules from general to specific:

- `QWidget` sets the base background, text colour and size for everything.
- The `QLabel#...` rules use object names that the screens set with `setObjectName`: `title`, `heading`, `dim`, `blurb` and `prompt`.
- The two `QLabel[state=...]` rules colour feedback.
- Then the rules for `QListWidget`, including its `::item` sub-control states, `QTextBrowser` and `QLineEdit` (with a green border on `:focus`).
- `QPushButton`, with `text-align: left` because the choice buttons hold long answers. Then `:hover`/`:focus`, then `:disabled`, then the two `[state=...]` rules **after** `:disabled`, as explained in section 1.
- Last, `QProgressBar`, styled as a thin green line, and its `::chunk`.

**CODE TO ADD (complete new file):**

```python
"""The look of Code Quest: one Qt stylesheet built from the colours in settings."""
from PyQt5.QtGui import QColor, QFont, QPalette
from PyQt5.QtWidgets import QApplication, QWidget

import settings as cfg


def apply_theme(app: QApplication) -> None:
    """Stylesheet for the widgets, palette for what stylesheets cannot reach (link colours)."""
    palette = app.palette()
    palette.setColor(QPalette.Link, QColor(cfg.BLUE))
    palette.setColor(QPalette.LinkVisited, QColor(cfg.BLUE))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet())


def code_font(point_size: int = 12) -> QFont:
    """Consolas, or any fixed-width font where Consolas is not installed."""
    font = QFont("Consolas", point_size)
    font.setStyleHint(QFont.Monospace)
    return font


def repolish(widget: QWidget) -> None:
    """Re-apply the stylesheet after a dynamic property such as "state" changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def stylesheet() -> str:
    return f"""
    QWidget {{ background: {cfg.BG}; color: {cfg.TEXT}; font-size: 11pt; }}
    QLabel#title {{ color: {cfg.GREEN}; font-size: 26pt; font-family: Consolas, monospace; }}
    QLabel#heading {{ color: {cfg.GREEN}; font-size: 18pt; }}
    QLabel#dim {{ color: {cfg.DIM}; }}
    QLabel#blurb {{ color: {cfg.BLUE}; }}
    QLabel#prompt {{ color: {cfg.GREEN}; font-family: Consolas, monospace; font-size: 13pt; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
    QLabel[state="wrong"] {{ color: {cfg.RED}; }}
    QListWidget {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                   padding: 6px; font-size: 14pt; outline: none; }}
    QListWidget::item {{ padding: 6px; }}
    QListWidget::item:selected {{ background: {cfg.BORDER}; color: {cfg.GREEN}; }}
    QListWidget::item:disabled {{ color: {cfg.DIM}; }}
    QTextBrowser {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                    padding: 8px; font-size: 12pt; }}
    QLineEdit {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                 padding: 6px; font-size: 13pt; }}
    QLineEdit:focus {{ border-color: {cfg.GREEN}; }}
    QPushButton {{ background: {cfg.PANEL}; border: 2px solid {cfg.BORDER}; border-radius: 6px;
                   padding: 6px 14px; text-align: left; }}
    QPushButton:hover, QPushButton:focus {{ border-color: {cfg.GREEN}; color: {cfg.GREEN}; }}
    QPushButton:disabled {{ color: {cfg.DIM}; border-color: {cfg.PANEL}; }}
    QPushButton[state="right"] {{ border-color: {cfg.GREEN}; color: {cfg.GREEN}; }}
    QPushButton[state="wrong"] {{ border-color: {cfg.RED}; color: {cfg.RED}; }}
    QProgressBar {{ background: {cfg.PANEL}; border: none; border-radius: 3px; max-height: 6px; }}
    QProgressBar::chunk {{ background: {cfg.GREEN}; border-radius: 3px; }}
    """
```

**AFTER:** `ui/theme.py` contains exactly the block above.

**Explanation:** `outline: none` on the list removes the dotted focus rectangle around the current item; the selected background already shows it. `max-height: 6px` turns the progress bar into a thin line.

**Verify:** `.\.venv\Scripts\python.exe -c "from ui.theme import stylesheet; s = stylesheet(); print(s.count('{'), s.count('}'))"`
**Expected:** Two equal numbers (`22 22` in the reference build). Unequal counts mean a brace was not doubled.
**Actual:** Not run on your machine. The reference file is identical. Its screens were rendered and inspected (dark theme, green title, blue links).
**Common failure:** `KeyError` or `NameError` when calling `stylesheet()`. A single `{` before a QSS property made Python treat it as an expression.

---

### IMPLEMENTATION STEP 7.2 — Create `ui/window.py`

**Operation:** CREATE
**File:** `ui/window.py`
**Where:** New file in `ui/`.
**Why:** It is the only object every screen knows. Screens reach the bank, the progress and the navigation through it.

**Directory placement:**

```text
CodeQuest/
└── ui/
    ├── theme.py
    └── window.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QMainWindow.setCentralWidget`, `QStackedWidget.addWidget/removeWidget/setCurrentWidget` and `deleteLater` from section 1. [windowTitle](https://doc.qt.io/qt-5/qwidget.html#windowTitle-prop) via `setWindowTitle`.

**Original method and explanation:**

```text
void QMainWindow::setCentralWidget(QWidget *widget)
```

The documentation notes that `QMainWindow` takes ownership of the widget and deletes it at the appropriate time.

**Writing walkthrough:** Import `QMainWindow` and `QStackedWidget`, `settings as cfg`, and, for the annotations, `Bank` and `Progress`.

In `__init__`, call `super().__init__()`, store `bank` and `progress`, set the title, create the stack as in the example, and start `self.screens = []`.

`push(screen)` is the example's push, but it ends with `self._show_top()`. `pop()` is the example's pop, also ending with `_show_top()`. `reset(screen)` empties the whole stack, removing and scheduling each old screen for deletion, then pushes the new one. `main.py` uses it for the menu. Later milestones use it to return to the menu from deep inside a game.

`_show_top()` makes the last screen current and calls its `entered()`. This is the one place that guarantees `entered()` runs both after a push *and* after a pop.

**CODE TO ADD (complete new file):**

```python
"""The main window: a stack of screens. The top screen is the one you see."""
from PyQt5.QtWidgets import QMainWindow, QStackedWidget

import settings as cfg
from core.packs import Bank
from core.progress import Progress


class GameWindow(QMainWindow):
    def __init__(self, bank: Bank, progress: Progress):
        super().__init__()
        self.bank, self.progress = bank, progress
        self.setWindowTitle(cfg.TITLE)
        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.screens = []

    def push(self, screen) -> None:
        """Show screen on top; the screens below stay alive and keep their state."""
        self.screens.append(screen)
        self.stack.addWidget(screen)
        self._show_top()

    def pop(self) -> None:
        """Close the top screen and return to the one below. The bottom screen stays."""
        if len(self.screens) <= 1:
            return
        screen = self.screens.pop()
        self.stack.removeWidget(screen)
        screen.deleteLater()
        self._show_top()

    def reset(self, screen) -> None:
        """Replace every screen with this one."""
        while self.screens:
            old = self.screens.pop()
            self.stack.removeWidget(old)
            old.deleteLater()
        self.push(screen)

    def _show_top(self) -> None:
        top = self.screens[-1]
        self.stack.setCurrentWidget(top)
        top.entered()
```

**AFTER:** `ui/window.py` contains exactly the block above.

**Explanation:** `self.screens` duplicates information the `QStackedWidget` also has (`count()`, `widget(i)`). The Python list keeps the *stack order* explicit and gives typed access (`self.game.screens[-1]` in tests) without casting.

**Verify:** After Step 7.5, start the game. The checks are in section 6.
**Expected:** The menu appears.
**Actual:** Not run on your machine. The reference file is identical; the UI tests in Chapter 10 drive push, pop and reset.
**Common failure:** `AttributeError: 'MenuScreen' object has no attribute 'entered'`. The screen does not derive from `Screen` (Step 7.3).

---

### IMPLEMENTATION STEP 7.3 — Create `ui/screens/base.py`

**Operation:** CREATE
**File:** `ui/screens/base.py`
**Where:** New file in `ui/screens/`.
**Why:** Every screen needs a reference to the game, Esc for back, and the `entered()` hook. Writing that once in a base class keeps every screen's `__init__` about its own widgets.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── __init__.py
        └── base.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QShortcut`, `QKeySequence(Qt.Key_Escape)` ([QKeySequence](https://doc.qt.io/qt-5/qkeysequence.html#QKeySequence-2), [Qt::Key](https://doc.qt.io/qt-5/qt.html#Key-enum)) and `Qt.WidgetWithChildrenShortcut` from section 1. In PyQt5, `QShortcut` lives in `PyQt5.QtWidgets`; it moved to `QtGui` only in Qt 6.

**Original method and explanation:** See the `QShortcut` declaration in section 1.

**Writing walkthrough:** Import `Qt`, `QKeySequence`, `QShortcut` and `QWidget`.

`Screen(QWidget)`. Its `__init__(self, game)` calls `super().__init__()` without a parent. The `QStackedWidget` becomes the parent in `addWidget`. Store `self.game` with the comment that explains the name. Create the shortcut with `self` as parent, set the context, and connect `activated` to `self.back`. You do not need to keep a reference to the shortcut: its Qt parent keeps it alive.

`back()` asks the game to pop. Subclasses may override it, for example to ask "quit the lesson?" in a later milestone.

`entered()` has only a docstring. That is a valid function body, and it documents that overriding it is optional.

**CODE TO ADD (complete new file):**

```python
"""Base class for every screen: a reference to the game window and Esc for "back"."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QShortcut, QWidget


class Screen(QWidget):
    def __init__(self, game):
        super().__init__()
        # Not "self.window": QWidget already has a method window()
        self.game = game
        escape = QShortcut(QKeySequence(Qt.Key_Escape), self)
        escape.setContext(Qt.WidgetWithChildrenShortcut)
        escape.activated.connect(self.back)

    def back(self) -> None:
        self.game.pop()

    def entered(self) -> None:
        """Called every time this screen becomes the visible one. Override to refresh."""
```

**AFTER:** `ui/screens/base.py` contains exactly the block above.

**Explanation:** The shortcut belongs to the *screen*, not to the window. When a screen is popped and deleted, its shortcut goes with it.

**Verify:** Covered by `test_escape_goes_back` in Chapter 10, and manually in section 6.
**Expected:** Esc on a screen above the menu returns to the previous screen.
**Actual:** Not run on your machine. `test_escape_goes_back` passed in the reference build.
**Common failure:** Esc does nothing. The focus is outside the screen (for example nothing has focus after a push). `entered()` must call `setFocus()` on one of the screen's widgets; the menu does that in Step 7.4.

---

### IMPLEMENTATION STEP 7.4 — Create `ui/screens/menu.py` (first version)

**Operation:** CREATE
**File:** `ui/screens/menu.py`
**Where:** New file in `ui/screens/`.
**Why:** The first screen. This version can show the modes and quit. Chapter 9 connects "Learning mode" once the track screen exists. That way this file does not import a module you have not written yet.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── screens/
        ├── base.py
        └── menu.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QListWidget`, `QListWidgetItem`, `setData(Qt.UserRole, ...)`, flags, `currentRowChanged` and `itemActivated` from section 1. [QLabel::wordWrap](https://doc.qt.io/qt-5/qlabel.html#wordWrap-prop), [objectName](https://doc.qt.io/qt-5/qobject.html#objectName-prop) via `setObjectName`, [currentRow](https://doc.qt.io/qt-5/qlistwidget.html#currentRow-prop) via `setCurrentRow`, [QWidget::setFocus](https://doc.qt.io/qt-5/qwidget.html#setFocus) and [QWidget::close](https://doc.qt.io/qt-5/qwidget.html#close).

**Original method and explanation:**

```text
void QBoxLayout::addWidget(QWidget *widget, int stretch = 0, Qt::Alignment alignment = Qt::Alignment())
void QLayout::setContentsMargins(int left, int top, int right, int bottom)
```

`stretch=1` for the list makes it take all extra height; the labels keep their natural height (stretch 0). Margins are in pixels: 90 left and right, 60 top, 40 bottom.

**Writing walkthrough:** Imports: `Qt`, the three widget classes plus `QVBoxLayout`, `settings as cfg`, and `Screen`.

In `__init__`, call `super().__init__(game)`. This creates the Esc shortcut. Create the title label with the object name `title` (the style sheet makes it big, green and monospace) and the subtitle with `dim`.

Build the list. For each mode, the label is the title, plus "(coming in Mx)" when it has a milestone. Create the item, store the mode in `UserRole`, and disable it if it has a milestone. Add a final **Quit** item whose data is `None`. `None` is the marker `_activate` checks.

Create the blurb label (blue, wrapping), the status label (dim) and a hint label with the keys.

Lay everything out in a `QVBoxLayout(self)` with the list stretching.

Connect the signals *after* the widgets exist, and set the current row **last**. `setCurrentRow(0)` emits `currentRowChanged(0)`, which must find `self.blurb` already created.

`entered()` writes the status line from `self.game.bank` and `self.game.progress`, adding an error count if content failed to load, and focuses the list.

`_show_blurb(row)` handles `row == -1` (no current item) and the Quit item (`None`).

`_activate(item)`: `None` closes the window, and `QApplication` quits when its last window closes. Learning mode is connected in Chapter 9.

**CODE TO ADD (complete new file):**

```python
"""The main menu: choose a game mode."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout

import settings as cfg
from ui.screens.base import Screen


class MenuScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        title = QLabel(">>> import code_quest")
        title.setObjectName("title")
        subtitle = QLabel("Learn Python, lexers, parsers and PyQt by playing.")
        subtitle.setObjectName("dim")

        self.modes = QListWidget()
        for mode in cfg.MODES:
            label = f"{mode.title}    (coming in {mode.milestone})" if mode.milestone else mode.title
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, mode)
            if mode.milestone:
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            self.modes.addItem(item)
        quit_item = QListWidgetItem("Quit")
        quit_item.setData(Qt.UserRole, None)
        self.modes.addItem(quit_item)

        self.blurb = QLabel()
        self.blurb.setObjectName("blurb")
        self.blurb.setWordWrap(True)
        self.status = QLabel()
        self.status.setObjectName("dim")
        hint = QLabel("Up/Down: choose    Enter or double-click: start    Esc: back")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(90, 60, 90, 40)
        layout.setSpacing(14)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.modes, 1)
        layout.addWidget(self.blurb)
        layout.addWidget(self.status)
        layout.addWidget(hint)

        self.modes.currentRowChanged.connect(self._show_blurb)
        self.modes.itemActivated.connect(self._activate)
        self.modes.setCurrentRow(0)

    def entered(self) -> None:
        bank = self.game.bank
        xp = self.game.progress.xp
        text = f"XP {xp}    ·    {len(bank.questions)} questions in {len(bank.topics)} topics"
        if bank.errors:
            text += f"    ·    {len(bank.errors)} content errors (details in the terminal)"
        self.status.setText(text)
        self.modes.setFocus()

    def _show_blurb(self, row: int) -> None:
        mode = self.modes.item(row).data(Qt.UserRole) if row >= 0 else None
        self.blurb.setText(mode.blurb if mode else "Close Code Quest.")

    def _activate(self, item: QListWidgetItem) -> None:
        mode = item.data(Qt.UserRole)
        if mode is None:
            self.game.close()
```

**AFTER:** `ui/screens/menu.py` contains exactly the block above.

**Explanation:** `item.flags() & ~Qt.ItemIsEnabled` keeps every other flag (selectable and so on) and clears only "enabled". A disabled item cannot become current with the arrow keys and cannot be activated, so `_activate` never sees an unfinished mode.

**Verify:** After Step 7.5. See section 6.
**Expected:** Six mode rows, five of them grey, plus Quit.
**Actual:** Not run on your machine. The reference build's final menu (Chapter 9 version) was rendered and showed exactly this list.
**Common failure:** `AttributeError: 'MenuScreen' object has no attribute 'blurb'` at start. `setCurrentRow(0)` was called before `self.blurb` was created.

---

### IMPLEMENTATION STEP 7.5 — Create `main.py`

**Operation:** CREATE
**File:** `main.py`
**Where:** Project root.
**Why:** The entry point: `python main.py`.

**Directory placement:**

```text
CodeQuest/
├── settings.py
└── main.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `QApplication.setAttribute` (static) with [Qt::AA_EnableHighDpiScaling and Qt::AA_UseHighDpiPixmaps](https://doc.qt.io/qt-5/qt.html#ApplicationAttribute-enum). The [setAttribute](https://doc.qt.io/qt-5/qcoreapplication.html#setAttribute) documentation notes that some attributes must be set before the application object is created. [applicationName](https://doc.qt.io/qt-5/qcoreapplication.html#applicationName-prop), [QWidget::resize](https://doc.qt.io/qt-5/qwidget.html#size-prop), [QApplication::exec](https://doc.qt.io/qt-5/qapplication.html#exec) (PyQt5 spells it `exec_()`). Errors go to [sys.stderr](https://docs.python.org/3/library/sys.html#sys.stderr).

**Original method and explanation:**

```text
[static] void QCoreApplication::setAttribute(Qt::ApplicationAttribute attribute, bool on = true)
[static] int QApplication::exec()
```

`setAttribute(attribute, on=True)` sets an application-wide flag. `AA_EnableHighDpiScaling` (Qt 5.6+) makes Qt scale everything by the screen's scale factor, so the window is not tiny at 150 %. `AA_UseHighDpiPixmaps` makes icons sharp at that scale. `exec()` runs the event loop and returns the exit code.

**Writing walkthrough:** Import `sys`, `Qt` and `QApplication`, then your modules: `settings as cfg`, `load_bank`, `Progress`, `MenuScreen`, `apply_theme` and `GameWindow`.

Inside `main()`, set the two attributes as the first two lines, then create the application with `sys.argv` (Qt reads options such as `-stylesheet` from it). Set the name and apply the theme.

Load the bank and print every content error to stderr. A broken topic is then visible in the terminal, while the game still starts with everything else.

Create the window with the bank and the progress loaded from `cfg.PROGRESS_FILE`, put a `MenuScreen` on the empty stack with `reset`, size it to 1024 × 720, show it, and return `app.exec_()`.

The `if __name__ == "__main__":` guard calls `sys.exit(main())`. Wrapping the start in a function keeps module-level code free of side effects. Importing `main` from a test does not open a window.

**CODE TO ADD (complete new file):**

```python
"""Start Code Quest: python main.py"""
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

import settings as cfg
from core.packs import load_bank
from core.progress import Progress
from ui.screens.menu import MenuScreen
from ui.theme import apply_theme
from ui.window import GameWindow


def main() -> int:
    # Application attributes must be set before the QApplication exists
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(sys.argv)
    app.setApplicationName(cfg.TITLE)
    apply_theme(app)

    bank = load_bank(cfg.PACK_DIRS)
    for error in bank.errors:
        print(f"content error: {error}", file=sys.stderr)

    window = GameWindow(bank, Progress.load(cfg.PROGRESS_FILE))
    window.reset(MenuScreen(window))
    window.resize(1024, 720)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
```

**AFTER:** `main.py` contains exactly the block above.

**Explanation:** The menu screen is created with `MenuScreen(window)` **before** it is added to the stack, so its `__init__` cannot rely on being visible. That is another reason for the `entered()` hook, which runs after it is shown.

**Verify:** `.\.venv\Scripts\python.exe main.py`
**Expected:** A dark window titled "Code Quest" with `>>> import code_quest`, the mode list with Learning mode highlighted, a blue blurb, `XP 0 · 40 questions in 6 topics`, and the key hint. Down/Up move and update the blurb. Enter on Quit closes the window. Esc does nothing (the menu is the bottom screen).
**Actual:** Not run on your machine. The reference build's menu was rendered offscreen to PNG on 2026-12-09 and matched this description. Enter on Learning mode is wired in Chapter 9.
**Common failure:** `qt.qpa.plugin: Could not find the Qt platform plugin "windows"`. PyQt5 and PyQt5-Qt5 come from different installations. Reinstall both in the venv.

### 6. Expected behavior and debugging

- **Start:** Learning mode is highlighted, and the blurb shows its text.
- **Arrow keys:** the cursor skips the grey modes and reaches Quit.
- **Status line:** `XP 0` on the first start. If a topic file is broken, the line adds "· N content errors (details in the terminal)", and the terminal lists them.
- **High DPI:** at 150 % Windows scaling the window and text are scaled, not tiny.

### 7. Checkpoint

- **Taught:** `QStackedWidget` ownership and `deleteLater`, shortcut contexts, `QListWidget` signals and item data, QSS selectors with dynamic properties and repolishing, rule order, palette link colours, font fallbacks, application attributes, and the `window()`/`layout()` naming traps.
- **Implemented:** Not yet: Steps 7.1–7.5 are ready to apply.
- **Verified:** The small example started without errors offscreen; it was not clicked through. The reference project's menu was rendered and inspected.
- **Pending:** Chapter 8 builds the three widgets the lesson screen needs. Chapter 9 connects Learning mode.
