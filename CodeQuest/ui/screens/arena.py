"""Arcade: code panels fall, you shoot them down by typing the answers."""
import datetime
import random

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QFrame, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QVBoxLayout

import settings as cfg
from core.arcade import FIELD_HEIGHT, ArcadeRun, Event, Hit
from ui.arena.effects import Effects
from ui.arena.enemy_item import EnemyItem
from ui.screens.base import Screen
from ui.theme import repolish
from ui.widgets.answer_input import AnswerInput
from ui.widgets.pause_overlay import PauseOverlay

SCENE_WIDTH = 1200.0
SCENE_HEIGHT = FIELD_HEIGHT + 60      # the field, the floor line and the cannon
CANNON = QPointF(SCENE_WIDTH / 2, FIELD_HEIGHT + 30)


class ArenaView(QGraphicsView):
    """Shows the whole scene, scaled to fit, whatever the window size."""

    def __init__(self, scene: QGraphicsScene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.NoFocus)   # the keyboard belongs to the answer field
        self.setBackgroundBrush(QColor(cfg.BG))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)


def arcade_questions(bank, progress) -> tuple[list, bool]:
    """Questions of finished lessons. Free play (every question) until one lesson is done."""
    unlocked = [q for q in bank.questions.values() if progress.is_complete(q.topic)]
    return (unlocked, False) if unlocked else (list(bank.questions.values()), True)


class ArenaScreen(Screen):
    def __init__(self, game, rng: random.Random | None = None):
        super().__init__(game)
        questions, free_play = arcade_questions(game.bank, game.progress)
        self.run = ArcadeRun(questions, rng)
        self.items: dict[int, EnemyItem] = {}      # id(enemy) -> its panel
        self.paused = False

        self.scene = QGraphicsScene(0, 0, SCENE_WIDTH, SCENE_HEIGHT, self)
        self.scene.addLine(0, FIELD_HEIGHT, SCENE_WIDTH, FIELD_HEIGHT, QPen(QColor(cfg.RED), 2))
        cannon = QPolygonF([CANNON + QPointF(-18, 18), CANNON + QPointF(0, -14), CANNON + QPointF(18, 18)])
        self.scene.addPolygon(cannon, QPen(Qt.NoPen), QBrush(QColor(cfg.GREEN)))
        self.view = ArenaView(self.scene)
        self.effects = Effects(self.scene, rng)

        self.hud = QLabel()
        self.hud.setObjectName("hud")
        notice = QLabel("Free play: every topic. Finish lessons to choose your Arcade topics."
                        if free_play else f"{len(questions)} questions from your finished lessons")
        notice.setObjectName("dim")
        self.answer = AnswerInput()
        self.answer.edit.setPlaceholderText("Type an answer (or a choice number) and press Enter")
        hint = QLabel("The lowest panel (green border) is checked first.    Esc: pause")
        hint.setObjectName("dim")

        top = QHBoxLayout()
        top.addWidget(self.hud, 1)
        top.addWidget(notice)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.addLayout(top)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.answer)
        layout.addWidget(hint)

        self.overlay = PauseOverlay(self)
        self.overlay.resumed.connect(self.resume)
        self.overlay.quit.connect(self._quit)
        self.answer.submitted.connect(self._submit)
        self._update_hud()

    # --- Screen hooks --------------------------------------------------------------
    def entered(self) -> None:
        self.answer.setFocus()

    def back(self) -> None:
        """Esc pauses instead of leaving; Esc again resumes."""
        if self.paused:
            self.resume()
        else:
            self.pause()

    def tick(self, dt: float) -> None:
        if self.paused:
            return
        for event in self.run.update(dt):
            self._handle(event)
            if event.kind == "over":
                return
        for enemy in self.run.enemies:
            item = self.items[id(enemy)]
            item.setPos(self._x(enemy, item), enemy.y - item.size.height())
            item.set_targeted(enemy is self.run.target)
        self.effects.update(dt)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.overlay.isVisible():
            self.overlay.setGeometry(self.rect())

    # --- the run -------------------------------------------------------------------
    def _x(self, enemy, item: EnemyItem) -> float:
        """Map the enemy's 0..1 position to a left edge that keeps the panel inside the scene."""
        return enemy.x * (SCENE_WIDTH - item.size.width())

    def _handle(self, event: Event) -> None:
        if event.kind == "spawned":
            item = EnemyItem(event.enemy)
            event.enemy.height = item.size.height()    # the model needs it to stack panels
            item.setPos(self._x(event.enemy, item), -item.size.height())
            self.scene.addItem(item)
            self.items[id(event.enemy)] = item
        elif event.kind == "landed":
            item = self.items.pop(id(event.enemy))
            self.effects.burst(QPointF(item.x() + item.size.width() / 2, FIELD_HEIGHT), cfg.RED, 40)
            self.scene.removeItem(item)
            self._update_hud()
        elif event.kind == "over":
            self._game_over()

    def _submit(self, text: str) -> None:
        if self.paused or self.run.over:
            return
        hit = self.run.answer(text)
        if hit is None:
            self.answer.edit.setProperty("state", "wrong")
            repolish(self.answer.edit)
            self.answer.retry()
        else:
            self.answer.edit.setProperty("state", "")
            repolish(self.answer.edit)
            self.answer.reset()
            self._show_hit(hit)
        self._update_hud()

    def _show_hit(self, hit: Hit) -> None:
        item = self.items[id(hit.enemy)]
        centre = item.pos() + QPointF(item.size.width() / 2, item.size.height())
        self.effects.shot(CANNON, centre, cfg.GREEN)
        if hit.destroyed:
            self.items.pop(id(hit.enemy))
            self.effects.burst(item.pos() + item.size.center(), cfg.GREEN)
            self.scene.removeItem(item)
        else:
            item.relayout()                                  # the solved blank is filled in
            hit.enemy.height = item.size.height()

    def _update_hud(self) -> None:
        run = self.run
        hearts = "♥" * run.lives + "♡" * (run.rules.lives - run.lives)
        self.hud.setText(f"Score {run.score}    ×{run.multiplier}    combo {run.combo}    "
                         f"Level {run.level}    {hearts}")

    # --- pause and end ---------------------------------------------------------------
    def pause(self) -> None:
        self.paused = True
        self.overlay.open()

    def resume(self) -> None:
        self.paused = False
        self.overlay.hide()
        self.answer.setFocus()

    def _quit(self) -> None:
        self.game.pop()

    def _game_over(self) -> None:
        from ui.screens.game_over import GameOverScreen   # imported here: game_over imports this module
        run, progress = self.run, self.game.progress
        for question_id, correct in run.results:
            progress.record(question_id, correct)
        progress.xp += run.score
        rank = progress.add_highscore(run.score, run.level, datetime.date.today().isoformat())
        saved = progress.save()
        self.game.replace(GameOverScreen(self.game, run, rank, saved))