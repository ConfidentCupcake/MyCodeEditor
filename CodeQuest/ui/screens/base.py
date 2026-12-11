from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QShortcut, QWidget

def shortcut(screen: QWidget, key: str, slot) -> None:
    """A key that works while screen or any of its children has the focus."""
    action = QShortcut(QKeySequence(key), (screen))
    action.setContext(Qt.WidgetWithChildrenShortcut)
    action.activated.connect(slot)
    

class Screen(QWidget):
    def __init__(self, game):
        super().__init__()
        self.game = game
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.setContext(Qt.WidgetWithChildrenShortcut)
        escape.activated.connect(self.back)
        
    def back(self) -> None:
        self.game.pop()
        
    def entered(self) -> None:
        """Called every time this screen becomes the visible one. Override to refresh."""
        
    def tick(self, dt: float) -> None:
        """Called about 60 times a second while this screen is on top; dt in seconds.

        Not named update(): QWidget.update() already exists and schedules a repaint.
        """