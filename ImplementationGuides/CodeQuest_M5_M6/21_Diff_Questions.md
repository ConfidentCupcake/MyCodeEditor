# CHAPTER 21: Diff questions from OLD and NEW code

## LESSON 21: Compare token sequences with `difflib`

**Behavior:**

- Your guides show most changes as two Python blocks: the code **before** (labelled `**OLD**`, `**Exact OLD block:**`, `**BEFORE …**`, *find exactly*, …) and the code **after** (`**NEW**`, `**Code to REPLACE WITH:**`, `**AFTER …**`, …). Chapter 23 finds these pairs. This chapter turns one pair into a **fill-in-the-blank template**: the NEW code, with every changed piece replaced by a `{?…?}` blank. The player sees the OLD code on the card before and fills in what the step changed.
- Changes are found **token by token**, not character by character. Changing `3.14` to `math.pi` is one change, not "3 became m, . stayed, 14 became ath.pi". Spaces, line breaks and comments are not tokens here, so re-indenting or a new comment is not a "change" to guess.
- Not every pair makes a fair puzzle. A pair is **skipped** (`None`) when:
  - NEW is empty, has 25 lines or more, or already contains `{?` or `?}`;
  - either side cannot be tokenized (an unfinished string in an excerpt, wrong indentation);
  - a change covers part of a line and continues onto the next line, or is longer than 40 characters (a copy job, not a blank);
  - a change contains `|` (the answer separator of the blank format);
  - there are no blanks at all, or more than 6.
- **Whole new lines are shown, not blanked.** Nobody can guess a complete new statement. If a step adds `import math` as a new line and changes `3.14` to `math.pi`, the import line is visible and only `math.pi` is a blank.
- Measured on your guides: Chapter 23 finds 855 OLD/NEW pairs; **100** of them pass these rules.

**Baseline:** Chapter 20 is done. 75 tests pass.

### 1. From the behavior to the API

"Which parts of B differ from A" is a **sequence comparison**. Search terms: *python diff two lists*, *difflib opcodes*. The standard library module **`difflib`** compares any two sequences of hashable items, not just lines of text.

