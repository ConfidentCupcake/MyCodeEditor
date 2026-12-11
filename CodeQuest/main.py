"""Start Code Quest: python main.py"""
import sys

import settings as cfg
from core.packs import load_bank
from core.progress import Progress
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication
from ui.screens.menu import MenuScreen
from ui.theme import apply_theme
from ui.window import GameWindow


def main() -> int:
    # Application attributes must be set before the QApplication exists
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(sys.argv)
    app.setApplicationName(cfg.TITLE)
    apply_theme(app)

    bank = load_bank(cfg.pack_dirs())
    for error in bank.errors:
        print(f"content error: {error}", file=sys.stderr)

    window = GameWindow(bank, Progress.load(cfg.PROGRESS_FILE), pack_dirs=cfg.pack_dirs)
    window.reset(MenuScreen(window))
    window.resize(1024, 720)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())