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