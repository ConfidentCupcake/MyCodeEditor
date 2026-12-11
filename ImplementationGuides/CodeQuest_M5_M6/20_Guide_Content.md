# CHAPTER 20: Prose, code blocks, guide quizzes and knowledge checks

## LESSON 20: Reading the inside of a section

**Behavior:**

- Chapter 19 gives each section as a list of body lines. This chapter reads four kinds of content from those lines. Each is used by a later chapter:
  - **Code blocks**, with their language (`python`, `powershell`, …), their code, the line of the opening fence and their **label**. The label is the last non-empty prose line before the fence, such as `**OLD**`, `**NEW**` or `**Create this file:**`. Chapter 23 pairs OLD and NEW blocks by their labels.
  - **Prose paragraphs**, with the line where each starts. Code blocks, HTML comments (one line or several) and `<details>` blocks are not prose. A paragraph that ends with `:` only introduces the next code block (*"Replace only that block with:"*), so it is dropped. Chapter 23 turns paragraphs into reading cards and recall answers.
  - **Guide quizzes.** Your interactive guide (`NewTopics/MyCodeEditor_Learning_Guide_Interactive_Guides_and_Detachable_Tabs.md`) stores its *Jetzt bist du dran* quizzes as HTML comments. A comment starts with a line `<!-- guide-quiz:1`, then JSON with a list of `fields` (each with a `label`, a list of `accepted` answers and an `explanation`), then `-->`. The guide also *mentions* that marker inside sentences and code examples; those mentions are not quizzes. Only a line that **starts** with the marker and lies **outside** code fences counts. Broken JSON is skipped, not fatal.
  - **Knowledge-check questions**: numbered or bulleted list items that end with `?`. Several of your rewritten topics end with a `## Knowledge check` section of such questions, without answers.
- Measured on your 33 guides: 36 quiz fields (all in the interactive guide), 34 knowledge-check questions, 3,165 code blocks (2,985 of them Python) and about 8,150 prose paragraphs.

**Baseline:** Chapter 19 is done. 74 tests pass.

### 1. From the behavior to the API

The four readers share one loop shape: go through `section.numbered()`, keep track of the open fence with `closes()` from Chapter 19, and decide what each line is. What is new is parsing the quiz **data**.

