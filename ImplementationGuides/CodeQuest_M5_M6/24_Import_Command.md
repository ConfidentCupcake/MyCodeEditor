# CHAPTER 24: Importing all guides into the `editor-guides` pack

## LESSON 24: A configuration file, a priority rule and a command-line tool

**Behavior:**

- `python -m tools.import_guides` reads every guide named in **`importers/guides.toml`** and writes the drafts into your **guide pack** `%APPDATA%\CodeQuest\packs\editor-guides\` (layout in Chapter 23). It prints a short report and exits with code 1 if any draft is invalid.
- `guides.toml` has three lists:
  - `sources`: the folders with your guides (`Implementation_Topics`, `NewTopics`, `ImplementationGuides` in your MyCodeEditor folder). Only `*.md` files directly inside them are read; subfolders such as `CodeQuest_M1_M2` are not.
  - `priority`: file-name patterns, best first. When two guides contain the same topic key, the guide whose file name matches the **earlier** pattern wins. Your rewritten guides come first, then the complete learning guides, the chapter/lesson guides, the single-topic guides, and last the two collections. A guide that matches no pattern ranks after all of them; between equal ranks, the first file found wins.
  - `skip`: patterns of files to ignore: `CodeQuest_*`, so the game's own design and guides never become lessons.
- Every import **replaces the drafts folder completely**. Your decisions are in `review.json`, so nothing you decided is lost. Accepted files in `topics/` and `typing/` are not touched by an import.
- The first import also creates `pack.toml` with the track **"My guides"** (`guides`). From then on the game loads the guide pack together with the core pack.
- The pack loader keeps typing texts from the guide pack apart: they go into **`bank.guide_snippets`**, not into the core typing texts. Chapter 27 gives them their own typing mode, *My guides*.
- Measured on your guides (reference run, 2026-12-11): 33 guides, 135 topics, 37 duplicates skipped, **47 draft topics** (297 explain, 13 example, 57 diff, 35 blank, 36 typed, 28 recall cards) and **180 typing texts** in 54 files, in 1.5 s. The other 51 chosen topics produced no question and therefore no draft.

**Baseline:** Chapter 23 is done. 78 tests pass.

### 1. From the behavior to the API

- "A configuration file" → TOML again, read with **`tomllib.loads`** (Chapter 4).
- "Does a file name match a pattern like `*Rewritten*`?" → **`fnmatch.fnmatch`**: shell-style wildcards for strings. `Path.glob` finds files; `fnmatch` tests a name you already have.
- "Start with an empty drafts folder" → **`shutil.rmtree(path, ignore_errors=True)`**, which deletes a folder with everything in it, and does not complain if it does not exist yet.
- "How long did it take" → **`time.perf_counter()`**, a clock for measuring durations.
- "Constructor from a file" → a **`@classmethod`** `Config.load(path)`, like `Progress.load` (Chapter 5).
- "Load the guide pack only if it exists" → a function `pack_dirs()` in `settings.py` instead of a fixed tuple. The pack appears while the game is running (Pack Studio can import, Chapter 26), so the answer must be computed each time.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Wildcard match | `fnmatch.fnmatch(name, pat)` | `True`/`False` | [fnmatch.fnmatch](https://docs.python.org/3.14/library/fnmatch.html#fnmatch.fnmatch) |
| Delete a folder tree | `shutil.rmtree(path, ignore_errors)` | Everything inside, too | [shutil.rmtree](https://docs.python.org/3.14/library/shutil.html#shutil.rmtree) |
| Files in a folder | `Path.glob(pattern)` | Iterator of paths | [Path.glob](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.glob) |
| Read TOML | `tomllib.loads(s)` | `dict` | [tomllib.loads](https://docs.python.org/3.14/library/tomllib.html#tomllib.loads) |
| Measure time | `time.perf_counter()` | Seconds as `float` | [time.perf_counter](https://docs.python.org/3.14/library/time.html#time.perf_counter) |

**Original declarations**

```text
fnmatch.fnmatch(name, pat)
shutil.rmtree(path, ignore_errors=False, onerror=None, *, onexc=None, dir_fd=None)
Path.glob(pattern, *, case_sensitive=None, recurse_symlinks=False)
tomllib.loads(s, /, *, parse_float=float)
time.perf_counter() → float
```

**Documentation and use, one by one:**

- **`fnmatch.fnmatch`** ([docs](https://docs.python.org/3.14/library/fnmatch.html#fnmatch.fnmatch)): "Test whether the filename string name matches the pattern string pat, returning True or False. Both parameters are case-normalized using os.path.normcase()." On Windows `normcase` lowercases, so `*rewritten*` would match too. `*` matches any run of characters, `?` one character.
- **`shutil.rmtree`** ([docs](https://docs.python.org/3.14/library/shutil.html#shutil.rmtree)): "Delete an entire directory tree … If ignore_errors is true, errors resulting from failed removals will be ignored". The only folder it is called on is `<pack>/drafts`, which only the importer writes.
- **`Path.glob`** ([docs](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.glob)): "Glob the given relative pattern in the directory represented by this path". `"*.md"` has no `**`, so subfolders are not searched.
- **`tomllib.loads`** ([docs](https://docs.python.org/3.14/library/tomllib.html#tomllib.loads)): "Load TOML from a str object. Return a dict." An invalid file raises `TOMLDecodeError` and stops the tool with a traceback that shows the line; that is the right reaction to a broken configuration.
- **`time.perf_counter`** ([docs](https://docs.python.org/3.14/library/time.html#time.perf_counter)): "a clock with the highest available resolution to measure a short duration … only the difference between the results of two calls is valid."

**One bank, two kinds of typing texts.** `_load_pack` reads the pack's id from `pack.toml`. For the guide pack it appends the texts to `bank.guide_snippets`, for every other pack to `bank.snippets`. The code picks the target list once: `snippets = bank.guide_snippets if … else bank.snippets`. Then `snippets += load_snippet_file(path)` extends **that list object in place**: for lists, `+=` is `list.extend`, it does not create a new list. So the bank's list grows, although the loop only uses the local name. (For an `int` or a `str`, `+=` would create a new object and the bank would not see it.)

### 2. Writing the small example, from the first line

`playground/priority_demo.py` keeps one file per topic key, choosing the file whose name matches the best pattern.

Import `fnmatch`. Write `PRIORITY`, three patterns best first, and `FOUND`, four `(key, file name)` pairs in the order a folder scan might find them: the 63-topic collection first, then a single-topic guide, then a rewritten one.

`rank(name)`: the index of the first pattern that matches, or `len(PRIORITY)` if none does. `next()` with a default does exactly that.

Loop over `FOUND` and keep `best[key]` if the key is new or the new file ranks better. Print each key with the chosen file and its rank.

### 3. Complete small runnable example

`playground/priority_demo.py`:

```python
"""The same topic in three files: the file that matches the best pattern wins."""
from fnmatch import fnmatch

