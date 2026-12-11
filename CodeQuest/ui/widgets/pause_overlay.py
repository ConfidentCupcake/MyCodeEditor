"""A dark, see-through layer over a screen with Resume and Quit buttons."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class PauseOverlay(QWidget):
    resumed = pyqtSignal()
    quit = pyqtSignal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)          # a child widget is drawn on top of its parent's layout
        title = QLabel("Paused")
        title.setObjectName("title")
        self.resume_button = QPushButton("Resume    (Enter or Esc)")
        self.resume_button.setAutoDefault(True)
        self.quit_button = QPushButton("Quit to menu")
        self.quit_button.setAutoDefault(True)
        box = QVBoxLayout(self)
        box.addStretch(1)
        box.addWidget(title, 0, Qt.AlignHCenter)
        box.addWidget(self.resume_button, 0, Qt.AlignHCenter)
        box.addWidget(self.quit_button, 0, Qt.AlignHCenter)
        box.addStretch(1)
        self.resume_button.clicked.connect(self.resumed)
        self.quit_button.clicked.connect(self.quit)
        self.hide()

    def open(self) -> None:
        self.setGeometry(self.parentWidget().rect())   # cover the whole parent
        self.raise_()
        self.show()
        self.resume_button.setFocus()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 170))   # alpha 170 of 255: the game shows through