- "The quiz is JSON" → **`json.loads`**, which turns the text into dicts and lists. Chapter 5 used it for `progress.json`.
- "Broken JSON must not stop the import" → catch **`json.JSONDecodeError`**, as `Progress.load` does in Chapter 5.
- "The JSON ends with `-->`" → **`str.removesuffix("-->")`** before parsing.
- "Only trust data of the right shape" → **`isinstance`** and **`all`**: a `label` must be a string, `accepted` a non-empty list of strings.
- "Prose lines one by one, without building a list first" → a **generator function** with `yield`. `paragraphs()` consumes it.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Parse JSON text | `json.loads(s)` | `str` → dict/list/str/… | [json.loads](https://docs.python.org/3.14/library/json.html#json.loads) |
| Invalid JSON | `json.JSONDecodeError` | Subclass of `ValueError` | [json.JSONDecodeError](https://docs.python.org/3.14/library/json.html#json.JSONDecodeError) |
| Cut the comment end | `str.removesuffix(suffix)` | Only if it ends with it | [str.removesuffix](https://docs.python.org/3.14/library/stdtypes.html#str.removesuffix) |
| Check the shape | `isinstance(obj, classinfo)`, `all(iterable)` | `True`/`False` | [isinstance](https://docs.python.org/3.14/library/functions.html#isinstance), [all](https://docs.python.org/3.14/library/functions.html#all) |
| Lines one at a time | `yield` in a function | Makes a generator | [Generator functions](https://docs.python.org/3.14/reference/expressions.html#yield-expressions) |

**Original declarations**

```text
json.loads(s, *, cls=None, object_hook=None, parse_float=None, parse_int=None, parse_constant=None,
           object_pairs_hook=None, **kw)
exception json.JSONDecodeError(msg, doc, pos)
str.removesuffix(suffix, /)
isinstance(object, classinfo, /)
all(iterable, /)
```

**Documentation and use, one by one:**

- **`json.loads`** ([docs](https://docs.python.org/3.14/library/json.html#json.loads)): "deserialize s (a str, bytes or bytearray instance containing a JSON document) to a Python object". Only `s` is passed; the keyword arguments change how numbers and objects are built, which the quiz does not need. A JSON object becomes a `dict`, an array a `list`, a string a `str`. The 3.15 documentation lists one more keyword argument (`array_hook`), which does not exist in 3.14. That is why this guide links the 3.14 pages.
- **`json.JSONDecodeError`** ([docs](https://docs.python.org/3.14/library/json.html#json.JSONDecodeError)): "Subclass of ValueError with the following additional attributes: msg … doc … pos … lineno … colno". A quiz with a typo is skipped, and the rest of the guide is still imported.
- **`str.removesuffix`** ([docs](https://docs.python.org/3.14/library/stdtypes.html#str.removesuffix)): "If the string ends with the suffix string and that suffix is not empty, return string[:-len(suffix)]. Otherwise, return a copy of the original string". `"{...}\n-->".removesuffix("-->")` leaves the JSON and a newline, which JSON allows.
- **`isinstance`** and **`all`**: `json.loads` returns whatever the text contains. A field with `"accepted": "is"` (a string instead of a list) would make every *character* an answer. Checking `isinstance(accepted, list)` and `all(isinstance(answer, str) for answer in accepted)` keeps such a field out.
- **Generators** ([reference](https://docs.python.org/3.14/reference/expressions.html#yield-expressions)): a function that contains `yield` returns a generator. Each `yield number, line` hands one pair to the loop that consumes it and pauses there. `prose_lines()` decides *which* lines are prose; `paragraphs()` decides *how* to group them. Each function has one job.

**The `<details>` counter.** Your guides fold long outputs into `<details>` … `</details>` blocks, sometimes one inside another. `details` counts how deep we are. `details -= stripped.startswith("</details>")` subtracts 1 on a closing tag and 0 otherwise: `bool` is a subclass of `int`, so `True` counts as 1.

### 2. Writing the small example, from the first line

`playground/quiz_demo.py` finds headings and one guide quiz in a text where a heading-like line hides inside a code fence.

Import `json` and `re`. Copy `FENCE` and `HEADING` from Chapter 19.

The guide text has a chapter heading, a prose line, a Python block with a `# CHAPTER 99` comment, a quiz comment over three lines, and a `## Knowledge check` heading.

Two state variables: `fence` (as before) and `quiz`. `quiz` is `None` outside a quiz comment and a list of collected JSON lines inside one.

In the loop, handle the fence first, as in Chapter 19. Outside a fence: if the stripped line is exactly the marker, start collecting (`quiz = []`). While collecting, the line `-->` ends the comment: join the lines, parse them with `json.loads`, print the first field, and set `quiz` back to `None`. Any other line while collecting is added to `quiz`. Only when none of this applies, test for a heading.

### 3. Complete small runnable example

`playground/quiz_demo.py`:

````python
"""Headings and guide-quiz comments outside code fences only."""
import json
import re

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")

GUIDE = """# CHAPTER 01: Tokens
Some prose.
```python
# CHAPTER 99: this is a comment in code
```
<!-- guide-quiz:1
{"fields": [{"label": "Which operator compares identity?", "accepted": ["is"]}]}
-->
## Knowledge check
"""

fence, quiz = None, None
for number, line in enumerate(GUIDE.splitlines(), 1):
    match = FENCE.match(line)
    if fence:                                     # inside a code block: only look for its end
        if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                and not match.group(2).strip():
            fence = None
        continue
    if match:
        fence = match.group(1)
    elif line.strip() == "<!-- guide-quiz:1":
        quiz = []
    elif quiz is not None:
        if line.strip() == "-->":
            print(number, "quiz:", json.loads("\n".join(quiz))["fields"][0])
            quiz = None
        else:
            quiz.append(line)
    elif heading := HEADING.match(line):
        print(number, "heading level", len(heading.group(1)), repr(heading.group(2)))
````

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\quiz_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
1 heading level 1 'CHAPTER 01: Tokens'
8 quiz: {'label': 'Which operator compares identity?', 'accepted': ['is']}
9 heading level 2 'Knowledge check'
```

The quiz is reported on line 8, where `-->` ends it. `# CHAPTER 99` is not a heading. Move the three quiz lines *into* the Python block and run it again: the quiz is no longer found. This is how the importer ignores quiz examples that your guide shows as code.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Exact marker line | `stripped.startswith(QUIZ_START)` | Your guide may put JSON right after the marker on the same line |
| Line `-->` | A line that **ends** with `-->` | The same for the closing line |
| Prints the field | `QuizField(line, label, accepted, explanation)` | The line of the marker, for the card order |
| `json.loads` without checks | `_quiz_fields()` | Skips broken JSON and badly shaped fields |
| — | `code_blocks()`, `prose_lines()`, `paragraphs()`, `questions_in()` | The other three readers |

**Labels are taken from prose only.** `code_blocks()` sets `label` to the last non-empty line **outside** a fence. Your guides write `**OLD**` and the like on their own line right above the block, so that line is the label.

**Why `code_blocks` stores the language.** The importer turns only `python` blocks into questions and typing texts. `powershell` commands and `text` outputs are skipped by Chapter 23.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 20.1 | CREATE | `importers/guide_content.py` | `CodeBlock`, `QuizField`, `code_blocks`, `prose_lines`, `paragraphs`, `quizzes`, `questions_in` | The four readers | new |
| 20.2 | CREATE | `tests/test_guide_content.py` | 1 test | | new |

**Source baseline:** Chapter 19 (`importers/guide_formats.py` after Step 19.2).

---

### IMPLEMENTATION STEP 20.1 — Create `importers/guide_content.py`

**Operation:** CREATE
**File:** `importers/guide_content.py`
**Where:** New file in `importers/`.
**Why:** Prose, code blocks, quizzes and knowledge-check questions of one section.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── guide_content.py   <-- CREATE
    └── guide_formats.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1. From your own project (Chapter 19):

```text
FENCE                          the fence pattern, group 1 = marker, group 2 = info string
Section.numbered()             (line number, text) for every body line
closes(match, fence) -> bool   does this fence line close the open block?
```

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Module docstring, then imports: `json`, `re`, `dataclass`, and `FENCE`, `Section` and `closes` from `importers.guide_formats`.

Two constants: `QUIZ_START = "<!-- guide-quiz:1"` and `LIST_ITEM`, which matches a line that starts with `1.`, `1)`, `-` or `*` and captures the item text.

**`CodeBlock`** and **`QuizField`**: two small dataclasses with the fields from the behavior list. `accepted` is a tuple, so a field cannot be changed by accident.

**`code_blocks(section)`**: state `fence`, `label`, `start`, `code` and `lang`. Inside a fence: if this line closes it, append a `CodeBlock` with the collected lines joined by `\n`, and reset `fence`; otherwise collect the line. A fence line outside opens a block: remember the marker and the line number, start a new list, and take the first word of the info string, lowercased, as the language (an empty string if there is none). Any other non-empty line is prose and becomes the new `label`.

**`prose_lines(section)`**: a generator. Skip fence lines and everything inside fences. Skip HTML comments: a line that starts with `<!--` starts one, and it ends on the line that contains `-->` (often the same line). Skip `<details>` blocks with the counter from section 1. `yield` every other line with its number.

**`paragraphs(section)`**: collect non-empty prose lines into `lines` and remember the number of the first one. A blank line ends a paragraph. The trick `[*prose_lines(section), (0, "")]` adds one extra blank line at the end, so the last paragraph is ended by the same code. Keep a paragraph unless it ends with `:` or starts with `:::`.

**`quizzes(section)`**: state `fence` and `data` (the collected JSON lines, or `None`). Fences are skipped only while no quiz is being collected. Outside a fence, a stripped line that starts with the marker starts `data` with the rest of that line. While collecting, add each stripped line. When a line ends with `-->`, join `data`, cut `-->` with `removesuffix`, and add the fields that `_quiz_fields` returns.

**`_quiz_fields(text, line)`**: `json.loads` inside `try`; on `JSONDecodeError` return an empty list. If the result is a dict, go through its `fields`. Keep a field only if its `label` is a string and `accepted` is a non-empty list of strings. Strip every text. The leading underscore marks it as a helper for this module only.

**`questions_in(section)`**: for every prose line that matches `LIST_ITEM`, strip the item and any `*` around it (some guides write the question in bold). Keep it if it ends with `?`.

**CODE TO ADD (complete new file):**

```python
"""Read the parts of a guide section: prose paragraphs, code blocks and guide-quiz comments."""
import json
import re
from dataclasses import dataclass

from importers.guide_formats import FENCE, Section, closes

QUIZ_START = "<!-- guide-quiz:1"
LIST_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+(.+)$")


@dataclass
class CodeBlock:
    lang: str                 # the info string's first word: "python", "powershell", ""
    code: str
    line: int                 # line of the opening fence
    label: str                # the last prose line before the fence, e.g. "**OLD**"


@dataclass
class QuizField:
    line: int
    label: str
    accepted: tuple[str, ...]
    explanation: str


def code_blocks(section: Section) -> list[CodeBlock]:
    blocks, fence, label, start, code, lang = [], None, "", 0, [], ""
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                blocks.append(CodeBlock(lang, "\n".join(code), start, label))
                fence = None
            else:
                code.append(line)
        elif match:
            fence, start, code = match.group(1), number, []
            words = match.group(2).split()
            lang = words[0].lower() if words else ""
        elif line.strip():
            label = line.strip()
    return blocks


def prose_lines(section: Section):
    """(line number, text) of the lines outside code fences, HTML comments and <details> blocks."""
    fence, comment, details = None, False, 0
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        stripped = line.strip()
        if comment:
            comment = "-->" not in stripped
            continue
        if stripped.startswith("<!--"):
            comment = "-->" not in stripped
            continue
        if stripped.startswith("<details"):
            details += 1
        if details:
            details -= stripped.startswith("</details>")
            continue
        yield number, line


def paragraphs(section: Section) -> list[tuple[int, str]]:
    """Prose paragraphs as (first line, text). Lines that only introduce a code block are dropped."""
    result, lines, first = [], [], 0
    for number, line in [*prose_lines(section), (0, "")]:
        if line.strip():
            if not lines:
                first = number
            lines.append(line.rstrip())
            continue
        text = "\n".join(lines).strip()
        lines = []
        if text and not text.endswith(":") and not text.startswith(":::"):
            result.append((first, text))
    return result


def quizzes(section: Section) -> list[QuizField]:
    """Fields of every top-level <!-- guide-quiz:1 {json} --> comment in the section."""
    fields, fence, data, start = [], None, None, 0
    for number, line in section.numbered():
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
            continue
        if match and data is None:
            fence = match.group(1)
            continue
        stripped = line.strip()
        if data is None and stripped.startswith(QUIZ_START):
            data, start = [stripped[len(QUIZ_START):]], number
        elif data is not None:
            data.append(stripped)
        if data is not None and stripped.endswith("-->"):
            text = "\n".join(data).removesuffix("-->")
            fields += _quiz_fields(text, start)
            data = None
    return fields


def _quiz_fields(text: str, line: int) -> list[QuizField]:
    try:
        quiz = json.loads(text)
    except json.JSONDecodeError:
        return []
    result = []
    for entry in quiz.get("fields", []) if isinstance(quiz, dict) else []:
        label, accepted = entry.get("label"), entry.get("accepted")
        if isinstance(label, str) and isinstance(accepted, list) and accepted \
                and all(isinstance(answer, str) for answer in accepted):
            result.append(QuizField(line, label.strip(), tuple(a.strip() for a in accepted),
                                    str(entry.get("explanation", "")).strip()))
    return result


def questions_in(section: Section) -> list[tuple[int, str]]:
    """List items that end with '?', as (line, text): a knowledge check."""
    result = []
    for number, line in prose_lines(section):
        if item := LIST_ITEM.match(line):
            text = item.group(1).strip().strip("*").strip()
            if text.endswith("?"):
                result.append((number, text))
    return result
```

**AFTER:** `importers/guide_content.py` contains exactly the block above.

**Explanation:** `prose_lines()` is used by `paragraphs()` and `questions_in()`, so a question inside a `<details>` block or a code example is never asked.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; from importers.guide_formats import split_sections; from importers.guide_content import quizzes; p = Path(r'C:\Users\DaSchuhbauer\MyCodeEditor\NewTopics\MyCodeEditor_Learning_Guide_Interactive_Guides_and_Detachable_Tabs.md'); f = [q for s in split_sections(p.read_text(encoding='utf-8')) for q in quizzes(s)]; print(len(f), f[0].line, f[0].accepted)"
```

**Expected:** `36 197 ('is',)`. Your guide has 36 quiz fields; the first quiz starts on line 197.
**Actual:** Not run on your machine. The reference build printed `36 197 ('is',)`.

---

### IMPLEMENTATION STEP 20.2 — Create `tests/test_guide_content.py`

**Operation:** CREATE
**File:** `tests/test_guide_content.py`
**Where:** New file in `tests/`.
**Why:** The four readers on the sample guide of Step 19.3.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_guide_content.py   <-- CREATE
    └── test_guide_formats.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** Make a dict from section title to section with a dict comprehension, so the test can pick sections by name. Then check, in order: the two labels in *Step 1* are `**OLD**` and `**NEW**`, and the second block is Python and contains `math.pi`; the first paragraph of *Why tokens matter* starts with "A lexer reads"; the quiz in *The complete lexer* has the right label and answer; the knowledge check finds the question.

**CODE TO ADD (complete new file):**

```python
"""Reading prose, code blocks, guide quizzes and knowledge checks from a section."""
from importers.guide_content import code_blocks, paragraphs, questions_in, quizzes
from importers.guide_formats import split_sections
from tests.guide_sample import GUIDE


def test_content_readers():
    sections = {s.title: s for s in split_sections(GUIDE)}
    blocks = code_blocks(sections["Step 1"])
    assert [b.label for b in blocks] == ["**OLD**", "**NEW**"]
    assert blocks[1].lang == "python" and "math.pi" in blocks[1].code
    assert paragraphs(sections["Why tokens matter"])[0][1].startswith("A lexer reads")
    fields = quizzes(sections["The complete lexer"])
    assert fields[0].label == "Which operator compares identity?" and fields[0].accepted == ("is",)
    assert questions_in(sections["Knowledge check"])[0][1].startswith("Why does a lexer")
```

**AFTER:** `tests/test_guide_content.py` contains exactly the block above.

**Explanation:** The quiz belongs to the section *The complete lexer*, because the quiz comment comes after that heading and before *Knowledge check*.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `75 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 75 tests.

### 6. Expected behavior and debugging

- **0 quiz fields in your interactive guide:** the marker test compares the whole line with `==`, but the line has trailing spaces; strip it first. Or `quizzes()` skips the quiz because `prose_lines()` already treats `<!--` as a comment: the two readers are separate on purpose.
- **Quiz examples from code blocks become questions:** the fence test in `quizzes()` is missing.
- **A paragraph contains code:** `prose_lines()` does not skip the lines *inside* a fence, only the fence lines.
- **Everything after a `<details>` block disappears:** the counter is decreased on the opening tag too, or never decreased. Only `</details>` decreases it.
- **A label is a line of code:** `label` is also set inside the fence branch.

### 7. Checkpoint

- **Taught:** Reading structured data hidden in HTML comments; `json.loads` and `JSONDecodeError`; validating untrusted data with `isinstance` and `all`; generator functions that separate "which lines" from "how to group them"; counting nested blocks with `bool` arithmetic.
- **Implemented:** Not yet: Steps 20.1–20.2 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 75 tests and read 36 quiz fields and 34 knowledge-check questions from your guides.
- **Pending:** Chapter 21 compares OLD and NEW code to make diff questions.
