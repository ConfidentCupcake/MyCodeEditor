# CHAPTER 19: Reading your guides: sections and topics

## LESSON 19: Fence-aware sections, and one topic per chapter

**Behavior:**

- The guide importer (Chapter 24) reads your Markdown implementation guides. This chapter does the first step for **one** guide text: split it into **sections** and group the sections into **topics**.
- A section is one heading with the lines below it, up to the next heading: its level (1 for `#`, 2 for `##`, …), its title, the line number of the heading, and the body lines. The text before the first heading is a section of level 0.
- A line that starts with `#` **inside a code block** is code, not a heading. Your guides contain hundreds of Python blocks, and almost every one has `# comment` lines.
- A code block starts with a **fence**: at least three backticks or tildes, indented by at most three spaces, optionally followed by an info string such as `python`. It ends with a fence of the **same character**, **at least as long**, with **nothing after it**. A fence like ```` ```python ```` inside a four-backtick block is content.
- One topic per guide chapter. Your guides use three layouts, and the splitter recognizes them in this order:
  1. **`## Topic NN: …` headings** (the 63-topic and the 30-topic collections): one topic per such heading.
  2. **Two or more `# CHAPTER NN` headings** in one file (the interactive-guides guide has 12): one topic per chapter.
  3. **Everything else** (one rewritten topic per file, Bug Sweeper, …): the whole file is one topic, titled by its first `#` heading, or by the file name if it has none.
- The same topic appears in several guides. The numbers do not help: "Topic 03" is *Breadcrumb navigation* in the 30-topic guide and *Provider-neutral diagnostics* in the 63-topic guide. So each topic gets a **key from its title**: without a `MyCodeEditor —` prefix, without the `Topic NN:` or `CHAPTER NN:` prefix, cut at the first ` — ` if a title of at least two words remains, lowercase words joined with `-`. *Topic 01: Unified design system* and *Topic 12: Unified design system* both become `unified-design-system`. Chapter 24 keeps one topic per key.
- Measured on your 33 guides: **135 topics, 98 different keys**, so 37 topics are duplicates of another guide's topic.

**Baseline:** M4 is finished (Chapter 18). `python -m pytest` reports 72 passed.

### 1. From the behavior to the API

The splitter reads text line by line and remembers one thing between lines: **are we inside a code block, and which fence opened it?**

