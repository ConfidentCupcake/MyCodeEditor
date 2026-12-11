# CHAPTER 23: Draft topics, recall cards and review decisions

## LESSON 23: From a guide topic to a topic file that the pack loader accepts

**Behavior:**

- For each guide topic of Chapter 19, the importer writes one **draft topic file** in the pack format of Chapter 4 (`+++` front matter, then `:::` blocks). A draft is not played until you **accept** it in Pack Studio (Chapter 26).
- A draft contains, in the order of the guide:
  - **explain** cards: one per section with at least 25 words of prose, the section's first paragraphs up to about 1,500 characters. Sections such as *Contents*, *References*, *File inventory*, *Exercises*, *Knowledge check*, *Verification*, *Step 3* or *Implementation step …* are skipped: they are lists or instructions, not explanations.
  - **typed** questions from guide quizzes (Chapter 20), with the quiz's accepted answers and explanation, case ignored.
  - **recall** cards from knowledge checks: the question, and as the answer the prose paragraph of the same topic that shares the most words with it (at least two). A table is never an answer.
  - **diff** questions (Chapter 21) from OLD/NEW pairs. Each is written as an **example** card with the OLD code, followed by a **blank** question on the NEW code.
  - **blank** questions (Chapter 22) from complete code blocks of 6–30 lines whose label says *complete*, *create this file*, *new file* or *full*.
  - **example** cards from Python blocks of 3–40 lines whose label or section mentions *example*.
- At most 12 explain cards, 3 examples, 10 typed, 6 recall, 4 diff and 3 blank questions per topic, and no question twice. A topic with **no question at all** gets no draft (Chapter 24).
- Every question gets an id from a short hash of its content, such as `diff-19b54f6f`. The same question gets the same id in every import, so your statistics (Chapter 5) stay attached to it after you import again.
- A new question kind, **recall**: the lesson shows the question and a *Show answer* button; you answer in your head, read the passage, and grade yourself with *I knew it* or *Not yet* (Chapter 25 builds the buttons). In this chapter, `core/` learns the kind: the topic parser requires the answer passage, and the checker never crashes on it.
- **Review decisions** are kept in `review.json` in the pack folder: for each draft file, its content hash and `accepted` or `rejected`. A draft's status is `new` (no decision), `accepted`, `rejected`, or `changed` (the file differs from the one you decided on). Accepting copies the draft into the pack's `topics/` or `typing/` folder; rejecting deletes that copy.

**Baseline:** Chapter 22 is done. 77 tests pass.

### 1. From the behavior to the API

