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