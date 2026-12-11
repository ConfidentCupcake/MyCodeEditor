+++
id = "pyqt.widgets"
title = "Application, widgets and layouts"
track = "pyqt"
+++

::: explain
Every PyQt program needs exactly one **`QApplication`**. It owns the **event loop**: `app.exec_()` waits for mouse clicks, key presses and timers and delivers them to your widgets until the last window closes.

A **widget** (`QLabel`, `QPushButton`, `QLineEdit`, …) is a rectangle on screen. A widget without a parent is a window. A **layout** (`QVBoxLayout`, `QHBoxLayout`, `QGridLayout`) positions the widgets inside a parent and resizes them with it. Adding a widget to a layout makes it a child of the layout's widget, and Qt deletes children together with their parent.
:::

::: example
```python
import sys

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

app = QApplication(sys.argv)
window = QWidget()
layout = QVBoxLayout(window)
layout.addWidget(QLabel("Hello, Code Quest"))
layout.addWidget(QPushButton("Start"))
window.show()
sys.exit(app.exec_())
```
:::

::: typed id=application difficulty=1
Which class must exist exactly once before any widget is created?
answers: QApplication
docs: https://doc.qt.io/qt-5/qapplication.html#details
:::

::: blank id=hello difficulty=1
Complete the smallest PyQt program.
```python
import sys

from PyQt5.QtWidgets import QApplication, QLabel

app = {?QApplication?}(sys.argv)
label = QLabel("Hello")
label.{?show?}()
sys.exit(app.{?exec_|exec?}())
```
> `show()` makes the parentless label a window; `exec_()` runs the event loop and returns the exit code.
:::

::: choice id=vertical difficulty=1
Which layout arranges widgets in one vertical column?
- [x] `QVBoxLayout`
- [ ] `QHBoxLayout`
- [ ] `QStackedLayout`
- [ ] `QSplitter`
> V for vertical, H for horizontal. A stacked layout shows only one widget at a time.
docs: https://doc.qt.io/qt-5/qvboxlayout.html
:::

::: line id=add_widget difficulty=1
Put the button into the layout.
```python
from PyQt5.QtWidgets import QPushButton, QVBoxLayout, QWidget

window = QWidget()
layout = QVBoxLayout(window)
button = QPushButton("Run")
{?layout.addWidget(button)?}
```
> `addWidget` appends the widget to the layout and makes it a child of `window`.
docs: https://doc.qt.io/qt-5/qboxlayout.html#addWidget
:::

::: typed id=central difficulty=2
Which `QMainWindow` method sets the one big widget in the middle of the window?
answers: setCentralWidget
docs: https://doc.qt.io/qt-5/qmainwindow.html#setCentralWidget
:::

::: choice id=ownership difficulty=2
What happens to a child widget when its parent widget is deleted?
- [x] It is deleted too
- [ ] It becomes a top-level window
- [ ] Nothing, it stays alive
- [ ] Qt raises an error
> Parents own their children. That is why you rarely delete widgets yourself in Qt.
docs: https://doc.qt.io/qt-5/objecttrees.html
:::

::: typed id=module difficulty=1
In PyQt5, which module contains `QLabel`, `QPushButton` and `QMainWindow`?
answers: PyQt5.QtWidgets | QtWidgets
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/module_index.html
:::