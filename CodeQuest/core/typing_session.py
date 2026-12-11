"""One typing run: what was typed, what is correct, and the statistics. No Qt."""
from collections import Counter
from dataclasses import dataclass, field
from enum import IntEnum
from itertools import pairwise
from statistics import mean, pstdev


class CharState(IntEnum):
    UNTYPED = 0
    CORRECT = 1
    WRONG = 2


@dataclass
class TypingSession:
    target: str
    auto_indent: bool = True                            # after Enter, the indentation is typed for you
    typed: list[str] = field(default_factory=list)
    auto: set[int] = field(default_factory=set)         # indexes filled by auto-indent
    keystrokes: int = 0
    errors: int = 0                                     # wrong keystrokes, even if fixed later
    error_at: Counter = field(default_factory=Counter)  # target index -> mistakes there
    started: float | None = None
    finished: float | None = None
    samples: list[tuple[float, int, int]] = field(default_factory=list)  # (seconds, keystrokes, errors)

    @property
    def pos(self) -> int:
        return len(self.typed)

    @property
    def done(self) -> bool:
        return self.finished is not None

    def type_char(self, char: str, now: float) -> None:
        if self.done or self.pos >= len(self.target):
            return
        if self.started is None:
            self.started = now
        expected = self.target[self.pos]
        self.keystrokes += 1
        if char != expected:
            self.errors += 1
            self.error_at[self.pos] += 1
        self.typed.append(char)
        if char == expected == "\n" and self.auto_indent:
            while self.pos < len(self.target) and self.target[self.pos] == " ":
                self.auto.add(self.pos)
                self.typed.append(" ")
        if self.pos >= len(self.target):
            self.finish(now)

    def backspace(self) -> None:
        if self.done:
            return
        while self.typed and self.pos - 1 in self.auto:  # auto-indent goes as one unit
            self.auto.discard(self.pos - 1)
            self.typed.pop()
        if self.typed:
            self.typed.pop()

    def delete_word(self) -> None:
        """Ctrl+Backspace: remove the spaces before the caret, then the word before them."""
        if self.done:
            return
        while self.typed and self.typed[-1] == " ":
            self.backspace()
        while self.typed and not self.typed[-1].isspace():
            self.backspace()

    def finish(self, now: float) -> None:
        """End the run: the text is complete or the time is up."""
        if self.finished is None:
            self.finished = now
            if not self.samples or self.samples[-1][0] < self.elapsed(now):
                self.sample(now)  # the last part of a second, unless just sampled

    def state(self, index: int) -> CharState:
        if index >= self.pos:
            return CharState.UNTYPED
        return CharState.CORRECT if self.typed[index] == self.target[index] else CharState.WRONG

    def sample(self, now: float) -> None:
        """Called about once per second by the UI; feeds the chart and the consistency."""
        if self.started is not None:
            self.samples.append((now - self.started, self.keystrokes, self.errors))

    def elapsed(self, now: float) -> float:
        if self.started is None:
            return 0.0
        end = self.finished if self.finished is not None else now
        return end - self.started

    def _minutes(self, now: float) -> float:
        return max(self.elapsed(now), 1e-6) / 60

    def correct_chars(self) -> int:
        """Characters that are right now and were typed by you, not by auto-indent."""
        return sum(1 for i in range(self.pos)
                   if i not in self.auto and self.typed[i] == self.target[i])

    def wpm(self, now: float) -> float:
        """Words per minute; by convention a word is 5 characters."""
        return self.correct_chars() / 5 / self._minutes(now)

    def raw_wpm(self, now: float) -> float:
        """Every keystroke counts, right or wrong."""
        return self.keystrokes / 5 / self._minutes(now)

    def accuracy(self) -> float:
        if not self.keystrokes:
            return 100.0
        return 100 * (self.keystrokes - self.errors) / self.keystrokes

    def consistency(self) -> float:
        """100 = a perfectly even pace, measured on the keystrokes between two samples."""
        counts = [b - a for (_, a, _), (_, b, _) in pairwise(self.samples)]
        if len(counts) < 2 or mean(counts) == 0:
            return 100.0
        return max(0.0, 100 * (1 - pstdev(counts) / mean(counts)))