PRIORITY = ["*Rewritten*", "*Complete_Learning*", "MyCodeEditor_63_Topic.md"]
FOUND = [("focus-mode", "MyCodeEditor_63_Topic.md"),
         ("focus-mode", "MyCodeEditor_Topic_20_Focus_Mode_Implementation_Guide.md"),
         ("welcome-screen", "MyCodeEditor_63_Topic.md"),
         ("focus-mode", "MyCodeEditor_Topic_20_Rewritten.md")]


def rank(name: str) -> int:
    return next((i for i, pattern in enumerate(PRIORITY) if fnmatch(name, pattern)), len(PRIORITY))


best = {}
for key, name in FOUND:
    if key not in best or rank(name) < rank(best[key]):
        best[key] = name
for key, name in best.items():
    print(f"{key:15} {name}  (rank {rank(name)})")
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\priority_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
focus-mode      MyCodeEditor_Topic_20_Rewritten.md  (rank 0)
welcome-screen  MyCodeEditor_63_Topic.md  (rank 2)
```

The rewritten Focus Mode guide wins although it was found last. The single-topic guide matches no pattern (rank 3), so it loses even to the collection. In your real `guides.toml`, `MyCodeEditor_Topic_*` is in the list, so single-topic guides rank above the collections.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `PRIORITY` constant | `priority` in `guides.toml` | Editable without code |
| `FOUND` list | `split_topics` of every guide | Chapter 19 |
| `best` dict of names | `choose_topics()`: `{key: (rank, GuideTopic)}` | Keeps the topic, and reports each skipped duplicate |
| Prints | `import_guides()` writes drafts, `ImportReport` | Counted, validated |
| — | `tools/import_guides.py` | Prints the report |

**What `import_guides` does, in order:**

1. Delete and recreate `drafts/topics` and `drafts/typing`.
2. Write `pack.toml` if it does not exist yet. An existing one is never overwritten, so you can rename the track there.
3. For every chosen topic: `extract_topic`. If it has at least one question card, render and write the draft, count its cards, and load it with `load_topic`; a `PackError` goes into the report. If it has typing texts, write them as one `.py` file, separated by two blank lines.

**Why validate right after writing.** If a guide contains something the renderer does not handle, you see it in the import report with file and line, not later as a content error in the game. The reference run on your guides reports no errors.

**The file name of a draft** is the topic id without `guides.`, for example `incremental-syntax-highlighting.md`. Topic and typing drafts have the same stem; `Review.key` (Chapter 23) keeps them apart.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 24.1 | INSERT | `core/packs.py` | after the imports | `GUIDE_PACK_ID` | existing |
| 24.2 | INSERT | `core/packs.py` | `Bank` | `guide_snippets` | existing |
| 24.3 | REPLACE | `core/packs.py` | `_load_pack()`, typing loop | Texts of the guide pack go apart | existing |
| 24.4 | INSERT | `settings.py` | after `PROGRESS_FILE` | Guide pack paths, `pack_dirs()` | existing |
| 24.5 | CREATE | `importers/guides.toml` | | Sources, priority, skip | new |
| 24.6 | CREATE | `importers/guide_import.py` | `Config`, `ImportReport`, `choose_topics`, `import_guides` | The import | new |
| 24.7 | CREATE | `tools/import_guides.py` | `main()` | The command | new |
| 24.8 | CREATE | `tests/test_guide_import.py` | 1 test | | new |

**Source baseline:** `core/packs.py` after Step 12.8 (Chapter 12), `settings.py` after Step 17.5 (Chapter 17), and Chapters 19–23.

---

### IMPLEMENTATION STEP 24.1 — Add `GUIDE_PACK_ID`

**Operation:** INSERT
**File:** `core/packs.py`
**Where:** Module level, between the last import and `@dataclass class Bank`.
**Source baseline:** `core/packs.py` after Step 12.8.

**BEFORE (exact original neighboring lines copied from source):**

```python
from core.typing_texts import load_snippet_file


