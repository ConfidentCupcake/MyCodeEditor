"""Typing mode: one run, then its results. Not named typing.py: that would hide the stdlib module."""
import random

from PyQt5.QtCore import QAbstractAnimation, QPropertyAnimation, Qt
from PyQt5.QtWidgets import QGraphicsOpacityEffect, QGridLayout, QLabel, QVBoxLayout

import settings as cfg
from core.typing_session import CharState, TypingSession
from core.typing_texts import snippet_text, time_text
from ui.screens.base import Screen, shortcut
from ui.widgets.results_chart import ResultsChart
from ui.widgets.typing_view import TypingView


class TypingScreen(Screen):
    def __init__(self, game, mode: cfg.TypingMode, rng: random.Random | None = None):
        super().__init__(game)
        self.mode = mode
        self.rng = rng or random.Random()
        heading = QLabel(mode.title)
        heading.setObjectName("heading")
        self.view = TypingView()
        hint = QLabel("Start typing.    Enter: new line    Ctrl+Backspace: delete a word    "
                      "Ctrl+R: new text    Esc: back")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.addWidget(heading)
        layout.addStretch(1)
        layout.addWidget(self.view)
        layout.addStretch(1)
        layout.addWidget(hint)

        # Everything except the text (and its counter) fades out while you type
        self.effects = []
        for widget in (heading, hint):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            self.effects.append(effect)

        shortcut(self, "Ctrl+R", self.restart)
        self.view.started.connect(self._started)
        self.view.finished.connect(self._show_results)
        self.restart()

    def restart(self) -> None:
        if self.mode.time_limit:
            text = time_text(self.game.bank.snippets, self.rng)
        else:
            text = snippet_text(self.game.bank.snippets, self.rng)
        self.session = TypingSession(text)
        self.next_sample = 1.0                 # seconds after the first keystroke
        self.view.start(self.session)
        for effect in self.effects:
            effect.setOpacity(1.0)
        self._update_counter()
        self.view.setFocus()

    def entered(self) -> None:
        self.view.setFocus()

    def tick(self, dt: float) -> None:
        session = self.session
        if session.started is None or session.done:
            return
        elapsed = self.view.clock() - session.started
        limit = self.mode.time_limit
        while elapsed >= self.next_sample and (limit is None or self.next_sample <= limit):
            session.sample(session.started + self.next_sample)
            self.next_sample += 1.0
        if limit is not None and elapsed >= limit:
            session.finish(session.started + limit)
            self._show_results()
            return
        self._update_counter()

    def _update_counter(self) -> None:
        session = self.session
        if self.mode.time_limit:
            left = self.mode.time_limit - session.elapsed(self.view.clock())
            self.view.set_counter(f"{max(0, left):.0f}")
        else:
            self.view.set_counter(f"{session.pos} / {len(session.target)}")

    def _started(self) -> None:
        for effect in self.effects:
            animation = QPropertyAnimation(effect, b"opacity", self)
            animation.setDuration(300)
            animation.setEndValue(0.0)
            animation.start(QAbstractAnimation.DeleteWhenStopped)

    def _show_results(self) -> None:
        session, now = self.session, self.view.clock()
        earned, new_best = self.game.progress.record_typing(
            self.mode.key, session.wpm(now), session.accuracy())
        saved = self.game.progress.save()
        self.game.replace(TypingResultsScreen(self.game, self.mode, session, now, earned, new_best, saved))


class TypingResultsScreen(Screen):
    def __init__(self, game, mode, session: TypingSession, now: float, earned: int, new_best: bool,
                 saved: bool = True):
        super().__init__(game)
        self.mode = mode
        self.setFocusPolicy(Qt.StrongFocus)      # the screen itself takes the keys
        heading = QLabel(f"{mode.title} — results")
        heading.setObjectName("heading")

        wrong = sum(1 for i in range(session.pos) if session.state(i) is CharState.WRONG)
        big = QGridLayout()
        values = (("wpm", f"{session.wpm(now):.0f}"), ("accuracy", f"{session.accuracy():.0f} %"))
        for column, (name, value) in enumerate(values):
            number = QLabel(value)
            number.setObjectName("big")
            caption = QLabel(name)
            caption.setObjectName("dim")
            big.addWidget(number, 0, column)
            big.addWidget(caption, 1, column)
        details = QLabel(
            f"raw {session.raw_wpm(now):.0f} wpm    ·    consistency {session.consistency():.0f} %    ·    "
            f"characters {session.correct_chars()} correct / {wrong} wrong    ·    "
            f"time {session.elapsed(now):.1f} s")
        details.setObjectName("dim")
        details.setWordWrap(True)
        best = self.game.progress.best_wpm(mode.key)
        message = f"New personal best: {best:.0f} wpm!" if new_best else f"Personal best: {best:.0f} wpm"
        reward = QLabel(f"{message}    +{earned} XP" + ("" if saved else "    (could not save progress)"))
        reward.setObjectName("blurb")
        hint = QLabel("Enter or Ctrl+R: again    Esc: back")
        hint.setObjectName("dim")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 30, 60, 30)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addLayout(big)
        layout.addWidget(details)
        layout.addWidget(ResultsChart(session.samples), 1)
        layout.addWidget(reward)
        layout.addWidget(hint)

        for key in ("Return", "Enter", "Ctrl+R"):
            shortcut(self, key, self.again)

    def entered(self) -> None:
        self.setFocus()

    def again(self) -> None:
        self.game.replace(TypingScreen(self.game, self.mode))