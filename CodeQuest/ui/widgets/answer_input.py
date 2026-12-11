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