- "A short, stable id from content" → a **hash**: **`hashlib.sha1(data).hexdigest()[:8]`**. It is not for security, only to name things. For the review file, **`hashlib.sha256`** of the draft's bytes says whether the file changed since the decision.
- "A title in TOML front matter" → a TOML **basic string**. Its escapes (`\"`, `\\`, `\n`, `\uXXXX`, …) are the same as JSON's, so **`json.dumps(text, ensure_ascii=False)`** writes a valid TOML string and keeps `ä` and `—` readable.
- "Fill in the first answer of every blank" → **`re.sub` with a function** as replacement.
- "Copy a draft into play" → **`shutil.copyfile`**. "Delete it again, even if it is already gone" → **`Path.unlink(missing_ok=True)`**.
- "Save `review.json` safely" → write a temporary file, then **`os.replace`**, exactly as `Progress.save` does (Chapter 5).

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Content id | `hashlib.sha1(data)` | Hash object | [hashlib.sha1](https://docs.python.org/3.14/library/hashlib.html#hashlib.sha1) |
| File fingerprint | `hashlib.sha256(data)` | Hash object | [hashlib.sha256](https://docs.python.org/3.14/library/hashlib.html#hashlib.sha256) |
| As text | `hash.hexdigest()` | Hex string | [hexdigest](https://docs.python.org/3.14/library/hashlib.html#hashlib.hash.hexdigest) |
| A TOML string | `json.dumps(obj, ensure_ascii=False)` | `"…"` with escapes | [json.dumps](https://docs.python.org/3.14/library/json.html#json.dumps), [TOML strings](https://toml.io/en/v1.0.0#string) |
| Replace with a function | `re.sub(pattern, repl, string)` | `repl(match)` returns the text | [re.sub](https://docs.python.org/3.14/library/re.html#re.sub) |
| Copy a file | `shutil.copyfile(src, dst)` | Overwrites `dst` | [shutil.copyfile](https://docs.python.org/3.14/library/shutil.html#shutil.copyfile) |
| Delete a file | `Path.unlink(missing_ok=False)` | `True`: no error if missing | [Path.unlink](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.unlink) |
| Atomic save | `os.replace(src, dst)` | Rename over `dst` | [os.replace](https://docs.python.org/3.14/library/os.html#os.replace) |

**Original declarations**

```text
hashlib.sha1([data, ]*, usedforsecurity=True)
hashlib.sha256([data, ]*, usedforsecurity=True)
hash.hexdigest()
json.dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True, allow_nan=True, cls=None,
           indent=None, separators=None, default=None, sort_keys=False, **kw)
re.sub(pattern, repl, string, count=0, flags=0)
shutil.copyfile(src, dst, *, follow_symlinks=True)
Path.unlink(missing_ok=False)
os.replace(src, dst, *, src_dir_fd=None, dst_dir_fd=None)
```

**Documentation and use, one by one:**

- **`hashlib.sha1` / `sha256`** ([sha1](https://docs.python.org/3.14/library/hashlib.html#hashlib.sha1), [sha256](https://docs.python.org/3.14/library/hashlib.html#hashlib.sha256)): `data` is `bytes`, so the text is encoded first (`.encode()` uses UTF-8). `usedforsecurity` stays at its default. **`hexdigest()`** ([docs](https://docs.python.org/3.14/library/hashlib.html#hashlib.hash.hexdigest)) is the digest "returned as a string object of double length, containing only hexadecimal digits". Eight hex digits are 4 billion values, plenty for the few hundred questions of one pack; the bank still reports a duplicate id if it ever happens (Chapter 6).
- **`json.dumps(..., ensure_ascii=False)`** ([docs](https://docs.python.org/3.14/library/json.html#json.dumps)): with `ensure_ascii` false, "all characters will be outputted as-is, except for the characters that must be escaped: quotation mark, reverse solidus, and the control characters". [TOML basic strings](https://toml.io/en/v1.0.0#string) allow "Any Unicode character … except those that must be escaped: quotation mark, backslash, and the control characters other than tab", with the escapes `\b \t \n \f \r \" \\ \uXXXX`. The only gap is the rare character U+007F, which JSON leaves as it is and TOML forbids. If a guide title ever contained it, the validation of each draft (Chapter 24) would report the file.
- **`re.sub` with a function** ([docs](https://docs.python.org/3.14/library/re.html#re.sub)): "repl can be a string or a function". The function receives each `Match` and returns its replacement. `template_solution` replaces `{?a|b?}` with `a`, the first answer, to test whether the solution is complete Python.
- **`shutil.copyfile`** ([docs](https://docs.python.org/3.14/library/shutil.html#shutil.copyfile)): "Copy the contents (no metadata) of the file named src to a file named dst … If dst already exists, it will be replaced." Accepting a changed draft again overwrites the old accepted copy.
- **`Path.unlink(missing_ok=True)`** ([docs](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.unlink)): "If missing_ok is true, FileNotFoundError exceptions will be ignored". Rejecting a draft that was never accepted is not an error.
- **`os.replace`** ([docs](https://docs.python.org/3.14/library/os.html#os.replace)): "If successful, the renaming will be an atomic operation". Chapter 5 explains why `Progress.save` writes this way; `Review.save` does the same.

**The recall kind in `core/`.** Three small additions:

- `Kind.RECALL = "recall"`, so the topic parser accepts `::: recall`.
- `_problem()` returns an error if a recall question has no explanation: the explanation (`> ` lines) **is** the answer.
- `is_correct()` returns `False` for recall (nothing is typed), and `solution()` returns the explanation. Without the `solution` case, `case _:` would return `question.answers[0]`, and a recall question has no answers: `IndexError`.

### 2. Writing the small example, from the first line

`playground/review_demo.py` remembers a decision for a file and notices when the file changes.

Import `hashlib`, `json`, `os`, `tempfile` and `Path`. Make a temporary folder, a draft file with `version 1`, and the path of `review.json` in it.

`digest(path)` hashes the file's bytes with SHA-256 and keeps 16 hex digits.

`save(decisions)` writes the dict to `review.tmp` with `json.dumps(..., indent=2)` and moves it over `review.json` with `os.replace`.

`status(decisions)` looks up the draft's name. No entry: `new`. An entry whose hash equals the current hash: the stored decision. Otherwise: `changed`.

At module level: print the status with an empty dict; store an `accepted` decision with the current hash and save it; print the status read back from the file; change the draft and print the status again.

### 3. Complete small runnable example

`playground/review_demo.py`:

```python
"""Remember a decision per file; a changed file needs a new decision."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

folder = Path(tempfile.mkdtemp())
draft = folder / "draft.md"
draft.write_text("version 1\n", encoding="utf-8")
store = folder / "review.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def save(decisions: dict) -> None:
    temporary = store.with_suffix(".tmp")
    temporary.write_text(json.dumps(decisions, indent=2), encoding="utf-8")
    os.replace(temporary, store)                 # readers see the old file or the new one, never half


def status(decisions: dict) -> str:
    entry = decisions.get(draft.name)
    if entry is None:
        return "new"
    return entry["decision"] if entry["hash"] == digest(draft) else "changed"


decisions = {}
print(status(decisions))
decisions[draft.name] = {"hash": digest(draft), "decision": "accepted"}
save(decisions)
print(status(json.loads(store.read_text(encoding="utf-8"))))
draft.write_text("version 2\n", encoding="utf-8")
print(status(json.loads(store.read_text(encoding="utf-8"))))
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\review_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
new
accepted
changed
```

The decision is still in `review.json`, but the hash no longer matches. Pack Studio shows such a draft as *changed*, so you look at it again instead of silently playing a different text.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| One file | `Review.drafts()`: every `drafts/topics/*.md` and `drafts/typing/*.py` | Topics and typing texts |
| Key: file name | `Review.key()`: `"topics/name.md"` | A topic and a typing file may share a name |
| Status only | `accept()` copies, `reject()` deletes | The pack's own `topics/` and `typing/` folders |
| — | `DraftCard`, `DraftTopic`, `extract_topic()` | What goes into a draft |
| — | `render_topic()` | The topic file text |

**The pack layout** (Chapter 24 creates it):

```text
%APPDATA%\CodeQuest\packs\editor-guides\
├── pack.toml           track "guides"
├── drafts\topics\*.md  written by every import (you review these)
├── drafts\typing\*.py
├── topics\*.md         accepted copies: the pack loader reads these
├── typing\*.py
└── review.json         your decisions
```

The pack loader of Chapter 6 reads only `topics/` and `typing/`, so drafts are never played by accident.

**How OLD and NEW are paired.** A label with *old*, *before*, *existing* or *find exactly* (and none of the NEW words) starts a pair. A label with *new*, *after*, *replace with*, *replacement*, *result* or *replace only* sets the pair's NEW block. If a guide shows several NEW blocks after one OLD (a REPLACE and then the combined AFTER), the **last** one wins, because it is the complete result.

**How a draft looks.** For the sample guide's first chapter, `render_topic` writes:

```text
+++
id = "guides.tokens"
title = "CHAPTER 01: Tokens"
track = "guides"
source = "guide.md:1"
+++

::: explain
### Why tokens matter

A lexer reads characters and groups them into tokens. ...
:::

::: example
(the OLD code in a fence)
:::

::: blank id=diff-19b54f6f difficulty=2
The card before shows the code before this step. Fill in what the step changed.
(the NEW code with {?math.pi?} and {?** 2?} in a fence)
:::

::: blank id=blank-49ae54a9 difficulty=2
Complete the code from *The complete lexer*.
(the lexer with {?compile?}, {?finditer?}, {?yield?} and {?lastgroup?} in a fence)
:::

::: typed id=typed-c44b4a83 ignore_case
Which operator compares identity?
answers: is
> `is` compares identity.
:::

::: recall id=recall-c212ad03
Why does a lexer group characters into tokens?
> A lexer reads characters and groups them into tokens. ...
:::
```

The `source` key is ignored by the topic parser (Chapter 4 reads only `id`, `title`, `track` and `requires`), but it tells you where the topic came from when you open the file.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 23.1 | INSERT | `core/question.py` | `Kind` | The recall kind | existing |
| 23.2 | INSERT | `core/pack_markdown.py` | `_problem()` | A recall question needs its passage | existing |
| 23.3 | INSERT | `core/checker.py` | `is_correct()` | Recall is never "typed correct" | existing |
| 23.4 | INSERT | `core/checker.py` | `solution()` | Recall's solution is its passage | existing |
| 23.5 | CREATE | `importers/extract.py` | `DraftCard`, `DraftTopic`, `extract_topic`, … | Guide topic → draft | new |
| 23.6 | CREATE | `importers/drafts.py` | `render_topic`, `Review`, … | Draft text and decisions | new |
| 23.7 | CREATE | `tests/test_drafts.py` | 1 test | | new |

**Source baseline:** `core/question.py` after Step 2.2, `core/pack_markdown.py` after Step 4.1 and `core/checker.py` after Step 3.1 (none changed since), and Chapters 19–22.

---

### IMPLEMENTATION STEP 23.1 — Add `Kind.RECALL`

**Operation:** INSERT
**File:** `core/question.py`
**Where:** Class `Kind`, immediately **AFTER** the `OUTPUT` member.
**Source baseline:** `core/question.py` after Step 2.2.

**BEFORE (exact original neighboring lines copied from source):**

```python
    LINE = "line"        # type one missing line of a code snippet
    OUTPUT = "output"    # predict what a snippet prints


@dataclass(frozen=True)
```

**Sources and API choice:** A `StrEnum` member, like the five above it (Chapter 2).

**Original method and explanation:** No new API.

**Writing walkthrough:** One member with the value that the topic files use after `:::`, and a comment that describes the game play in one line.

**CODE TO INSERT (entire code for this step):**

```python
    RECALL = "recall"    # answer in your head, reveal the passage, grade yourself
```

**AFTER (the exact resulting surrounding code):**

```python
    LINE = "line"        # type one missing line of a code snippet
    OUTPUT = "output"    # predict what a snippet prints
    RECALL = "recall"    # answer in your head, reveal the passage, grade yourself


@dataclass(frozen=True)
```

**Explanation:** `Kind("recall")` now works, so `_question()` in the topic parser builds recall questions without further changes.

**Verify:** After Step 23.4.
**Do not change:** The other members.

---

### IMPLEMENTATION STEP 23.2 — Require the answer passage of a recall question

**Operation:** INSERT
**File:** `core/pack_markdown.py`
**Where:** Function `_problem()`, inside `match question.kind:`, immediately **AFTER** the `case Kind.CHOICE:` branch and **BEFORE** `case Kind.BLANK | Kind.LINE:`.
**Source baseline:** `core/pack_markdown.py` after Step 4.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
        case Kind.CHOICE:
            if len(question.choices) < 2 or correct is None:
                return "needs at least two '- [ ]' choices and one '- [x]'"
        case Kind.BLANK | Kind.LINE:
```

**Sources and API choice:** A new `case` in the existing `match` (Chapter 3).

**Original method and explanation:** No new API.

**Writing walkthrough:** `case Kind.RECALL:`; if the explanation is empty, return a message that says what to add.

**CODE TO INSERT (entire code for this step):**

```python
        case Kind.RECALL:
            if not question.explanation:
                return "a recall question needs the answer passage as '> ' lines"
```

**AFTER (the exact resulting surrounding code):**

```python
        case Kind.CHOICE:
            if len(question.choices) < 2 or correct is None:
                return "needs at least two '- [ ]' choices and one '- [x]'"
        case Kind.RECALL:
            if not question.explanation:
                return "a recall question needs the answer passage as '> ' lines"
        case Kind.BLANK | Kind.LINE:
```

**Explanation:** The message appears in Pack Studio and in the validator if you edit a draft and delete its `> ` lines.

**Verify:** After Step 23.4.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 23.3 — Recall in `is_correct`

**Operation:** INSERT
**File:** `core/checker.py`
**Where:** Function `is_correct()`, immediately **AFTER** the `case Kind.CHOICE:` branch and **BEFORE** `case _:`.
**Source baseline:** `core/checker.py` after Step 3.1.

**BEFORE (exact original neighboring lines copied from source):**

```python
        case Kind.CHOICE:
            return given == question.choices[0]
        case _:
            return check_typed(question, given)
```

**Sources and API choice:** As in Step 23.2.

**Original method and explanation:** No new API.

**Writing walkthrough:** `case Kind.RECALL:` returns `False`, with a comment why.

**CODE TO INSERT (entire code for this step):**

```python
        case Kind.RECALL:
            return False             # the player grades a recall question; nothing to check
```

**AFTER (the exact resulting surrounding code):**

```python
        case Kind.CHOICE:
            return given == question.choices[0]
        case Kind.RECALL:
            return False             # the player grades a recall question; nothing to check
        case _:
            return check_typed(question, given)
```

**Explanation:** Without it, `case _:` would compare the typed text with the empty `answers` tuple, which is also `False`, but only by accident.

**Verify:** After Step 23.4.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 23.4 — Recall in `solution`

**Operation:** INSERT
**File:** `core/checker.py`
**Where:** Function `solution()`, immediately **AFTER** the `case Kind.CHOICE:` branch and **BEFORE** `case _:`.
**Source baseline:** `core/checker.py` after Step 23.3.

**BEFORE (exact original neighboring lines copied from source):**

```python
        case Kind.CHOICE:
            return question.choices[0]
        case _:
            return question.answers[0]
```

**Sources and API choice:** As in Step 23.2.

**Original method and explanation:** No new API.

**Writing walkthrough:** `case Kind.RECALL:` returns the explanation.

**CODE TO INSERT (entire code for this step):**

```python
        case Kind.RECALL:
            return question.explanation
```

**AFTER (the exact resulting surrounding code):**

```python
        case Kind.CHOICE:
            return question.choices[0]
        case Kind.RECALL:
            return question.explanation
        case _:
            return question.answers[0]
```

**Explanation:** This prevents the `IndexError` described in section 1.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `77 passed`. Nothing uses the new kind yet; the existing tests prove nothing broke.
**Actual:** Not run on your machine. The reference build at this stage passed 77 tests.
**Do not change:** The other branches.

---

### IMPLEMENTATION STEP 23.5 — Create `importers/extract.py`

**Operation:** CREATE
**File:** `importers/extract.py`
**Where:** New file in `importers/`.
**Why:** One guide topic → one `DraftTopic` with cards and typing texts.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── extract.py   <-- CREATE
    └── guide_formats.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1, and from your own project:

```text
chunks(source) -> list[str]                    core/typing_texts.py (Chapter 12): functions and classes of a source
autoblank(code, targets) -> str | None         Chapter 22
diff_template(old, new) -> str | None          Chapter 21
is_complete_python(code) -> bool               Chapter 21
code_blocks, paragraphs, questions_in, quizzes Chapter 20
GuideTopic, Section                            Chapter 19
```

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Module docstring and imports: `hashlib`, `re`, `dataclass` and `field`, then the project functions above.

**Constants.** `SKIP_SECTION` matches the titles that never become explain cards. `KNOWLEDGE_CHECK` finds the knowledge-check sections. `OLD_LABEL`, `NEW_LABEL` and `COMPLETE_LABEL` classify code labels, with `\b` word boundaries so *knew* is not *new*. `BACKTICKED` captures a name in backticks with an optional `()`. `WORD` is a lowercase word of at least 4 characters; `STOP` lists the frequent words that would make every paragraph look related. `LIMITS`, `MAX_SNIPPETS` and `EXPLAIN_CHARS` hold the numbers from the behavior list.

**`DraftCard`**: `kind`, `line`, and the optional fields `text`, `code`, `old`, `answers`, `explanation`, `difficulty`, `ignore_case`, `fragment`. The property `local_id` is `kind-` plus 8 hex digits of the SHA-1 of text and code.

**`DraftTopic`**: `id`, `title`, `source`, and two lists with `default_factory`.

**`extract_topic(topic)`**:

1. Create the draft. The id is `guides.` plus the key, cut to 60 characters, without a dash at the end.
2. `passages`: every paragraph of every section that is not skipped, with its line. `targets`: every backticked name in those paragraphs, only the part after the last dot.
3. For each section: add its explain card; a typed card per quiz field (dropping answers with `|`, the answer separator); in a knowledge-check section, a recall card per question that has a matching passage; and the cards from the code (`_from_code`).
4. Typing texts: for every Python block, `chunks()` (skip a block that is not valid Python); keep texts of 3–25 lines that are not already in the list; at most `MAX_SNIPPETS`.
5. Sort the cards by line and apply the limits.

**`_explain(section)`**: nothing for the level-0 section or a skipped title. Collect paragraphs while the total stays under `EXPLAIN_CHARS` (always at least one). Under 25 words: nothing. Otherwise one card whose text starts with a level-3 heading with the section title.

**`_from_code(section, targets)`**: the Python blocks of the section. Build the OLD/NEW pairs as described in section 4. For each pair with a template, add a diff card (prompt, template, OLD code, difficulty 2, `fragment` when the solution is not complete Python) and remember the NEW block in `used` by its `id()`. Then, for each block of 3–40 lines that is not used: *example* in the label or section → an example card; a *complete* label and 6–30 lines → a blank card if `autoblank` finds enough blanks.

**`template_solution(template)`**: the `re.sub` from section 1.

**`best_passage(question, passages)`**: the words of the question without the stop words; for each non-table passage, count the shared words; keep the best with at least 2; return at most 800 characters.

**`_limit(cards)`**: count per kind and skip a card when its kind is full or its `local_id` was already kept.

**CODE TO ADD (complete new file):**

```python
"""Turn one guide topic into a draft lesson: cards, questions and typing texts."""
import hashlib
import re
from dataclasses import dataclass, field

from core.typing_texts import chunks
from importers.autoblank import autoblank
from importers.diffquiz import diff_template, is_complete_python
from importers.guide_content import code_blocks, paragraphs, questions_in, quizzes
from importers.guide_formats import GuideTopic, Section

SKIP_SECTION = re.compile(r"contents|reference|inventory|exercise|solution|knowledge check|checklist|"
                          r"checkpoint|progress|verification|expected|debug|how to use|^implementation step|"
                          r"^step \d", re.IGNORECASE)
KNOWLEDGE_CHECK = re.compile(r"knowledge check", re.IGNORECASE)
OLD_LABEL = re.compile(r"\b(old|before|existing|find exactly)\b", re.IGNORECASE)
NEW_LABEL = re.compile(r"\b(new|after|replace with|replacement|result|replace only)\b", re.IGNORECASE)
COMPLETE_LABEL = re.compile(r"complete|create this file|new file|full", re.IGNORECASE)
BACKTICKED = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)(?:\(\))?`")
WORD = re.compile(r"[a-z][a-z0-9_]{3,}")
STOP = {"this", "that", "with", "from", "what", "which", "when", "where", "does", "must", "should",
        "rather", "than", "into", "your", "have", "there", "their", "they", "only", "after", "before"}
LIMITS = {"explain": 12, "example": 3, "typed": 10, "recall": 6, "diff": 4, "blank": 3}
MAX_SNIPPETS = 6
EXPLAIN_CHARS = 1500


@dataclass
class DraftCard:
    kind: str                 # explain | example | typed | recall | blank | diff
    line: int                 # where it came from in the guide; cards are sorted by it
    text: str = ""            # explain: Markdown; example: code; questions: the prompt
    code: str = ""            # blank and diff: the template with {?...?}
    old: str = ""             # diff: the code before the change, shown on its own card first
    answers: tuple[str, ...] = ()
    explanation: str = ""
    difficulty: int = 1
    ignore_case: bool = False
    fragment: bool = False

    @property
    def local_id(self) -> str:
        """Stable while the question's content stays the same."""
        digest = hashlib.sha1(f"{self.text}\n{self.code}".encode()).hexdigest()[:8]
        return f"{self.kind}-{digest}"


@dataclass
class DraftTopic:
    id: str
    title: str
    source: str
    cards: list[DraftCard] = field(default_factory=list)
    snippets: list[str] = field(default_factory=list)


def extract_topic(topic: GuideTopic) -> DraftTopic:
    draft = DraftTopic(f"guides.{topic.key[:60].strip('-')}", topic.title, f"{topic.source}:{topic.line}")
    cards: list[DraftCard] = []
    passages = [(line, text) for section in topic.sections if not SKIP_SECTION.search(section.title)
                for line, text in paragraphs(section)]
    targets = {name.rsplit(".", 1)[-1] for _line, text in passages for name in BACKTICKED.findall(text)}
    for section in topic.sections:
        cards += _explain(section)
        for quiz in quizzes(section):
            answers = tuple(answer for answer in quiz.accepted if answer and "|" not in answer)
            if answers:                         # "|" separates answers in the pack format
                cards.append(DraftCard("typed", quiz.line, quiz.label, answers=answers,
                                       explanation=quiz.explanation, ignore_case=True))
        if KNOWLEDGE_CHECK.search(section.title):
            for line, question in questions_in(section):
                passage = best_passage(question, passages)
                if passage:
                    cards.append(DraftCard("recall", line, question, explanation=passage))
        cards += _from_code(section, targets)
    for block in (b for s in topic.sections for b in code_blocks(s) if b.lang == "python"):
        try:
            texts = chunks(block.code)
        except SyntaxError:
            continue
        for text in texts:
            if 3 <= text.count("\n") + 1 <= 25 and text not in draft.snippets:
                draft.snippets.append(text)
    del draft.snippets[MAX_SNIPPETS:]
    draft.cards = _limit(sorted(cards, key=lambda card: card.line))
    return draft


def _explain(section: Section) -> list[DraftCard]:
    """One reading card: the section's first paragraphs, up to about EXPLAIN_CHARS characters."""
    if section.level == 0 or SKIP_SECTION.search(section.title):
        return []
    parts, size = [], 0
    for _line, text in paragraphs(section):
        if size + len(text) > EXPLAIN_CHARS and parts:
            break
        parts.append(text)
        size += len(text)
    body = "\n\n".join(parts)
    if len(body.split()) < 25:
        return []
    return [DraftCard("explain", section.line, f"### {section.title}\n\n{body}")]


def _from_code(section: Section, targets: set[str]) -> list[DraftCard]:
    """Diff questions from OLD/NEW pairs, example cards, and auto-blanks from complete code."""
    cards = []
    blocks = [block for block in code_blocks(section) if block.lang == "python"]
    pairs = []                                  # [OLD block, the last NEW block after it]
    for block in blocks:
        if OLD_LABEL.search(block.label) and not NEW_LABEL.search(block.label):
            pairs.append([block, None])
        elif NEW_LABEL.search(block.label) and pairs:
            pairs[-1][1] = block
    used = set()
    for old_block, new_block in pairs:
        template = diff_template(old_block.code, new_block.code) if new_block else None
        if template:
            used.add(id(new_block))
            cards.append(DraftCard("diff", new_block.line, "The card before shows the code before this "
                                   "step. Fill in what the step changed.", code=template,
                                   old=old_block.code.strip("\n"), difficulty=2,
                                   fragment=not is_complete_python(template_solution(template))))
    for block in blocks:
        lines = block.code.strip("\n").count("\n") + 1
        if id(block) in used or not 3 <= lines <= 40:
            continue
        if "example" in block.label.lower() or "example" in section.title.lower():
            cards.append(DraftCard("example", block.line, block.code.strip("\n")))
        elif COMPLETE_LABEL.search(block.label) and 6 <= lines <= 30:
            template = autoblank(block.code, targets)
            if template:
                cards.append(DraftCard("blank", block.line, f"Complete the code from *{section.title}*.",
                                       code=template, difficulty=2))
    return cards


def template_solution(template: str) -> str:
    """The code with every blank replaced by its first answer."""
    return re.sub(r"\{\?(.+?)\?\}", lambda m: m.group(1).split("|")[0], template)


def best_passage(question: str, passages: list[tuple[int, str]]) -> str | None:
    """The paragraph that shares the most words with the question (at least two), or None."""
    wanted = {word for word in WORD.findall(question.lower().replace("`", "")) if word not in STOP}
    best, best_score = None, 1
    for _line, text in passages:
        if text.startswith("|"):
            continue                            # a table reads badly as an answer
        score = len(wanted & set(WORD.findall(text.lower().replace("`", ""))))
        if score > best_score:
            best, best_score = text, score
    return best[:800] if best else None


def _limit(cards: list[DraftCard]) -> list[DraftCard]:
    """At most LIMITS[kind] cards of each kind, and no question twice."""
    counts: dict[str, int] = {}
    kept, seen = [], set()
    for card in cards:
        if counts.get(card.kind, 0) >= LIMITS[card.kind] or card.local_id in seen:
            continue
        counts[card.kind] = counts.get(card.kind, 0) + 1
        seen.add(card.local_id)
        kept.append(card)
    return kept
```

**AFTER:** `importers/extract.py` contains exactly the block above.

**Explanation:** The cards are sorted by line **before** the limits are applied, so the first questions of a topic are kept and the lesson follows the guide.

**Verify:** After Step 23.7.

---

### IMPLEMENTATION STEP 23.6 — Create `importers/drafts.py`

**Operation:** CREATE
**File:** `importers/drafts.py`
**Where:** New file in `importers/`.
**Why:** The text of a draft topic file, and the review decisions.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── drafts.py   <-- CREATE
    └── extract.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. The block syntax is the one your topic parser reads (Chapter 4).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `hashlib`, `json`, `os`, `re`, `shutil`, `Path`, and `DraftCard` and `DraftTopic`.

`toml_string(text)`: `json.dumps(text, ensure_ascii=False)`.

`fenced(code, lang)`: find the longest run of backticks in the code and make the fence one longer, at least three. A guide example that contains a Markdown fence stays inside its block. Return the lines: opening fence with language, the code lines, closing fence.

`clean(text)`: one line of prompt text. Collapse whitespace and remove leading `>`, `:`, `-` and spaces, and a leading `docs:` or `answers:`. The topic parser treats lines starting with these as explanation, block marker, choice, docs link or answers.

`render_card(card)`: a `match` on the kind.
- `explain`: the text inside `::: explain` … `:::`, without lines that are exactly `:::`, because such a line would end the block early.
- `example`: the code in a fence.
- `typed`: the header with the id and `ignore_case`, the prompt, `answers:` with `" | "` between the answers, the explanation as `> ` lines.
- `recall`: header, prompt, explanation.
- `blank` and `diff`: the header with difficulty and `fragment`, the prompt, the template in a fence. A diff card is preceded by an example card with its OLD code.

An unknown kind raises `ValueError`: a programming error should be loud.

`render_topic(draft, track)`: the front matter with the four values through `toml_string`, a blank line, then every card followed by a blank line.

`file_hash(path)`: 16 hex digits of the SHA-256 of the file's bytes.

**`Review`**:
- `__init__`: remember the pack folder and the path of `review.json`; read it, or start with an empty dict if it is missing or broken.
- `drafts()`: the sorted topic drafts, then the sorted typing drafts.
- `target(draft)`: the same file name in the pack's `topics/` or `typing/` folder (`draft.parent.name` is `topics` or `typing`).
- `key(draft)`: `"topics/name.md"` or `"typing/name.py"`.
- `status(draft)`: as in the small example.
- `accept(draft)`: create the target folder, copy, store `accepted`. `reject(draft)`: delete the target, store `rejected`.
- `_decide` and `save`: store `{hash, decision}` and save atomically, with `sort_keys=True` so the file is easy to compare.

**CODE TO ADD (complete new file):**

```python
"""Write draft topic files in the pack format, and remember the review decisions."""
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from importers.extract import DraftCard, DraftTopic


def toml_string(text: str) -> str:
    """A TOML basic string: JSON escapes the same characters the same way."""
    return json.dumps(text, ensure_ascii=False)


def fenced(code: str, lang: str = "python") -> list[str]:
    """A code fence longer than any backtick run inside the code."""
    longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence + lang, *code.splitlines(), fence]


def clean(text: str) -> str:
    """One line of prompt text that the topic parser cannot mistake for a special line."""
    text = " ".join(text.split()).lstrip(">:- ")
    return text.removeprefix("docs:").removeprefix("answers:")


def render_card(card: DraftCard) -> list[str]:
    explanation = [f"> {line}" if line else ">" for line in card.explanation.splitlines()]
    match card.kind:
        case "explain":
            body = [line for line in card.text.splitlines() if line.strip() != ":::"]
            return ["::: explain", *body, ":::"]
        case "example":
            return ["::: example", *fenced(card.text), ":::"]
        case "typed":
            flags = " ignore_case" if card.ignore_case else ""
            return [f"::: typed id={card.local_id}{flags}", clean(card.text),
                    "answers: " + " | ".join(card.answers), *explanation, ":::"]
        case "recall":
            return [f"::: recall id={card.local_id}", clean(card.text), *explanation, ":::"]
        case "blank" | "diff":
            flags = " fragment" if card.fragment else ""
            head = [f"::: blank id={card.local_id} difficulty={card.difficulty}{flags}", clean(card.text),
                    *fenced(card.code), ":::"]
            return (["::: example", *fenced(card.old), ":::", ""] if card.kind == "diff" else []) + head
    raise ValueError(f"unknown card kind {card.kind!r}")


def render_topic(draft: DraftTopic, track: str) -> str:
    lines = ["+++", f"id = {toml_string(draft.id)}", f"title = {toml_string(draft.title)}",
             f"track = {toml_string(track)}", f"source = {toml_string(draft.source)}", "+++", ""]
    for card in draft.cards:
        lines += [*render_card(card), ""]
    return "\n".join(lines)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


class Review:
    """Accept or reject drafts. Decisions survive a new import unless the draft changed."""

    def __init__(self, pack_dir: Path):
        self.pack_dir = Path(pack_dir)
        self.path = self.pack_dir / "review.json"
        try:
            self.decisions: dict[str, dict] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.decisions = {}

    def drafts(self) -> list[Path]:
        folder = self.pack_dir / "drafts"
        return sorted(folder.glob("topics/*.md")) + sorted(folder.glob("typing/*.py"))

    def target(self, draft: Path) -> Path:
        """Where an accepted draft lives: topics/ or typing/ of the pack itself."""
        return self.pack_dir / draft.parent.name / draft.name

    def key(self, draft: Path) -> str:
        return f"{draft.parent.name}/{draft.name}"

    def status(self, draft: Path) -> str:
        """new, changed, accepted or rejected."""
        entry = self.decisions.get(self.key(draft))
        if entry is None:
            return "new"
        if entry["hash"] != file_hash(draft):
            return "changed"
        return entry["decision"]

    def accept(self, draft: Path) -> None:
        target = self.target(draft)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(draft, target)
        self._decide(draft, "accepted")

    def reject(self, draft: Path) -> None:
        self.target(draft).unlink(missing_ok=True)
        self._decide(draft, "rejected")

    def _decide(self, draft: Path, decision: str) -> None:
        self.decisions[self.key(draft)] = {"hash": file_hash(draft), "decision": decision}
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.decisions, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(temporary, self.path)
```

**AFTER:** `importers/drafts.py` contains exactly the block above.

**Explanation:** The hash is taken from the **draft** file at the moment of the decision. A new import that writes the same text gives the same hash, so your decision is kept; a guide change that alters the draft makes it *changed*.

**Verify:** After Step 23.7.

---

### IMPLEMENTATION STEP 23.7 — Create `tests/test_drafts.py`

**Operation:** CREATE
**File:** `tests/test_drafts.py`
**Where:** New file in `tests/`.
**Why:** The first chapter of the sample guide becomes a draft with every card kind, and the topic parser accepts it.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_drafts.py   <-- CREATE
    └── test_diffquiz.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** pytest's `tmp_path` fixture (Chapter 4).

**Original method and explanation:** No new API.

**Writing walkthrough:** Extract the first topic of the sample guide. Assert that the five generated kinds are all there and that there is a typing text. Write the rendered topic into `tmp_path` and load it with `load_topic`; that raises `PackError` if anything is malformed. Check the id, then find the recall question and check that its passage is the *Why tokens matter* paragraph.

**CODE TO ADD (complete new file):**

```python
"""A guide topic becomes a draft topic file that the pack loader accepts."""
from core.pack_markdown import load_topic
from core.question import Kind
from importers.drafts import render_topic
from importers.extract import extract_topic
from importers.guide_formats import split_topics
from tests.guide_sample import GUIDE


def test_extract_and_render_a_valid_topic(tmp_path):
    draft = extract_topic(split_topics(GUIDE, "guide.md")[0])
    kinds = [card.kind for card in draft.cards]
    assert {"explain", "diff", "blank", "typed", "recall"} <= set(kinds)
    assert draft.snippets                                    # the complete example is a typing text
    path = tmp_path / "tokens.md"
    path.write_text(render_topic(draft, "guides"), encoding="utf-8")
    topic = load_topic(path)                                 # raises PackError if the draft is broken
    assert topic.id == "guides.tokens"
    recall = next(q for q in topic.questions if q.kind is Kind.RECALL)
    assert "lexer reads characters" in recall.explanation
```

**AFTER:** `tests/test_drafts.py` contains exactly the block above.

**Explanation:** `load_topic` runs every check of Chapter 4, including `ast.parse` of the blank solutions. A draft that loads here loads in the game.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `78 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 78 tests.

### 6. Expected behavior and debugging

- **`PackError: … unknown block kind 'recall'`:** Step 23.1 is missing.
- **`PackError: … the code needs at least one {?...?} blank` for a diff question:** the template was written without `fenced()`, so the topic parser did not see a code block.
- **`TOMLDecodeError` in the front matter:** the title was written with an f-string and quotes (`title = "{title}"`) instead of `toml_string`. A title with `"` breaks it.
- **A long explain card swallows the next question:** an explain text contained a line `:::`, which `render_card` must drop.
- **Statistics are lost after every import:** `local_id` includes the line number. It must depend only on the content.
- **Every draft is *changed* after a new import:** the hash includes something that changes on every run, such as a date in the file.

### 7. Checkpoint

- **Taught:** Content hashes as stable ids and as change detectors; writing a TOML string with `json.dumps`; `re.sub` with a function; extending a `match`-based design by one kind in three places; copy, delete and atomic save for a review workflow.
- **Implemented:** Not yet: Steps 23.1–23.7 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 78 tests.
- **Pending:** Chapter 24 runs this for every guide and writes the files.
