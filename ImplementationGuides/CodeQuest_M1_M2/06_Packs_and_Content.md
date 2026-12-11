# CHAPTER 6: Pack loader, validator and the 40 core questions

## LESSON 6: Many files, one question bank, and broken files that never stop the game

**Behavior:**
 
- A *pack* is a folder with a `pack.toml` (its tracks) and a `topics/` folder with any number of topic files in any subfolders.
- `load_bank(pack_dirs)` loads every pack into one `Bank` with dicts of tracks, topics and questions. Every problem goes into `bank.errors`: a broken topic, a duplicate id, an unknown track, or a `requires` entry that names no topic. Loading continues with the next file.
- Topics of a track are ordered by file name, so `01_strings.md` comes before `02_json.md`.
- `python -m tools.validate_bank` prints all errors and a summary. Its exit code is 1 when there are errors, so it can guard a commit later.
- The core pack contains 40 questions in 3 tracks: Python basics, Lexers and PyQt / Qt.

**Baseline:** Chapters 1–5 are done; 22 tests pass. `packs/core/topics/{python,lexer,pyqt}` exist and are empty.

### 1. From the behavior to the API

"Several tracks in one TOML file" → TOML's **array of tables**, `[[tracks]]`, which `tomllib` returns as a list of dicts. "Every `.md` file below a folder, at any depth" → **`Path.rglob("*.md")`**. "Count questions per kind" → **`collections.Counter`**. "Run a module of the project as a command" → **`python -m package.module`**, which runs the module with the project root on `sys.path`, so `import settings` works.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| List of tracks in TOML | `[[tracks]]` | Each `[[tracks]]` header starts a new dict in the list `tracks` | [TOML array of tables](https://toml.io/en/v1.0.0#array-of-tables) |
| All topic files | `Path.rglob(pattern)` | Recursive glob; the order is not defined, so sort it | [Path.rglob](https://docs.python.org/3/library/pathlib.html#pathlib.Path.rglob) |
| Mutable defaults in a dataclass | `field(default_factory=dict)` | A new dict per instance | [dataclasses.field](https://docs.python.org/3/library/dataclasses.html#dataclasses.field) |
| Count by kind | `collections.Counter(iterable)` | dict of value → count | [collections.Counter](https://docs.python.org/3/library/collections.html#collections.Counter) |
| Accept a tuple or list of paths | `collections.abc.Iterable` | Type annotation | [collections.abc.Iterable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterable) |
| Exit code for scripts | `sys.exit(code)` | 0 = OK, 1 = errors | [sys.exit](https://docs.python.org/3/library/sys.html#sys.exit) |
| Run as a script | `if __name__ == "__main__":` | True when started with `python -m tools.validate_bank` | [`__main__`](https://docs.python.org/3/library/__main__.html) |

**Original declaration: `Path.rglob`**

```text
Path.rglob(pattern, *, case_sensitive=None, recurse_symlinks=False)
```

**Documentation:** [Path.rglob](https://docs.python.org/3/library/pathlib.html#pathlib.Path.rglob).
**Use case:** Find every topic file below `packs/core/topics`, whether it is in `python/` or in a future `python/advanced/`.
**Parameters:** `pattern="*.md"` matches file names that end in `.md`, in every subfolder. `case_sensitive=None` follows the platform, which is case-insensitive on Windows. `recurse_symlinks=False` is the safe default.
**Return value / effects:** A generator of `Path` objects in arbitrary order. `sorted(...)` makes the loading order, and so the error order, reproducible.
**Our call:** `for path in sorted((pack_dir / "topics").rglob("*.md")):`.

**Original declaration: `dataclasses.field`**

```text
dataclasses.field(*, default=MISSING, default_factory=MISSING, init=True, repr=True,
                  hash=None, compare=True, metadata=None, kw_only=MISSING, doc=None)
```

**Documentation:** [dataclasses.field](https://docs.python.org/3/library/dataclasses.html#dataclasses.field). The `doc` parameter is listed in the newest documentation; Python 3.14 does not need it.
**Use case:** `Bank` starts empty and is filled by the loader, so it is **not** frozen, and its fields are dicts and a list. `default_factory=dict` calls `dict()` for every new `Bank`. A plain `= {}` would be refused, because one dict would be shared by all instances.
**Our call:** `tracks: dict[str, Track] = field(default_factory=dict)`.

**Original declaration: `collections.Counter`**

```text
class collections.Counter([iterable-or-mapping])
```

**Documentation:** [collections.Counter](https://docs.python.org/3/library/collections.html#collections.Counter).
**Use case:** `Counter(question.kind.value for question in ...)` gives `{"typed": 12, "choice": 9, ...}`, which the validator prints sorted.

### 2. Writing the small example, from the first line

`playground/manifest_demo.py` shows the two inputs of the loader: the manifest and the files.

Import `tempfile`, `tomllib` and `Path`. Parse a manifest with two `[[tracks]]` entries and print `manifest["tracks"]`. It is a list of two dicts in file order.

Then build a fake pack in a temporary folder: `topics/lexer/` with two Markdown files in "wrong" creation order, plus a `notes.txt` directly in `topics/`. Print the sorted `rglob("*.md")` results relative to the root. The `.txt` file is ignored, and `01_` comes before `02_`.

### 3. Complete small runnable example

`playground/manifest_demo.py`:

```python
import tempfile
import tomllib
from pathlib import Path

manifest = tomllib.loads("""
[[tracks]]
id = "python"
title = "Python basics"
order = 1

[[tracks]]
id = "lexer"
title = "Lexers"
order = 4
""")
print(manifest["tracks"])

root = Path(tempfile.mkdtemp())
(root / "topics" / "lexer").mkdir(parents=True)
for name in ("lexer/02_regex.md", "lexer/01_tokens.md", "notes.txt"):
    (root / "topics" / name).write_text("", encoding="utf-8")
print([path.relative_to(root).as_posix() for path in sorted((root / "topics").rglob("*.md"))])
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\manifest_demo.py
```

**Expected (and actual, 2026-12-09):**

```text
[{'id': 'python', 'title': 'Python basics', 'order': 1}, {'id': 'lexer', 'title': 'Lexers', 'order': 4}]
['topics/lexer/01_tokens.md', 'topics/lexer/02_regex.md']
```

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `tomllib.loads(...)` | `_load_pack()` reads `pack.toml` | `OSError` and `TOMLDecodeError` become a `PackError`, and that pack is skipped |
| `manifest["tracks"]` | `Track(id, title, order)` per entry | Missing keys become an error; `order` defaults to the position in the file |
| `sorted(rglob("*.md"))` | the same | `load_topic()` per file, catching `PackError` |
| — | duplicate checks | Same topic id or question id twice → error, first one wins |
| — | `_check_references()` | After **all** packs are loaded, because a topic may require a topic from another pack |
| — | `Bank.sorted_tracks()`, `Bank.topics_of()` | What the track-select screen (Chapter 9) shows |

Why is the track `order` 1, 4, 7 and not 1, 2, 3? The design's curriculum has nine tracks (Python, CPython internals, regex, lexers, parsers, …). The core pack uses the numbers those tracks will have, so a future pack can insert, for example, Parsers at order 5 without renumbering anything.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 6.1 | CREATE | `core/packs.py` | `Bank`, `load_bank` | Loads every pack | new |
| 6.2 | CREATE | `packs/core/pack.toml` | `[[tracks]]` | The three tracks | new |
| 6.3 | CREATE | `tools/validate_bank.py` | `main()` | Content check command | new |
| 6.4 | CREATE | `packs/core/topics/python/01_strings.md` | 7 questions | Content | new |
| 6.5 | CREATE | `packs/core/topics/python/02_json.md` | 6 questions | Content | new |
| 6.6 | CREATE | `packs/core/topics/lexer/01_tokens.md` | 7 questions | Content | new |
| 6.7 | CREATE | `packs/core/topics/lexer/02_regex.md` | 7 questions | Content | new |
| 6.8 | CREATE | `packs/core/topics/pyqt/01_widgets.md` | 7 questions | Content | new |
| 6.9 | CREATE | `packs/core/topics/pyqt/02_signals.md` | 6 questions | Content | new |
| 6.10 | CREATE | `tests/test_packs.py` | 4 tests | Proves 6.1–6.9 | new |

**Source baseline:** Chapters 1–5.

---

### IMPLEMENTATION STEP 6.1 — Create `core/packs.py`

**Operation:** CREATE
**File:** `core/packs.py`
**Where:** New file in `core/`.
**Why:** `main.py` calls `load_bank(cfg.PACK_DIRS)` once. Every screen reads the resulting `Bank`.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── pack_markdown.py
    └── packs.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tomllib.loads` (Chapter 4), `Path.rglob`, `field(default_factory=...)`, `Iterable`, and `sorted(iterable, key=...)` ([sorted](https://docs.python.org/3/library/functions.html#sorted)) with a `lambda` that returns the sort key.

**Original method and explanation:** `sorted(tracks, key=lambda track: track.order)` calls the lambda once per element and sorts by the returned numbers. `topics_of` sorts by `topic.path.name`, the file name only. Topics of one track may live in different folders and still sort by their `01_`/`02_` prefixes.

**Writing walkthrough:** Docstring, then imports: `tomllib`, `Iterable`, `dataclass` and `field`, `Path`, then `PackError` and `load_topic` from your parser and the three model classes.

Write `Bank` first. It has four fields with `default_factory`, and two query methods that the UI needs. Keep it a normal (non-frozen) dataclass. The loader mutates it, and nobody else should.

`load_bank(pack_dirs)` is the public function: create a `Bank`, load each pack (converting each entry to `Path`, so plain strings work too), check the references, and return it.

`_load_pack(bank, pack_dir)`: read and parse `pack.toml` inside `try`. On failure, record the error with line 1 and **return**, because without tracks the topics are meaningless. Loop over `meta.get("tracks", [])` with `enumerate`, so a missing `order` gets the position. A `KeyError` (missing id or title) or a `TypeError` (`[[tracks]]` written as a plain value) becomes one error.

Then the topic loop. `load_topic` either returns a `Topic` or raises `PackError`; record the error and `continue`. A duplicate topic id is an error, and the second file is skipped. Otherwise store the topic and register each question under its id, reporting duplicates with the question's own line number.

`_check_references(bank)` runs once at the end: each topic's track must exist, and each required topic must exist.

**CODE TO ADD (complete new file):**

```python
"""Load content packs into one Bank and check how the files fit together."""
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from core.pack_markdown import PackError, load_topic
from core.question import Question, Topic, Track


@dataclass
class Bank:
    tracks: dict[str, Track] = field(default_factory=dict)
    topics: dict[str, Topic] = field(default_factory=dict)
    questions: dict[str, Question] = field(default_factory=dict)
    errors: list[PackError] = field(default_factory=list)

    def sorted_tracks(self) -> list[Track]:
        return sorted(self.tracks.values(), key=lambda track: track.order)

    def topics_of(self, track_id: str) -> list[Topic]:
        """Topics of one track in file-name order (01_..., 02_...)."""
        return sorted((t for t in self.topics.values() if t.track == track_id),
                      key=lambda topic: topic.path.name)


def load_bank(pack_dirs: Iterable[Path]) -> Bank:
    """Load every pack. Broken files are collected in bank.errors; they never stop the game."""
    bank = Bank()
    for pack_dir in pack_dirs:
        _load_pack(bank, Path(pack_dir))
    _check_references(bank)
    return bank


def _load_pack(bank: Bank, pack_dir: Path) -> None:
    manifest = pack_dir / "pack.toml"
    try:
        meta = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        bank.errors.append(PackError(manifest, 1, str(exc)))
        return
    for order, entry in enumerate(meta.get("tracks", [])):
        try:
            bank.tracks[entry["id"]] = Track(entry["id"], entry["title"], entry.get("order", order))
        except (KeyError, TypeError):
            bank.errors.append(PackError(manifest, 1, "every [[tracks]] entry needs id and title"))
    for path in sorted((pack_dir / "topics").rglob("*.md")):
        try:
            topic = load_topic(path)
        except PackError as exc:
            bank.errors.append(exc)
            continue
        if topic.id in bank.topics:
            bank.errors.append(PackError(path, 1, f"topic id {topic.id!r} is used twice"))
            continue
        bank.topics[topic.id] = topic
        for question in topic.questions:
            if question.id in bank.questions:
                message = f"question id {question.id!r} is used twice"
                bank.errors.append(PackError(path, question.line, message))
            else:
                bank.questions[question.id] = question


def _check_references(bank: Bank) -> None:
    for topic in bank.topics.values():
        if topic.track not in bank.tracks:
            bank.errors.append(PackError(topic.path, 1, f"unknown track {topic.track!r}"))
        for required in topic.requires:
            if required not in bank.topics:
                bank.errors.append(PackError(topic.path, 1, f"requires unknown topic {required!r}"))
```

**AFTER:** `core/packs.py` contains exactly the block above.

**Explanation:** `PackError(manifest, 1, str(exc))` reuses the exception class for problems that are not in a topic file. The validator prints them all the same way. Nothing in this module prints anything; reporting is the caller's job.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings; from core.packs import load_bank; b = load_bank(settings.PACK_DIRS); print(len(b.tracks), len(b.topics), b.errors)"`
**Expected before Step 6.2:** `0 0` followed by a list with one `PackError` that mentions `pack.toml`, because the manifest is missing. **After Step 6.2:** `3 0 []`.
**Actual:** Not run on your machine. In the reference build, a pack with only `pack.toml` and an empty `topics/` loaded as `3 0 []`.
**Common failure:** Topics appear in a random order in the game. `rglob` results were used without `sorted`, or `topics_of` sorts by `topic.id` instead of the file name.

---

### IMPLEMENTATION STEP 6.2 — Create `packs/core/pack.toml`

**Operation:** CREATE
**File:** `packs/core/pack.toml`
**Where:** New file in `packs/core/`, next to the `topics` folder.
**Why:** It declares the three tracks that the topic files refer to with `track = "..."`.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** TOML's [array of tables](https://toml.io/en/v1.0.0#array-of-tables) as shown in the small example.

**Original method and explanation:** The top-level keys `id`, `title`, `version` and `format` are not read by M1. They are written now so that the Pack Studio (M8) and future format changes can tell packs apart. `format = 1` names the version of the topic-file format this pack uses.

**Writing walkthrough:** Write the four top-level keys first. In TOML, plain keys after a `[[tracks]]` header would belong to that track. Then one `[[tracks]]` block per track with `id` (the value topic files use), `title` (what the player sees) and `order`.

**CODE TO ADD (complete new file):**

```toml
id = "core"
title = "Code Quest core"
version = "0.1.0"
format = 1

[[tracks]]
id = "python"
title = "Python basics"
order = 1

[[tracks]]
id = "lexer"
title = "Lexers"
order = 4

[[tracks]]
id = "pyqt"
title = "PyQt / Qt"
order = 7
```

**AFTER:** `packs/core/pack.toml` contains exactly the block above.

**Explanation:** Track ids are short and lowercase because they also prefix every topic id (`python.strings`) and question id (`python.strings.slice`).

**Verify:** Re-run the command of Step 6.1.
**Expected:** `3 0 []`
**Actual:** Not run on your machine. It matched in the reference build.
**Common failure:** `3 0` becomes `1 0`: the `[[tracks]]` headers were written as `[tracks]` (a single table), and each one overwrote the previous.

---

### IMPLEMENTATION STEP 6.3 — Create `tools/validate_bank.py`

**Operation:** CREATE
**File:** `tools/validate_bank.py`
**Where:** New file in `tools/` (which has its `__init__.py` from Chapter 1).
**Why:** You will write content far more often than code. One command must tell you whether all files load and what the bank contains.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `collections.Counter`, `sys.exit`, the `__main__` check and `python -m`. The f-string format spec `{track.title:<14}` left-aligns in 14 columns, and `{n:>3}` right-aligns in 3 ([Format specification mini-language](https://docs.python.org/3/library/string.html#format-specification-mini-language)).

**Original method and explanation:** `sys.exit(main())` passes `main()`'s return value as the process exit code. In PowerShell you can read it with `$LASTEXITCODE`.

**Writing walkthrough:** Put the usage in the docstring. Import `sys` and `Counter`, then `settings` and `load_bank`.

`main()` loads the bank and prints each error as `ERROR <full path>:<line>: <message>`. That is the full path, so a click in a terminal can open it. Then print one summary line with the counts, one line with the kinds, and one line per topic, grouped by track in the track order. Return 1 if there were errors.

**CODE TO ADD (complete new file):**

```python
"""Check all packs and print a summary. Run from the project root:

    python -m tools.validate_bank
"""
import sys
from collections import Counter

import settings
from core.packs import load_bank


def main() -> int:
    bank = load_bank(settings.PACK_DIRS)
    for error in bank.errors:
        print(f"ERROR {error.path}:{error.line}: {error.message}")
    kinds = Counter(question.kind.value for question in bank.questions.values())
    print(f"{len(bank.tracks)} tracks, {len(bank.topics)} topics, {len(bank.questions)} questions")
    print("by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())))
    for track in bank.sorted_tracks():
        for topic in bank.topics_of(track.id):
            print(f"  {track.title:<14} {topic.id:<16} {len(topic.questions):>3} questions")
    return 1 if bank.errors else 0


if __name__ == "__main__":
    sys.exit(main())
```

**AFTER:** `tools/validate_bank.py` contains exactly the block above.

**Explanation:** The module reads `settings.PACK_DIRS`, so it validates exactly what the game will load.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank; $LASTEXITCODE`
**Expected (no topics yet):** `3 tracks, 0 topics, 0 questions`, then `by kind:`, then `0`.
**Actual:** Not run on your machine. With all topics, the reference build printed the output shown after Step 6.9.
**Common failure:** `ModuleNotFoundError: No module named 'settings'`. You ran `python tools\validate_bank.py` instead of `python -m tools.validate_bank`. With a file path, Python puts `tools\` (not the project root) on `sys.path`.

---

### Writing content: how the six topic files are built

Each topic file follows the same teaching order, which the lesson screen shows card by card:

1. One or two `explain` cards: the concept, in short paragraphs, with a table where it helps.
2. One `example` card: a complete runnable snippet. Run it yourself before you write the questions about it.
3. Six or seven questions that mix the kinds: first recall (typed or choice), then application (blank or line), then prediction (output). Each question has an explanation (`>`) that says *why*, and a `docs:` link wherever a precise documentation page exists.

**Rules the validator enforces** (Chapter 4): unique `id` per topic, `difficulty` 1–3, `answers:` for typed and output, a code block for output, exactly one `[x]` among two or more choices, at least one blank in blank questions and exactly one in line questions, and a filled-in solution that is valid Python.

**Rules nobody enforces, so check them yourself:**

- Every `output` answer must be what Python **really** prints. Run each snippet. All 8 output questions below were run with Python 3.14.10 on 2026-12-09, and their printed output equals the first answer.
- Every blank's solution should be checked by `is_correct`. In the reference build, every stored solution of all 40 questions was passed to `core.checker.is_correct` and accepted.
- A choice's wrong answers must be clearly wrong, not "also right in another context".

The files are listed complete. Type them yourself. Typing the explanations is part of learning their content.

---

### IMPLEMENTATION STEP 6.4 — Create `packs/core/topics/python/01_strings.md`

**Operation:** CREATE
**File:** `packs/core/topics/python/01_strings.md`
**Where:** New file in `packs/core/topics/python/`.
**Why:** The first topic of the first track. Strings, slices and the character-versus-byte difference are what every lexer is built on. The UTF-8 byte count is exactly the bug class that Chapter 8's code view avoids.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [common sequence operations](https://docs.python.org/3/library/stdtypes.html#common-sequence-operations), [reversed](https://docs.python.org/3/library/functions.html#reversed), [str.split](https://docs.python.org/3/library/stdtypes.html#str.split), [str.partition](https://docs.python.org/3/library/stdtypes.html#str.partition), [str.strip](https://docs.python.org/3/library/stdtypes.html#str.strip) and [Unicode HOWTO: Encodings](https://docs.python.org/3/howto/unicode.html#encodings).

**Original method and explanation:** Not code. The format is in [Chapter 4](04_Topic_Parser.md#the-complete-format-reference-for-writing-content).

**Writing walkthrough:** The front matter has no `requires`, because this is the starting topic. The explain card uses a bulleted list for the three operations. The example prints three results with the expected output as comments. The questions go from easy to harder: two outputs (slice, reversed), a typed method name, a blank with the same method, a choice about `partition`'s 3-tuple, a line question, and the byte-count output with difficulty 2. The line question's blank is the whole line `clean = name.strip()`, so the checker's AST comparison also accepts `clean=name.strip( )`.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "python.strings"
title = "Strings, slices and bytes"
track = "python"
+++

::: explain
A **string** (`str`) is an immutable sequence of Unicode characters. Everything a lexer does starts here: looking at one character, cutting out a piece, splitting at whitespace.

- `text[i]` is one character, `text[start:end]` is a **slice** (the end is not included).
- `text.split()` cuts at runs of whitespace, `text.strip()` removes whitespace at both ends.
- `text.encode("utf-8")` turns characters into **bytes**. `ö` needs two bytes, so `len()` of the bytes can be larger than `len()` of the string. QScintilla counts bytes, which is why MyCodeEditor's lexer does too.
:::

::: example
```python
text = "def main():"
print(text[0:3])          # def
print(text.split("("))    # ['def main', '):']
print(len("Größe"), len("Größe".encode("utf-8")))  # 5 7
```
:::

::: output id=slice difficulty=1
What does this print?
```python
print("lexer"[1:4])
```
answers: exe
> Index 1 is `e`, the slice stops before index 4: `e`, `x`, `e`.
docs: https://docs.python.org/3/library/stdtypes.html#common-sequence-operations
:::

::: output id=reversed difficulty=1
What does this print?
```python
print("".join(reversed("lexer")))
```
answers: rexel
> `reversed()` yields the characters from the end; `"".join()` glues them back into one string.
docs: https://docs.python.org/3/library/functions.html#reversed
:::

::: typed id=split_name difficulty=1
Which `str` method splits `"def main ( )"` into `['def', 'main', '(', ')']`?
answers: split | str.split | .split
> Without an argument, `split()` cuts at every run of whitespace and drops empty pieces.
docs: https://docs.python.org/3/library/stdtypes.html#str.split
:::

::: blank id=split_call difficulty=1
Split the source at whitespace.
```python
words = "def main ( )".{?split?}()
```
> `split()` is the simplest possible lexer, but only works when every token is surrounded by spaces.
:::

::: choice id=partition difficulty=2
What does `"a,b".partition(",")` return?
- [x] `('a', ',', 'b')`
- [ ] `['a', 'b']`
- [ ] `('a', 'b')`
- [ ] `'a'`
> `partition` always returns a 3-tuple: the part before, the separator, the part after.
docs: https://docs.python.org/3/library/stdtypes.html#str.partition
:::

::: line id=strip difficulty=1
Remove the spaces at both ends of `name` and store the result in `clean`.
```python
name = "  lexer  "
{?clean = name.strip()?}
print(clean)
```
> `strip()` returns a new string; strings are immutable, so `name` itself does not change.
docs: https://docs.python.org/3/library/stdtypes.html#str.strip
:::

::: output id=utf8_bytes difficulty=2
What does this print?
```python
print(len("Größe".encode("utf-8")))
```
answers: 7
> `G`, `r` and `e` take one byte each, `ö` and `ß` take two: 1 + 1 + 2 + 2 + 1 = 7. Five characters, seven bytes.
docs: https://docs.python.org/3/howto/unicode.html#encodings
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** `answers: split | str.split | .split` accepts three spellings. `check_typed` also strips a trailing `()`, so `split()` works too.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** `3 tracks, 1 topics, 7 questions` and no `ERROR` lines.
**Actual:** Not run on your machine. In the reference build this file loads with 0 errors.
**Common failure:** `ERROR ...01_strings.md:5: text outside a ::: block`. The closing `+++` is missing, so the parser never left the front matter, or an empty line holds stray spaces followed by text.

---

### IMPLEMENTATION STEP 6.5 — Create `packs/core/topics/python/02_json.md`

**Operation:** CREATE
**File:** `packs/core/topics/python/02_json.md`
**Where:** New file in `packs/core/topics/python/`.
**Why:** JSON is how Code Quest saves progress (Chapter 5), and it contains the question from your original idea: `payload = __.dumps(self.renderer(self.editor.__()))`.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [json](https://docs.python.org/3/library/json.html), [json.dumps](https://docs.python.org/3/library/json.html#json.dumps), [json.dump](https://docs.python.org/3/library/json.html#json.dump) and [Path.read_text](https://docs.python.org/3/library/pathlib.html#pathlib.Path.read_text).

**Original method and explanation:** Not code.

**Writing walkthrough:** The explain card uses a Markdown table, which `QTextBrowser.setMarkdown` renders (Chapter 9), to contrast the string and file functions. The `dumps` blank question is your example, with both editor methods accepted for the second blank: QScintilla's `text()` and `QPlainTextEdit.toPlainText()`. The output question `dumps_output` teaches that JSON uses double quotes. Its answer `{"a": [1, 2]}` is also a valid Python literal, so `{'a': [1, 2]}` would be accepted by the literal comparison. The lesson there is the *structure*. The exact quote style is in the explanation.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "python.json"
title = "Saving data as JSON"
track = "python"
+++

::: explain
**JSON** is text that looks like Python literals: objects `{}`, arrays `[]`, strings, numbers, `true`/`false`/`null`. Code Quest saves your progress as JSON.

The `json` module has two pairs of functions. The ones ending in **s** work with **strings**; the others work with open **files**:

| String | File |
|---|---|
| `json.dumps(obj)` → `str` | `json.dump(obj, file)` |
| `json.loads(text)` → object | `json.load(file)` |
:::

::: example
```python
import json

data = {"xp": 120, "lessons": ["python.strings"]}
text = json.dumps(data, indent=2)
print(text)
print(json.loads(text)["xp"])  # 120
```
:::

::: typed id=module difficulty=1
Which standard-library module reads and writes JSON?
answers: json
docs: https://docs.python.org/3/library/json.html
:::

::: blank id=dumps difficulty=1
Serialize the rendered editor text to a JSON string.
```python
payload = {?json?}.dumps(self.renderer(self.editor.{?text|toPlainText?}()))
```
> `json.dumps` returns a `str`. QScintilla's editor returns its content with `text()`; a `QPlainTextEdit` uses `toPlainText()`.
docs: https://docs.python.org/3/library/json.html#json.dumps
:::

::: choice id=dump_file difficulty=1
Which function writes JSON directly into an open file?
- [x] `json.dump`
- [ ] `json.dumps`
- [ ] `json.write`
- [ ] `json.save`
> No `s`: file. With `s`: string.
docs: https://docs.python.org/3/library/json.html#json.dump
:::

::: output id=dumps_output difficulty=2
What does this print?
```python
import json

print(json.dumps({"a": [1, 2]}))
```
answers: {"a": [1, 2]}
> JSON always uses double quotes, so the dict is written with `"a"`, not `'a'`.
:::

::: output id=loads_index difficulty=1
What does this print?
```python
import json

print(json.loads("[1, 2, 3]")[-1])
```
answers: 3
> `loads` turns the JSON array into a Python `list`; `[-1]` is its last element.
:::

::: blank id=read_file difficulty=2
Read `progress.json` and turn its text into Python objects.
```python
import json
from pathlib import Path

data = json.{?loads?}(Path("progress.json").{?read_text?}(encoding="utf-8"))
```
> `Path.read_text()` returns the whole file as a `str`, so the string version `loads` fits.
docs: https://docs.python.org/3/library/pathlib.html#pathlib.Path.read_text
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** `read_file` has two blanks on one line; the player solves them one after the other, and the active one is drawn in green.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** `3 tracks, 2 topics, 13 questions`, no errors.
**Actual:** Not run on your machine. In the reference build this file loads with 0 errors.
**Common failure:** The table renders as plain text in the game. Every table row needs leading and trailing `|`, and the separator row `|---|---|` is required.

---

### IMPLEMENTATION STEP 6.6 — Create `packs/core/topics/lexer/01_tokens.md`

**Operation:** CREATE
**File:** `packs/core/topics/lexer/01_tokens.md`
**Where:** New file in `packs/core/topics/lexer/`.
**Why:** The first lexer topic. It introduces tokens with Python's own lexer, `tokenize`, so you see a real token stream before you write one.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [token.NUMBER](https://docs.python.org/3/library/token.html#token.NUMBER), [keyword.iskeyword](https://docs.python.org/3/library/keyword.html#keyword.iskeyword) and [tokenize.generate_tokens](https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens). The tokenize documentation describes that operators are reported with the generic type `OP` and that `exact_type` holds the specific type such as `PLUS`. The `keyword` question was confirmed by running `tokenize` on `def`: it is reported as `NAME`.

**Original method and explanation:** Not code.

**Writing walkthrough:** `requires = ["python.strings"]`, because the split questions refer to the strings topic. The track list shows "recommended first: Strings, slices and bytes" until that topic is complete. The `generate` blank question asks for `readline` *without* parentheses. Passing the method itself rather than calling it is the same idea as connecting a Qt signal (PyQt topic 2), so the explanation stresses it.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "lexer.tokens"
title = "What is a token?"
track = "lexer"
requires = ["python.strings"]
+++

::: explain
A **lexer** (also: tokenizer, scanner) reads text character by character and groups the characters into **tokens**. A token has a **type** and the **text** it covers:

| Text | Type |
|---|---|
| `x` | NAME |
| `=` | OP |
| `3.14` | NUMBER |

A parser never looks at single characters; it reads the token stream. A syntax highlighter is a lexer that gives each token a colour.
:::

::: explain
Python ships its own lexer: the **`tokenize`** module. `tokenize.generate_tokens(readline)` takes a function that returns one line per call, which is exactly what `io.StringIO(text).readline` is. Each result is a `TokenInfo` with `type`, `string`, `start` and `end`. `tokenize.tok_name` turns the numeric type into a name. Keywords such as `def` are NAME tokens: telling keywords apart is left to the parser.
:::

::: example
```python
import io
import tokenize

source = "x = 3.14\n"
for tok in tokenize.generate_tokens(io.StringIO(source).readline):
    print(tokenize.tok_name[tok.type], repr(tok.string))
```
:::

::: typed id=what difficulty=1 ignore_case
A lexer turns text into a stream of ...?
answers: tokens | token
> Characters in, tokens out.
:::

::: typed id=number difficulty=1 ignore_case
`tokenize`: which token type does `3.14` get?
answers: NUMBER | tokenize.NUMBER | token.NUMBER
> Integers, floats and complex numbers are all NUMBER.
docs: https://docs.python.org/3/library/token.html#token.NUMBER
:::

::: typed id=keyword difficulty=2 ignore_case
`tokenize`: which token type does the keyword `def` get?
answers: NAME | tokenize.NAME | token.NAME
> `tokenize` reports keywords as NAME tokens; `keyword.iskeyword()` tells them apart.
docs: https://docs.python.org/3/library/keyword.html#keyword.iskeyword
:::

::: choice id=operator difficulty=2
`tokenize`: what is `tokenize.tok_name[tok.type]` for the token `+`?
- [x] `OP`
- [ ] `PLUS`
- [ ] `NAME`
- [ ] `SYMBOL`
> Every operator has the generic type OP. `tok.exact_type` holds the specific one, `PLUS`.
docs: https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens
:::

::: blank id=generate difficulty=2
Run Python's own lexer over `source`.
```python
import io
import tokenize

source = "x = 3.14\n"
for tok in tokenize.{?generate_tokens?}(io.StringIO(source).{?readline?}):
    print(tokenize.tok_name[tok.type], tok.string)
```
> `generate_tokens` wants a *function* that returns the next line. Pass `readline` itself, without calling it.
docs: https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens
:::

::: output id=split_fails difficulty=1
What does this print?
```python
print("x=3.14".split())
```
answers: ['x=3.14']
> There is no whitespace, so `split()` returns the whole text as one piece.
:::

::: choice id=why_not_split difficulty=1
Why can't `str.split()` tokenize `x=3.14`?
- [x] The tokens are not separated by spaces
- [ ] `split()` does not work on numbers
- [ ] `split()` needs a regular expression
- [ ] Strings cannot contain `=`
> A real lexer decides where a token ends by looking at the characters themselves, not at spaces.
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** `ignore_case` on the typed questions accepts `number` for `NUMBER`.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** `3 tracks, 3 topics, 20 questions`, no errors.
**Actual:** Not run on your machine. In the reference build this file loads with 0 errors.
**Common failure:** `requires unknown topic 'python.string'`. A typo in `requires`; the error names the exact id.

---

### IMPLEMENTATION STEP 6.7 — Create `packs/core/topics/lexer/02_regex.md`

**Operation:** CREATE
**File:** `packs/core/topics/lexer/02_regex.md`
**Where:** New file in `packs/core/topics/lexer/`.
**Why:** The step from "using a lexer" to "writing one": a single regular expression with named groups, the shape of MyCodeEditor's own highlighter.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [re.Match.lastgroup](https://docs.python.org/3/library/re.html#re.Match.lastgroup), [regular expression syntax](https://docs.python.org/3/library/re.html#regular-expression-syntax), [re.findall](https://docs.python.org/3/library/re.html#re.findall), [re.Match.group](https://docs.python.org/3/library/re.html#re.Match.group) and [re.compile](https://docs.python.org/3/library/re.html#re.compile).

**Original method and explanation:** Not code.

**Writing walkthrough:** The example and the `finditer` question use the same `TOKEN_RE`, so the question checks what the example showed. The `named_group` typed answer `(?P<NUMBER>` is not Python code, which is fine for a typed question. The line question `compile` contains a raw string with a backslash. In the topic file it is written exactly as in Python (`r"\d+"`); the parser does not process escapes.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "lexer.regex"
title = "Regex tokenizers"
track = "lexer"
requires = ["lexer.tokens"]
+++

::: explain
The quickest real lexer is one regular expression. Write one **named group** per token type, `(?P<NAME>...)`, and join them with `|`. Then `pattern.finditer(text)` walks through the text and yields one `Match` per token.

`match.lastgroup` is the name of the group that matched, which is the token type. `match.group()` is the matched text. A `SKIP` group for whitespace lets you drop spaces instead of turning them into tokens.
:::

::: example
```python
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>[A-Za-z_]\w*)|(?P<OP>[-+*/()=])|(?P<SKIP>\s+)")
for match in TOKEN_RE.finditer("x = 42 + y"):
    if match.lastgroup != "SKIP":
        print(match.lastgroup, match.group())
```
:::

::: blank id=finditer difficulty=2
Loop over every token match and get the name of the group that matched.
```python
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>[A-Za-z_]\w*)|(?P<OP>[-+*/()=])|(?P<SKIP>\s+)")
for match in TOKEN_RE.{?finditer?}("x = 42"):
    kind = match.{?lastgroup?}
```
> `finditer` yields a `Match` per token; `lastgroup` is the name of the named group that matched.
docs: https://docs.python.org/3/library/re.html#re.Match.lastgroup
:::

::: typed id=named_group difficulty=2
How does a named group called `NUMBER` start in a Python regex?
answers: (?P<NUMBER> | (?P<NUMBER>...)
> `(?P<name>...)` is Python's syntax for a named group.
docs: https://docs.python.org/3/library/re.html#regular-expression-syntax
:::

::: output id=findall difficulty=1
What does this print?
```python
import re

print(re.findall(r"\d+", "a1 b22 c333"))
```
answers: ['1', '22', '333']
> `findall` returns the matched strings, not numbers.
docs: https://docs.python.org/3/library/re.html#re.findall
:::

::: choice id=group difficulty=1
What does `match.group()` without arguments return?
- [x] The whole matched text
- [ ] The name of the matching group
- [ ] The start position
- [ ] A list of all groups
> Group 0 is the whole match. `lastgroup` gives the name, `start()` the position.
docs: https://docs.python.org/3/library/re.html#re.Match.group
:::

::: typed id=skip difficulty=1 ignore_case
Which group in this lexer matches whitespace that is thrown away?
```python
TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<OP>[-+*/])|(?P<SKIP>\s+)")
```
answers: SKIP
:::

::: line id=compile difficulty=2
Compile a pattern that matches one or more digits.
```python
import re

{?NUMBER = re.compile(r"\d+")?}
print(NUMBER.match("42abc").group())
```
> Compiling once and reusing the pattern object is the normal shape of a regex lexer.
docs: https://docs.python.org/3/library/re.html#re.compile
:::

::: output id=match difficulty=1
What does this print?
```python
import re

print(re.match(r"\d+", "42abc").group())
```
answers: 42
> `match` only matches at the start of the text; `\d+` stops at the first non-digit.
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** The `skip` question shows code without blanks in a typed question. The code view displays it, and the answer is typed below.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** `3 tracks, 4 topics, 27 questions`, no errors.
**Actual:** Not run on your machine. In the reference build this file loads with 0 errors.
**Common failure:** `the solution is not valid Python (unterminated string literal ...)` for `compile`. A quote got lost in the blank.

---

### IMPLEMENTATION STEP 6.8 — Create `packs/core/topics/pyqt/01_widgets.md`

**Operation:** CREATE
**File:** `packs/core/topics/pyqt/01_widgets.md`
**Where:** New file in `packs/core/topics/pyqt/`.
**Why:** The first PyQt topic covers exactly what Chapter 7 uses: `QApplication`, widgets, layouts, `setCentralWidget` and parent ownership.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [QApplication](https://doc.qt.io/qt-5/qapplication.html#details) (exactly one `QApplication` per GUI application), [QVBoxLayout](https://doc.qt.io/qt-5/qvboxlayout.html), [QBoxLayout::addWidget](https://doc.qt.io/qt-5/qboxlayout.html#addWidget), [QMainWindow::setCentralWidget](https://doc.qt.io/qt-5/qmainwindow.html#setCentralWidget), [Object Trees & Ownership](https://doc.qt.io/qt-5/objecttrees.html) and the [PyQt5 module index](https://www.riverbankcomputing.com/static/Docs/PyQt5/module_index.html).

**Original method and explanation:** Not code.

**Writing walkthrough:** The `hello` blank question accepts `exec_` and `exec` for the last blank. PyQt5 offers `exec_()` (the original spelling from when `exec` was a Python keyword) and, in recent versions, also `exec()`. The example card is a complete program; run it before the lesson asks about it.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "pyqt.widgets"
title = "Application, widgets and layouts"
track = "pyqt"
+++

::: explain
Every PyQt program needs exactly one **`QApplication`**. It owns the **event loop**: `app.exec_()` waits for mouse clicks, key presses and timers and delivers them to your widgets until the last window closes.

A **widget** (`QLabel`, `QPushButton`, `QLineEdit`, …) is a rectangle on screen. A widget without a parent is a window. A **layout** (`QVBoxLayout`, `QHBoxLayout`, `QGridLayout`) positions the widgets inside a parent and resizes them with it. Adding a widget to a layout makes it a child of the layout's widget, and Qt deletes children together with their parent.
:::

::: example
```python
import sys

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

app = QApplication(sys.argv)
window = QWidget()
layout = QVBoxLayout(window)
layout.addWidget(QLabel("Hello, Code Quest"))
layout.addWidget(QPushButton("Start"))
window.show()
sys.exit(app.exec_())
```
:::

::: typed id=application difficulty=1
Which class must exist exactly once before any widget is created?
answers: QApplication
docs: https://doc.qt.io/qt-5/qapplication.html#details
:::

::: blank id=hello difficulty=1
Complete the smallest PyQt program.
```python
import sys

from PyQt5.QtWidgets import QApplication, QLabel

app = {?QApplication?}(sys.argv)
label = QLabel("Hello")
label.{?show?}()
sys.exit(app.{?exec_|exec?}())
```
> `show()` makes the parentless label a window; `exec_()` runs the event loop and returns the exit code.
:::

::: choice id=vertical difficulty=1
Which layout arranges widgets in one vertical column?
- [x] `QVBoxLayout`
- [ ] `QHBoxLayout`
- [ ] `QStackedLayout`
- [ ] `QSplitter`
> V for vertical, H for horizontal. A stacked layout shows only one widget at a time.
docs: https://doc.qt.io/qt-5/qvboxlayout.html
:::

::: line id=add_widget difficulty=1
Put the button into the layout.
```python
from PyQt5.QtWidgets import QPushButton, QVBoxLayout, QWidget

window = QWidget()
layout = QVBoxLayout(window)
button = QPushButton("Run")
{?layout.addWidget(button)?}
```
> `addWidget` appends the widget to the layout and makes it a child of `window`.
docs: https://doc.qt.io/qt-5/qboxlayout.html#addWidget
:::

::: typed id=central difficulty=2
Which `QMainWindow` method sets the one big widget in the middle of the window?
answers: setCentralWidget
docs: https://doc.qt.io/qt-5/qmainwindow.html#setCentralWidget
:::

::: choice id=ownership difficulty=2
What happens to a child widget when its parent widget is deleted?
- [x] It is deleted too
- [ ] It becomes a top-level window
- [ ] Nothing, it stays alive
- [ ] Qt raises an error
> Parents own their children. That is why you rarely delete widgets yourself in Qt.
docs: https://doc.qt.io/qt-5/objecttrees.html
:::

::: typed id=module difficulty=1
In PyQt5, which module contains `QLabel`, `QPushButton` and `QMainWindow`?
answers: PyQt5.QtWidgets | QtWidgets
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/module_index.html
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** The `ownership` choice prepares Chapter 7's `deleteLater` discussion: removing a widget from a stack does not delete it.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** `3 tracks, 5 topics, 34 questions`, no errors.
**Actual:** Not run on your machine. In the reference build this file loads with 0 errors.
**Common failure:** An `…` (ellipsis character) in the explain card shows as `â€¦`. The file was saved in a non-UTF-8 encoding; save it as UTF-8.

---

### IMPLEMENTATION STEP 6.9 — Create `packs/core/topics/pyqt/02_signals.md`

**Operation:** CREATE
**File:** `packs/core/topics/pyqt/02_signals.md`
**Where:** New file in `packs/core/topics/pyqt/`.
**Why:** Signals and slots are how every Code Quest screen reacts to input. `AnswerInput.submitted` in Chapter 8 is the custom signal from the `custom` question.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content links: [QTimer::timeout](https://doc.qt.io/qt-5/qtimer.html#timeout), [PyQt5 signals and slots](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html) and its section [Defining New Signals with pyqtSignal](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#defining-new-signals-with-pyqtsignal), which states that new signals should only be defined in sub-classes of `QObject`, and [QLineEdit::returnPressed](https://doc.qt.io/qt-5/qlineedit.html#returnPressed).

**Original method and explanation:** Not code.

**Writing walkthrough:** The explain card contrasts `connect(self.save)` with `connect(self.save())`, the most common signal bug. A choice question asks about it again. The `custom` blank question uses a class named `AnswerInput`, the name of the widget you write in Chapter 8.

**CODE TO ADD (complete new file):**

````markdown
+++
id = "pyqt.signals"
title = "Signals and slots"
track = "pyqt"
requires = ["pyqt.widgets"]
+++

::: explain
Qt objects talk through **signals**. A signal is emitted when something happens (`clicked`, `timeout`, `returnPressed`). You **connect** it to any Python callable, the **slot**. When the signal is emitted, Qt calls the slot with the signal's arguments.

`button.clicked.connect(self.save)` passes the method itself. `button.clicked.connect(self.save())` would call `save` immediately, once, and try to connect whatever it returned.

Your own classes declare signals with **`pyqtSignal`** as a *class attribute* of a `QObject` subclass and send them with `emit()`.
:::

::: example
```python
import sys

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QLabel

app = QApplication(sys.argv)
label = QLabel("0")
label.show()
count = 0


def tick():
    global count
    count += 1
    label.setText(str(count))


timer = QTimer()
timer.timeout.connect(tick)
timer.start(1000)
sys.exit(app.exec_())
```
:::

::: blank id=timer difficulty=1
Call `print` every 16 ms.
```python
from PyQt5.QtCore import QTimer

timer = QTimer()
timer.{?timeout?}.{?connect?}(print)
timer.{?start?}(16)
```
> `timeout` is the signal, `connect` attaches the slot, `start(ms)` begins the repeating timer.
docs: https://doc.qt.io/qt-5/qtimer.html#timeout
:::

::: choice id=called_too_early difficulty=2
What is wrong with `button.clicked.connect(self.save())`?
- [x] It calls `save` immediately and connects its return value
- [ ] `clicked` cannot be connected to methods
- [ ] It connects `save` twice
- [ ] Nothing, it is correct
> Pass the method without parentheses. Qt calls it later, when the button is clicked.
:::

::: typed id=declare difficulty=1
Which PyQt5 function declares a custom signal on a class?
answers: pyqtSignal | PyQt5.QtCore.pyqtSignal
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html
:::

::: blank id=custom difficulty=2
Declare a signal that carries a `str`, and send it.
```python
from PyQt5.QtCore import QObject, pyqtSignal


class AnswerInput(QObject):
    submitted = {?pyqtSignal?}(str)

    def finish(self, text):
        self.submitted.{?emit?}(text)
```
> The class attribute is a template; PyQt turns it into a bound signal on every instance.
docs: https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html#defining-new-signals-with-pyqtsignal
:::

::: choice id=where difficulty=2
Where must a custom `pyqtSignal` be declared?
- [x] As a class attribute of a `QObject` subclass
- [ ] In `__init__`, as `self.submitted = pyqtSignal(str)`
- [ ] As a module-level variable
- [ ] Anywhere, as long as it is imported
> PyQt reads signals from the class definition. A signal created in `__init__` is never bound and cannot be connected.
:::

::: typed id=return_pressed difficulty=1
Which `QLineEdit` signal is emitted when the user presses Enter?
answers: returnPressed
docs: https://doc.qt.io/qt-5/qlineedit.html#returnPressed
:::
````

**AFTER:** The file contains exactly the block above.

**Explanation:** The `timer` question connects `print` directly. Any callable can be a slot.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank; $LASTEXITCODE`
**Expected (actual output of the reference build, 2026-12-09):**

```text
3 tracks, 6 topics, 40 questions
by kind: blank 8, choice 9, line 3, output 8, typed 12
  Python basics  python.strings     7 questions
  Python basics  python.json        6 questions
  Lexers         lexer.tokens       7 questions
  Lexers         lexer.regex        7 questions
  PyQt / Qt      pyqt.widgets       7 questions
  PyQt / Qt      pyqt.signals       6 questions
0
```

**Actual:** The block above is the reference build's output. Your copy has not been run.
**Common failure:** 39 questions and an `ERROR ... question id ... is used twice`. Two questions in one topic share a local `id`.

---

### IMPLEMENTATION STEP 6.10 — Create `tests/test_packs.py`

**Operation:** CREATE
**File:** `tests/test_packs.py`
**Where:** New file in `tests/`.
**Why:** It makes "the core pack is valid" part of every test run, and it proves the loader's error collection with small packs built in `tmp_path`.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tmp_path` (Chapter 4). Two helper functions build packs as text, so each test says only what is special about it.

**Original method and explanation:** No new API.

**Writing walkthrough:** `make_pack(root, topics)` creates `topics/`, writes a one-track manifest, and writes each `name → text` entry as a file. `topic(topic_id, requires, question_id)` returns a minimal valid topic with one typed question. The f-string's `{requires}` inserts TOML array syntax such as `["python.missing"]` directly.

1. `test_core_pack_is_valid` loads the real `settings.PACK_DIRS`. It asserts no errors, at least 40 questions and the three track ids. When you add content later, this test guards it.
2. `test_broken_topic_is_reported_not_raised`: one good and one broken file. The good topic is loaded, and exactly one error mentions `+++`.
3. `test_unknown_requirement_and_duplicate_topic`: both problems are reported.
4. `test_topics_of_uses_file_order`: the files are created as `02_` then `01_`, and the result is `01_` first.

**CODE TO ADD (complete new file):**

```python
import settings
from core.packs import load_bank


def make_pack(root, topics):
    (root / "topics").mkdir(parents=True)
    (root / "pack.toml").write_text('[[tracks]]\nid = "python"\ntitle = "Python"\n', encoding="utf-8")
    for name, text in topics.items():
        (root / "topics" / name).write_text(text, encoding="utf-8")
    return root


def topic(topic_id, requires="[]", question_id="q"):
    return (f'+++\nid = "{topic_id}"\ntitle = "T"\ntrack = "python"\nrequires = {requires}\n+++\n\n'
            f"::: typed id={question_id}\nQuestion?\nanswers: yes\n:::\n")


def test_core_pack_is_valid():
    bank = load_bank(settings.PACK_DIRS)
    assert bank.errors == []
    assert len(bank.questions) >= 40
    assert {track.id for track in bank.sorted_tracks()} == {"python", "lexer", "pyqt"}


def test_broken_topic_is_reported_not_raised(tmp_path):
    pack = make_pack(tmp_path, {"01_ok.md": topic("python.ok"), "02_bad.md": "no front matter"})
    bank = load_bank([pack])
    assert list(bank.topics) == ["python.ok"]
    assert len(bank.errors) == 1 and "+++" in bank.errors[0].message


def test_unknown_requirement_and_duplicate_topic(tmp_path):
    pack = make_pack(tmp_path, {
        "01_a.md": topic("python.a", '["python.missing"]'),
        "02_b.md": topic("python.a"),
    })
    messages = [error.message for error in load_bank([pack]).errors]
    assert any("used twice" in m for m in messages)
    assert any("python.missing" in m for m in messages)


def test_topics_of_uses_file_order(tmp_path):
    pack = make_pack(tmp_path, {"02_second.md": topic("python.b"), "01_first.md": topic("python.a")})
    assert [t.id for t in load_bank([pack]).topics_of("python")] == ["python.a", "python.b"]
```

**AFTER:** `tests/test_packs.py` contains exactly the block above.

**Explanation:** `assert len(bank.questions) >= 40` uses `>=` so that adding questions never breaks the test.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `26 passed`. This is the complete M1 test suite.
**Actual:** Not run on your machine. In the reference build: 26 core tests passed on 2026-12-09.
**Common failure:** `test_core_pack_is_valid` fails and prints the errors list. Run the validator for readable messages.

### 6. Expected behavior and debugging

- The validator is your main tool for content. Run it after every change to a topic file.
- An error for a question names the line where its `:::` block starts. The problem is somewhere in that block.
- To check one question's stored solutions by hand: `.\.venv\Scripts\python.exe -c "import settings; from core.packs import load_bank; from core.checker import is_correct, solution; q = load_bank(settings.PACK_DIRS).questions['python.json.dumps']; print([is_correct(q, solution(q, i), i) for i in range(q.steps)])"` prints `[True, True]`.

### 7. Checkpoint — end of M1

- **Taught:** arrays of tables, recursive globbing with stable order, `default_factory`, `Counter`, `python -m` and exit codes, and how to write and validate content.
- **Implemented:** Not yet: Steps 6.1–6.10 are ready to apply.
- **Verified:** The small example ran with the shown output on 2026-12-09. In the reference build: 26 core tests passed, the validator reported 40 questions and 0 errors, every output answer equals real Python output, and every stored solution is accepted by the checker.
- **Pending:** M2 starts in Chapter 7 with the window.
