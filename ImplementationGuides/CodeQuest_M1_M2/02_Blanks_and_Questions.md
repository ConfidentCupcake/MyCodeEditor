# CHAPTER 2: Blank templates and the content model

## LESSON 2: From `payload = {?json?}.dumps(...)` to Python objects

**Behavior:** A question's code can contain blanks written inline as `{?answer|alias?}`. The game must:

- split such code into the fixed parts and the accepted answers,
- show it with `____` where a blank is still open, and remember where each blank sits so the code view can draw a box there,
- fill the blanks back in, either with the solutions or with what the player typed, so the checker can compare whole programs.

Every question, explanation card, topic and track becomes an immutable Python object that the rest of the game passes around.

**Baseline:** Chapter 1 is done. `core/` contains only an empty `__init__.py`.

### 1. From the behavior to the API

"Find every `{?...?}` and what is inside it" is a pattern-matching job. In the Python documentation, that leads to the **`re`** module. The function that walks through *all* matches and also tells you *where* each one is is `finditer`. `findall` would give only the inner texts, without positions, and you need the positions to cut out the code between the blanks.

"Immutable record with named fields" leads to **`dataclasses`** with `frozen=True` (introduced in Chapter 1). "A fixed set of question kinds that are also strings" leads to **`enum.StrEnum`**. "Compute the parsed template once and keep it" leads to **`functools.cached_property`**.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Compile the blank pattern once | `re.compile(pattern, flags=0)` | Returns a `re.Pattern` | [re.compile](https://docs.python.org/3/library/re.html#re.compile) |
| Every match, with positions | `Pattern.finditer(string)` | Iterator of `re.Match` | [Pattern.finditer](https://docs.python.org/3/library/re.html#re.Pattern.finditer) |
| Text inside the braces | `Match.group(1)` | First capture group | [Match.group](https://docs.python.org/3/library/re.html#re.Match.group) |
| Where the match starts and ends | `Match.start()`, `Match.end()` | Indexes into the string | [Match.start](https://docs.python.org/3/library/re.html#re.Match.start) |
| Split `text|toPlainText` | `str.split("|")`, `str.strip()` | List of aliases without spaces | [str.split](https://docs.python.org/3/library/stdtypes.html#str.split), [str.strip](https://docs.python.org/3/library/stdtypes.html#str.strip) |
| Question kinds that compare equal to strings | `enum.StrEnum` | `Kind("blank") is Kind.BLANK` and `Kind.BLANK == "blank"` | [enum.StrEnum](https://docs.python.org/3/library/enum.html#enum.StrEnum), added in 3.11 |
| Parse the template lazily, once | `@functools.cached_property` | Computed on first access, then stored in the instance `__dict__` | [functools.cached_property](https://docs.python.org/3/library/functools.html#functools.cached_property) |

**Original declaration: `re.compile`**

```text
re.compile(pattern, flags=0)
```

**Documentation:** [re.compile](https://docs.python.org/3/library/re.html#re.compile).
**Use case:** The blank pattern is used for every question at load time. Compiling it once at module level keeps one `Pattern` object for all of them and gives it a name, `BLANK`, that tests and other modules can import.
**Parameters:** `pattern` is the regular expression as a string. Write it as a raw string `r"..."` so that backslashes reach `re` unchanged. `flags` stays `0`; no `IGNORECASE` or `MULTILINE` is needed.
**Return value / effects:** A `re.Pattern`. An invalid pattern raises `re.error` at import time, which is better than failing later in the middle of a game.
**Connections:** `BLANK.finditer(source)` in `parse()`.
**Our call:** `BLANK = re.compile(r"\{\?(.+?)\?\}")`.

How to read the pattern, piece by piece (see [Regular expression syntax](https://docs.python.org/3/library/re.html#regular-expression-syntax)):

| Piece | Meaning |
|---|---|
| `\{` | a literal `{`. Unescaped, `{` starts a repetition such as `{2,3}`. |
| `\?` | a literal `?`. Unescaped, `?` means "optional". |
| `(.+?)` | capture group 1: one or more characters, **non-greedy**. It stops at the first following `?}` instead of the last one. |
| `\?\}` | the literal closing `?}`. |

Without the `?` after `.+`, the line `{?json?}.dumps(self.editor.{?text?}())` would produce **one** match running from the first `{?` to the last `?}`.

**Original declaration: `re.Pattern.finditer` and the `Match` methods**

```text
Pattern.finditer(string[, pos[, endpos]])
Match.group([group1, ...])
Match.start([group])
Match.end([group])
```

**Documentation:** [Pattern.finditer](https://docs.python.org/3/library/re.html#re.Pattern.finditer), [re.finditer](https://docs.python.org/3/library/re.html#re.finditer), [Match.group](https://docs.python.org/3/library/re.html#re.Match.group), [Match.start](https://docs.python.org/3/library/re.html#re.Match.start).
**Use case:** `parse()` needs, for each blank, the text inside it (`group(1)`) and its position (`start()`, `end()`). The code between two blanks is `source[previous_end:this_start]`.
**Parameters:** `string` is the code. `pos` and `endpos` are not used, so the whole string is searched. `group(1)` selects capture group 1; `group()` or `group(0)` would be the whole `{?json?}`. `start()` and `end()` without an argument refer to the whole match.
**Return value / effects:** `finditer` returns a lazy iterator of `Match` objects, left to right, without overlaps. `end()` is exclusive, like a slice end.
**Connections:** The loop in `parse()` collects `parts` and `blanks` from the matches.
**Our call:** `for match in BLANK.finditer(source): ... match.start() ... match.group(1) ... match.end()`.

**Original declaration: `enum.StrEnum`**

```text
class enum.StrEnum
```

**Documentation:** [enum.StrEnum](https://docs.python.org/3/library/enum.html#enum.StrEnum). The page says "Added in version 3.11".
**Use case:** Topic files write `::: blank`. The parser turns the word into `Kind("blank")`, and an unknown word raises `ValueError`, which becomes a clear content error. The rest of the code compares with `question.kind is Kind.BLANK`, so a typo such as `Kind.BLNAK` fails loudly instead of silently never matching.
**Parameters:** Each member is `NAME = "value"`. Calling the class with a value, `Kind("blank")`, looks a member up.
**Return value / effects:** Members *are* `str` instances, so `Kind.BLANK == "blank"` is `True` and `question.kind.value` gives `"blank"` for display and counting.
**Connections:** `Question.kind`, the parser's `_question()` (Chapter 4), the checker's `match` statement (Chapter 3) and the lesson screen (Chapter 9).
**Our call:** `class Kind(StrEnum): TYPED = "typed"; ...`.

**Original declaration: `functools.cached_property`**

```text
@functools.cached_property(func)
```

**Documentation:** [functools.cached_property](https://docs.python.org/3/library/functools.html#functools.cached_property).
**Use case:** `question.template` is used on every keypress in a lesson (to redraw the code) and by the checker. Parsing it again each time would work but would be wasteful. `cached_property` parses on first access and stores the result.
**Parameters:** `func` is the decorated method. It receives only `self`.
**Return value / effects:** On first access it calls `func(self)` and writes the result into `self.__dict__["template"]`. Later accesses find it there and never call `func` again. The documentation notes that this needs an instance `__dict__`, so it does not work on classes with `__slots__` unless `__dict__` is included. A frozen dataclass without `slots=True` has a `__dict__`. And because `cached_property` writes into `__dict__` directly instead of using normal attribute assignment, the frozen check does not block it. The small example below shows both facts.
**Connections:** `Question.template` → `Template.blanks`, `Template.fill()`, `Template.display()`.
**Our call:** `@cached_property` above `def template(self) -> Template: return parse(self.code)`.

### 2. Writing the small example, from the first line

There are two examples: one for the regex and one for the data model.

**`playground/blank_split.py`.** Import `re`. Compile the pattern as explained above and store it in `BLANK`. Put the line from your Code Quest idea into `source`.

Now loop. Before the loop, `last = 0` marks where the not-yet-printed code begins. For each match, the code before the blank is `source[last:match.start()]`. Print it with `repr()` so the spaces are visible. The blank's content is `match.group(1)`; splitting it at `|` gives the list of accepted answers. `match.span()` is `(start, end)` together, printed only so you can see the positions. Then move `last` to `match.end()`, the first character after `?}`. After the loop, the rest `source[last:]` is the code after the last blank.

**`playground/frozen_question.py`.** Import `FrozenInstanceError` and `dataclass`, then `StrEnum` and `cached_property`. Define a two-member `Kind`. Define a frozen `Question` with an `id`, a `kind` and a `code`. Add a `cached_property` named `length` that prints a message, so you can *see* when it runs. Create one question using `Kind("blank")`, which is exactly how the parser will turn the word from the file into a member. Print `is` and `==` against the member and the plain string. Access `length` twice. Finally, try to assign `question.id` inside `try`/`except FrozenInstanceError`.

### 3. Complete small runnable examples

`playground/blank_split.py`:

```python
import re

BLANK = re.compile(r"\{\?(.+?)\?\}")
source = "payload = {?json?}.dumps(self.editor.{?text|toPlainText?}())"

last = 0
for match in BLANK.finditer(source):
    print("code :", repr(source[last:match.start()]))
    print("blank:", match.group(1).split("|"), "at", match.span())
    last = match.end()
print("code :", repr(source[last:]))
```

`playground/frozen_question.py`:

```python
from dataclasses import FrozenInstanceError, dataclass
from enum import StrEnum
from functools import cached_property


class Kind(StrEnum):
    TYPED = "typed"
    BLANK = "blank"


@dataclass(frozen=True)
class Question:
    id: str
    kind: Kind
    code: str = ""

    @cached_property
    def length(self) -> int:
        print("  (computing length)")
        return len(self.code)


question = Question("demo.q1", Kind("blank"), "x = 1")
print(question.kind is Kind.BLANK, question.kind == "blank")
print(question.length)
print(question.length)
try:
    question.id = "other"
except FrozenInstanceError as exc:
    print("frozen:", exc)
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\blank_split.py
```

```powershell
.\.venv\Scripts\python.exe playground\frozen_question.py
```

**Expected (and actual, run on 2026-12-09 with Python 3.14.10):**

```text
code : 'payload = '
blank: ['json'] at (10, 18)
code : '.dumps(self.editor.'
blank: ['text', 'toPlainText'] at (37, 57)
code : '())'
```

```text
True True
  (computing length)
5
5
frozen: cannot assign to field 'id'
```

`(computing length)` appears **once**: the second access used the cached value. The assignment to `id` was refused, but the cache could still be written.

**Trace:** `finditer` finds `{?json?}` at 10..18. The code before it is `source[0:10]`. `last` becomes 18. The next match starts at 37, so `source[18:37]` is `.dumps(self.editor.`. After the loop, `source[57:]` is `())`. There are always **one more code part than blanks**; that invariant is what `Template.fill()` relies on.

### 4. Applying the examples to the project

| Example | Project | Change |
|---|---|---|
| `print(...)` of parts and blanks | `parse()` returns a `Template(parts, blanks)` | Collect into lists, then freeze them as tuples |
| `match.group(1).split("|")` | the same, plus `.strip()` per alias | Content authors may write `{?text | toPlainText?}` with spaces |
| — | `Template.fill(given)` | Rebuilds the code: given answers where present, solutions elsewhere |
| — | `Template.display(solved)` | `____` for open blanks, plus `(start, end)` offsets of every blank in the *displayed* text |
| `Question` with 3 fields | `Question` with 14 fields, `Card`, `Topic`, `Track` | All frozen |
| `cached_property length` | `cached_property template` | Calls `parse(self.code)` |

Why does `display()` compute its own offsets instead of reusing the regex positions? The displayed text is different from the source: `{?json?}` (8 characters) becomes `____` (4) or `json` (4). Every later blank moves. `display()` measures `len(text)` while it builds the string, so each span is exact for the text the code view really shows.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 2.1 | CREATE | `core/blanks.py` | `BLANK`, `Template`, `parse` | Blank syntax | new |
| 2.2 | CREATE | `core/question.py` | `Kind`, `Question`, `Card`, `Topic`, `Track` | Content model, uses 2.1 | new |
| 2.3 | CREATE | `tests/test_blanks.py` | 4 tests | Proves 2.1 | new |

**Source baseline:** Chapter 1 files only.

---

### IMPLEMENTATION STEP 2.1 — Create `core/blanks.py`

**Operation:** CREATE
**File:** `core/blanks.py`
**Where:** New file in `core/`.
**Why:** Blank and line questions store their code with `{?...?}` blanks. The checker, the parser's validation and the code view all need the split form.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── __init__.py
    └── blanks.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `re.compile`, `Pattern.finditer`, `Match.start/end/group`, `str.split`, `str.strip` and `@dataclass(frozen=True)`, all explained in section 1 and Chapter 1. A `dict[int, str]` maps a blank number to an answer, which is the natural shape for "the player has solved blanks 0 and 2 so far".

**Original method and explanation:** No further new APIs. `"".join(list_of_strings)` ([str.join](https://docs.python.org/3/library/stdtypes.html#str.join)) glues the pieces together; it is faster and clearer than repeated `+=` on a string.

**Writing walkthrough:** Start with the module docstring. It documents the blank syntax with the real example and says why `{?` is safe: `?` is not a Python operator, so `{?` cannot appear in valid Python code outside a string literal. Then `import re` and `from dataclasses import dataclass`.

Write `BLANK` next, at module level, so tests and other modules can import it.

Now the `Template` dataclass. It has two fields, both tuples, so the frozen object really is immutable (a list inside a frozen dataclass could still be changed). `parts` holds the code around the blanks and has `len(blanks) + 1` elements. `blanks` holds one tuple of aliases per blank, with the solution first.

Write `fill()` first, because it is the simpler method. Its parameter defaults to `None`, never to `{}`. A mutable default is created once and shared by every call. Replace `None` with an empty dict on the first line. Start the output with `parts[0]`. Then for each blank append the given answer or, if this blank has none, `aliases[0]`, followed by the code part after it, `parts[index + 1]`. Return the joined string.

`display()` has the same shape, but it builds `text` step by step, because it needs `len(text)` *before* adding each blank. The open-blank marker is `"____"`: four underscores, wide enough to see and short enough not to shift the code much. Append `(len(text), len(text) + len(shown))` to `spans`, then extend `text`. Return both.

Last, `parse()`. Start three accumulators: `parts`, `blanks` and `last = 0`. The loop body is the small example's loop, but it appends instead of printing, and it strips every alias. After the loop, append the final code part and return the frozen `Template` with both lists converted to tuples.

**CODE TO ADD (complete new file):**

```python
"""Code templates with blanks.

A blank is written inline as {?answer|alias?}, for example:

    payload = {?json?}.dumps(self.editor.{?text|toPlainText?}())

The first alias is the solution. "{?" never occurs in valid Python, so a blank
cannot be confused with a dict, a set, an f-string brace or a dunder name.
"""
import re
from dataclasses import dataclass

BLANK = re.compile(r"\{\?(.+?)\?\}")


@dataclass(frozen=True)
class Template:
    parts: tuple[str, ...]               # code around the blanks: len(blanks) + 1 pieces
    blanks: tuple[tuple[str, ...], ...]  # accepted answers per blank; the first is the solution

    def fill(self, given: dict[int, str] | None = None) -> str:
        """The code with every blank filled: given answers where present, else the solution."""
        given = given or {}
        out = [self.parts[0]]
        for index, aliases in enumerate(self.blanks):
            out += [given.get(index, aliases[0]), self.parts[index + 1]]
        return "".join(out)

    def display(self, solved: dict[int, str] | None = None) -> tuple[str, list[tuple[int, int]]]:
        """Text for the screen, plus (start, end) character offsets of every blank."""
        solved = solved or {}
        text, spans = self.parts[0], []
        for index in range(len(self.blanks)):
            shown = solved.get(index, "____")
            spans.append((len(text), len(text) + len(shown)))
            text += shown + self.parts[index + 1]
        return text, spans


def parse(source: str) -> Template:
    """Split source at every {?...?} into the code parts and the accepted answers."""
    parts, blanks, last = [], [], 0
    for match in BLANK.finditer(source):
        parts.append(source[last:match.start()])
        blanks.append(tuple(alias.strip() for alias in match.group(1).split("|")))
        last = match.end()
    parts.append(source[last:])
    return Template(tuple(parts), tuple(blanks))
```

**AFTER:** `core/blanks.py` contains exactly the block above.

**Explanation:** `enumerate(self.blanks)` gives the blank number and its aliases together ([enumerate](https://docs.python.org/3/library/functions.html#enumerate)). Code without blanks gives `parts == (source,)` and `blanks == ()`. Then `fill()` returns the code unchanged and `display()` returns it with no spans. Example cards and output questions use exactly that.

**Verify:** `.\.venv\Scripts\python.exe -c "from core.blanks import parse; t = parse('a = {?json?}.x({?b|c?})'); print(t.blanks, t.fill({1: 'c'}), t.display({0: 'json'}))"`
**Expected:** `(('json',), ('b', 'c')) a = json.x(c) ('a = json.x(____)', [(4, 8), (11, 15)])`
**Actual:** Not run on your machine. The reference file is identical, and the four tests of Step 2.3 passed there.
**Common failure:** `blanks` contains one huge entry. The pattern lacks the non-greedy `?` in `(.+?)`.

---

### IMPLEMENTATION STEP 2.2 — Create `core/question.py`

**Operation:** CREATE
**File:** `core/question.py`
**Where:** New file in `core/`.
**Why:** Every other module speaks in these types. The parser (Chapter 4) creates them, the checker (Chapter 3) reads them, and the screens (Chapter 9) display them.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── blanks.py
    └── question.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `StrEnum` and `cached_property` as explained in section 1. `@property` ([property](https://docs.python.org/3/library/functions.html#property)) is used for `steps` and `Topic.questions`. They are cheap to compute, and computing them every time keeps the object free of duplicated state. `pathlib.Path` is the type of `Topic.path`, used in error messages.

**Original method and explanation:** `Question | None` in an annotation is the [union type](https://docs.python.org/3/library/stdtypes.html#types-union) syntax (Python 3.10+). A dataclass field with a default must come after every field without one. That is why `id`, `kind`, `topic` and `track` come first.

**Writing walkthrough:** Begin with the docstring, which states the rule "no Qt". Import `dataclass`, `StrEnum`, `cached_property` and `Path`, then `Template` and `parse` from your new `core.blanks`.

Write `Kind` first, because `Question` uses it. M1 has five kinds; give each a comment that says what the player does.

Now `Question`. Order the fields as "required first, optional after". `id` is `"<topic id>.<local id>"`, for example `python.json.dumps`. Progress is stored under this id, so it must never change once players have data. Then `kind`, `topic` and `track`, which every question needs. The rest have defaults: `difficulty=1`, Markdown `prompt` and `explanation`, `answers` (typed and output), `code`, `choices` (correct one first, which the parser guarantees), `docs` (links), `ignore_case`, `fragment` (code that is not a complete Python program, so the checker must not use `ast.parse`) and `line` (where the question starts in its file, for error messages). Every sequence is a **tuple** with `()` as default. A tuple default is immutable, so it is safe; a list default is refused by `dataclass`.

Add the cached `template` and the `steps` property. A blank or line question needs one answer per blank; every other kind needs one answer.

`Card` is one screen of a lesson: `"explain"` (Markdown), `"example"` (code) or `"question"` (with `question` set). `Topic` holds the ordered cards plus metadata. Its `questions` property filters the question cards and is used for counting and validation. `Track` is one column of the track list with its display `order`.

**CODE TO ADD (complete new file):**

```python
"""The content model: questions, lesson cards, topics and tracks. Pure data, no Qt."""
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path

from core.blanks import Template, parse


class Kind(StrEnum):
    TYPED = "typed"      # type a short answer
    CHOICE = "choice"    # pick one of several answers
    BLANK = "blank"      # fill the {?...?} blanks in a code snippet
    LINE = "line"        # type one missing line of a code snippet
    OUTPUT = "output"    # predict what a snippet prints


@dataclass(frozen=True)
class Question:
    id: str                         # "<topic id>.<local id>", stable forever
    kind: Kind
    topic: str
    track: str
    difficulty: int = 1             # 1 easy .. 3 hard
    prompt: str = ""                # Markdown
    explanation: str = ""           # Markdown, shown after answering
    answers: tuple[str, ...] = ()   # typed / output
    code: str = ""                  # snippet; blank and line questions contain {?...?}
    choices: tuple[str, ...] = ()   # the first one is the correct one
    docs: tuple[str, ...] = ()      # documentation links
    ignore_case: bool = False
    fragment: bool = False          # the code is not a complete Python program
    line: int = 0                   # line in the topic file, for error messages

    @cached_property
    def template(self) -> Template:
        return parse(self.code)

    @property
    def steps(self) -> int:
        """How many answers the question needs: one per blank, otherwise one."""
        if self.kind in (Kind.BLANK, Kind.LINE):
            return len(self.template.blanks)
        return 1


@dataclass(frozen=True)
class Card:
    kind: str                       # "explain", "example" or "question"
    text: str = ""                  # Markdown (explain) or code (example)
    question: Question | None = None


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    track: str
    requires: tuple[str, ...]
    cards: tuple[Card, ...]
    path: Path

    @property
    def questions(self) -> tuple[Question, ...]:
        return tuple(card.question for card in self.cards if card.question is not None)


@dataclass(frozen=True)
class Track:
    id: str
    title: str
    order: int
```

**AFTER:** `core/question.py` contains exactly the block above.

**Explanation:** A *line* question is a blank question whose single blank is a whole line, for example `{?clean = name.strip()?}`. Sharing the representation means the checker and the code view need no extra code for it. The parser (Chapter 4) only checks that a line question has exactly one blank.

**Verify:** `.\.venv\Scripts\python.exe -c "from core.question import Kind, Question; q = Question('t.q', Kind('blank'), 't', 'python', code='x = {?1?} + {?2?}'); print(q.steps, q.template.fill())"`
**Expected:** `2 x = 1 + 2`
**Actual:** Not run on your machine. The reference file is identical. The checker and parser tests of Chapters 3 and 4 use these classes and passed there.
**Common failure:** `TypeError: non-default argument 'topic' follows default argument`. A field without a default was placed after one with a default.

---

### IMPLEMENTATION STEP 2.3 — Create `tests/test_blanks.py`

**Operation:** CREATE
**File:** `tests/test_blanks.py`
**Where:** New file in `tests/`.
**Why:** `parse`, `fill` and `display` are the foundation of blank questions. These tests fail immediately if an offset is off by one.

**BEFORE (original source):** File does not exist. `tests/` is empty.

**Sources and API choice:** pytest collects functions whose names start with `test_` from files named `test_*.py` and reports failed `assert` statements with both values ([Get started](https://docs.pytest.org/en/stable/getting-started.html)). Nothing has to be imported from pytest for that.

**Original method and explanation:** A pytest test is a plain function. `assert a == b` is rewritten by pytest so that a failure shows both sides.

**Writing walkthrough:** Import only `parse`. Define the shared `SOURCE` once at module level. It is the line from your original idea, so the tests document the real use case.

The first test checks the split: the three parts and the two alias tuples. The second checks `fill()` twice: with no answers (every solution) and with the alias for blank 1. The third checks `display()`. Blank 0 is solved as `json`, and blank 1 is still open. The test then uses the returned spans to slice the text. If an offset were wrong, the slices would not be exactly `"json"` and `"____"`. The fourth test guards the promise from the docstring: a dict literal and a dunder method contain no blanks.

**CODE TO ADD (complete new file):**

```python
from core.blanks import parse

SOURCE = "payload = {?json?}.dumps(self.editor.{?text|toPlainText?}())"


def test_parse_splits_code_and_answers():
    template = parse(SOURCE)
    assert template.parts == ("payload = ", ".dumps(self.editor.", "())")
    assert template.blanks == (("json",), ("text", "toPlainText"))


def test_fill_uses_solutions_and_given_answers():
    template = parse(SOURCE)
    assert template.fill() == "payload = json.dumps(self.editor.text())"
    assert template.fill({1: "toPlainText"}) == "payload = json.dumps(self.editor.toPlainText())"


def test_display_marks_every_blank():
    text, spans = parse(SOURCE).display({0: "json"})
    assert text == "payload = json.dumps(self.editor.____())"
    assert [text[start:end] for start, end in spans] == ["json", "____"]


def test_dict_and_dunder_are_not_blanks():
    template = parse("x = {'a': 1}\ndef __init__(self): pass")
    assert template.blanks == ()
```

**AFTER:** `tests/test_blanks.py` contains exactly the block above.

**Explanation:** The original example's code is `self.renderer(self.editor.text())`. The test uses a shorter variant; Chapter 6's content file uses the full line.

**Verify:** `.\.venv\Scripts\python.exe -m pytest tests\test_blanks.py -v`
**Expected:** `4 passed`
**Actual:** Not run on your machine. In the reference build: 4 passed (part of the full run of 30 on 2026-12-09).
**Common failure:** `ModuleNotFoundError: No module named 'core'`. pytest did not read `pyproject.toml`; see Chapter 1, Step 1.3.

### 6. Expected behavior and debugging

- `pytest -v` lists four `PASSED` lines for `test_blanks.py`.
- If `test_display_marks_every_blank` fails with `['json', '___(']`, a span was computed *after* extending `text`. Compute it first.
- To inspect a template interactively: `.\.venv\Scripts\python.exe -c "from core.blanks import parse; print(parse(open('x.py').read()))"`.

### 7. Checkpoint

- **Taught:** `re.compile`, `finditer`, `Match.group/start/end`, non-greedy groups, frozen dataclasses with tuple fields, `StrEnum`, `cached_property` on frozen dataclasses, and pytest's plain `assert` tests.
- **Implemented:** Not yet: Steps 2.1–2.3 are ready to apply.
- **Verified:** Both small examples ran with the shown output on 2026-12-09. The project files passed in the reference build only.
- **Pending:** Chapter 3 decides whether an answer is right.