- "The tokens of a code string" → **`tokenize.generate_tokens(io.StringIO(code).readline)`**, as in Chapter 12's highlighter.
- "Ignore layout and comments" → drop the token types `NL`, `NEWLINE`, `INDENT`, `DEDENT`, `ENDMARKER` and `COMMENT`.
- "What turns A into B" → **`difflib.SequenceMatcher`** on the two lists of token **strings**, and **`get_opcodes()`**.
- "Where is that token in the text" → **`TokenInfo.start`** and **`TokenInfo.end`**, `(row, column)` pairs. A list of line-start offsets turns them into string indexes.
- "Code from an indented excerpt" → **`textwrap.dedent`** (Chapter 19).

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Compare two sequences | `difflib.SequenceMatcher(isjunk, a, b, autojunk)` | A matcher object | [SequenceMatcher](https://docs.python.org/3.14/library/difflib.html#difflib.SequenceMatcher) |
| What changed | `SequenceMatcher.get_opcodes()` | List of `(tag, i1, i2, j1, j2)` | [get_opcodes](https://docs.python.org/3.14/library/difflib.html#difflib.SequenceMatcher.get_opcodes) |
| Why `autojunk=False` | the junk heuristic | Popular items are ignored | [Junk heuristic](https://docs.python.org/3.14/library/difflib.html#junk-heuristic) |
| Tokens of a string | `tokenize.generate_tokens(readline)` | Iterator of `TokenInfo` | [generate_tokens](https://docs.python.org/3.14/library/tokenize.html#tokenize.generate_tokens) |
| Token position | `TokenInfo.start`, `TokenInfo.end` | `(row, col)`, end exclusive | [TokenInfo.start](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenInfo.start), [TokenInfo.end](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenInfo.end) |
| Unfinished code | `tokenize.TokenError` | Raised for an open bracket or string | [TokenError](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenError) |
| A `readline` for a string | `io.StringIO(text).readline` | One line per call | [io.StringIO](https://docs.python.org/3.14/library/io.html#io.StringIO) |

**Original declarations**

```text
class difflib.SequenceMatcher(isjunk=None, a='', b='', autojunk=True)
SequenceMatcher.get_opcodes()
tokenize.generate_tokens(readline)
class tokenize.TokenInfo(type, string, start, end, line)
exception tokenize.TokenError
class io.StringIO(initial_value='', newline='\n')
```

**Documentation and use, one by one:**

- **`SequenceMatcher`** ([docs](https://docs.python.org/3.14/library/difflib.html#difflib.SequenceMatcher)):
  - `isjunk`: "must be None (the default) or a one-argument function that takes a sequence element and returns true if and only if the element is 'junk' and should be ignored." We pass `None`: layout tokens are already removed from the lists.
  - `a` and `b`: "the sequences to be compared … The elements of both sequences must be hashable." Two lists of token strings, OLD as `a` and NEW as `b`.
  - `autojunk`: "can be used to disable the automatic junk heuristic." The [heuristic](https://docs.python.org/3.14/library/difflib.html#junk-heuristic) applies "if the second input sequence is at least 200 items long": items that make up more than 1 % of it are treated as junk. In code, `(`, `)`, `.` and `self` are exactly such items. A 24-line NEW block easily has 200 tokens, and then the matcher would refuse to align on parentheses and produce huge, unfair blanks. `autojunk=False` turns that off; the blocks are small, so speed does not matter.
- **`get_opcodes()`** ([docs](https://docs.python.org/3.14/library/difflib.html#difflib.SequenceMatcher.get_opcodes)): "Return list of 5-tuples describing how to turn a into b. Each tuple is of the form (tag, i1, i2, j1, j2)." The tags: `'replace'` (`a[i1:i2]` should be replaced by `b[j1:j2]`), `'delete'`, `'insert'` (`b[j1:j2]` should be inserted) and `'equal'`. Only `insert` and `replace` put new tokens into NEW, so only they become blanks. `j1:j2` are indexes into the NEW token list.
- **`generate_tokens`** ([docs](https://docs.python.org/3.14/library/tokenize.html#tokenize.generate_tokens)): "the readline argument is a callable returning a single line of input … The result is an iterator yielding TokenInfo objects". `io.StringIO(code).readline` is that callable, as in Chapter 12.
- **`TokenInfo.start` / `end`** ([start](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenInfo.start), [end](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenInfo.end)): "Rows are numbered from 1 and columns from 0", and `end` is "the exclusive end position of the token". With `starts[row - 1]` being the string index where that row begins, `starts[row - 1] + col` is the string index of a position.
- **`TokenError`** ([docs](https://docs.python.org/3.14/library/tokenize.html#tokenize.TokenError)): "Raised when either a docstring or expression that may be split over several lines is not completed anywhere in the file". A guide excerpt that stops inside a bracket raises it. A badly indented excerpt raises an `IndentationError`, which is a `SyntaxError`. Both make the pair unusable, so both are caught.

### 2. Writing the small example, from the first line

`playground/diff_demo.py` compares the token lists of two versions of a function and prints the changes with their position.

Import `io`, `tokenize` and `SequenceMatcher` from `difflib`. Write OLD (`3.14 * r * r`) and NEW (`math.pi * r ** 2`) as two strings.

Write `tokens(code)`: a set of the layout token types, then a list comprehension over `generate_tokens(io.StringIO(code).readline)` that keeps every token whose `type` is not in the set.

Create the two token lists. Create the matcher with `None`, the two lists of `.string`s, and `autojunk=False`. Loop over `get_opcodes()`; for every tag other than `equal`, join the OLD tokens `old[i1:i2]` and the NEW tokens `new[j1:j2]` and print them with the tag and the row and column where the NEW part starts.

### 3. Complete small runnable example

`playground/diff_demo.py`:

```python
"""Compare two versions of code token by token and show what changed."""
import io
import tokenize
from difflib import SequenceMatcher

OLD = "def area(r):\n    return 3.14 * r * r\n"
NEW = "def area(r):\n    return math.pi * r ** 2\n"


def tokens(code):
    skip = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    return [tok for tok in tokenize.generate_tokens(io.StringIO(code).readline) if tok.type not in skip]


old, new = tokens(OLD), tokens(NEW)
matcher = SequenceMatcher(None, [t.string for t in old], [t.string for t in new], autojunk=False)
for tag, i1, i2, j1, j2 in matcher.get_opcodes():
    if tag != "equal":
        before = " ".join(t.string for t in old[i1:i2])
        after = " ".join(t.string for t in new[j1:j2])
        print(f"{tag:8} {before!r:14} -> {after!r:14} at line {new[j1].start[0]}, column {new[j1].start[1]}")
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\diff_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
replace  '3.14'         -> 'math . pi'    at line 2, column 11
replace  '* r'          -> '** 2'         at line 2, column 23
```

`math . pi` is three tokens (`math`, `.`, `pi`), but one change. The first `*` and the first `r` stayed equal, so the second change is only `* r` → `** 2`. Line 2, column 11 is where `math` starts in NEW (`    return ` is 11 characters).

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Prints the changes | Builds the template text with `{?` and `?}` around each change | The blank format of Chapter 2 |
| Row and column | String index via `starts` | To cut the text |
| Every change | The rules from the behavior list | Only fair puzzles |
| `COMMENT` kept | `COMMENT` in `SKIP` | A new comment is not a blank |
| — | `is_complete_python(code)` | Chapter 23 marks a template whose solution is not a complete program as `fragment` |

**Line starts.** `new.splitlines(keepends=True)` keeps the line breaks, so the running sum of the line lengths is the index where each line starts: `starts = [0, len(line1), len(line1) + len(line2), …]`.

**Whole lines.** `first_on_line[row]` is the index of the first token that **starts** on that row, and `last_on_line[row]` is the index of the last token that **ends** on it. An insert or replace that begins with the first token of a line and ends with the last token of a line covers complete lines. It stays visible. Because `first_on_line` uses `setdefault`, it keeps the first index; `last_on_line` is overwritten, so it keeps the last.

**Why `fragment` is needed.** Chapter 4's topic parser checks that the solution of every blank question parses with `ast.parse`, unless the question is marked `fragment`. A NEW block from a guide is often a few lines from the middle of a method (`self.timer.setInterval(300)` without the method around it). After `dedent` that parses, but an `elif` branch without its `if` does not. `is_complete_python` decides which.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 21.1 | CREATE | `importers/diffquiz.py` | `SKIP`, `tokens`, `diff_template`, `is_complete_python` | OLD/NEW → template | new |
| 21.2 | CREATE | `tests/test_diffquiz.py` | 1 test | | new |

**Source baseline:** Chapter 20. No existing file changes.

---

### IMPLEMENTATION STEP 21.1 — Create `importers/diffquiz.py`

**Operation:** CREATE
**File:** `importers/diffquiz.py`
**Where:** New file in `importers/`.
**Why:** A blank template from an OLD/NEW pair, or `None`.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── diffquiz.py   <-- CREATE
    └── guide_content.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1.

**Original method and explanation:** See section 1. The blank syntax `{?answer?}` is the one from Chapter 2 (`core/blanks.py`).

**Writing walkthrough:**

Module docstring. Imports: `ast`, `io`, `textwrap`, `tokenize`, and `SequenceMatcher` from `difflib`.

`SKIP`: the six token types that are layout or comments.

`tokens(code)`: the list comprehension from the small example, with `SKIP`.

`diff_template(old, new, max_spans=6, max_lines=25)`:

1. Dedent both texts and strip leading and trailing **newlines** (not spaces: the indentation of the first line matters). Return `None` for an empty NEW, too many lines, or existing blank markers.
2. Tokenize both inside `try`; on `TokenError` or `SyntaxError` return `None`.
3. Create the matcher on the token strings with `autojunk=False`.
4. Build `starts` from the line lengths of NEW, and `first_on_line` / `last_on_line` from the NEW tokens.
5. For every opcode with tag `insert` or `replace`: take its first and last NEW token. Skip it if it covers whole lines. Return `None` if it spans several rows. Compute `begin` and `end` as string indexes; return `None` if the span is longer than 40 characters or contains `|`. Otherwise append `(begin, end)` to `spans`.
6. Return `None` unless there are between 1 and `max_spans` spans.
7. Build the result: the text before the first span, `{?`, the span, `?}`, the text up to the next span, and so on, and the rest after the last span.

`is_complete_python(code)`: `ast.parse` of the dedented code; `True` unless it raises `SyntaxError`.

**CODE TO ADD (complete new file):**

```python
"""OLD -> NEW code becomes a blank question: every changed run of tokens in NEW is a blank."""
import ast
import io
import textwrap
import tokenize
from difflib import SequenceMatcher

SKIP = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER, tokenize.COMMENT}


def tokens(code: str) -> list[tokenize.TokenInfo]:
    """The meaningful tokens of code; layout and comments do not count as changes."""
    return [tok for tok in tokenize.generate_tokens(io.StringIO(code).readline) if tok.type not in SKIP]


def diff_template(old: str, new: str, max_spans: int = 6, max_lines: int = 25) -> str | None:
    """NEW with {?...?} around what changed, or None if it would not make a fair puzzle."""
    old, new = textwrap.dedent(old).strip("\n"), textwrap.dedent(new).strip("\n")
    if not new or new.count("\n") >= max_lines or "{?" in new or "?}" in new:
        return None
    try:
        old_tokens, new_tokens = tokens(old), tokens(new)
    except (tokenize.TokenError, SyntaxError):
        return None
    matcher = SequenceMatcher(None, [t.string for t in old_tokens], [t.string for t in new_tokens],
                              autojunk=False)
    starts = [0]
    for line in new.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    first_on_line, last_on_line = {}, {}
    for index, tok in enumerate(new_tokens):
        first_on_line.setdefault(tok.start[0], index)
        last_on_line[tok.end[0]] = index
    spans = []
    for op, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if op not in ("insert", "replace"):
            continue
        first, last = new_tokens[j1], new_tokens[j2 - 1]
        if first_on_line.get(first.start[0]) == j1 and last_on_line.get(last.end[0]) == j2 - 1:
            continue                         # whole new lines: shown, nobody could guess them
        if first.start[0] != last.end[0]:
            return None                      # a change across lines is a copy job, not a blank
        begin = starts[first.start[0] - 1] + first.start[1]
        end = starts[last.end[0] - 1] + last.end[1]
        if end - begin > 40 or "|" in new[begin:end]:
            return None
        spans.append((begin, end))
    if not 1 <= len(spans) <= max_spans:
        return None
    out, last = [], 0
    for begin, end in spans:
        out += [new[last:begin], "{?", new[begin:end], "?}"]
        last = end
    out.append(new[last:])
    return "".join(out)


def is_complete_python(code: str) -> bool:
    try:
        ast.parse(textwrap.dedent(code))
    except SyntaxError:
        return False
    return True
```

**AFTER:** `importers/diffquiz.py` contains exactly the block above.

**Explanation:** The spans come out of `get_opcodes()` in order and never overlap, so cutting the string from left to right with `last` as the position after the previous span is safe.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -c "from importers.diffquiz import diff_template; print(diff_template('def area(r):\n    return 3.14 * r * r\n', 'import math\n\ndef area(r):\n    return math.pi * r ** 2\n'))"
```

**Expected:**

```text
import math

def area(r):
    return {?math.pi?} * r {?** 2?}
```

The new `import math` line is shown; the two changes inside the `return` line are blanks.
**Actual:** Not run on your machine. The reference build printed exactly these four lines.

---

### IMPLEMENTATION STEP 21.2 — Create `tests/test_diffquiz.py`

**Operation:** CREATE
**File:** `tests/test_diffquiz.py`
**Where:** New file in `tests/`.
**Why:** One change becomes one blank; no change gives no question.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_diffquiz.py   <-- CREATE
    └── test_guide_content.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** Two lines of code where only the second value changes: the template is the NEW text with `{?3?}`, and the trailing newline is gone because of the `strip("\n")`. Then the same code twice: no blank, so `None`.

**CODE TO ADD (complete new file):**

```python
"""OLD -> NEW code becomes a blank question."""
from importers.diffquiz import diff_template


def test_diff_template_blanks_only_the_changes():
    template = diff_template("x = 1\ny = 2\n", "x = 1\ny = 3\n")
    assert template == "x = 1\ny = {?3?}"
    assert diff_template("x = 1\n", "x = 1\n") is None             # nothing changed
```

**AFTER:** `tests/test_diffquiz.py` contains exactly the block above.

**Explanation:** The whole-line rule is covered by the Verify command of Step 21.1 and by the sample guide in Chapter 23.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `76 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 76 tests.

### 6. Expected behavior and debugging

- **Every token after the first change is a blank:** the lists given to `SequenceMatcher` are the `TokenInfo` objects instead of their `.string`s. A `TokenInfo` contains its position, so a token that moved is never "equal".
- **Huge blanks in long blocks:** `autojunk=False` is missing.
- **Blanks are shifted by a few characters:** `starts` was built from `splitlines()` without `keepends=True`, so every line after the first is off by one per line break.
- **`IndentationError` stops the import:** only `TokenError` is caught. Catch `SyntaxError` too.
- **A new import line is a blank:** the whole-line test is missing or uses `first_on_line.get(first.start[0]) == j2`.

### 7. Checkpoint

- **Taught:** Finding an API by describing the problem ("compare two sequences"); `difflib.SequenceMatcher` on tokens instead of characters; opcodes; why the junk heuristic must be off for code; converting `(row, column)` positions to string indexes; turning a heuristic into explicit rules that say *no* when a puzzle would be unfair.
- **Implemented:** Not yet: Steps 21.1–21.2 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 76 tests.
- **Pending:** Chapter 22 chooses blanks in complete code blocks, where there is no OLD version to compare with.
