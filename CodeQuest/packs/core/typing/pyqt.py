"""Typing texts: PyQt5. The game only parses this file; it never runs it."""
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QAction, QListWidget, QListWidgetItem, QPushButton, QWidget


class Counter(QWidget):
    clicked_twice = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.count = 0
        self.button = QPushButton("Click me")
        self.button.clicked.connect(self.on_click)


def build_menu(window):
    menu = window.menuBar().addMenu("&File")
    action = QAction("&Open", window)
    action.setShortcut(QKeySequence.Open)
    menu.addAction(action)
    return action


def make_list(names):
    widget = QListWidget()
    for name in names:
        item = QListWidgetItem(name)
        item.setData(Qt.UserRole, name.lower())
        widget.addItem(item)
    return widget


def start_timer(owner, slot):
    timer = QTimer(owner)
    timer.timeout.connect(slot)
    timer.start(16)
    return timer