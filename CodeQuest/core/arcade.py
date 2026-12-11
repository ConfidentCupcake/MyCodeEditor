"""One Arcade run: falling questions, hits, lives, levels and the combo. No Qt.

Positions are in field units: y = 0 is the top of the field, FIELD_HEIGHT the floor.
An enemy's y is its bottom edge, so it starts just above the field and slides in.
"""
import random
from dataclasses import dataclass, field

from core.checker import is_correct
from core.question import Kind, Question

FIELD_HEIGHT = 600.0
GAP = 30.0                  # free space between a new enemy and the one above it


@dataclass(frozen=True)
class Rules:
    lives: int = 3
    speed: float = 22.0           # field units per second at level 1
    speed_step: float = 0.15      # + 15 % per level
    spawn_interval: float = 7.0   # seconds between enemies at level 1
    spawn_step: float = 0.5       # - 0.5 s per level ...
    spawn_min: float = 2.5        # ... but never below this
    max_enemies: int = 2          # at level 1; one more every 3 levels
    kills_per_level: int = 8
    combo_step: int = 5           # the multiplier grows every 5 hits in a row
    max_multiplier: int = 5


@dataclass(eq=False)              # eq=False: two enemies are equal only if they are the same object
class Enemy:
    question: Question
    x: float                      # 0.0 = left edge .. 1.0 = right edge; the view maps it to pixels
    y: float = 0.0                # bottom edge
    height: float = 0.0           # set by the view, which knows how tall the panel is drawn
    choices: tuple[str, ...] = () # choice questions: the order shown, numbered from 1
    solved: dict[int, str] = field(default_factory=dict)

    @property
    def step(self) -> int:
        """The blank to answer next (0 for single-answer questions)."""
        return len(self.solved)

    @property
    def destroyed(self) -> bool:
        return len(self.solved) >= self.question.steps


@dataclass(frozen=True)
class Event:
    kind: str                     # "spawned", "landed" or "over"
    enemy: Enemy | None = None


@dataclass(frozen=True)
class Hit:
    enemy: Enemy
    points: int
    destroyed: bool
    level_up: bool


class ArcadeRun:
    def __init__(self, questions: list[Question], rng: random.Random | None = None,
                 rules: Rules | None = None):
        if not questions:
            raise ValueError("an Arcade run needs at least one question")
        self.questions = list(questions)
        self.rng = rng or random.Random()
        self.rules = rules or Rules()
        self.enemies: list[Enemy] = []
        self.deck: list[Question] = []
        self.lives = self.rules.lives
        self.level = 1
        self.score = 0
        self.combo = 0
        self.best_combo = 0
        self.hits = 0
        self.misses = 0
        self.kills = 0
        self.results: list[tuple[str, bool]] = []   # (question id, answered before it landed)
        self.spawn_timer = 0.0
        self.over = False

    # --- difficulty by level -----------------------------------------------------
    @property
    def speed(self) -> float:
        return self.rules.speed * (1 + self.rules.speed_step * (self.level - 1))

    @property
    def spawn_interval(self) -> float:
        return max(self.rules.spawn_min, self.rules.spawn_interval - self.rules.spawn_step * (self.level - 1))

    @property
    def max_enemies(self) -> int:
        return self.rules.max_enemies + (self.level - 1) // 3

    @property
    def multiplier(self) -> int:
        return min(1 + self.combo // self.rules.combo_step, self.rules.max_multiplier)

    @property
    def target(self) -> Enemy | None:
        """The lowest enemy: the most dangerous one, answered first."""
        return max(self.enemies, key=lambda enemy: enemy.y, default=None)

    # --- time ----------------------------------------------------------------------
    def update(self, dt: float) -> list[Event]:
        """Move everything by dt seconds. Returns what happened, for the view."""
        if self.over:
            return []
        events = []
        for enemy in list(self.enemies):
            enemy.y += self.speed * dt
            if enemy.y >= FIELD_HEIGHT:
                self.enemies.remove(enemy)
                self.lives -= 1
                self.combo = 0
                self.results.append((enemy.question.id, False))
                events.append(Event("landed", enemy))
        if self.lives <= 0:
            self.over = True
            events.append(Event("over"))
            return events
        self.spawn_timer -= dt
        if (self.spawn_timer <= 0 or not self.enemies) and self._room_for_one_more():
            events.append(Event("spawned", self._spawn()))
            self.spawn_timer = self.spawn_interval
        return events

    def _room_for_one_more(self) -> bool:
        if len(self.enemies) >= self.max_enemies:
            return False
        # Only when every panel has fully entered the field, plus a gap: panels never overlap
        return all(enemy.y - enemy.height >= GAP for enemy in self.enemies)

    def _spawn(self) -> Enemy:
        on_field = {enemy.question.id for enemy in self.enemies}
        if not self.deck:
            self.deck = self.rng.sample(self.questions, len(self.questions))
        # Take the first card of the deck whose question is not already falling
        index = next((i for i, q in enumerate(self.deck) if q.id not in on_field), 0)
        question = self.deck.pop(index)
        choices = tuple(self.rng.sample(question.choices, len(question.choices)))
        enemy = Enemy(question, x=self.rng.uniform(0.0, 1.0), choices=choices)
        self.enemies.append(enemy)
        return enemy

    # --- answers ---------------------------------------------------------------------
    def answer(self, text: str) -> Hit | None:
        """Try text on every enemy, lowest first. None (and the combo is lost) if none fits."""
        text = text.strip()
        if self.over or not text:
            return None
        for enemy in sorted(self.enemies, key=lambda e: e.y, reverse=True):
            if self._fits(enemy, text):
                return self._hit(enemy, text)
        self.misses += 1
        self.combo = 0
        return None

    @staticmethod
    def _fits(enemy: Enemy, text: str) -> bool:
        question = enemy.question
        if question.kind is Kind.CHOICE:
            if text.isdigit() and 1 <= int(text) <= len(enemy.choices):
                text = enemy.choices[int(text) - 1]
            # The player cannot see the Markdown backticks, so they need not type them
            return text.replace("`", "") == question.choices[0].replace("`", "")
        return is_correct(question, text, enemy.step)

    def _hit(self, enemy: Enemy, text: str) -> Hit:
        enemy.solved[enemy.step] = text
        self.hits += 1
        self.combo += 1
        self.best_combo = max(self.best_combo, self.combo)
        points = 10 * enemy.question.difficulty * self.multiplier
        self.score += points
        level_up = False
        if enemy.destroyed:
            self.enemies.remove(enemy)
            self.kills += 1
            self.results.append((enemy.question.id, True))
            if self.kills % self.rules.kills_per_level == 0:
                self.level += 1
                level_up = True
        return Hit(enemy, points, enemy.destroyed, level_up)