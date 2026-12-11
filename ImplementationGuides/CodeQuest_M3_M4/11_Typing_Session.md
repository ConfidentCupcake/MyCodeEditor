# CHAPTER 11: One typing run and its statistics

## LESSON 11: A Qt-free model of typing

**Behavior:** Typing mode needs one object that knows, for a target text:

- which characters you typed and whether each one is **correct**, **wrong** or still **untyped**;
- that **Enter** after a line types the next line's indentation for you (auto-indent), and that **Backspace** removes that indentation together with the newline, in one step;
- that **Ctrl+Backspace** deletes the previous word;
- when the run **started** (first key) and **finished** (last character, or the time limit);
- the numbers on the results screen: **WPM** (correct characters you typed yourself ÷ 5 per minute), **raw WPM** (every keystroke), **accuracy** (keystrokes without mistakes, even if you fixed them later) and **consistency** (how even your pace was);
- once a second, a **sample** of the keystroke and error counts, for the chart in Chapter 14.

None of this needs a window. It is a class in `core/` that receives characters and timestamps and can be tested with plain pytest. The widget in Chapter 13 only forwards keys to it.

**Baseline:** M1 and M2 are finished: Chapters 1–10 of the first guide, 30 tests pass.

### 1. From the behavior to the API

Translate each requirement into a Python topic:

- "Remember a few values per run, with sensible defaults" → a **dataclass**. Mutable defaults (lists, sets) need **`field(default_factory=...)`**. Search *dataclasses mutable default*.
- "Three named states that are also small numbers" → **`enum.IntEnum`**.
- "Count mistakes per position without checking whether the key exists" → **`collections.Counter`**.
- "Average and spread of the keystrokes per second" → the **`statistics`** module: `mean` and `pstdev`.
- "Each sample minus the previous one" → **`itertools.pairwise`**, which yields neighbouring pairs.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| A record with defaults | `@dataclass`, `field(default_factory=list)` | A new list per instance | [dataclasses.field](https://docs.python.org/3/library/dataclasses.html#dataclasses.field) |
| Three states | `class CharState(IntEnum)` | Members are also ints | [enum.IntEnum](https://docs.python.org/3/library/enum.html#enum.IntEnum) |
| Mistakes per index | `Counter()`, `counter[key] += 1` | Missing keys count as 0 | [collections.Counter](https://docs.python.org/3/library/collections.html#collections.Counter) |
| Average | `statistics.mean(data)` | Arithmetic mean | [statistics.mean](https://docs.python.org/3/library/statistics.html#statistics.mean) |
| Spread | `statistics.pstdev(data)` | Population standard deviation | [statistics.pstdev](https://docs.python.org/3/library/statistics.html#statistics.pstdev) |
| Neighbouring pairs | `itertools.pairwise(iterable)` | `(s0, s1), (s1, s2), …` | [itertools.pairwise](https://docs.python.org/3/library/itertools.html#itertools.pairwise) |

**Original declaration: `field`**

```text
dataclasses.field(*, default=MISSING, default_factory=MISSING, init=True, repr=True, hash=None,
                  compare=True, metadata=None, kw_only=MISSING, doc=None)
```

**Documentation:** [dataclasses.field](https://docs.python.org/3/library/dataclasses.html#dataclasses.field). Its own example is `mylist: list[int] = field(default_factory=list)`.
**Use case:** `typed`, `auto`, `error_at` and `samples` are containers that must not be shared between sessions.
**Parameters:** Only `default_factory` is used. It is a zero-argument callable (`list`, `set`, `Counter`) that the generated `__init__` calls once per new instance. `default` is for immutable values such as `True` or `None`, and the plain `= None` syntax already covers that.
**Why not `typed: list[str] = []`:** a dataclass refuses it with `ValueError: mutable default <class 'list'> for field typed is not allowed: use default_factory`. Without that check, all instances would share one list.

**Original declarations: `Counter`, `mean`, `pstdev`, `pairwise`**

```text
class collections.Counter(**kwargs)
statistics.mean(data)
statistics.pstdev(data, mu=None)
itertools.pairwise(iterable)
```

**Documentation:** [Counter](https://docs.python.org/3/library/collections.html#collections.Counter): "A Counter is a dict subclass for counting hashable objects." [pstdev](https://docs.python.org/3/library/statistics.html#statistics.pstdev) returns "the population standard deviation". [pairwise](https://docs.python.org/3/library/itertools.html#itertools.pairwise): "Return successive overlapping pairs taken from the input iterable."
**Use case and parameters:**
- `error_at[self.pos] += 1`: a `Counter` returns 0 for a missing key, so this line works the first time a position is mistyped. A plain `dict` would raise `KeyError`.
- `mean(counts)` and `pstdev(counts)` take a list of numbers. `mu` is not needed (pstdev computes the mean itself).
- `pairwise(self.samples)` yields `(sample_0, sample_1), (sample_1, sample_2), …`. "The number of 2-tuples in the output iterator will be one fewer than the number of inputs." It exists since Python 3.10, and `pyproject.toml` requires 3.11.

**How consistency is computed.** Consistency is `100 × (1 − pstdev / mean)` of the keystrokes in each one-second interval. `pstdev / mean` is the *coefficient of variation*: 0 for a perfectly even pace. A pace of 6, 4 and 7 keys per second gives mean 5.67, pstdev 1.25 and 78 % consistency; the small example prints exactly that. With fewer than two intervals there is nothing to compare, so the result is 100.

**Why "÷ 5":** typing tests count a "word" as 5 characters, so code with long identifiers and short keywords is comparable with prose. The value is a convention, not a library rule.

### 2. Writing the small example, from the first line

`playground/wpm_demo.py` shows the three calculations before they disappear into a class.

Import `Counter`, `pairwise`, `mean` and `pstdev`. Write a list of four samples, `(seconds, keystrokes so far)`. Build `per_second` with a list comprehension over `pairwise(samples)`: unpack each pair as `(_, a), (_, b)`, because only the counts matter, and subtract. Print the list, its mean and pstdev rounded, and the consistency formula.

Then compute WPM for 20 correct characters in 4 seconds: `20 / 5 / (4 / 60)` = 60.

Finally create an empty `Counter`, increase it for positions 3, 7 and 3 in a loop without any `if key in ...` check, and print it and `most_common(1)`.

### 3. Complete small runnable example

`playground/wpm_demo.py`:

```python
from collections import Counter
from itertools import pairwise
from statistics import mean, pstdev

# (seconds since the first key, keystrokes so far) once per second
samples = [(1.0, 5), (2.0, 11), (3.0, 15), (4.0, 22)]
per_second = [b - a for (_, a), (_, b) in pairwise(samples)]
print("keystrokes per second:", per_second)
print("mean", round(mean(per_second), 2), "pstdev", round(pstdev(per_second), 2))
print("consistency", round(100 * (1 - pstdev(per_second) / mean(per_second)), 1), "%")

correct_chars, seconds = 20, 4.0
print("wpm", correct_chars / 5 / (seconds / 60))

mistakes = Counter()
for index in (3, 7, 3):
    mistakes[index] += 1          # a missing key counts as 0, no KeyError
print(mistakes, mistakes.most_common(1))
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\wpm_demo.py
```

**Expected (and actual, 2026-12-10):**

```text
keystrokes per second: [6, 4, 7]
mean 5.67 pstdev 1.25
consistency 78.0 %
wpm 60.0
Counter({3: 2, 7: 1}) [(3, 2)]
```

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Loose variables | `TypingSession` dataclass | All state of one run in one object |
| `samples` of 2 values | `(seconds, keystrokes, errors)` | The chart also marks seconds with mistakes |
| WPM from fixed numbers | `wpm(now)`, `raw_wpm(now)` | Time comes from `started`/`finished`; `now` is passed in |
| — | `type_char`, `backspace`, `delete_word`, `finish` | The editing rules |
| — | `CharState` per index | The widget colours each character from it |

**Why `now` is a parameter.** The session never reads a clock itself. The caller passes the time: `time.monotonic()` in the game, any number in a test. This makes every test exact and fast, because nothing has to wait for real seconds. Chapter 14 uses the same idea with a fake clock for the UI tests.

**The auto-indent rule.** When the typed character is a correct `"\n"`, the following spaces of the target are appended at once and their indexes go into `self.auto`. They count as correct characters on screen, but `correct_chars()` skips them, so they don't inflate WPM. `backspace()` first removes every auto-filled space before the caret, then one more character: the newline. One Backspace undoes one Enter.

**The end of a run.** `done` is true once `finished` is set. That happens in two ways: `type_char` reaches the end of the text, or the screen calls `finish(now)` when the time limit is reached. `finish` adds a final sample unless a sample for that exact moment already exists, so a time run has exactly one sample per second.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 11.1 | CREATE | `core/typing_session.py` | `CharState`, `TypingSession` | The model of a typing run | new |
| 11.2 | CREATE | `tests/test_typing_session.py` | 7 tests | Lock the rules down | new |

**Source baseline:** The project after Chapter 10 of the M1 + M2 guide.

---

### IMPLEMENTATION STEP 11.1 — Create `core/typing_session.py`

**Operation:** CREATE
**File:** `core/typing_session.py`
**Where:** New file in `core/`.
**Why:** Typing mode's rules and statistics, without Qt.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── score.py
    └── typing_session.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. `IntEnum` instead of `Enum`, so a state can be used where a number is expected (for example as an index into a colour table), and it prints its name in test failures.

**Original method and explanation:** All APIs are explained in section 1. The `@property` decorator was used in Chapter 2 (`Question.steps`).

**Writing walkthrough:**

Start with the docstring and the imports: `Counter`, `dataclass` and `field`, `IntEnum`, `pairwise`, and `mean` and `pstdev`.

Define `CharState(IntEnum)` with `UNTYPED = 0`, `CORRECT = 1` and `WRONG = 2`.

Define the dataclass `TypingSession`. The first field, `target`, has no default, because every session needs a text. Then `auto_indent: bool = True`. Then the containers, each with `field(default_factory=...)`: `typed` (a list of characters), `auto` (a set of indexes), `error_at` (a `Counter`). Then the counters `keystrokes` and `errors`, the optional floats `started` and `finished`, and `samples`. Comment each field with its meaning; the comments are the documentation of the model.

Add two properties. `pos` is `len(self.typed)`: the caret is always after the last typed character. `done` is `self.finished is not None`.

Write `type_char(char, now)`. Return at once if the run is done or the caret is already at the end. Set `started` on the first character. Read the expected character, count the keystroke, and if it differs count an error and increase `error_at[self.pos]` **before** appending, while `pos` still points at the mistyped place. Append. If the character was a correct newline and auto-indent is on, append spaces while the target has spaces and record their indexes in `auto`. If the caret reached the end, call `finish(now)`.

Write `backspace()`. Return if done. Pop auto-filled spaces in a `while` loop as long as the previous index is in `auto`, discarding it from the set each time. Then pop one more character if there is one.

Write `delete_word()` on top of `backspace()`. First remove trailing spaces, then remove characters until the previous one is whitespace. Using `backspace()` keeps the auto-indent rule in one place.

Write `finish(now)`. Only the first call counts. Set `finished`, then add a sample unless the last sample has the same elapsed time.

Write `state(index)`: `UNTYPED` at or after `pos`, otherwise `CORRECT` or `WRONG` by comparing typed and target.

Write `sample(now)`. It appends `(now - started, keystrokes, errors)`, but only after the run started.

Write the timing helpers. `elapsed(now)` is 0 before the start and otherwise uses `finished` when set, else `now`. `_minutes(now)` converts to minutes and never returns 0, so the WPM division is safe.

Write the statistics: `correct_chars()` (skipping `auto` indexes), `wpm`, `raw_wpm`, `accuracy` (100 with no keystrokes) and `consistency` with `pairwise`, as in the small example.

**CODE TO ADD (complete new file):**

```python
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
```

**AFTER:** `core/typing_session.py` contains exactly the block above.

**Explanation:** `accuracy()` uses `errors`, which is never decreased. A mistake that you fixed with Backspace still lowers accuracy, while WPM only counts characters that are correct at the end. That is the usual split between the two numbers.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -c "from core.typing_session import TypingSession as T; s = T('ab'); s.type_char('a', 0); s.type_char('b', 1.2); print(s.done, s.wpm(9), s.accuracy())"
```

**Expected:** `True 20.0 100.0` (2 correct characters = 0.4 words in 1.2 s = 0.02 minutes; `now` = 9 is ignored because the run is finished).
**Actual:** Not run on your machine. The reference build prints `True 20.0 100.0`.

---

### IMPLEMENTATION STEP 11.2 — Create `tests/test_typing_session.py`

**Operation:** CREATE
**File:** `tests/test_typing_session.py`
**Where:** New file in `tests/`.
**Why:** Every rule from the behavior list becomes one test.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_progress.py
    └── test_typing_session.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `pytest.approx` ([pytest.approx](https://docs.pytest.org/en/stable/reference/reference.html#pytest-approx)) for float comparisons, as in M1.

**Original method and explanation:** No new API.

**Writing walkthrough:** Start with a helper `type_text(session, text, start, step)` that types each character at increasing times and returns the next time. Every test uses it, so each test reads like a sentence. Then write one test per rule:

1. correct, wrong and untyped states, plus `error_at`;
2. the run finishes at the end, and later keys are ignored;
3. auto-indent fills four spaces, and one Backspace removes them together with the newline;
4. auto-indented spaces do not count for WPM; the expected value is written as the formula, not as a magic number;
5. `delete_word` removes the space and the word;
6. a fixed mistake still lowers accuracy: 2 of 3 keystrokes were right;
7. consistency is 100 with one interval, the formula with two, and `finish` sets `done`.

**CODE TO ADD (complete new file):**

```python
import pytest

from core.typing_session import CharState, TypingSession


def type_text(session: TypingSession, text: str, start: float = 0.0, step: float = 0.1) -> float:
    now = start
    for char in text:
        session.type_char(char, now)
        now += step
    return now


def test_correct_and_wrong_characters():
    session = TypingSession("abc")
    type_text(session, "ax")
    assert [session.state(i) for i in range(3)] == [CharState.CORRECT, CharState.WRONG, CharState.UNTYPED]
    assert session.errors == 1 and session.error_at[1] == 1


def test_finishes_at_the_end_of_the_text():
    session = TypingSession("ab")
    type_text(session, "ab", start=10.0, step=0.5)
    assert session.done and session.started == 10.0 and session.finished == 10.5
    session.type_char("x", 11.0)          # ignored after the end
    assert session.pos == 2


def test_auto_indent_fills_spaces_and_backspace_removes_them_with_the_newline():
    session = TypingSession("if x:\n    y\n")
    type_text(session, "if x:\n")
    assert session.pos == 10 and session.auto == {6, 7, 8, 9}
    session.backspace()
    assert session.pos == 5 and not session.auto


def test_auto_indent_is_not_counted_as_typed_by_you():
    session = TypingSession("a\n    b")
    type_text(session, "a\nb", step=1.0)   # 3 keystrokes in 2 seconds
    assert session.correct_chars() == 3
    assert session.wpm(0) == pytest.approx(3 / 5 / (2 / 60))


def test_delete_word():
    session = TypingSession("self.name = value")
    type_text(session, "self.name = ")
    session.delete_word()
    assert "".join(session.typed) == "self.name "
    session.delete_word()
    assert "".join(session.typed) == ""


def test_accuracy_counts_fixed_mistakes():
    session = TypingSession("ab")
    type_text(session, "x")
    session.backspace()
    type_text(session, "ab")
    assert session.accuracy() == pytest.approx(100 * 2 / 3)


def test_finish_by_time_and_consistency():
    session = TypingSession("a" * 100)
    type_text(session, "a" * 10)
    for second, strokes in enumerate((5, 10)):
        session.samples.append((second + 1.0, strokes, 0))
    assert session.consistency() == 100.0     # only one interval: not enough data
    session.samples.append((3.0, 20, 0))      # 5, then 10 keystrokes per second
    assert session.consistency() == pytest.approx(100 * (1 - 2.5 / 7.5))
    session.finish(30.0)
    assert session.done and session.elapsed(99.0) == 30.0
```

**AFTER:** `tests/test_typing_session.py` contains exactly the block above.

**Explanation:** In test 7 the samples are appended by hand. That checks the formula independently of `sample()`, which the UI test in Chapter 14 covers.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `37 passed` (30 + 7).
**Actual:** Not run on your machine. In the reference build, the project at the end of this chapter gave `37 passed`.

### 6. Expected behavior and debugging

- If test 3 fails with `pos == 6`, the auto-indent loop is missing or checks `self.done` instead of `self.pos < len(self.target)`. `done` only becomes true in `finish()`.
- If test 6 gives 100, `errors` is decreased somewhere, or `backspace()` changes `keystrokes`.
- Print a session while debugging: the dataclass `__repr__` shows every field.

### 7. Checkpoint

- **Taught:** dataclass fields with `default_factory`, `IntEnum`, `Counter`, `statistics.mean`/`pstdev`, `itertools.pairwise`, passing time in instead of reading a clock, and the WPM, raw WPM, accuracy and consistency definitions.
- **Implemented:** Not yet: Steps 11.1–11.2 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build passed 37 tests at this stage.
- **Pending:** Chapter 12 gives the session real code to type.
