"""Learning mode, step 1: pick a track on the left and a topic on the right."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ui.screens.base import Screen
from ui.screens.lesson import LessonScreen


class TrackSelectScreen(Screen):
    def __init__(self, game):
        super().__init__(game)
        heading = QLabel("Learning mode")
        heading.setObjectName("heading")
        self.tracks = QListWidget()
        self.topics = QListWidget()
        self.detail = QLabel()
        self.detail.setObjectName("dim")
        self.detail.setWordWrap(True)
        back = QPushButton("Back (Esc)")
        back.clicked.connect(self.back)

        lists = QHBoxLayout()
        lists.addWidget(self.tracks, 1)
        lists.addWidget(self.topics, 2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 40, 60, 30)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addLayout(lists, 1)
        layout.addWidget(self.detail)
        layout.addWidget(back, 0, Qt.AlignRight)

        for track in game.bank.sorted_tracks():
            item = QListWidgetItem(track.title)
            item.setData(Qt.UserRole, track.id)
            self.tracks.addItem(item)

        self.tracks.currentRowChanged.connect(self._fill_topics)
        self.tracks.itemActivated.connect(lambda _item: self.topics.setFocus())
        self.topics.currentRowChanged.connect(self._show_detail)
        self.topics.itemActivated.connect(self._start)
        self.tracks.setCurrentRow(0)

    def entered(self) -> None:
        # Coming back from a lesson: refresh the ticks, keep the selection
        self._fill_topics(self.tracks.currentRow())
        self.topics.setFocus()

    def _fill_topics(self, row: int) -> None:
        keep = self.topics.currentRow()
        self.topics.clear()
        if row < 0:
            return
        track_id = self.tracks.item(row).data(Qt.UserRole)
        for topic in self.game.bank.topics_of(track_id):
            mark = "✓ " if self.game.progress.is_complete(topic.id) else "    "
            item = QListWidgetItem(mark + topic.title)
            item.setData(Qt.UserRole, topic.id)
            self.topics.addItem(item)
        self.topics.setCurrentRow(max(0, min(keep, self.topics.count() - 1)))

    def _show_detail(self, row: int) -> None:
        if row < 0:
            self.detail.clear()
            return
        bank = self.game.bank
        topic = bank.topics[self.topics.item(row).data(Qt.UserRole)]
        missing = [bank.topics[r].title if r in bank.topics else r
                   for r in topic.requires if not self.game.progress.is_complete(r)]
        text = f"{len(topic.questions)} questions"
        if missing:
            text += "    ·    recommended first: " + ", ".join(missing)
        self.detail.setText(text)

    def _start(self, item: QListWidgetItem) -> None:
        topic = self.game.bank.topics[item.data(Qt.UserRole)]
        self.game.push(LessonScreen(self.game, topic))