@dataclass
class Bank:
```

**Sources and API choice:** A module constant.

**Original method and explanation:** No new API.

**Writing walkthrough:** The id that `pack.toml` of the guide pack contains. The importer writes it (Step 24.6), the loader recognizes it (Step 24.3), so it lives here, in the module both use.

**CODE TO INSERT (entire code for this step):**

```python
GUIDE_PACK_ID = "editor-guides"     # the pack the guide importer writes

```

**AFTER (the exact resulting surrounding code):**

```python
from core.typing_texts import load_snippet_file

GUIDE_PACK_ID = "editor-guides"     # the pack the guide importer writes


@dataclass
class Bank:
```

**Explanation:** Two blank lines still separate the constant from the class.

**Verify:** After Step 24.3.
**Do not change:** The imports.

---

### IMPLEMENTATION STEP 24.2 — Add `Bank.guide_snippets`

**Operation:** INSERT
**File:** `core/packs.py`
**Where:** Class `Bank`, immediately **AFTER** the `snippets` field.
**Source baseline:** `core/packs.py` after Step 24.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
    snippets: list[str] = field(default_factory=list)   # Typing mode texts
    errors: list[PackError] = field(default_factory=list)
```

**Sources and API choice:** `field(default_factory=list)` (Chapter 19).

