"""The Main Menu: choose a game mode."""
import settings as cfg
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen
from ui.screens.track_selected import TrackSelectScreen
from ui.screens.typing_menu import TypingMenuScreen


class MenuScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        title = QLabel(">>> import code_quest")
        title.setObjectName("title")
        subtitle = QLabel("Learn Python, lexers, parsers and PyQt by playing")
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
        elif mode.key == "learn":
            self.game.push(TrackSelectScreen(self.game))
        elif mode.key == "typing":
            self.game.push(TypingMenuScreen(self.game))
        elif mode.key == "arcade":
            self.game.push(ArenaScreen(self.game))
            
