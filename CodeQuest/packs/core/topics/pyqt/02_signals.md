+++
id = "pyqt.signals"
title = "Signals and slots"
track = "pyqt"
requires = ["pyqt.widgets"]
+++

::: explain
Qt objects talk through **signals**. A signal is emitted when something happens (`clicked`, `timeout`, `returnPressed`). You **connect** it to any Python callable, the **slot**. When the signal is emitted, Qt calls the slot with the signal's arguments.

`button.clicked.connect(self.save)` passes the method itself. `button.clicked.connect(self.save())` would call `save` immediately, once, and try to connect whatever it returned.

Your own classes declare signals with **`pyqtSignal`** as a *class attribute* of a `QObject` subclass and send them with `emit()`.
:::

::: example
```python
import sys

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QLabel

app = QApplication(sys.argv)
label = QLabel("0")
label.show()
count = 0


def tick():
    global count
    count += 1
    label.setText(str(count))


timer = QTimer()
timer.timeout.connect(tick)
timer.start(1000)
sys.exit(app.exec_())
```
:::

::: blank id=timer difficulty=1
Call `print` every 16 ms.
```python
from PyQt5.QtCore import QTimer

timer = QTimer()
timer.{?timeout?}.{?connect?}(print)
timer.{?start?}(16)
```
> `timeout` is the signal, `connect` attaches the slot, `start(ms)` begins the repeating timer.
docs: https://doc.qt.io/qt-5/qtimer.html#timeout
:::

::: choice id=called_too_early difficulty=2
What is wrong with `button.clicked.connect(self.save())`?
- [x] It calls `save` immediately and connects its return value
- [ ] `clicked` cannot be connected to methods
- [ ] It connects `save` twice
- [ ] Nothing, it is correct
> Pass the method without parentheses. Qt calls it later, when the button is clicked.
:::

::: typed id=declare difficulty=1
Which PyQt5 function declares a custom signal on a class?
answers: pyqtSignal | PyQt5.QtCore.pyqtSignal
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html
:::

::: blank id=custom difficulty=2
Declare a signal that carries a `str`, and send it.
```python
from PyQt5.QtCore import QObject, pyqtSignal


class AnswerInput(QObject):
    submitted = {?pyqtSignal?}(str)

    def finish(self, text):
        self.submitted.{?emit?}(text)
```
> The class attribute is a template; PyQt turns it into a bound signal on every instance.
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#defining-new-signals-with-pyqtsignal
:::

::: choice id=where difficulty=2
Where must a custom `pyqtSignal` be declared?
- [x] As a class attribute of a `QObject` subclass
- [ ] In `__init__`, as `self.submitted = pyqtSignal(str)`
- [ ] As a module-level variable
- [ ] Anywhere, as long as it is imported
> PyQt reads signals from the class definition. A signal created in `__init__` is never bound and cannot be connected.
:::

::: typed id=return_pressed difficulty=1
Which `QLineEdit` signal is emitted when the user presses Enter?
answers: returnPressed
docs: https://doc.qt.io/qt-5/qlineedit.html#returnPressed
:::