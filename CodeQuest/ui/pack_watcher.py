"""Hot reload: watch the pack folders and load the bank again after a change."""
from PyQt5.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtSignal

from core.packs import load_bank


class PackWatcher(QObject):
    reloaded = pyqtSignal(object)        # the new Bank

    def __init__(self, pack_dirs, parent: QObject | None = None, delay: int = 300):
        super().__init__(parent)
        self.pack_dirs = pack_dirs       # a function: the guide pack can appear while the game runs
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self._changed)
        self.watcher.fileChanged.connect(self._changed)
        # Saving one file can cause several notifications; wait until they stop
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(delay)
        self.timer.timeout.connect(self.reload)
        self._watch()

    def _watch(self) -> None:
        """(Re)build the watch list: editors that save by replacing a file end its watch."""
        old = self.watcher.files() + self.watcher.directories()
        if old:
            self.watcher.removePaths(old)
        paths = []
        for pack in self.pack_dirs():
            paths.append(pack)
            for folder in (pack / "topics", pack / "typing"):
                if folder.is_dir():
                    paths.append(folder)
                    paths += [p for p in folder.rglob("*") if p.is_dir() or p.suffix in (".md", ".py")]
            if (pack / "pack.toml").exists():
                paths.append(pack / "pack.toml")
        if paths:
            self.watcher.addPaths([str(path) for path in paths])

    def _changed(self, _path: str) -> None:
        self.timer.start()               # restarts the countdown if it is already running

    def reload(self) -> None:
        self.timer.stop()
        bank = load_bank(self.pack_dirs())
        self._watch()
        self.reloaded.emit(bank)