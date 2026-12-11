# CHAPTER 15: The Arcade rules without Qt

## LESSON 15: A game model you can test without a window

**Behavior:**

- An Arcade run is a field 600 units high. **Enemies**, one question each, appear above the top edge and fall at a steady speed. An enemy that reaches the floor costs a **life**. With 0 of 3 lives left, the run is **over**.
- The first enemy appears at once. Later ones come every few seconds, but **only if there is room**: every enemy on the field must have fully entered the field plus a gap of 30 units. Panels never overlap. There is a maximum number of enemies at the same time.
- The player types an answer and presses Enter. The answer is tried on the **lowest enemy first** (the most dangerous one), then on the others.
  - Typed and output questions: the normal checker of Chapter 3.
  - Fill-in-the-blank and line questions: **one hit per blank**, in order; the enemy is destroyed after its last blank.
  - Choice questions: the **number** shown next to an option, or the option's text **without the Markdown backticks**.
- A hit gives `10 × difficulty × multiplier` points. The multiplier is `1 + combo // 5`, at most 5. A miss or a landed enemy resets the combo to 0.
- Every 8 destroyed enemies the **level** goes up: speed +15 % per level, the spawn interval 0.5 s shorter (never below 2.5 s), one more enemy at the same time every 3 levels.
- The run records, for each question, whether it was answered before it landed. Chapter 17 books these results in the per-question statistics of `Progress.record` (Chapter 5), which later milestones use for weak spots.
- The **ten best runs** are saved in `progress.json` with score, level and date.

**Baseline:** Chapter 14 is done.

### 1. From the behavior to the API

This chapter is plain Python. The work is in **designing the model**: which data, which methods, and who calls them.

