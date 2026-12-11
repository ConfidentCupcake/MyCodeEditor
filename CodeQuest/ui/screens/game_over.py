"""After an Arcade run: the result and the highscore table."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QVBoxLayout

from core.arcade import ArcadeRun
from ui.screens.arena import ArenaScreen
from ui.screens.base import Screen, shortcut


class GameOverScreen(Screen):
    def __init__(self, game, run: ArcadeRun, rank: int | None, saved: bool = True):
        super().__init__(game)
        self.setFocusPolicy(Qt.StrongFocus)
        heading = QLabel("Game over")
        heading.setObjectName("title")
        score = QLabel(f"{run.score}")
        score.setObjectName("big")
        answered = run.hits + run.misses
        accuracy = 100 * run.hits / answered if answered else 0
        details = QLabel(f"level {run.level}    ·    {run.kills} panels destroyed    ·    "
                         f"best combo {run.best_combo}    ·    accuracy {accuracy:.0f} %    ·    "
                         f"+{run.score} XP")
        details.setObjectName("dim")
        message = f"Rank {rank} in your highscores!" if rank else "Not in your top 10 this time."
        if not saved:
            message += "    (could not save progress)"
        place = QLabel(message)
        place.setObjectName("blurb")

        rows = [f"{number:>2}.  {entry['score']:>7}   level {entry['level']:<3} {entry['date']}"
                for number, entry in enumerate(game.progress.highscores, 1)]
        table = QLabel("\n".join(rows) or "No highscores yet.")
        table.setObjectName("table")
        hint = QLabel("Enter: play again    Esc: menu")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(90, 40, 90, 40)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(score)
        layout.addWidget(details)
        layout.addWidget(place)
        layout.addWidget(table, 1, Qt.AlignTop)
        layout.addWidget(hint)
        for key in ("Return", "Enter"):
            shortcut(self, key, self.again)

    def entered(self) -> None:
        self.setFocus()

    def again(self) -> None:
        self.game.replace(ArenaScreen(self.game))