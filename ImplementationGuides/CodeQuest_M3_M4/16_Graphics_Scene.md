# CHAPTER 16: Falling panels with the Graphics View framework

## LESSON 16: Scene, items, and a coordinate system of your own

**Behavior:**

- Every Arcade enemy is drawn as a **code panel**: a rounded rectangle with a header (kind and ★ difficulty), the question text (wrapped), the code with syntax colours, and for choice questions the numbered options. A too-long code line is cut off at the panel edge.
- In fill-in-the-blank and line questions, the **blank to answer next** has a green box, the later ones a yellow box. After a hit, the answer appears in the code and the panel is measured again (it can become wider).
- The **targeted** panel (the lowest, which the next answer tries first) has a green border, the others a grey one.
- A hit draws a **shot**: a line from the cannon to the panel that disappears after 0.15 s. A destroyed panel bursts into **particles** that fly outwards, fall, and fade out.
- Panels must move smoothly without repainting their text 60 times a second.

**Baseline:** Chapter 15 is done.

### 1. From the behavior to the API

- "Many moving objects on a 2D field, independent of the window size" → Qt's **Graphics View framework**. Search *Qt graphics view framework* and read the [overview](https://doc.qt.io/qt-5/graphicsview.html). Three classes work together:
  - **`QGraphicsScene`** holds the items and has its own coordinate system (here: 1200 × 660 units: the 600-unit field of Chapter 15 plus 60 units for the floor line and the cannon; Chapter 17 creates it).
  - **`QGraphicsView`** is the widget that shows a scene. It can scale it to the window size (Chapter 17).
  - **Items** (`QGraphicsItem` and subclasses) are the objects. Ready-made ones exist for lines, ellipses, polygons and text; a custom one implements two methods.