**Original method and explanation:** No new API.

**Writing walkthrough:** One more list field with a comment.

**CODE TO INSERT (entire code for this step):**

```python
    guide_snippets: list[str] = field(default_factory=list)   # Typing texts from your guides
```

**AFTER (the exact resulting surrounding code):**

```python
    snippets: list[str] = field(default_factory=list)   # Typing mode texts
    guide_snippets: list[str] = field(default_factory=list)   # Typing texts from your guides
    errors: list[PackError] = field(default_factory=list)
```

**Explanation:** All fields have defaults, so `Bank()` in `load_bank` still works without arguments.

**Verify:** After Step 24.3.
**Do not change:** The methods.

---

### IMPLEMENTATION STEP 24.3 — Put the guide pack's typing texts into `guide_snippets`

**Operation:** REPLACE
**File:** `core/packs.py`
**Where:** Function `_load_pack()`, the start of the typing loop at the end of the function.
**Source baseline:** `core/packs.py` after Step 24.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
                bank.questions[question.id] = question
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            bank.snippets += load_snippet_file(path)
```

**Sources and API choice:** A conditional expression and `+=` on a list (section 1).

**Original method and explanation:**

```text
list += iterable      same as list.extend(iterable): the list object itself grows
```

([Mutable sequence types](https://docs.python.org/3.14/library/stdtypes.html#mutable-sequence-types): `s.extend(t)` or `s += t` "extends s with the contents of t".)

**Writing walkthrough:** Before the loop, choose the target list by the pack id from `meta`. In the loop, extend that list instead of `bank.snippets`.

**CODE TO REPLACE WITH (entire code for this step):**

```python
    snippets = bank.guide_snippets if meta.get("id") == GUIDE_PACK_ID else bank.snippets
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            snippets += load_snippet_file(path)
```

**AFTER (the exact resulting surrounding code):**

```python
                bank.questions[question.id] = question
    snippets = bank.guide_snippets if meta.get("id") == GUIDE_PACK_ID else bank.snippets
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            snippets += load_snippet_file(path)
```

**Explanation:** `meta.get("id")` is `None` for a `pack.toml` without an id; that is not the guide pack, so the texts go where they always went.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** The same output as after Chapter 18, including `typing: 13 snippets` and no errors.
**Actual:** Not run on your machine. The reference build printed 13 snippets and no errors.
**Do not change:** The `except` branches below.

---

### IMPLEMENTATION STEP 24.4 — Guide pack paths in `settings.py`

**Operation:** INSERT
**File:** `settings.py`
**Where:** Immediately **AFTER** `PROGRESS_FILE`, **BEFORE** the colours.
**Source baseline:** `settings.py` after Step 17.5.

**BEFORE (exact original neighboring lines copied from source):**

```python
USER_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeQuest"
PROGRESS_FILE = USER_DIR / "progress.json"

BG = "#0d1117"
```

**Sources and API choice:** `Path` operators as for `PROGRESS_FILE` (Chapter 1).

**Original method and explanation:** No new API.

**Writing walkthrough:** A comment, then three constants: `GUIDE_PACK` under `USER_DIR/packs`, `GUIDES_CONFIG` in the project's `importers` folder, and `GUIDE_TRACK = "guides"`. Then `pack_dirs()`: `PACK_DIRS` plus the guide pack if its `pack.toml` exists, as a tuple.

**CODE TO INSERT (entire code for this step):**

```python
# The pack the guide importer writes, and which guides it reads
GUIDE_PACK = USER_DIR / "packs" / "editor-guides"
GUIDES_CONFIG = BASE_DIR / "importers" / "guides.toml"
GUIDE_TRACK = "guides"


def pack_dirs() -> tuple[Path, ...]:
    """The packs to load now: the guide pack only once the importer has created it."""
    return PACK_DIRS + ((GUIDE_PACK,) if (GUIDE_PACK / "pack.toml").exists() else ())

