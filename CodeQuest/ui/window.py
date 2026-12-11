"""The main window: a stack of screens. The top screen is the one you see."""
import settings as cfg
from core.packs import Bank
from core.progress import Progress
from ui.pack_watcher import PackWatcher
from PyQt5.QtCore import QElapsedTimer, QTimer
from PyQt5.QtWidgets import QMainWindow, QStackedWidget


class GameWindow(QMainWindow):
    def __init__(self, bank: Bank, progress: Progress, pack_dirs=None):
        super().__init__()
        self.bank, self.progress = bank, progress 
        self.setWindowTitle(cfg.TITLE)
        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.screens = []
        # The game loop: about 60 times a second the top screen gets tick(dt)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        self.watcher = None
        if pack_dirs is not None:
            self.watcher = PackWatcher(pack_dirs, self)
            self.watcher.reloaded.connect(self.set_bank)

    
    def push(self, screen) -> None:
        """Show screen on top; the screens below stay alive and keep their state."""
        self.screens.append(screen)
        self.stack.addWidget(screen)
        self._show_top()
        
    def pop(self) -> None:
        """Close the top screen and return to the one below. The bottom screen stays."""
        if len(self.screens) <= 1:
            return
        screen = self.screens.pop()
        self.stack.removeWidget(screen)
        screen.deleteLater()
        self._show_top()
        
    def reset(self, screen) -> None:
        """Replace every screen with this one."""
        while self.screens:
            old = self.screens.pop()
            self.stack.removeWidget(old)
            old.deleteLater()
        self.push(screen)
        
    def replace(self, screen) -> None:
        """Swap the top screen for screen; the screens below are not disturbed."""
        old = self.screens.pop()
        self.stack.removeWidget(old)
        old.deleteLater()
        self.push(screen)

    def set_bank(self, bank) -> None:
        """New content after a reload; the screen on top refreshes itself."""
        self.bank = bank
        message = f"Content reloaded: {len(bank.topics)} topics, {len(bank.questions)} questions"
        if bank.errors:
            message += f", {len(bank.errors)} content errors"
        self.statusBar().showMessage(message, 5000)
        if self.screens:
            self.screens[-1].entered()

    def reload_content(self) -> None:
        if self.watcher is not None:
            self.watcher.reload()

    def _tick(self) -> None:
        dt = min(self.clock.restart() / 1000, 0.1) # seconds; capped after a stall
        if self.screens:
            self.screens[-1].tick(dt)
        
    def _show_top(self) -> None:
        top = self.screens[-1]
        self.stack.setCurrentWidget(top)
        top.entered()