- "Is this line a fence, and which characters?" → a regular expression with groups: **`re.compile`**, **`Pattern.match`**, **`Match.group`**. Chapter 12 used `re` for the typing texts; here the groups matter.
- "Is this line a heading?" → a second pattern. The **assignment expression** `heading := HEADING.match(line)` tests and keeps the match in one line.
- "Line numbers, starting at 1" → **`enumerate(text.splitlines(), 1)`**. The line numbers end up in every question the importer writes, so you can find the source of a question in the guide.
- "A section has a list of body lines" → a dataclass with **`field(default_factory=list)`**. A plain `= []` default is refused by `dataclass`, because every section would share the same list.
- "Normalize a title" → **`re.sub`** (remove the prefix), **`re.split(..., maxsplit=1)`** (cut at the first dash), **`re.findall`** (the words).
- "The first level-1 section, if any" → **`next(generator, None)`**, as in Chapter 15.
- "A title from the file name" → **`Path.stem`**.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Compile a pattern once | `re.compile(pattern, flags=0)` | Returns a `Pattern` | [re.compile](https://docs.python.org/3.14/library/re.html#re.compile) |
| Match at the start of a line | `Pattern.match(string)` | `Match` or `None` | [Pattern.match](https://docs.python.org/3.14/library/re.html#re.Pattern.match) |
| Read a group | `Match.group(n)` | Text of group `n` | [Match.group](https://docs.python.org/3.14/library/re.html#re.Match.group) |
| Cut once | `re.split(pattern, string, maxsplit=1)` | At most one split | [re.split](https://docs.python.org/3.14/library/re.html#re.split) |
| All words | `re.findall(pattern, string)` | List of matches | [re.findall](https://docs.python.org/3.14/library/re.html#re.findall) |
| Lines | `str.splitlines()` | Without line breaks | [str.splitlines](https://docs.python.org/3.14/library/stdtypes.html#str.splitlines) |
| Numbering | `enumerate(iterable, start)` | Pairs `(n, item)` | [enumerate](https://docs.python.org/3.14/library/functions.html#enumerate) |
| A list per object | `dataclasses.field(default_factory=list)` | New list per instance | [dataclasses.field](https://docs.python.org/3.14/library/dataclasses.html#dataclasses.field) |
| Test and keep | `name := expression` | Assigns inside an expression | [Assignment expressions](https://docs.python.org/3.14/reference/expressions.html#assignment-expressions) |
| File name without suffix | `PurePath.stem` | `"Bug_Sweeper"` | [PurePath.stem](https://docs.python.org/3.14/library/pathlib.html#pathlib.PurePath.stem) |
| The fence rules | CommonMark 0.31.2, section 4.5 | Opening and closing fences | [Fenced code blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) |

**Original declarations**

```text
re.compile(pattern, flags=0)
Pattern.match(string[, pos[, endpos]])
Match.group([group1, ...])
re.sub(pattern, repl, string, count=0, flags=0)
re.split(pattern, string, maxsplit=0, flags=0)
re.findall(pattern, string, flags=0)
str.splitlines(keepends=False)
enumerate(iterable, start=0)
dataclasses.field(*, default=MISSING, default_factory=MISSING, init=True, repr=True, hash=None, compare=True,
                  metadata=None, kw_only=MISSING, doc=None)
```

All Python links in Chapters 19–27 go to the **Python 3.14** documentation, the version your project runs. The page `docs.python.org/3/` already shows Python 3.15, and some signatures differ there. For example, 3.15 marks `Pattern.match` as "soft deprecated" in favour of a new name `prefixmatch`, and that name does not exist in 3.14.

**Documentation and use, one by one:**

- **The fence rules** ([CommonMark 4.5](https://spec.commonmark.org/0.31.2/#fenced-code-blocks)): "A code fence is a sequence of at least three consecutive backtick characters (`` ` ``) or tildes (`~`). (Tildes and backticks cannot be mixed.) A fenced code block begins with a code fence, preceded by up to three spaces of indentation." The closing fence must be "of the same type as the code block began with (backticks or tildes), and with at least as many backticks or tildes as the opening code fence", and it may not have an info string. These three sentences become the pattern `^ {0,3}(`{3,}|~{3,})(.*)$` and the function `closes()`.
- **`re.compile`** ([docs](https://docs.python.org/3.14/library/re.html#re.compile)): `pattern` is the regular expression as a string; `flags` changes how it matches (`re.IGNORECASE` for the topic headings, because some guides write `Chapter`). The patterns are compiled once, at import time, as module constants.
- **`Pattern.match`** ([docs](https://docs.python.org/3.14/library/re.html#re.Pattern.match)): "If zero or more characters at the beginning of string match this regular expression, return a corresponding Match. Return None if the string does not match the pattern". Only the beginning of the line counts, which is what a fence or heading needs. `pos` and `endpos` are not used.
- **`Match.group`** ([docs](https://docs.python.org/3.14/library/re.html#re.Match.group)): "If there is a single argument, the result is a single string". In `FENCE`, group 1 is the fence itself (```` ``` ```` or `~~~~`), group 2 the rest of the line. In `HEADING`, group 1 is the run of `#` (its length is the level) and group 2 the title.
- **`re.sub`** ([docs](https://docs.python.org/3.14/library/re.html#re.sub)): replaces matches of `pattern` in `string` with `repl`. `TITLE_PREFIX.sub("", title)` removes the prefix; the compiled form has the same method on the `Pattern`.
- **`re.split`** ([docs](https://docs.python.org/3.14/library/re.html#re.split)): "If maxsplit is nonzero, at most maxsplit splits occur, and the remainder of the string is returned as the final element of the list." `re.split(r"\s+[—–-]\s+", text, maxsplit=1)[0]` is everything before the first dash that has spaces around it. A hyphen inside a word (`fence-aware`) has no spaces and is kept.
- **`re.findall`** ([docs](https://docs.python.org/3.14/library/re.html#re.findall)): "If there are no groups, return a list of strings matching the whole pattern." `re.findall(r"[a-z0-9]+", text.lower())` is the list of words, with all punctuation dropped.
- **`str.splitlines`** ([docs](https://docs.python.org/3.14/library/stdtypes.html#str.splitlines)): "Line breaks are not included in the resulting list unless keepends is given and true." It also splits at `\r\n`, so guides with Windows line endings work.
- **`enumerate(..., 1)`** ([docs](https://docs.python.org/3.14/library/functions.html#enumerate)): `start=1` makes the numbers match the line numbers your editor shows.
- **`field(default_factory=list)`** ([docs](https://docs.python.org/3.14/library/dataclasses.html#dataclasses.field)): "default_factory: If provided, it must be a zero-argument callable that will be called when a default value is needed for this field." Every `Section` gets its own new list.
- **`:=`** ([reference](https://docs.python.org/3.14/reference/expressions.html#assignment-expressions)): `elif heading := HEADING.match(line):` runs the match, stores it in `heading` and tests it. Without it, you would match twice or need a nested `if`.
- **`PurePath.stem`** ([docs](https://docs.python.org/3.14/library/pathlib.html#pathlib.PurePath.stem)): "The final path component, without its suffix". It is used only for a guide without any `#` heading.

### 2. Writing the small example, from the first line

`playground/sections_demo.py` splits a five-heading text whose code block contains a `#` comment.

Import `re`. Write the two patterns as constants, `FENCE` and `HEADING`, exactly as in section 1.

Put a short guide in a string: one line of intro text, a `# CHAPTER 01` heading, a `## Why` heading, a Python block whose only line is a `#` comment, and a `# CHAPTER 02` heading.

Create the result list with one entry for the text before the first heading: `[0, "", []]`, meaning level 0, no title, no lines yet. Create `fence = None`: we are not inside a block.

Loop over the lines. First try the fence pattern, because a fence line can never be a heading. Then three cases:

- **Inside a block** (`fence` is set): the only interesting question is whether this line closes it. It closes if it is a fence of the same character (`match.group(1)[0] == fence[0]`), at least as long, and has nothing after it. If so, set `fence` back to `None`. In both cases the line belongs to the current section.
- **A fence line outside a block** opens a block: remember `match.group(1)`.
- **A heading** outside a block starts a new section: append `[level, title, []]` and `continue`, so the heading line itself is not added to the body.

Every other line is appended to the body of the last section. At the end, print level, title and the number of body lines of every section.

### 3. Complete small runnable example

`playground/sections_demo.py`:

````python
"""Split Markdown into sections; a '#' line inside a code fence is not a heading."""
import re

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")

GUIDE = """Intro text.
# CHAPTER 01: Tokens
## Why
```python
# not a heading, a comment
```
# CHAPTER 02: Parsing
"""

sections = [[0, "", []]]                        # level, title, body lines
fence = None
for line in GUIDE.splitlines():
    match = FENCE.match(line)
    if fence:
        if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                and not match.group(2).strip():
            fence = None                        # this line closes the block
    elif match:
        fence = match.group(1)                  # this line opens a block
    elif heading := HEADING.match(line):
        sections.append([len(heading.group(1)), heading.group(2), []])
        continue
    sections[-1][2].append(line)

for level, title, body in sections:
    print(level, repr(title), len(body), "body lines")
````

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\sections_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
0 '' 1 body lines
1 'CHAPTER 01: Tokens' 0 body lines
2 'Why' 3 body lines
1 'CHAPTER 02: Parsing' 0 body lines
```

`Why` has three body lines: the opening fence, the comment and the closing fence. The comment `# not a heading, a comment` did not start a section. Delete the `if fence:` branch and run it again: a fifth section titled `not a heading, a comment` appears.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `[level, title, lines]` lists | `Section` dataclass with `line` | The heading's line number, for every later card |
| — | `Section.numbered()` | `(line number, text)` for each body line; Chapter 20 needs them |
| Inline close test | `closes(match, fence)` | Chapter 20 uses the same rule four more times |
| — | `split_topics(text, source)` | The three topic layouts |
| — | `title_key(title)` | The key that finds duplicates |
| — | `GuideTopic` | Title, key, source file, line, and its sections |

**Why `numbered()` starts at `self.line + 1`.** The body begins on the line after the heading. For the level-0 section `line` is 0, so its first body line is line 1. Every later chapter that reports a line number gets the right one without counting again.

**Why the fallbacks need "at least two".** A rewritten single-topic guide often has exactly one `# CHAPTER 37` heading. One topic per chapter would give the same result there, but a file with one `## Topic 05:` heading inside a longer document would lose everything before that heading. With "at least two", a single match falls through to "the whole file is one topic".

**The sample guide for the tests.** `tests/guide_sample.py` holds a small guide that uses every format the importer understands: a fenced `# CHAPTER 99` comment, an OLD/NEW pair, a complete code block, a guide-quiz comment, a knowledge check and a second chapter. You create it now; Chapters 20–27 test their parts against the same text, so it is built once and stays the same.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 19.1 | CREATE | `importers/__init__.py` | package docstring | A new package for the importer | new |
| 19.2 | CREATE | `importers/guide_formats.py` | `Section`, `GuideTopic`, `split_sections`, `title_key`, `split_topics` | Sections and topics | new |
| 19.3 | CREATE | `tests/guide_sample.py` | `QUIZ`, `GUIDE` | The sample guide | new |
| 19.4 | CREATE | `tests/test_guide_formats.py` | 2 tests | | new |

**Source baseline:** M4 finished (Chapter 18). No existing file changes in this chapter.

---

### IMPLEMENTATION STEP 19.1 — Create the `importers` package

**Operation:** CREATE
**File:** `importers/__init__.py`
**Where:** New folder `importers/` next to `core/`.
**Why:** The importer is its own package. Like `core/`, it never imports Qt, so it can run from the command line and in tests without a window.

**Directory placement:**

```text
CodeQuest/
├── core/
├── importers/
│   └── __init__.py   <-- CREATE
└── ui/
```

**BEFORE (original source):** File and folder do not exist.

**Sources and API choice:** A folder with an `__init__.py` is a regular package ([Regular packages](https://docs.python.org/3.14/reference/import.html#regular-packages)).

**Original method and explanation:** No API.

**Writing walkthrough:** Create the folder, then the file with a one-line docstring that says what the package does and that it has no Qt.

**CODE TO ADD (complete new file):**

```python
"""Read implementation guides and turn them into draft lessons. No Qt."""
```

**AFTER:** `importers/__init__.py` contains exactly the block above.

**Explanation:** The rest of Code Quest imports it as `from importers.guide_formats import ...`, the same way it imports `core`.

**Verify:** After Step 19.2.

---

### IMPLEMENTATION STEP 19.2 — Create `importers/guide_formats.py`

**Operation:** CREATE
**File:** `importers/guide_formats.py`
**Where:** New file in `importers/`.
**Why:** Sections and topics from one guide text.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── __init__.py
    └── guide_formats.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Module docstring: what the module does, and the fence rule in one sentence, because that rule is the reason the module exists.

Imports: `re`, `dataclass` and `field`, `Path`.

**The patterns.** `FENCE` and `HEADING` as in the small example. `TOPIC_HEADING` matches `Topic 05:` or `Topic 05.` at the start of a title, ignoring case. `CHAPTER_HEADING` matches `CHAPTER 37` followed by a word boundary. `TITLE_PREFIX` removes an optional `MyCodeEditor —` (or `:` or `-`), then an optional `Topic NN:` or `CHAPTER NN:` with any of the separators your guides use. Everything in it is optional, so it matches every title, often with an empty match, which removes nothing.

**`Section`**: `level`, `title`, `line`, and `body` with `field(default_factory=list)`. The method `numbered()` returns `enumerate(self.body, self.line + 1)`.

**`GuideTopic`**: `title`, `key`, `source` (the guide's file name), `line`, and `sections`.

**`closes(match, fence)`**: the closing rule as a function. `marker = match.group(1)`; return whether the first character equals `fence[0]`, the length is at least `len(fence)`, and `match.group(2).strip()` is empty.

**`split_sections(text)`**: the loop of the small example, with a `Section` object as `current`. When a heading arrives, append `current` to the list and start a new `Section(level, title, number)`. After the loop, append the last `current`. The level-0 section is always first, even if it is empty.

**`title_key(title)`**: remove the prefix with `TITLE_PREFIX.sub`. Cut at the first spaced dash with `re.split(..., maxsplit=1)[0]` into `head`. Use `head` only if it has at least two words: *MarkdownEditor — complete implementation guide* would otherwise become `markdowneditor`, the same key as *MarkdownEditor — topic-by-topic implementation guide*, and one of your two MarkdownEditor guides would disappear as a "duplicate". Return the words of the result joined with `-`.

**`split_topics(text, source)`**: split into sections. Collect the indexes of level-2 sections whose title matches `TOPIC_HEADING`. If there are fewer than two, collect the level-1 `CHAPTER` sections instead. If there are still fewer than two, return one topic: the first level-1 section's title (or the file name's stem with `_` replaced by spaces), its line, and **all** sections. Otherwise each start index begins a topic that runs to the next start index; the sections before the first start (contents, introduction) belong to no topic.

**CODE TO ADD (complete new file):**

```python
"""Split a Markdown guide into sections and topics. No Qt.

A '#' line inside a code fence is code, not a heading, and a fence closes only with
the same character, at least as long, and without an info string after it.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
TOPIC_HEADING = re.compile(r"^Topic\s+\d+\s*[:.]", re.IGNORECASE)
CHAPTER_HEADING = re.compile(r"^CHAPTER\s+\d+\b", re.IGNORECASE)
# "MyCodeEditor — Topic 08: Snippets" or "CHAPTER 37: Incremental ..." -> the part after the prefix
TITLE_PREFIX = re.compile(r"^(?:MyCodeEditor\s*[—:-]\s*)?(?:(?:Topic|CHAPTER)\s+\d+\s*[:.—-]\s*)?",
                          re.IGNORECASE)


@dataclass
class Section:
    level: int                # 1..6; 0 for the text before the first heading
    title: str
    line: int                 # line number of the heading; 0 for that first text
    body: list[str] = field(default_factory=list)

    def numbered(self):
        """(line number, text) for every body line."""
        return enumerate(self.body, self.line + 1)


@dataclass
class GuideTopic:
    title: str
    key: str                  # the normalized title: the same topic in two guides has the same key
    source: str               # file name of the guide
    line: int
    sections: list[Section]


def closes(match: re.Match, fence: str) -> bool:
    """Does this fence line close a block that was opened with fence?"""
    marker = match.group(1)
    return marker[0] == fence[0] and len(marker) >= len(fence) and not match.group(2).strip()


def split_sections(text: str) -> list[Section]:
    sections, fence = [], None
    current = Section(0, "", 0)
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            if match and closes(match, fence):
                fence = None
        elif match:
            fence = match.group(1)
        elif heading := HEADING.match(line):
            sections.append(current)
            current = Section(len(heading.group(1)), heading.group(2), number)
            continue
        current.body.append(line)
    sections.append(current)
    return sections


def title_key(title: str) -> str:
    """'CHAPTER 37: Incremental syntax highlighting — preserve colors' -> 'incremental-syntax-highlighting'"""
    text = TITLE_PREFIX.sub("", title.strip())
    head = re.split(r"\s+[—–-]\s+", text, maxsplit=1)[0]
    if len(head.split()) >= 2:          # "MarkdownEditor — complete guide" keeps its details
        text = head
    return "-".join(re.findall(r"[a-z0-9]+", text.lower()))


def split_topics(text: str, source: str) -> list[GuideTopic]:
    """One topic per '## Topic NN:', else one per '# CHAPTER NN', else the whole file."""
    sections = split_sections(text)
    starts = [i for i, s in enumerate(sections) if s.level == 2 and TOPIC_HEADING.match(s.title)]
    if len(starts) < 2:
        starts = [i for i, s in enumerate(sections) if s.level == 1 and CHAPTER_HEADING.match(s.title)]
    if len(starts) < 2:
        first = next((s for s in sections if s.level == 1), None)
        title = first.title if first else Path(source).stem.replace("_", " ")
        return [GuideTopic(title, title_key(title), source, first.line if first else 1, sections)]
    topics = []
    for number, start in enumerate(starts):
        end = starts[number + 1] if number + 1 < len(starts) else len(sections)
        head = sections[start]
        topics.append(GuideTopic(head.title, title_key(head.title), source, head.line, sections[start:end]))
    return topics
```

**AFTER:** `importers/guide_formats.py` contains exactly the block above.

**Explanation:** `HEADING` accepts optional closing `#` characters (`## Title ##` is a valid Markdown heading) and strips them from the title. The level-0 section's `title` is empty, so `split_topics` never matches it.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; from importers.guide_formats import split_topics; p = Path(r'C:\Users\DaSchuhbauer\MyCodeEditor\ImplementationGuides\MyCodeEditor_63_Topic.md'); t = split_topics(p.read_text(encoding='utf-8'), p.name); print(len(t), t[0].key)"
```

**Expected:** `63 polished-empty-states`.
**Actual:** Not run on your machine. The reference build printed `63 polished-empty-states`.

---

### IMPLEMENTATION STEP 19.3 — Create the sample guide `tests/guide_sample.py`

**Operation:** CREATE
**File:** `tests/guide_sample.py`
**Where:** New file in `tests/`. Its name does not start with `test_`, so pytest does not collect it as a test file; the tests import it.
**Why:** One small guide with every format, shared by the importer tests of Chapters 19–24 and the screen tests of Chapters 25–27.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── guide_sample.py   <-- CREATE
    └── test_arcade.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `json.dumps` (Chapter 5) writes the guide-quiz data exactly as your interactive guide stores it. `textwrap.dedent` ([docs](https://docs.python.org/3.14/library/textwrap.html#textwrap.dedent)) removes the indentation of the triple-quoted string, so the Markdown starts at column 0.

**Original method and explanation:**

```text
textwrap.dedent(text)
```

"Remove any common leading whitespace from every line in text." The string is written indented inside the call, like the rest of the code, and `dedent` turns it into the text a guide file would contain.

**Writing walkthrough:**

Imports: `json` and `textwrap`.

`QUIZ` is one guide quiz in the format of your interactive guide (`version`, `id`, `title`, `prompt`, and a list of `fields` with `label`, `accepted` and `explanation`). `json.dumps` turns it into one line of JSON.

`GUIDE` is an f-string, so `{QUIZ}` inserts that line. Write it in this order:

1. `# CHAPTER 01: Tokens` and a section *Why tokens matter* with one prose paragraph of more than 25 words that mentions `` `finditer` `` and `` `lastgroup` `` in backticks, followed by a Python block whose comments look like headings.
2. `## Step 1` with an `**OLD**` and a `**NEW**` Python block (Chapter 21 turns them into a diff question).
3. `## The complete lexer` with `**Create this file:**` and a complete regex lexer (Chapter 22 blanks it).
4. The guide-quiz comment (Chapter 20).
5. `## Knowledge check` with one numbered question (Chapter 20 finds it, Chapter 23 answers it).
6. `# CHAPTER 02: Parsing` with one prose section and nothing else (Chapter 24 shows that a chapter without questions produces no draft).

Inside the f-string, the regular expression `\\d+` needs two backslashes: one is eaten by the string literal.

**CODE TO ADD (complete new file):**

````python
"""A small guide in the formats of your real guides. The importer tests and UI tests use it."""
import json
import textwrap

QUIZ = json.dumps({"version": 1, "id": "c1", "title": "Quiz", "prompt": "Answer.", "fields": [
    {"id": "q1", "label": "Which operator compares identity?", "accepted": ["is"],
     "explanation": "`is` compares identity."}]})

GUIDE = textwrap.dedent(f'''\
    # CHAPTER 01: Tokens

    ## Why tokens matter

    A lexer reads characters and groups them into tokens. Every later stage of the parser works with
    these tokens instead of single characters, which makes the grammar much simpler to write and test.
    The `finditer` method of a compiled pattern walks over every match in order, and `lastgroup`
    names the group that matched.

    ```python
    # A heading inside a fence is code, not a chapter:
    # CHAPTER 99: not a chapter
    ```

    ## Step 1

    **OLD**

    ```python
    def area(r):
        return 3.14 * r * r
    ```

    **NEW**

    ```python
    import math

    def area(r):
        return math.pi * r ** 2
    ```

    ## The complete lexer

    **Create this file:**

    ```python
    import re

    TOKEN_RE = re.compile(r"(?P<NUMBER>\\d+)|(?P<NAME>\\w+)")


    def kinds(source):
        for match in TOKEN_RE.finditer(source):
            yield match.lastgroup
    ```

    <!-- guide-quiz:1
    {QUIZ}
    -->

    ## Knowledge check

    1. Why does a lexer group characters into tokens?

    # CHAPTER 02: Parsing

    ## Grammar

    A parser reads tokens and builds a tree. Recursive descent writes one function per grammar rule,
    and each function calls the functions of the rules it contains, so the call stack mirrors the tree.
    ''')
````

**AFTER:** `tests/guide_sample.py` contains exactly the block above.

**Explanation:** The guide's own fences are written with three backticks inside a Python string. That is why this guide shows the file with a four-backtick fence.

**Verify:** After Step 19.4.

---

### IMPLEMENTATION STEP 19.4 — Create `tests/test_guide_formats.py`

**Operation:** CREATE
**File:** `tests/test_guide_formats.py`
**Where:** New file in `tests/`.
**Why:** Headings inside fences, the chapter split, the title keys, and the one-topic fallback.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── guide_sample.py
    └── test_guide_formats.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** pytest as in Chapter 2.

**Original method and explanation:** No new API.

**Writing walkthrough:**

`test_split_sections_ignores_headings_in_fences`: the titles of `split_sections(GUIDE)` must not contain the commented `CHAPTER 99` line, and the first three are the empty level-0 title, the chapter and *Why tokens matter*.

`test_split_topics_by_chapter_and_title_key`: the sample has two `# CHAPTER` headings, so two topics with the keys `tokens` and `parsing`. Then three `title_key` checks with real title shapes: a `MyCodeEditor —` prefix with a version suffix, and a `Topic 03:` prefix. Last, a file with a single `#` heading is one topic with that title.

**CODE TO ADD (complete new file):**

```python
"""Splitting a guide into sections and topics."""
from importers.guide_formats import split_sections, split_topics, title_key
from tests.guide_sample import GUIDE


def test_split_sections_ignores_headings_in_fences():
    titles = [s.title for s in split_sections(GUIDE)]
    assert "CHAPTER 99: not a chapter" not in titles
    assert titles[:3] == ["", "CHAPTER 01: Tokens", "Why tokens matter"]


def test_split_topics_by_chapter_and_title_key():
    topics = split_topics(GUIDE, "guide.md")
    assert [t.key for t in topics] == ["tokens", "parsing"]
    assert title_key("MyCodeEditor — Topic 08: Snippets and templates — v2") == "snippets-and-templates"
    assert title_key("Topic 03: Breadcrumb navigation") == "breadcrumb-navigation"
    one = split_topics("# Bug Sweeper\n\ntext\n", "x.md")
    assert len(one) == 1 and one[0].title == "Bug Sweeper"
```

**AFTER:** `tests/test_guide_formats.py` contains exactly the block above.

**Explanation:** The `Topic 03:` check is the case that made number-based matching impossible: the key has no number in it.

`from tests.guide_sample import GUIDE` works although `tests/` has no `__init__.py` (Chapter 1 left it out on purpose). The project root is on `sys.path` through `pythonpath` in `pyproject.toml`, and Python treats a folder without `__init__.py` as a *namespace package* ([Namespace packages](https://docs.python.org/3.14/reference/import.html#namespace-packages)).

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `74 passed` (72 + 2).
**Actual:** Not run on your machine. The reference build at this stage passed 74 tests.

### 6. Expected behavior and debugging

- **Python comments become sections** (more topics than expected, titles like `Read the file`): the fence branch is checked after the heading branch, or `fence` is never set.
- **Everything after a ```` ```text ```` block is missing:** the closing test compares the whole line with the opening line (```` ```text ````) instead of using `closes()`. A closing fence has no info string.
- **A four-backtick block ends early:** `closes()` forgot `len(marker) >= len(fence)`.
- **The 63-topic guide gives 1 topic:** `TOPIC_HEADING` is tested on level 1 instead of level 2, or without `re.IGNORECASE` on a guide that writes `topic`.
- **Both MarkdownEditor guides get the key `markdowneditor`:** the two-word rule in `title_key` is missing.

### 7. Checkpoint

- **Taught:** Reading Markdown line by line with state; the CommonMark fence rules as a regular expression and a function; regex groups, `sub`, `split(maxsplit=1)` and `findall`; per-instance lists in dataclasses; assignment expressions; turning titles into keys that survive renumbering.
- **Implemented:** Not yet: Steps 19.1–19.4 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 74 tests and split your 33 guides into 135 topics with 98 keys.
- **Pending:** Chapter 20 reads the inside of a section: prose, code blocks, guide quizzes and knowledge checks.