- "A custom item that can also have signals and properties later" → subclass **`QGraphicsObject`**: a `QGraphicsItem` that is also a `QObject`.
- "Its size changes after a hit" → **`prepareGeometryChange()`** before the new size.
- "Do not repaint the text on every move" → **`setCacheMode(DeviceCoordinateCache)`**.
- "Height of wrapped text" → **`QFontMetricsF.boundingRect(rect, flags, text)`**.
- "Short-lived lines and dots" → `scene.addLine`, `scene.addEllipse`, moved with **`moveBy`**, faded with **`setOpacity`**, removed with **`removeItem`**.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Scene | `QGraphicsScene(x, y, w, h)` | Scene rectangle in scene units | [QGraphicsScene](https://doc.qt.io/qt-5/qgraphicsscene.html#QGraphicsScene-2) |
| Add / remove | `scene.addItem(item)`, `scene.removeItem(item)` | Ownership moves to / from the scene | [addItem](https://doc.qt.io/qt-5/qgraphicsscene.html#addItem), [removeItem](https://doc.qt.io/qt-5/qgraphicsscene.html#removeItem) |
| Ready-made items | `addLine(QLineF, QPen)`, `addEllipse(x, y, w, h, QPen, QBrush)` | Returns the new item | [addLine](https://doc.qt.io/qt-5/qgraphicsscene.html#addLine), [addEllipse](https://doc.qt.io/qt-5/qgraphicsscene.html#addEllipse-1) |
| Custom item | `QGraphicsObject`, `boundingRect()`, `paint(painter, option, widget)` | Both must be implemented | [QGraphicsObject](https://doc.qt.io/qt-5/qgraphicsobject.html), [boundingRect](https://doc.qt.io/qt-5/qgraphicsitem.html#boundingRect), [paint](https://doc.qt.io/qt-5/qgraphicsitem.html#paint) |
| Size change | `prepareGeometryChange()` | Before the bounding rect changes | [prepareGeometryChange](https://doc.qt.io/qt-5/qgraphicsitem.html#prepareGeometryChange) |
| Caching | `setCacheMode(QGraphicsItem.DeviceCoordinateCache)` | Paint once, move the pixels | [setCacheMode](https://doc.qt.io/qt-5/qgraphicsitem.html#setCacheMode), [CacheMode](https://doc.qt.io/qt-5/qgraphicsitem.html#CacheMode-enum) |
| Position | `setPos(QPointF)`, `moveBy(dx, dy)`, `pos()` | Parent (here: scene) coordinates | [setPos](https://doc.qt.io/qt-5/qgraphicsitem.html#setPos), [moveBy](https://doc.qt.io/qt-5/qgraphicsitem.html#moveBy) |
| Opacity | `setOpacity(x)` | 0.0–1.0, also for cached items | [setOpacity](https://doc.qt.io/qt-5/qgraphicsitem.html#setOpacity) |
| Wrapped text height | `QFontMetricsF.boundingRect(QRectF, flags, text)` | With `Qt.TextWordWrap` | [boundingRect](https://doc.qt.io/qt-5/qfontmetricsf.html#boundingRect-2) |
| Panel shape | `QPainter.drawRoundedRect(QRectF, rx, ry)` | | [drawRoundedRect](https://doc.qt.io/qt-5/qpainter.html#drawRoundedRect) |
| Fill colour | `QPainter.setBrush(QColor)` | Inside of shapes | [setBrush](https://doc.qt.io/qt-5/qpainter.html#setBrush) |
| Default font | `QApplication.font()` | The application's font | [QApplication::font](https://doc.qt.io/qt-5/qapplication.html#font) |

**Original declarations: a custom item**

```text
[pure virtual] QRectF QGraphicsItem::boundingRect() const
[pure virtual] void   QGraphicsItem::paint(QPainter *painter, const QStyleOptionGraphicsItem *option,
                                           QWidget *widget = 0)
[protected]    void   QGraphicsItem::prepareGeometryChange()
void QGraphicsItem::setCacheMode(QGraphicsItem::CacheMode mode, const QSize &logicalCacheSize = QSize())
```

**Documentation:**
- [boundingRect](https://doc.qt.io/qt-5/qgraphicsitem.html#boundingRect): "This pure virtual function defines the outer bounds of the item as a rectangle; all painting must be restricted to inside an item's bounding rect. QGraphicsView uses this to determine whether the item requires redrawing." And: "If you want to change the item's bounding rectangle, you must first call prepareGeometryChange()."
- [paint](https://doc.qt.io/qt-5/qgraphicsitem.html#paint): it "paints the contents of an item in local coordinates."
- [DeviceCoordinateCache](https://doc.qt.io/qt-5/qgraphicsitem.html#CacheMode-enum): "This mode is for items that can move, but are not rotated, scaled or sheared."

**Use case:** `EnemyItem` measures itself in `relayout()`, returns its size from `boundingRect()` and paints everything in `paint()` in **local coordinates**: `(0, 0)` is the panel's top-left corner, wherever the panel is in the scene. Moving the panel only changes its `pos()`.
**Parameters:**
- `paint(painter, option, widget=None)`: Qt passes a ready painter; `option` and `widget` are not needed here, but the signature must accept them. The default for `widget` matches the C++ default.
- `boundingRect()` returns the panel size enlarged by 2 units on each side, because a 2-unit border pen is drawn **centred** on the outline, half outside it. Painting outside the bounding rect leaves stale pixels behind when the item moves.
- `setCacheMode(DeviceCoordinateCache)`: the second argument is only for `ItemCoordinateCache` and is omitted.
**Effects:** With the cache, `paint()` runs once and again only after `update()`; moving the item reuses the cached pixels. `relayout()` and `set_targeted()` call `self.update()` so the cache is refreshed when the content changes.
**Order inside `relayout`:** compute everything, then `prepareGeometryChange()`, then assign the new size. The documentation example for `prepareGeometryChange` uses the same order: call it, then change the value `boundingRect()` reads.

**Original declarations: the scene**

```text
QGraphicsScene::QGraphicsScene(qreal x, qreal y, qreal width, qreal height, QObject *parent = nullptr)
void QGraphicsScene::addItem(QGraphicsItem *item)
void QGraphicsScene::removeItem(QGraphicsItem *item)
QGraphicsLineItem    *QGraphicsScene::addLine(const QLineF &line, const QPen &pen = QPen())
QGraphicsEllipseItem *QGraphicsScene::addEllipse(qreal x, qreal y, qreal w, qreal h,
                                                 const QPen &pen = QPen(), const QBrush &brush = QBrush())
void QGraphicsItem::moveBy(qreal dx, qreal dy)
void QGraphicsItem::setOpacity(qreal opacity)
```

**Documentation:**
- [addItem](https://doc.qt.io/qt-5/qgraphicsscene.html#addItem): "This scene takes ownership of the item."
- [removeItem](https://doc.qt.io/qt-5/qgraphicsscene.html#removeItem): "Removes the item item and all its children from the scene. The ownership of item is passed on to the caller (i.e., QGraphicsScene will no longer delete item when destroyed)."
- [addLine](https://doc.qt.io/qt-5/qgraphicsscene.html#addLine): "Note that the item's geometry is provided in item coordinates, and its position is initialized to (0, 0)."
- [moveBy](https://doc.qt.io/qt-5/qgraphicsitem.html#moveBy): "This function is equivalent to calling setPos(pos() + QPointF(dx, dy))."

**Use case and parameters:**
- A shot: `addLine(QLineF(start, end), QPen(colour, 3))`. The line's points are the scene points, because its position is (0, 0).
- A particle: `addEllipse(-3, -3, 6, 6, QPen(Qt.NoPen), QBrush(colour))`, a 6-unit dot **centred on its own (0, 0)**, then `setPos(centre)`. Moving it with `moveBy` moves its centre.
- `QPen(Qt.NoPen)`: no outline ([Qt::PenStyle](https://doc.qt.io/qt-5/qt.html#PenStyle-enum)).
- **Ownership in PyQt:** after `removeItem`, Qt no longer owns the item; Python does. When the last Python reference disappears (the `Particle` is removed from the list), Python deletes it. That is what we want. Keeping removed items in a list would keep them alive forever.

**Original declaration: wrapped text height**

```text
QRectF QFontMetricsF::boundingRect(const QRectF &rect, int flags, const QString &text,
                                   int tabStops = 0, int *tabArray = nullptr) const
```

**Documentation:** [boundingRect](https://doc.qt.io/qt-5/qfontmetricsf.html#boundingRect-2): "Returns the bounding rectangle of the characters in the given text. This is the set of pixels the text would cover if drawn when constrained to the bounding rectangle specified by rect."
**Use case:** The question text is wrapped to the panel width. `boundingRect(QRectF(0, 0, inner, 10_000), Qt.TextWordWrap, prompt).height()` is its height: `inner` limits the width, 10 000 is "tall enough", and the result says how much is really used. The same flags are then passed to `drawText`, so the measured and the drawn text wrap identically.

**Two fonts.** The code uses `code_font(10)` (monospace, Chapter 7). The header and question use a copy of the application font, `QFont(QApplication.font())`, with 10 pt. A copy, because `setPointSize` on the application's font object itself would not be wise; the constructor `QFont(other)` makes an independent copy.

### 2. Writing the small example, from the first line

`playground/scene_demo.py` lets one custom panel fall through a scene and removes it at the bottom.

Imports: `sys`; `QRectF`, `Qt`, `QTimer`; `QColor`, `QPainter`; `QApplication`, `QGraphicsObject`, `QGraphicsScene`, `QGraphicsView`.

Write `class Panel(QGraphicsObject)`. `__init__` stores the text. `boundingRect` returns a fixed `QRectF(0, 0, 160, 40)`. `paint` sets a dark brush and a green pen, draws a rounded rectangle and the text centred.

**Create the `QApplication` first.** A `QGraphicsScene` created before it crashes the interpreter (on this machine with exit code 139, a segmentation fault, and no Python traceback). The comment in the example says so.

Create a scene of 400 × 300, a panel, `setPos(120, -40)` (above the visible area), add it. Create the view on the scene with antialiasing.

Write `tick()`: move the panel 2 units down; when its `y()` is below 300, remove it from the scene, stop the timer and print how many items are left. Create a `QTimer` (16 ms), connect, start. Show the view and print where the panel is in scene coordinates, using `mapToScene(boundingRect()).boundingRect()` ([mapToScene](https://doc.qt.io/qt-5/qgraphicsitem.html#mapToScene-1)).

### 3. Complete small runnable example

`playground/scene_demo.py`:

```python
import sys

from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QApplication, QGraphicsObject, QGraphicsScene, QGraphicsView


class Panel(QGraphicsObject):
    def __init__(self, text: str):
        super().__init__()
        self.text = text

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, 160, 40)          # local coordinates: (0, 0) is the item's pos()

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setBrush(QColor("#161b22"))
        painter.setPen(QColor("#3fb950"))
        painter.drawRoundedRect(self.boundingRect(), 6, 6)
        painter.drawText(self.boundingRect(), Qt.AlignCenter, self.text)


app = QApplication(sys.argv)                  # first: no Qt widget or scene may exist before it
scene = QGraphicsScene(0, 0, 400, 300)
panel = Panel("json.____()")
panel.setPos(120, -40)                        # start above the visible scene
scene.addItem(panel)
view = QGraphicsView(scene)
view.setRenderHint(QPainter.Antialiasing)


def tick() -> None:
    panel.moveBy(0, 2)                        # 2 scene units per frame
    if panel.y() > 300:
        scene.removeItem(panel)               # the scene no longer draws or owns it
        timer.stop()
        print("landed; items left in the scene:", len(scene.items()))


timer = QTimer()
timer.timeout.connect(tick)
timer.start(16)
view.resize(440, 340)
view.show()
print("panel in scene coordinates:", panel.mapToScene(panel.boundingRect()).boundingRect())
sys.exit(app.exec_())
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\scene_demo.py
```

**Expected:** A panel with `json.____()` glides down through the window and disappears at the bottom. The terminal prints:

```text
panel in scene coordinates: PyQt5.QtCore.QRectF(120.0, -40.0, 160.0, 40.0)
landed; items left in the scene: 0
```

**Actual (2026-12-10):** Run offscreen with `-u`, it printed exactly these two lines. The first version of this example created the scene before the `QApplication` and ended with exit code 139.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Fixed `boundingRect` | `relayout()` measures header, prompt, code and choices | Size depends on the question; `prepareGeometryChange` |
| Text centred | Header, wrapped prompt, code character by character with `categories` colours | Syntax colours like the typing view |
| — | Blank boxes from `template.display(solved)` | Shows progress inside one question |
| Green border | Green if `targeted`, grey otherwise | `set_targeted` |
| — | `DeviceCoordinateCache` | Moving costs no text painting |
| `removeItem` at the bottom | `Effects`: shots and particles with a lifetime | Decoration only |

**The blank boxes.** `Template.display(solved)` from Chapter 2 returns the text with every unsolved blank as `____` and solved ones filled in, plus `spans`: `(start, end)` character offsets of every blank in that text.

```text
def display(self, solved: dict[int, str] | None = None) -> tuple[str, list[tuple[int, int]]]   (core/blanks.py)
```

To draw a box, an offset must become a line and a column: the line is the number of `"\n"` before `start` (`str.count("\n", 0, start)`), the column is `start` minus the index after the last `"\n"` before it (`str.rfind("\n", 0, start) + 1`, which is 0 when there is none, because `rfind` returns -1). See [str.count](https://docs.python.org/3/library/stdtypes.html#str.count) and [str.rfind](https://docs.python.org/3/library/stdtypes.html#str.rfind). The boxes are drawn **before** the text, so the text stays readable on top of them.

**Panel width.** The widest code or choice line times the advance plus padding, between 320 and 820 units. The scene is 1200 units wide, so a panel always fits; a longer line is cut off when painted.

**`Effects` is not a Qt class.** It is a small Python class that owns a list of `Particle` records (item, velocity, remaining life, total life, gravity yes/no) and an `update(dt)` method. The name `update` is safe here: `Effects` does not inherit from `QWidget`. Every frame, each particle loses `dt` of life; at 0 it is removed from the scene and the list; otherwise gravity is added to `vy` (for dots), the item moves by `velocity × dt`, and its opacity is `life / total`, from 1.0 down to 0. A shot is a particle without velocity or gravity: it just stays 0.15 s and fades.

**Random directions.** A burst picks an angle in `[0, 2π)` and a speed for each dot; `cos(angle) × speed` and `sin(angle) × speed` give the velocity components ([math.cos](https://docs.python.org/3/library/math.html#math.cos), [math.sin](https://docs.python.org/3/library/math.html#math.sin)). Gravity of 400 units/s² pulls them into an arc.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 16.1 | CREATE | `ui/arena/__init__.py` | docstring | A new package | new |
| 16.2 | CREATE | `ui/arena/enemy_item.py` | `EnemyItem` | The code panel | new |
| 16.3 | CREATE | `ui/arena/effects.py` | `Particle`, `Effects` | Shots and bursts | new |

**Source baseline:** Chapter 15.

---

### IMPLEMENTATION STEP 16.1 — Create the `ui/arena` package

**Operation:** CREATE
**File:** `ui/arena/__init__.py`
**Where:** New folder `ui/arena/`.
**Why:** The graphics items of the Arcade get their own package, next to `screens` and `widgets`.

**Directory placement:**

```text
CodeQuest/
└── ui/
    ├── arena/            <-- CREATE the folder
    │   └── __init__.py   <-- CREATE
    ├── screens/
    └── widgets/
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** A package marker, as in Step 1.4 of the M1 + M2 guide.

**Original method and explanation:** No API.

**Writing walkthrough:** Create the folder and a file named `__init__.py` in it. The package markers from Step 1.4 are empty; this one gets a one-line docstring that says what the package holds, which is all it needs.

**CODE TO ADD (complete new file):**

```python
"""Graphics items of the Arcade field: code panels, shots and particles."""
```

**AFTER:** `ui/arena/__init__.py` contains exactly the line above.

**Explanation:** Every package folder in this project has an `__init__.py` (Step 1.4 of the M1 + M2 guide). Keeping that rule for `ui/arena` means it is a regular package like the others, not a namespace package.

**Verify:** After Step 16.3.

---

### IMPLEMENTATION STEP 16.2 — Create `ui/arena/enemy_item.py`

**Operation:** CREATE
**File:** `ui/arena/enemy_item.py`
**Where:** `ui/arena/`.
**Why:** Draws one enemy as a code panel.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── arena/
        ├── __init__.py
        └── enemy_item.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1; `Enemy` (Chapter 15), `categories` and `settings.SYNTAX` (Chapter 12), `Template.display` (Chapter 2), `code_font` (Chapter 7).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: from `QtCore` `QPointF`, `QRectF`, `Qt`; from `QtGui` `QColor`, `QFont`, `QFontMetricsF`, `QPainter`, `QPen`; from `QtWidgets` `QApplication`, `QGraphicsItem`, `QGraphicsObject`; `settings as cfg`; `Enemy`, `categories`, `Kind`, `code_font`. Constants: `PAD` and the width limits.

**`__init__(enemy)`**: `super().__init__()` without a parent (the scene becomes the owner when the item is added). Store the enemy, `targeted = False`, the two fonts. Turn on the cache with a comment. Start with an empty `size` and call `relayout()`.

**`relayout()`**: build the texts. The header is the kind's value plus stars. The prompt without backticks, or a default for output questions without a prompt. The code: for blank and line questions from `template.display(self.enemy.solved)`, otherwise the question's code and no spans. The colours per character. The choice lines, numbered from 1 **in the enemy's shuffled order**, without backticks.

Then measure: the code advance, line spacing and ascent; the text line spacing; the widest line; the width clamped between the limits; the prompt height with `boundingRect` and `TextWordWrap`; the code and choice heights. Add everything up with the fixed gaps (4 after the header, 8 after the prompt, 8 before the choices only if there are any). Finally `prepareGeometryChange()`, the new `size`, and `update()`.

**`boundingRect()`**: the size, 2 units larger on every side.

**`set_targeted(targeted)`**: only if it changes, store it and `update()`. The arena calls this every frame for every panel; without the check, every cache would be thrown away 60 times a second.

**`paint(painter, option, widget=None)`**: antialiasing; border pen (green or grey, 2 wide), panel brush, `drawRoundedRect` with radius 8. Then from the top, tracking `y`: header in dim, prompt in text colour with `TextWordWrap` in a rectangle of the measured height. The blank boxes (unsolved only; green for `enemy.step`, else yellow; alpha 90). The code character by character, like `TypingView`, skipping characters that would cross the right edge. If there is code, move `y` below it. The choice lines in blue.

**CODE TO ADD (complete new file):**

```python
"""A falling code panel in the Arcade scene. Multi-blank questions take one hit per blank."""
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QGraphicsItem, QGraphicsObject

import settings as cfg
from core.arcade import Enemy
from core.highlight import categories
from core.question import Kind
from ui.theme import code_font

PAD = 12.0
MIN_WIDTH, MAX_WIDTH = 320.0, 820.0


class EnemyItem(QGraphicsObject):
    def __init__(self, enemy: Enemy):
        super().__init__()
        self.enemy = enemy
        self.targeted = False
        self.code_font = code_font(10)
        self.text_font = QFont(QApplication.font())
        self.text_font.setPointSize(10)
        # Qt keeps the painted panel as a pixmap; moving it does not repaint the text
        self.setCacheMode(QGraphicsItem.DeviceCoordinateCache)
        self.size = QRectF()
        self.relayout()

    def relayout(self) -> None:
        """Measure everything again (after a hit the code is longer or shorter)."""
        question = self.enemy.question
        self.header = f"{question.kind.value}  " + "★" * question.difficulty
        self.prompt = question.prompt.replace("`", "") or "What does this print?"
        if question.kind in (Kind.BLANK, Kind.LINE):
            self.code, self.spans = question.template.display(self.enemy.solved)
        else:
            self.code, self.spans = question.code, []
        self.colours = [QColor(cfg.SYNTAX[c]) for c in categories(self.code)]
        self.choice_lines = [f"{number}  {text.replace('`', '')}"
                             for number, text in enumerate(self.enemy.choices, 1)]

        code_metrics = QFontMetricsF(self.code_font)
        text_metrics = QFontMetricsF(self.text_font)
        self.advance = code_metrics.horizontalAdvance("M")
        self.code_line_height = code_metrics.lineSpacing()
        self.code_ascent = code_metrics.ascent()
        lines = self.code.split("\n") if self.code else []
        widest = max([len(line) for line in lines + self.choice_lines] or [0])
        width = min(max(MIN_WIDTH, widest * self.advance + 2 * PAD), MAX_WIDTH)
        inner = width - 2 * PAD
        self.header_height = text_metrics.lineSpacing()
        self.prompt_height = text_metrics.boundingRect(
            QRectF(0, 0, inner, 10_000), Qt.TextWordWrap, self.prompt).height()
        code_height = len(lines) * self.code_line_height
        choices_height = len(self.choice_lines) * self.code_line_height
        height = PAD + self.header_height + 4 + self.prompt_height + 8 + code_height \
            + (8 if choices_height else 0) + choices_height + PAD
        # The bounding rectangle changes: Qt must be told before, or it leaves stale pixels
        self.prepareGeometryChange()
        self.size = QRectF(0, 0, width, height)
        self.update()

    def boundingRect(self) -> QRectF:
        return self.size.adjusted(-2, -2, 2, 2)   # room for the border pen

    def set_targeted(self, targeted: bool) -> None:
        if targeted != self.targeted:
            self.targeted = targeted
            self.update()

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        border = QColor(cfg.GREEN if self.targeted else cfg.BORDER)
        painter.setPen(QPen(border, 2))
        painter.setBrush(QColor(cfg.PANEL))
        painter.drawRoundedRect(self.size, 8, 8)

        inner = self.size.width() - 2 * PAD
        y = PAD
        painter.setFont(self.text_font)
        painter.setPen(QColor(cfg.DIM))
        painter.drawText(QRectF(PAD, y, inner, self.header_height), Qt.AlignLeft, self.header)
        y += self.header_height + 4
        painter.setPen(QColor(cfg.TEXT))
        painter.drawText(QRectF(PAD, y, inner, self.prompt_height), Qt.TextWordWrap, self.prompt)
        y += self.prompt_height + 8

        # Blanks first, as boxes behind the text: the active one green, the others yellow
        for number, (start, end) in enumerate(self.spans):
            if number in self.enemy.solved:
                continue
            line, column = self.code.count("\n", 0, start), start - (self.code.rfind("\n", 0, start) + 1)
            colour = QColor(cfg.GREEN if number == self.enemy.step else cfg.YELLOW)
            colour.setAlpha(90)
            painter.fillRect(QRectF(PAD + column * self.advance, y + line * self.code_line_height,
                                    (end - start) * self.advance, self.code_line_height), colour)
        painter.setFont(self.code_font)
        line, column = 0, 0
        for index, char in enumerate(self.code):
            if char == "\n":
                line, column = line + 1, 0
                continue
            x = PAD + column * self.advance
            if x + self.advance <= self.size.width() - PAD / 2:   # a too-long line is cut off
                painter.setPen(self.colours[index])
                painter.drawText(QPointF(x, y + line * self.code_line_height + self.code_ascent), char)
            column += 1
        if self.code:
            y += (self.code.count("\n") + 1) * self.code_line_height + 8

        painter.setPen(QColor(cfg.BLUE))
        for number, text in enumerate(self.choice_lines):
            painter.drawText(QPointF(PAD, y + number * self.code_line_height + self.code_ascent), text)
```

**AFTER:** `ui/arena/enemy_item.py` contains exactly the block above.

**Explanation:** The panel never asks `ArcadeRun` anything. It only reads its `Enemy`. After a hit, the arena calls `relayout()` (Chapter 17), because only then has `solved` changed.

**Verify:** After Step 16.3.

---

### IMPLEMENTATION STEP 16.3 — Create `ui/arena/effects.py`

**Operation:** CREATE
**File:** `ui/arena/effects.py`
**Where:** `ui/arena/`.
**Why:** Shots and particle bursts.

**Directory placement:**

```text
CodeQuest/
└── ui/
    └── arena/
        ├── __init__.py
        ├── effects.py   <-- CREATE
        └── enemy_item.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `addLine`, `addEllipse`, `setPos`, `moveBy`, `setOpacity`, `removeItem` (section 1); `math.cos`/`sin`, `random.uniform`.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `math`, `random`, `dataclass`; `QLineF`, `QPointF`, `Qt`; `QBrush`, `QColor`, `QPen`; `QGraphicsItem`, `QGraphicsScene`. A `GRAVITY` constant with its unit in the comment.

`Particle`: a dataclass with `item`, `vx`, `vy`, `life`, `total` and `gravity`.

`Effects.__init__(scene, rng=None)`: store the scene, a `Random`, an empty particle list.

`shot(start, end, colour)`: add a 3-wide line and a still particle that lives 0.15 s.

`burst(centre, colour, count=24)`: for each dot, a random angle and speed, a centred 6-unit ellipse without outline, moved to `centre`, a random life between 0.4 and 0.8 s, and a particle with the velocity components.

`update(dt)`: loop over a copy of the list (Chapter 15). Reduce the life; remove dead ones from the scene and the list and `continue`; apply gravity; move; set the opacity.

**CODE TO ADD (complete new file):**

```python
"""Short-lived decorations in the Arcade scene: shots and particle bursts."""
import math
import random
from dataclasses import dataclass

from PyQt5.QtCore import QLineF, QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QPen
from PyQt5.QtWidgets import QGraphicsItem, QGraphicsScene

GRAVITY = 400.0   # scene units per second², pulls particles down


@dataclass
class Particle:
    item: QGraphicsItem
    vx: float
    vy: float
    life: float      # seconds left
    total: float     # seconds at the start, for the fade
    gravity: bool


class Effects:
    def __init__(self, scene: QGraphicsScene, rng: random.Random | None = None):
        self.scene = scene
        self.rng = rng or random.Random()
        self.particles: list[Particle] = []

    def shot(self, start: QPointF, end: QPointF, colour: str) -> None:
        line = self.scene.addLine(QLineF(start, end), QPen(QColor(colour), 3))
        self.particles.append(Particle(line, 0.0, 0.0, 0.15, 0.15, gravity=False))

    def burst(self, centre: QPointF, colour: str, count: int = 24) -> None:
        for _ in range(count):
            angle = self.rng.uniform(0, 2 * math.pi)
            speed = self.rng.uniform(80, 260)
            dot = self.scene.addEllipse(-3, -3, 6, 6, QPen(Qt.NoPen), QBrush(QColor(colour)))
            dot.setPos(centre)
            life = self.rng.uniform(0.4, 0.8)
            self.particles.append(Particle(dot, math.cos(angle) * speed, math.sin(angle) * speed,
                                           life, life, gravity=True))

    def update(self, dt: float) -> None:
        for particle in list(self.particles):
            particle.life -= dt
            if particle.life <= 0:
                self.scene.removeItem(particle.item)
                self.particles.remove(particle)
                continue
            if particle.gravity:
                particle.vy += GRAVITY * dt
            particle.item.moveBy(particle.vx * dt, particle.vy * dt)
            particle.item.setOpacity(particle.life / particle.total)
```

**AFTER:** `ui/arena/effects.py` contains exactly the block above.

**Explanation:** `Effects` never decides anything about the game. If you deleted every call to it, the Arcade would play the same, only without decoration.

**Verify:** `.\.venv\Scripts\python.exe -c "import ui.arena.enemy_item, ui.arena.effects; print('arena items import')"`, then `.\.venv\Scripts\python.exe -m pytest -q`.
**Expected:** `arena items import`, then `67 passed` (no new tests in this chapter; the panels are tested through the arena in Chapter 18).
**Actual:** Not run on your machine. In the reference build both modules import, and the panels were rendered in arena screenshots (a blank question with a green box, a choice question with numbered options) and inspected.

### 6. Expected behavior and debugging

- **The interpreter exits without a traceback** when you test an item in a script: the `QApplication` was created after the scene or item.
- **Panels leave trails or cut-off borders when they move:** `boundingRect()` is smaller than what `paint()` draws (the border pen), or the size was changed without `prepareGeometryChange()`.
- **A panel does not show the new answer after a hit:** `relayout()` was not called, or it does not end with `update()`, so the old cached pixels are shown.
- **Wrapped question text overlaps the code:** `drawText` and `boundingRect` were given different flags or widths.

### 7. Checkpoint

- **Taught:** Scene, view and items; a custom `QGraphicsObject` with `boundingRect` and `paint` in local coordinates; `prepareGeometryChange` and the pen margin; `DeviceCoordinateCache` and when it is refreshed; ready-made line and ellipse items; ownership after `removeItem`; measuring wrapped text; offsets to line and column.
- **Implemented:** Not yet: Steps 16.1–16.3 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build passes 67 tests at this stage, and its panels were seen in rendered screenshots.
- **Pending:** Chapter 17 builds the arena screen around these items.