```

**AFTER (the exact resulting surrounding code):**

```python
USER_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeQuest"
PROGRESS_FILE = USER_DIR / "progress.json"
# The pack the guide importer writes, and which guides it reads
GUIDE_PACK = USER_DIR / "packs" / "editor-guides"
GUIDES_CONFIG = BASE_DIR / "importers" / "guides.toml"
GUIDE_TRACK = "guides"


def pack_dirs() -> tuple[Path, ...]:
    """The packs to load now: the guide pack only once the importer has created it."""
    return PACK_DIRS + ((GUIDE_PACK,) if (GUIDE_PACK / "pack.toml").exists() else ())


BG = "#0d1117"
```

**Explanation:** The guide pack lives next to `progress.json`, outside the project, like your progress: it is your content, not part of Code Quest. `GUIDE_TRACK` repeats the value that `importers/guide_import.py` uses; the importer does not import `settings`, so it can be tested with any folders.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings as cfg; print(cfg.pack_dirs() == cfg.PACK_DIRS)"`
**Expected:** `True`: no guide pack yet.
**Actual:** Not run on your machine. The reference build printed `True` before the first import.
**Do not change:** The colours and modes.

---

### IMPLEMENTATION STEP 24.5 — Create `importers/guides.toml`

**Operation:** CREATE
**File:** `importers/guides.toml`
**Where:** New file in `importers/`.
**Why:** Which guides are read, which file wins a duplicate, which files are skipped.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── guide_formats.py
    └── guides.toml   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** TOML arrays of strings ([TOML arrays](https://toml.io/en/v1.0.0#array)).

**Original method and explanation:** No API.

**Writing walkthrough:** A comment line that says what the file is for. `sources` with the three absolute folder paths, written with forward slashes (TOML basic strings treat `\` as an escape). `priority` with six patterns and a comment that unmatched files come last. `skip` with `CodeQuest_*`.

**CODE TO ADD (complete new file):**

```toml
# Which guides the importer reads, and which file wins when two guides cover the same topic.
sources = [
  "C:/Users/DaSchuhbauer/MyCodeEditor/Implementation_Topics",
  "C:/Users/DaSchuhbauer/MyCodeEditor/NewTopics",
  "C:/Users/DaSchuhbauer/MyCodeEditor/ImplementationGuides",
]
# Best first: a topic comes from the file whose name matches the earliest pattern.
# Files that match no pattern come last.
priority = ["*Rewritten*", "*Complete_Learning*", "*Chapter_Lesson*", "MyCodeEditor_Topic_*",
            "MyCodeEditor_63_Topic.md", "MyCodeEditor_30_Topic_*"]
skip = ["CodeQuest_*"]
```

**AFTER:** `importers/guides.toml` contains exactly the block above.

**Explanation:** `MyCodeEditor_Topic_*` ranks the single-topic guides above the two collections, which cover the same topics in less depth.

**Verify:** After Step 24.7.

---

### IMPLEMENTATION STEP 24.6 — Create `importers/guide_import.py`

**Operation:** CREATE
**File:** `importers/guide_import.py`
**Where:** New file in `importers/`.
**Why:** Read the configuration, choose one topic per key, write and validate the drafts.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── guide_import.py   <-- CREATE
    └── guides.toml
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. From your project: `load_topic` and `PackError` (Chapter 4), `GUIDE_PACK_ID` (Step 24.1), `render_topic` (Chapter 23), `extract_topic` (Chapter 23), `GuideTopic` and `split_topics` (Chapter 19).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `shutil`, `tomllib`, `dataclass` and `field`, `fnmatch`, `Path`, then the project names.

`GUIDE_TRACK = "guides"` and `PACK_TOML`, an f-string with the pack's id, title, version, format and one `[[tracks]]` entry. `QUESTION_KINDS` is the set of card kinds that are questions.

**`Config`**: a dataclass with `sources`, `priority` and `skip`. `load(path)` is a classmethod that reads the TOML and turns every source into a `Path`. `rank(name)` is the function from the small example. `guides()` lists the `*.md` files of every source folder, sorted, minus the skipped ones.

**`ImportReport`**: counters and lists for the summary.

**`choose_topics(config, report)`**: read each guide (an unreadable file goes into `errors`), split it, and keep `best[key] = (rank, topic)` as in the small example. Each time a topic loses, or wins against an earlier one, add a line `key: loser (kept winner)` to `duplicates`. Return the kept topics.

**`import_guides(config, pack_dir)`**: the three steps from section 4. Use `report.cards[card.kind] = report.cards.get(card.kind, 0) + 1` to count the cards per kind.

**CODE TO ADD (complete new file):**

```python
"""Import every guide into draft topic files of the editor-guides pack."""
import shutil
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

from core.pack_markdown import PackError, load_topic
from core.packs import GUIDE_PACK_ID
from importers.drafts import render_topic
from importers.extract import extract_topic
from importers.guide_formats import GuideTopic, split_topics

GUIDE_TRACK = "guides"
QUESTION_KINDS = {"typed", "recall", "blank", "diff"}     # a lesson without one is only reading
PACK_TOML = f'''id = "{GUIDE_PACK_ID}"
title = "My implementation guides"
version = "0.1.0"
format = 1

[[tracks]]
id = "{GUIDE_TRACK}"
title = "My guides"
order = 10
'''


@dataclass
class Config:
    sources: list[Path]
    priority: list[str] = field(default_factory=list)
    skip: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> "Config":
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        return cls([Path(s) for s in data.get("sources", [])], list(data.get("priority", [])),
                   list(data.get("skip", [])))

    def rank(self, name: str) -> int:
        """0 for the best pattern; files that match no pattern rank last."""
        return next((i for i, pattern in enumerate(self.priority) if fnmatch(name, pattern)),
                    len(self.priority))

    def guides(self) -> list[Path]:
        return [path for folder in self.sources for path in sorted(folder.glob("*.md"))
                if not any(fnmatch(path.name, pattern) for pattern in self.skip)]


@dataclass
class ImportReport:
    guides: int = 0
    topics: int = 0
    drafts: int = 0
    duplicates: list[str] = field(default_factory=list)   # "<key>: <loser> (kept <winner>)"
    errors: list[str] = field(default_factory=list)
    cards: dict[str, int] = field(default_factory=dict)
    snippets: int = 0


def choose_topics(config: Config, report: ImportReport) -> list[GuideTopic]:
    """One topic per key: the best-ranked guide wins, then the first one found."""
    best: dict[str, tuple[int, GuideTopic]] = {}
    for path in config.guides():
        report.guides += 1
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            report.errors.append(f"{path.name}: {exc}")
            continue
        for topic in split_topics(text, path.name):
            report.topics += 1
            rank = config.rank(path.name)
            if topic.key not in best:
                best[topic.key] = (rank, topic)
                continue
            kept = best[topic.key][1]
            if rank < best[topic.key][0]:
                best[topic.key] = (rank, topic)
                report.duplicates.append(f"{topic.key}: {kept.source} (kept {topic.source})")
            else:
                report.duplicates.append(f"{topic.key}: {topic.source} (kept {kept.source})")
    return [topic for _rank, topic in best.values()]


def import_guides(config: Config, pack_dir: Path) -> ImportReport:
    report = ImportReport()
    pack_dir = Path(pack_dir)
    drafts = pack_dir / "drafts"
    shutil.rmtree(drafts, ignore_errors=True)        # decisions live in review.json, not here
    (drafts / "topics").mkdir(parents=True)
    (drafts / "typing").mkdir(parents=True)
    if not (pack_dir / "pack.toml").exists():
        (pack_dir / "pack.toml").write_text(PACK_TOML, encoding="utf-8")
    for topic in choose_topics(config, report):
        draft = extract_topic(topic)
        name = draft.id.removeprefix("guides.")
        if any(card.kind in QUESTION_KINDS for card in draft.cards):
            path = drafts / "topics" / f"{name}.md"
            path.write_text(render_topic(draft, GUIDE_TRACK), encoding="utf-8")
            report.drafts += 1
            for card in draft.cards:
                report.cards[card.kind] = report.cards.get(card.kind, 0) + 1
            try:
                load_topic(path)
            except PackError as exc:
                report.errors.append(str(exc))
        if draft.snippets:
            text = "\n\n\n".join(draft.snippets) + "\n"
            (drafts / "typing" / f"{name}.py").write_text(text, encoding="utf-8")
            report.snippets += len(draft.snippets)
    return report
```

**AFTER:** `importers/guide_import.py` contains exactly the block above.

**Explanation:** `best.values()` keeps the order in which the keys were first found (dicts keep insertion order), so the drafts are written in a stable order.

**Verify:** After Step 24.8.

---

### IMPLEMENTATION STEP 24.7 — Create `tools/import_guides.py`

**Operation:** CREATE
**File:** `tools/import_guides.py`
**Where:** New file in `tools/`, next to `validate_bank.py`.
**Why:** The command you run after you have written or changed a guide.

**Directory placement:**

```text
CodeQuest/
└── tools/
    ├── import_guides.py   <-- CREATE
    └── validate_bank.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** The same shape as `tools/validate_bank.py` (Chapter 6): a `main()` that returns the exit code, called through `sys.exit(main())` under `if __name__ == "__main__":`. `time.perf_counter` from section 1.

**Original method and explanation:** See section 1.

**Writing walkthrough:** Remember the start time. Load the configuration from `cfg.GUIDES_CONFIG` and import into `cfg.GUIDE_PACK`. Print three summary lines (guides, topics and duplicates; drafts with their cards per kind; typing texts), then every duplicate line, then every error to `stderr`, then where the drafts are and how long it took. Return 1 if there were errors.

**CODE TO ADD (complete new file):**

```python
"""Import your implementation guides as drafts: python -m tools.import_guides"""
import sys
import time

import settings as cfg
from importers.guide_import import Config, import_guides


def main() -> int:
    started = time.perf_counter()
    report = import_guides(Config.load(cfg.GUIDES_CONFIG), cfg.GUIDE_PACK)
    print(f"{report.guides} guides, {report.topics} topics, {len(report.duplicates)} duplicates skipped")
    cards = ", ".join(f"{kind} {n}" for kind, n in sorted(report.cards.items()))
    print(f"{report.drafts} draft topics: {cards}")
    print(f"{report.snippets} typing snippets")
    for line in report.duplicates:
        print(f"  duplicate {line}")
    for error in report.errors:
        print(f"error: {error}", file=sys.stderr)
    print(f"drafts in {cfg.GUIDE_PACK / 'drafts'}  ({time.perf_counter() - started:.1f} s)")
    print("Review them in Pack Studio.")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
```

**AFTER:** `tools/import_guides.py` contains exactly the block above.

**Explanation:** The duplicates are printed so you can check that the right guide won. If not, change `priority` and run the tool again.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -m tools.import_guides
```

**Expected:** About 1–2 seconds, then:

```text
33 guides, 135 topics, 37 duplicates skipped
47 draft topics: blank 35, diff 57, example 13, explain 297, recall 28, typed 36
180 typing snippets
  duplicate ... (37 lines, one per skipped topic)
drafts in C:\Users\DaSchuhbauer\AppData\Roaming\CodeQuest\packs\editor-guides\drafts  (1.5 s)
Review them in Pack Studio.
```

Exit code 0. The numbers change when your guides change. This is the first command in this guide that writes outside the project: it creates `%APPDATA%\CodeQuest\packs\editor-guides\` with `pack.toml` and `drafts\`.
**Actual:** Not run on your machine. The reference build, importing into a scratch folder instead of `%APPDATA%`, printed exactly these numbers on 2026-12-11.

---

### IMPLEMENTATION STEP 24.8 — Create `tests/test_guide_import.py`

**Operation:** CREATE
**File:** `tests/test_guide_import.py`
**Where:** New file in `tests/`.
**Why:** Duplicates and priority, the review cycle, and loading only accepted drafts.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_guide_import.py   <-- CREATE
    └── test_guide_formats.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tmp_path` (Chapter 4). The test builds its own `Config` with a guides folder inside `tmp_path`, so it never reads your real guides or writes to `%APPDATA%`.

**Original method and explanation:** No new API.

**Writing walkthrough:**

Write the sample guide twice: as `Guide_A.md`, and with the first chapter title changed to `Tokens!` as `Guide_B_Rewritten.md`. `Tokens!` has the same key as `Tokens`, so both topics of B are duplicates of A's. Import with `priority=["*Rewritten*"]`.

Assert: no errors; one draft (the *Parsing* chapter has only an explain card, so no draft); two duplicate lines, both kept from B.

Then the review cycle: the topic draft is `new`; after `accept` it is `accepted`, also for a fresh `Review` object (it was saved). `load_bank([pack])` now has the topic and no errors, and `guide_snippets` is empty because the typing draft was not accepted. Append a newline to the draft: `changed`. Reject it: the topic is gone from a newly loaded bank.

**CODE TO ADD (complete new file):**

```python
"""Importing a folder of guides, reviewing the drafts, loading the accepted ones."""
from core.packs import load_bank
from importers.drafts import Review
from importers.guide_import import Config, import_guides
from tests.guide_sample import GUIDE


def test_import_review_and_load(tmp_path):
    guides = tmp_path / "guides"
    guides.mkdir()
    (guides / "Guide_A.md").write_text(GUIDE, encoding="utf-8")
    (guides / "Guide_B_Rewritten.md").write_text(GUIDE.replace("Tokens", "Tokens!"), encoding="utf-8")
    pack = tmp_path / "pack"
    config = Config([guides], priority=["*Rewritten*"])
    report = import_guides(config, pack)
    assert report.errors == [] and report.drafts == 1      # "Parsing" has only explain cards
    assert report.duplicates == ["tokens: Guide_A.md (kept Guide_B_Rewritten.md)",
                                 "parsing: Guide_A.md (kept Guide_B_Rewritten.md)"]

    review = Review(pack)
    draft = next(p for p in review.drafts() if p.suffix == ".md")
    assert review.status(draft) == "new"
    review.accept(draft)
    assert Review(pack).status(draft) == "accepted"         # saved in review.json
    bank = load_bank([pack])
    assert not bank.errors and "guides.tokens" in bank.topics and bank.guide_snippets == []

    draft.write_text(draft.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert review.status(draft) == "changed"
    review.reject(draft)
    assert "guides.tokens" not in load_bank([pack]).topics
```

**AFTER:** `tests/test_guide_import.py` contains exactly the block above.

**Explanation:** The two duplicate lines also show that a winner found *later* replaces the earlier topic (A was read first, because `Guide_A.md` sorts before `Guide_B_Rewritten.md`).

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `79 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 79 tests.

### 6. Expected behavior and debugging

- **`FileNotFoundError` for `guides.toml`:** the file is not in `importers/`, or the tool was started from another folder. `GUIDES_CONFIG` is based on `BASE_DIR`, so the working folder does not matter when the file is in the right place.
- **`0 guides`:** a path in `sources` uses backslashes. In a TOML basic string `\U` starts an escape; use `/`.
- **The game's design document appears as a topic:** `skip` is missing, or the pattern was written as `CodeQuest*.md` with a typo.
- **Your core typing modes suddenly contain guide code:** Step 24.3 is missing, so accepted guide texts go into `bank.snippets`.
- **An import made your accepted topics disappear:** `rmtree` was called on the pack folder instead of `pack_dir / "drafts"`.

### 7. Checkpoint

- **Taught:** A TOML configuration with priorities; `fnmatch` for names, `glob` for folders; ranking duplicates and reporting what was skipped; `rmtree` for a folder the program owns; `+=` as in-place extend on a list alias; validating generated files immediately.
- **Implemented:** Not yet: Steps 24.1–24.8 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 79 tests, and the import of your 33 guides wrote 47 valid drafts.
- **Pending:** Chapter 25 makes the game reload content when files change, and adds the recall buttons to the lesson screen.