- "Time passes" → a method `update(dt)` that moves everything. The Qt view calls it from `Screen.tick` (Chapter 13). The model never reads a clock, so a test can call `update(0.5)` and know exactly what happens. `ArcadeRun.update` is not a widget method, so the name `update` is free here.
- "Tell the view what happened" → `update` **returns a list of events** (`spawned`, `landed`, `over`). The view turns them into graphics and effects. The model does not know that a view exists.
- "The lowest enemy" → **`max(enemies, key=..., default=None)`**.
- "The first deck card that is not already on the field" → **`next(generator, default)`**.
- "A deck that uses every question before repeating" → `random.Random.sample` again (Chapter 12).
- "Two enemies with the same question are different enemies" → a dataclass with **`eq=False`**.
- "Values computed from the level" → **`@property`**.
- "Keep the ten best, and know whether the new run made it" → **`list.sort`** (stable), `del list[10:]`, and an **identity** check with `is`.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Lowest enemy | `max(iterable, *, key, default)` | `default` for an empty field | [max](https://docs.python.org/3/library/functions.html#max) |
| First match | `next(iterator, default)` | Stops at the first match | [next](https://docs.python.org/3/library/functions.html#next) |
| x position | `random.Random.uniform(a, b)` | Float between a and b | [random.uniform](https://docs.python.org/3/library/random.html#random.uniform) |
| Identity equality | `@dataclass(eq=False)` | Keeps `object.__eq__` | [dataclasses.dataclass](https://docs.python.org/3/library/dataclasses.html#dataclasses.dataclass) |
| Computed attributes | `@property` | Read like an attribute | [property](https://docs.python.org/3/library/functions.html#property) |
| Stable sort | `list.sort(*, key=None, reverse=False)` | In place, stable | [list.sort](https://docs.python.org/3/library/stdtypes.html#list.sort) |
| Ranks from 1 | `enumerate(iterable, start=1)` | Counting from 1 | [enumerate](https://docs.python.org/3/library/functions.html#enumerate) |
| Remove a tail | `del lst[10:]` | Slice deletion | [del statement](https://docs.python.org/3/reference/simple_stmts.html#the-del-statement) |
| Identity | `a is b` | Same object? | [Identity comparisons](https://docs.python.org/3/reference/expressions.html#is-not) |

**Original declarations**

```text
max(iterable, *, key=None)
max(iterable, *, default, key=None)
next(iterator)
next(iterator, default)
random.uniform(a, b)
@dataclasses.dataclass(*, init=True, repr=True, eq=True, order=False, unsafe_hash=False, frozen=False,
                       match_args=True, kw_only=False, slots=False, weakref_slot=False)
class property(fget=None, fset=None, fdel=None, doc=None)
sort(*, key=None, reverse=False)
enumerate(iterable, start=0)
```

**Documentation and use, one by one:**

- **`max`** ([docs](https://docs.python.org/3/library/functions.html#max)): "The default keyword-only argument specifies an object to return if the provided iterable is empty." `max(self.enemies, key=lambda enemy: enemy.y, default=None)` returns the enemy with the largest `y` (the lowest on screen, because y grows downwards), or `None` on an empty field. Without `default`, an empty list raises `ValueError`.
- **`next`** ([docs](https://docs.python.org/3/library/functions.html#next)): "Retrieve the next item from the iterator by calling its `__next__()` method. If default is given, it is returned if the iterator is exhausted". With a generator expression, `next((i for i, q in enumerate(deck) if ...), 0)` is "the index of the first matching card, or 0". The generator stops at the first match; nothing after it is checked.
- **`uniform`** ([docs](https://docs.python.org/3/library/random.html#random.uniform)): a float `N` with `a <= N <= b`. The model stores `x` from 0.0 (left) to 1.0 (right); the view maps it to pixels.
- **`dataclass(eq=...)`** ([docs](https://docs.python.org/3/library/dataclasses.html#dataclasses.dataclass)): "eq: If true (the default), an `__eq__()` method will be generated. This method compares the class as if it were a tuple of its fields, in order." With the default, two enemies with the same question at the same place would be *equal*, and `self.enemies.remove(enemy)` could remove the **wrong** one (`remove` deletes the first *equal* element). `eq=False` keeps the inherited identity comparison, so `remove` deletes exactly that object.
- **`property`** ([docs](https://docs.python.org/3/library/functions.html#property)): `speed`, `spawn_interval`, `max_enemies`, `multiplier` and `target` are computed from `level`, `combo` or `enemies` every time they are read. They can never be out of date, because nothing stores them.
- **`list.sort`** ([docs](https://docs.python.org/3/library/stdtypes.html#list.sort)): "The `sort()` method is guaranteed to be stable. A sort is stable if it guarantees not to change the relative order of elements that compare equal". The new run is appended at the **end** and then sorted by score, descending; a run with the same score as an older one stays **behind** it. The older run keeps its rank, which feels fair.
- **`enumerate(..., 1)`** and **`is`**: after sorting and cutting, the new run's rank is the position of *that dict object*. `run is entry` compares identity. `==` would match an older run with the same score, level and date, and report the wrong rank.

**What `update` does, in order.** Everything here is a design decision:

1. If the run is over, do nothing.
2. Move every enemy by `speed × dt`. An enemy at or below `FIELD_HEIGHT` is removed and costs a life; the combo is reset; the result is recorded; a `landed` event is added. The loop runs over `list(self.enemies)`, a **copy**, because removing from a list while iterating over it skips elements.
3. If no lives are left: `over`, an `over` event, return. No new enemies after the end.
4. Count down the spawn timer. Spawn if (the timer ran out **or** the field is empty) **and** there is room. "Or the field is empty" makes the first enemy appear at once and avoids waiting seconds after you have cleared the field.

**Coordinates.** `y` is the **bottom edge** of an enemy, starting at 0 (just above the field, so the panel slides in). `height` is set by the view, which knows how tall the panel is drawn. That is why room is tested with `enemy.y - enemy.height >= GAP`: the top edge must be at least `GAP` below the top of the field.

### 2. Writing the small example, from the first line

`playground/arcade_sim.py` is the moving part of `update`, nothing else. It shows why the loop needs a copy and how a pure function can return what happened.

Import `dataclass`. Define `FLOOR = 100.0`. Define a dataclass `Box` with `name` and `y`.

Write `update(boxes, speed, dt)`. Create an empty list `landed`. Loop over `list(boxes)`; add `speed × dt` to `y`; if it reaches the floor, remove it from `boxes` and append its name to `landed`. Return `landed`.

At module level, create two boxes, the second already halfway. Call `update` three times with `speed = 30` and `dt = 1`, and print the second, what landed, and what remains.

### 3. Complete small runnable example

`playground/arcade_sim.py`:

```python
from dataclasses import dataclass

FLOOR = 100.0


@dataclass
class Box:
    name: str
    y: float = 0.0


def update(boxes: list[Box], speed: float, dt: float) -> list[str]:
    """Move every box down; return the names of the boxes that reached the floor."""
    landed = []
    for box in list(boxes):            # a copy: we remove from the list while looping
        box.y += speed * dt
        if box.y >= FLOOR:
            boxes.remove(box)
            landed.append(box.name)
    return landed


boxes = [Box("a"), Box("b", y=50.0)]
for second in range(1, 4):
    print(second, update(boxes, speed=30.0, dt=1.0), [(b.name, b.y) for b in boxes])
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\arcade_sim.py
```

**Expected (and actual, 2026-12-10):**

```text
1 [] [('a', 30.0), ('b', 80.0)]
2 ['b'] [('a', 60.0)]
3 [] [('a', 90.0)]
```

In second 2, `b` reaches 110 and lands. Because the loop runs over a copy, `a` is still moved in the same call. Loop over `boxes` itself and remove `b` during the loop, and in some cases the element after a removed one is skipped and does not move in that frame.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `Box(name, y)` | `Enemy(question, x, y, height, choices, solved)` | A question, its place, and the answered blanks |
| `FLOOR`, fixed `speed` | `FIELD_HEIGHT`, `speed` property from the level | Gets faster |
| Returns names | Returns `Event` objects | `spawned`, `landed`, `over` |
| — | `Rules` (frozen dataclass) | All numbers in one place; tests pass their own |
| — | `answer(text) -> Hit | None` | Scoring, combo, levels |
| — | `Progress.add_highscore` | The ten best runs |

**Why a `Rules` object.** A test that checks "the level goes up" should not need 8 kills; `Rules(kills_per_level=2)` makes it 2. A test that checks landing should not need 3 lives. The defaults are the game's real values. The parameter is `rules: Rules | None = None` with `self.rules = rules or Rules()` inside: a default `Rules()` in the parameter list would be created once, when the function is defined. It is frozen here, so that would even work, but the linter rule B008 flags it, and the `None` pattern is the safe habit (Chapter 11 had the same issue with lists).

**Choices are shuffled per enemy.** `Question.choices[0]` is the correct one (M1). The enemy stores its own order in `choices`, and a number typed by the player is looked up in **that** order. The check then compares with `question.choices[0]`, both without backticks.

**Results.** `results` is a list of `(question id, answered before it landed)`. A question can appear several times in one run.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 15.1 | CREATE | `core/arcade.py` | `Rules`, `Enemy`, `Event`, `Hit`, `ArcadeRun` | The game model | new |
| 15.2 | CREATE | `tests/test_arcade.py` | 10 tests | | new |
| 15.3 | INSERT | `core/progress.py` | `__init__` | `highscores` data | existing |
| 15.4 | INSERT | `core/progress.py` | between `record_typing` and `best_wpm` | `add_highscore` | existing |
| 15.5 | REPLACE | `core/progress.py` | `save()` | Save the high scores | existing |
| 15.6 | INSERT | `tests/test_progress.py` | end of file | Test the high scores | existing |

**Source baseline:** Chapter 14 (`core/progress.py` after Step 14.3, `tests/test_progress.py` after Step 14.4).

---

### IMPLEMENTATION STEP 15.1 — Create `core/arcade.py`

**Operation:** CREATE
**File:** `core/arcade.py`
**Where:** New file in `core/`.
**Why:** The Arcade rules, testable without Qt.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── arcade.py   <-- CREATE
    └── checker.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. `is_correct(question, given, index)` from Chapter 3, `Question.steps`, `difficulty`, `choices` and `Kind` from Chapter 2.

**Original method and explanation:** See section 1. From your own project:

```text
def is_correct(question: Question, given: str, index: int = 0) -> bool     (core/checker.py)
Question.steps -> int        one per blank for blank and line questions, otherwise 1   (core/question.py)
```

**Writing walkthrough:**

Module docstring with the coordinate rules. Imports: `random`, `dataclass` and `field`, `is_correct`, `Kind` and `Question`. Two constants: `FIELD_HEIGHT` and `GAP`.

**`Rules`**: a frozen dataclass with one field per number from the behavior list, each with a comment.

**`Enemy`**: `@dataclass(eq=False)` with a comment that says why. Fields: `question`, `x`, `y`, `height`, `choices` and `solved` (a dict from blank index to the answer, with `default_factory`). Two properties: `step` is the number of solved blanks, which is also the index of the next one; `destroyed` is true when every step is solved.

**`Event`** and **`Hit`**: two small frozen dataclasses. They are only data for the view.

**`ArcadeRun.__init__(questions, rng=None, rules=None)`**: raise `ValueError` for an empty list, because a run without questions could never spawn. Copy the list, set up `rng` and `rules`, then the state: enemies, deck, lives, level, score, combo, best combo, hits, misses, kills, results, spawn timer and `over`.

**Properties** for the level-dependent values and `target`, as in section 1.

**`update(dt)`**: the four parts from section 1.

**`_room_for_one_more()`**: false at the maximum; otherwise `all(...)` of the room condition. `all([])` is `True`, so an empty field always has room.

**`_spawn()`**: collect the question ids on the field. Refill the deck with a shuffled copy when it is empty. Take the first card that is not on the field (or the first card, if all are, which happens only with very few questions). Shuffle the choices for this enemy, pick a random `x`, append and return the enemy.

**`answer(text)`**: strip the text; return `None` without counting a miss if the run is over or the text is empty (an accidental Enter is not a mistake). Try the enemies from lowest to highest with `sorted(..., reverse=True)`. The first that fits is hit. If none fits, count a miss and reset the combo.

**`_fits(enemy, text)`** as a `@staticmethod`: for choice questions, translate a valid number to the option text, then compare without backticks. For everything else ask `is_correct` with the enemy's current step.

**`_hit(enemy, text)`**: store the answer in `solved` (this advances `step`), count the hit and the combo, compute the points with the multiplier **after** this hit, add them. If the enemy is destroyed: remove it, count a kill, record the result, and level up every `kills_per_level` kills. Return a `Hit`.

**CODE TO ADD (complete new file):**

```python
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
```

**AFTER:** `core/arcade.py` contains exactly the block above.

**Explanation:** The multiplier is read after `combo += 1`, so the 5th hit in a row is the first one with ×2. `test_miss_resets_the_combo_and_multiplier_grows` uses `combo_step=2`: after 3 hits the combo is 3 and the multiplier is 2.

**Verify:** `.\.venv\Scripts\python.exe -c "import core.arcade as a, sys; print('PyQt5' in sys.modules, a.FIELD_HEIGHT)"`
**Expected:** `False 600.0`. The model imports no Qt.
**Actual:** Not run on your machine. In the reference build no module in `core/` imports PyQt5.

---

### IMPLEMENTATION STEP 15.2 — Create `tests/test_arcade.py`

**Operation:** CREATE
**File:** `tests/test_arcade.py`
**Where:** New file in `tests/`.
**Why:** Every rule from the behavior list, without a window.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_arcade.py   <-- CREATE
    └── test_blanks.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `pytest.approx` and `pytest.raises` (M1).

**Original method and explanation:** No new API.

**Writing walkthrough:** A helper `make(kind, local_id, **fields)` builds a `Question` with the required fields filled in. Three module-level questions: a typed one, a choice question with backticks in the correct option, and a blank question with two blanks and difficulty 2. `run_with(*questions, **rules)` creates a run with a seeded `Random(7)` and custom rules.

Then one test per rule: no questions; first spawn and falling speed (22 units after 1 s); a typed hit with spaces around the answer; choice by number and by text; one hit per blank (points 20 + 20 at difficulty 2); miss and multiplier; landing and the end of the run; the room rule; level up; lowest first.

The room test sets `height = 100` on the first enemy by hand, as the view would, then moves it to 1 unit **before** the room condition holds and checks that no second enemy appeared, then 2 units more and checks that one did, with a different question.

**CODE TO ADD (complete new file):**

```python
import random

import pytest

from core.arcade import FIELD_HEIGHT, GAP, ArcadeRun, Rules
from core.question import Kind, Question


def make(kind: Kind, local_id: str, **fields) -> Question:
    return Question(id=f"t.{local_id}", kind=kind, topic="t", track="python", **fields)


TYPED = make(Kind.TYPED, "typed", answers=("tokenize",))
CHOICE = make(Kind.CHOICE, "choice", choices=("`Pratt`", "LL(1)", "LR"))
BLANK = make(Kind.BLANK, "blank", difficulty=2, code="x = {?json?}.dumps({?data?})")


def run_with(*questions, **rules) -> ArcadeRun:
    return ArcadeRun(list(questions), random.Random(7), Rules(**rules))


def test_needs_questions():
    with pytest.raises(ValueError):
        ArcadeRun([])


def test_first_enemy_spawns_at_once_and_falls():
    run = run_with(TYPED)
    events = run.update(0.0)
    assert [event.kind for event in events] == ["spawned"]
    run.update(1.0)
    assert run.enemies[0].y == pytest.approx(22.0)


def test_typed_answer_destroys_and_scores():
    run = run_with(TYPED)
    run.update(0.0)
    hit = run.answer("  tokenize ")
    assert hit.destroyed and hit.points == 10 and run.score == 10
    assert run.enemies == [] and run.results == [("t.typed", True)]


def test_choice_by_number_or_text():
    run = run_with(CHOICE)
    run.update(0.0)
    number = run.enemies[0].choices.index("`Pratt`") + 1
    wrong = 2 if number == 1 else 1
    assert run.answer(str(wrong)) is None
    assert run.answer(str(number)).destroyed
    run.update(0.0)
    assert run.answer("Pratt").destroyed                                 # no backticks needed


def test_one_hit_per_blank():
    run = run_with(BLANK)
    run.update(0.0)
    first = run.answer("json")
    assert not first.destroyed and run.enemies[0].solved == {0: "json"}
    assert run.answer("data").destroyed
    assert run.score == 20 + 20


def test_miss_resets_the_combo_and_multiplier_grows():
    run = run_with(TYPED, combo_step=2)
    for _ in range(3):
        run.update(0.0)
        run.answer("tokenize")
    assert (run.combo, run.multiplier) == (3, 2)
    assert run.answer("wrong") is None
    assert (run.combo, run.multiplier, run.misses) == (0, 1, 1)


def test_landing_costs_a_life_and_ends_the_run():
    run = run_with(TYPED, lives=2)
    run.update(0.0)
    events = run.update(FIELD_HEIGHT / run.speed + 0.01)
    assert [e.kind for e in events][0] == "landed" and run.lives == 1
    run.update(FIELD_HEIGHT / run.speed + 0.01)
    assert run.over and run.results == [("t.typed", False), ("t.typed", False)]
    assert run.update(1.0) == [] and run.answer("tokenize") is None


def test_new_enemy_waits_until_the_last_one_has_entered():
    run = run_with(TYPED, CHOICE, spawn_interval=0.0)
    run.update(0.0)
    run.enemies[0].height = 100.0
    run.update((100.0 + GAP - 1) / run.speed)      # not quite in yet
    assert len(run.enemies) == 1
    run.update(2 / run.speed)
    assert len(run.enemies) == 2
    assert run.enemies[0].question is not run.enemies[1].question


def test_level_up_makes_it_faster():
    run = run_with(TYPED, kills_per_level=2)
    speed = run.speed
    for _ in range(2):
        run.update(0.0)
        hit = run.answer("tokenize")
    assert hit.level_up and run.level == 2 and run.speed > speed
    assert run.spawn_interval == 6.5


def test_lowest_enemy_is_answered_first():
    twin = make(Kind.TYPED, "twin", answers=("tokenize",))
    run = run_with(TYPED, twin, spawn_interval=0.0)
    run.update(0.0)
    run.update(GAP / run.speed + 0.01)
    low = run.target
    assert run.answer("tokenize").enemy is low
```

**AFTER:** `tests/test_arcade.py` contains exactly the block above.

**Explanation:** `spawn_interval=0.0` in some tests removes the timer from the picture, so only the room rule decides.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q tests\test_arcade.py`
**Expected:** `10 passed`.
**Actual:** Not run on your machine. The reference file passes all 10.

---

### IMPLEMENTATION STEP 15.3 — Add the `highscores` data to `Progress.__init__`

**Operation:** INSERT
**File:** `core/progress.py`
**Where:** `Progress.__init__`, immediately **AFTER** the `self.typing` line from Step 14.1.
**Source baseline:** `core/progress.py` after Step 14.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))
        self.typing: dict[str, dict] = dict(data.get("typing", {}))   # typing mode -> best and runs

    @classmethod
```

**Sources and API choice:** `data.get` with a list default, copied with `list()`.

**Original method and explanation:** No new API.

**Writing walkthrough:** One line. Each entry is a dict `{"score", "level", "date"}`, best first.

**CODE TO INSERT (entire code for this step):**

```python
        self.highscores: list[dict] = list(data.get("highscores", []))  # Arcade, best first
```

**AFTER (the exact resulting surrounding code):**

```python
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))
        self.typing: dict[str, dict] = dict(data.get("typing", {}))   # typing mode -> best and runs
        self.highscores: list[dict] = list(data.get("highscores", []))  # Arcade, best first

    @classmethod
```

**Explanation:** As in Step 14.1, an older file without the key loads fine.

**Verify:** After Step 15.6.
**Do not change:** The other fields.

---

### IMPLEMENTATION STEP 15.4 — Add `add_highscore`

**Operation:** INSERT
**File:** `core/progress.py`
**Where:** `class Progress`, immediately **AFTER** `record_typing` and **BEFORE** `def best_wpm`.
**Source baseline:** `core/progress.py` after Step 15.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
        earned = round(wpm * accuracy / 1000) + (10 if new_best else 0)
        self.xp += earned
        return earned, new_best

    def best_wpm(self, mode_key: str) -> float:
```

**Sources and API choice:** `list.sort` (stable), `del` with a slice, `enumerate(..., 1)`, `is`, `next(..., None)` (section 1).

**Original method and explanation:** See section 1.

**Writing walkthrough:** Build the new `entry` dict. Append it. Sort by score, descending, with a comment about stability. Delete everything after the tenth entry. Return the 1-based rank of `entry`, found by identity, or `None` if it was cut. The date is passed in (`"2026-12-10"`), like time in Chapter 11, so tests do not depend on today.

**CODE TO INSERT (entire code for this step):**

```python
    def add_highscore(self, score: int, level: int, date: str) -> int | None:
        """Keep the 10 best Arcade runs. Returns the new run's rank (1 = best) or None."""
        entry = {"score": score, "level": level, "date": date}
        self.highscores.append(entry)
        # sort() is stable: an older run with the same score stays ahead of the new one
        self.highscores.sort(key=lambda run: run["score"], reverse=True)
        del self.highscores[10:]
        return next((rank for rank, run in enumerate(self.highscores, 1) if run is entry), None)

```

**AFTER (the exact resulting surrounding code):**

```python
        earned = round(wpm * accuracy / 1000) + (10 if new_best else 0)
        self.xp += earned
        return earned, new_best

    def add_highscore(self, score: int, level: int, date: str) -> int | None:
        """Keep the 10 best Arcade runs. Returns the new run's rank (1 = best) or None."""
        entry = {"score": score, "level": level, "date": date}
        self.highscores.append(entry)
        # sort() is stable: an older run with the same score stays ahead of the new one
        self.highscores.sort(key=lambda run: run["score"], reverse=True)
        del self.highscores[10:]
        return next((rank for rank, run in enumerate(self.highscores, 1) if run is entry), None)

    def best_wpm(self, mode_key: str) -> float:
```

**Explanation:** `reverse=True` keeps the stability: the documentation states that with `reverse` the elements "are sorted as if each comparison were reversed", so equal elements keep their order.

**Verify:** After Step 15.6.
**Do not change:** `record_typing` and `best_wpm`.

---

### IMPLEMENTATION STEP 15.5 — Save the high scores

**Operation:** REPLACE
**File:** `core/progress.py`
**Where:** `Progress.save()`, the two lines that build `data` (from Step 14.3).
**Source baseline:** `core/progress.py` after Step 15.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing}
        try:
```

**Sources and API choice:** As in Step 14.3.

**Original method and explanation:** No new API.

**Writing walkthrough:** Add `"highscores": self.highscores` to the second line.

**CODE TO REPLACE WITH (entire code for this step):**

```python
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing, "highscores": self.highscores}
```

**AFTER (the exact resulting surrounding code):**

```python
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions,
                "typing": self.typing, "highscores": self.highscores}
        try:
```

**Explanation:** Without this step the high-score test in Step 15.6 fails on its last line.

**Verify:** After Step 15.6.
**Do not change:** The atomic write.

---

### IMPLEMENTATION STEP 15.6 — Test the high scores

**Operation:** INSERT
**File:** `tests/test_progress.py`
**Where:** The end of the file, after `test_typing_results_are_saved` (Step 14.4).
**Source baseline:** `tests/test_progress.py` after Step 14.4.

**BEFORE (exact original neighboring lines copied from source):**

```python
    assert again.best_wpm("time30") == 50.0 and again.typing["time30"]["runs"] == 2
    assert again.best_wpm("snippet") == 0.0 and again.xp == 18
```

**Sources and API choice:** `tmp_path`.

**Original method and explanation:** No new API.

**Writing walkthrough:** Add eleven runs with rising scores 10 … 110: each is a new best, rank 1. A run with 5 points does not make the top ten: `None`. A second run with 110 points is ranked **2**, behind the older 110. The list has 10 entries, the best one is still the old date. Save, load and compare.

**CODE TO INSERT (entire code for this step):**

```python


def test_highscores_keep_the_best_ten(tmp_path):
    progress = Progress.load(tmp_path / "progress.json")
    ranks = [progress.add_highscore(score, 1, "2026-12-10") for score in range(10, 120, 10)]
    assert ranks == [1] * 11                       # every run so far was a new best
    assert progress.add_highscore(5, 1, "2026-12-10") is None
    assert progress.add_highscore(110, 2, "2026-12-11") == 2   # a tie goes below the older run
    assert len(progress.highscores) == 10 and progress.highscores[0]["date"] == "2026-12-10"
    assert progress.save()
    assert Progress.load(progress.path).highscores == progress.highscores
```

**AFTER (the exact resulting surrounding code):**

```python
    assert again.best_wpm("time30") == 50.0 and again.typing["time30"]["runs"] == 2
    assert again.best_wpm("snippet") == 0.0 and again.xp == 18


def test_highscores_keep_the_best_ten(tmp_path):
    progress = Progress.load(tmp_path / "progress.json")
    ranks = [progress.add_highscore(score, 1, "2026-12-10") for score in range(10, 120, 10)]
    assert ranks == [1] * 11                       # every run so far was a new best
    assert progress.add_highscore(5, 1, "2026-12-10") is None
    assert progress.add_highscore(110, 2, "2026-12-11") == 2   # a tie goes below the older run
    assert len(progress.highscores) == 10 and progress.highscores[0]["date"] == "2026-12-10"
    assert progress.save()
    assert Progress.load(progress.path).highscores == progress.highscores
```

**Explanation:** The last line compares with `==` on purpose: after loading, the dicts are new objects, and only their contents can be equal.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `67 passed` (56 + 10 + 1).
**Actual:** Not run on your machine. The reference project at the end of this chapter gave `67 passed`.
**Do not change:** The other tests.

### 6. Expected behavior and debugging

- **`test_lowest_enemy_is_answered_first` fails:** the enemies are tried in list order (oldest first) instead of `sorted(..., reverse=True)`.
- **`test_choice_by_number_or_text` fails on `"Pratt"`:** the backticks are only removed from one side of the comparison.
- **`test_new_enemy_waits_...` fails with 2 enemies too early:** the room test uses `enemy.y >= GAP` and forgets the height.
- **A tie is ranked 1 instead of 2:** the new entry was inserted at the front, or the rank was found with `==`.

### 7. Checkpoint

- **Taught:** Designing a time-driven model with `update(dt)` and returned events; frozen rule objects for tests; `eq=False` and why `list.remove` needs it; properties for derived values; `max`/`next` with `default`; looping over a copy while removing; stable sorting and identity checks for ranks.
- **Implemented:** Not yet: Steps 15.1–15.6 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 67 tests.
- **Pending:** Chapter 16 draws the field with `QGraphicsScene`.
