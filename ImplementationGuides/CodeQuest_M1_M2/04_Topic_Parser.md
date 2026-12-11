# CHAPTER 4: Reading a topic Markdown file

## LESSON 4: A content format you can write by hand, and a parser that tells you exactly what is wrong

**Behavior:** Lessons and questions live in Markdown files that you write in MyCodeEditor. A file starts with metadata and then contains blocks:

````markdown
+++
id = "lexer.regex"
title = "Regex tokenizers"
track = "lexer"
requires = ["lexer.tokens"]
+++

::: explain
Markdown text for an explanation card.
:::

::: blank id=finditer difficulty=2
The prompt, in Markdown.
```python
for match in TOKEN_RE.{?finditer?}(source):
    kind = match.{?lastgroup?}
```
> The explanation, shown after answering.
docs: https://docs.python.org/3/library/re.html#re.Match.lastgroup
:::
````

`load_topic(path)` turns such a file into a `Topic`. Any mistake raises a `PackError` that names the file, the line and the problem, for example `02_regex.md:31: lexer.regex.finditer: the code needs at least one {?...?} blank`.

**Baseline:** Chapters 2 and 3 are done; 11 tests pass. The design document (section 13) used YAML front matter between `---`. This guide uses TOML between `+++`; the reason is in [00_Overview.md](00_Overview.md#decisions-that-differ-from-the-design-document).

### The complete format (reference for writing content)

| Element | Syntax | Notes |
|---|---|---|
| Front matter | `+++` on line 1, TOML lines, `+++` | Keys `id`, `title`, `track` (text, required) and `requires` (list of topic ids, optional) |
| Block | `::: kind attr=value attr ...` … `:::` | Every non-empty line outside the front matter must be inside a block |
| Card kinds | `explain` (Markdown), `example` (one code fence) | Shown in file order |
| Question kinds | `typed`, `choice`, `blank`, `line`, `output` | `id=` required; `difficulty=1..3`; flags `ignore_case`, `fragment` |
| Explanation | lines starting with `>` | One `>` line per paragraph line |
| Documentation link | `docs: URL` | Repeatable |
| Accepted answers | `answers: a | b | c` | `typed` and `output`; the first is shown on reveal |
| Choices | `- [x] right` / `- [ ] wrong` | Exactly one `[x]`; shuffled in the game |
| Code | one fenced block (```` ``` ```` or `~~~`) | Blanks `{?answer|alias?}`; a `:::` line inside a fence is code |
| Prompt | every other line | Markdown |

Attribute values containing spaces can be quoted, because the block line is split like a shell command: `::: typed id=q1 note="two words"`.

### 1. From the behavior to the API

Four sub-problems, four searches:

1. *Parse TOML in Python* → **`tomllib`** (standard library since 3.11, read-only). `tomllib.loads(text)` returns a `dict`, and invalid TOML raises `tomllib.TOMLDecodeError`.
2. *Split `id=finditer difficulty=2` respecting quotes* → **`shlex.split`**. This is the same splitting a POSIX shell does. Then `str.partition("=")` cuts each word into key and value.
3. *Walk through lines and hand out complete blocks one at a time* → a **generator function** with `yield`. The caller writes a simple `for` loop, while the generator keeps the state "inside a block? inside a code fence?".
4. *An error that carries the file and line* → a subclass of **`Exception`** with extra attributes.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Read the file | `Path.read_text(encoding="utf-8")` | Whole file as `str` | [Path.read_text](https://docs.python.org/3/library/pathlib.html#pathlib.Path.read_text). Always pass the encoding; the Windows default is not UTF-8. |
| Lines without `\n` | `str.splitlines()` | list of lines | [str.splitlines](https://docs.python.org/3/library/stdtypes.html#str.splitlines) |
| TOML → dict | `tomllib.loads(s)` | `dict`; `TOMLDecodeError` | [tomllib.loads](https://docs.python.org/3/library/tomllib.html#tomllib.loads) |
| Words with quoting | `shlex.split(s)` | `list[str]` | [shlex.split](https://docs.python.org/3/library/shlex.html#shlex.split) |
| `key=value` | `str.partition("=")` | `(key, "=", value)` or `(word, "", "")` | [str.partition](https://docs.python.org/3/library/stdtypes.html#str.partition) |
| First index that matches | `next(generator, None)` | First item or the default | [next](https://docs.python.org/3/library/functions.html#next) |
| Lazy block sequence | `yield` | Generator function | [Generators](https://docs.python.org/3/glossary.html#term-generator) |
| Error with a cause | `raise NewError(...) from exc` | Keeps the original as `__cause__` | [The raise statement](https://docs.python.org/3/reference/simple_stmts.html#the-raise-statement) |

**Original declaration: `tomllib.loads`**

```text
tomllib.loads(s, /, *, parse_float=float)
```

**Documentation:** [tomllib.loads](https://docs.python.org/3/library/tomllib.html#tomllib.loads).
**Use case:** The front matter, and in Chapter 6 the `pack.toml` manifest.
**Parameters:** `s` is the TOML text. It is positional-only (the `/`). `parse_float` is not needed.
**Return value / effects:** A `dict`: TOML strings become `str` and arrays become `list`. Invalid TOML raises `tomllib.TOMLDecodeError`, a subclass of `ValueError`.
**Connections:** `_front_matter()` joins the lines between the two `+++` lines and passes them in. The parser then checks the *types*, because TOML happily accepts `id = 1`.
**Our call:** `tomllib.loads("\n".join(lines[1:end]))`.

**Original declaration: `shlex.split`**

```text
shlex.split(s, comments=False, posix=True)
```

**Documentation:** [shlex.split](https://docs.python.org/3/library/shlex.html#shlex.split).
**Use case:** The block line after `:::`, for example ` blank id=finditer difficulty=2`.
**Parameters:** `s` is the text. `comments=False` keeps `#` as a normal character, which matters for future attributes such as `color=#fff`. `posix=True` removes the quotes around quoted values.
**Return value / effects:** A list of words. An unclosed quote raises `ValueError("No closing quotation")`.
**Our call:** `words = shlex.split(line[3:])`. `words[0]` is the kind, and the rest are attributes.

**Original declaration: `str.partition`**

```text
str.partition(sep, /)
```

**Documentation:** [str.partition](https://docs.python.org/3/library/stdtypes.html#str.partition).
**Use case:** `"difficulty=2"` → `("difficulty", "=", "2")`. A flag such as `"ignore_case"` has no `=` → `("ignore_case", "", "")`. The empty middle element tells you it is a flag.
**Our call:** `key, sep, value = word.partition("=")`, then `value if sep else True`.

### 2. Writing the small example, from the first line

`playground/blocks_demo.py` shows the three building blocks without the fence handling and without the validation.

Import `shlex` and `tomllib`. Parse a three-key front matter string with `tomllib.loads` and print the dict. The list stays a Python list.

Split a block line with `shlex.split` and print the words. Then print `partition("=")` for each attribute word, so you see the empty separator for the flag.

Now the generator. Put a two-block topic body into `TEXT`. Write `blocks(lines)`. It keeps one piece of state, `current`: `None` outside a block, otherwise a tuple `(line number, words, body lines)`. Loop with `enumerate(lines, 1)` so the numbers are human line numbers. Outside a block, a line that starts with `:::` opens one; ignore everything else for now. Inside a block, a line that is exactly `:::` (after stripping) closes it. **Yield** the finished tuple, then reset `current`. Any other line is appended to the body.

Last, the caller: a plain `for` loop that unpacks each yielded tuple. The generator runs only as far as the loop asks. Each `yield` pauses it until the next iteration.

### 3. Complete small runnable example

`playground/blocks_demo.py`:

```python
import shlex
import tomllib

front = 'id = "lexer.regex"\ntitle = "Regex tokenizers"\nrequires = ["lexer.tokens"]'
print(tomllib.loads(front))

words = shlex.split(' blank id=finditer difficulty=2 ignore_case')
print(words)
print([word.partition("=") for word in words[1:]])

TEXT = """::: explain
Hello
:::

::: typed id=q1
Question?
answers: yes
:::"""


def blocks(lines):
    current = None
    for number, line in enumerate(lines, 1):
        if current is None:
            if line.startswith(":::"):
                current = (number, line[3:].split(), [])
            continue
        if line.strip() == ":::":
            yield current
            current = None
        else:
            current[2].append(line)


for number, words, body in blocks(TEXT.splitlines()):
    print(number, words, body)
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\blocks_demo.py
```

**Expected (and actual, 2026-12-09):**

```text
{'id': 'lexer.regex', 'title': 'Regex tokenizers', 'requires': ['lexer.tokens']}
['blank', 'id=finditer', 'difficulty=2', 'ignore_case']
[('id', '=', 'finditer'), ('difficulty', '=', '2'), ('ignore_case', '', '')]
1 ['explain'] ['Hello']
5 ['typed', 'id=q1'] ['Question?', 'answers: yes']
```

**What it does not handle yet:** a code fence containing a line `:::` would end the block early, text outside blocks is silently ignored, and an unclosed block disappears. The project version fixes all three.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `tomllib.loads(front)` | `_front_matter(path, lines)` | Finds the two `+++` lines, converts `TOMLDecodeError` to `PackError`, and checks the types of `id`, `title`, `track` and `requires` |
| `line[3:].split()` | `shlex.split(line[3:])` + `_attributes()` | Quoting; `key=value` → dict; flags → `True` |
| `blocks()` | `_blocks(path, lines, start)` | Fence awareness; errors for stray text, a missing kind and an unclosed block |
| — | `_card_text()` | Example cards keep only the code between the fence lines |
| — | `_question()` | Sorts each body line into prompt, explanation, docs, answers, choices or code |
| — | `_problem()` | Content validation per kind, including `ast.parse` of the solution |

**The fence rule.** A line that starts with three or more backticks or tildes opens a fence. Inside a fence, `:::` is code. A fence closes only on a line that uses the **same character**, is **at least as long**, and has **no info string** after it. That is the [CommonMark](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) rule. It lets an explanation show a fenced block *inside* a longer fence. The regex `^(`{3,}|~{3,})(.*)$` captures the fence characters in group 1 and the rest (the info string, such as `python`) in group 2.

**Why a custom exception?** The pack loader (Chapter 6) catches `PackError`, collects it and **continues** with the next file. A broken lesson must never stop the game from starting. The message format `file:line: message` is the one editors understand, so you can jump straight to the line in MyCodeEditor.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 4.1 | CREATE | `core/pack_markdown.py` | `PackError`, `load_topic` and helpers | Topic files → `Topic` | new |
| 4.2 | CREATE | `tests/test_pack_markdown.py` | 3 test functions, 8 test cases | Proves 4.1 and every error path | new |

**Source baseline:** Chapters 1–3.

---

### IMPLEMENTATION STEP 4.1 — Create `core/pack_markdown.py`

**Operation:** CREATE
**File:** `core/pack_markdown.py`
**Where:** New file in `core/`.
**Why:** It is the only place that knows the topic file syntax. Everything after it works with `Topic` and `Question` objects.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── checker.py
    └── pack_markdown.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tomllib.loads`, `shlex.split`, `str.partition`, generators and `next` are explained in section 1. `ast.parse` and `textwrap.dedent` are from Chapter 3. `Kind(name)` raises `ValueError` for an unknown kind (Chapter 2). `isinstance(value, str)` checks types coming from TOML ([isinstance](https://docs.python.org/3/library/functions.html#isinstance)). `str.removeprefix(" ")` removes one optional space after `>` ([str.removeprefix](https://docs.python.org/3/library/stdtypes.html#str.removeprefix)). The walrus operator `:=` assigns inside a condition ([assignment expressions](https://docs.python.org/3/reference/expressions.html#assignment-expressions)).

**Original method and explanation:**

```text
class PackError(Exception):
    def __init__(self, path, line, message): super().__init__(f"{path.name}:{line}: {message}")
```

This is the project's own class, not a library API. `super().__init__(text)` sets what `str(error)` prints. The three attributes let the validator print the full path while the menu prints only a count.

`raise PackError(...) from exc` sets `__cause__`, so a traceback shows both the TOML error and the content error. `from None` hides the original, which is used where the original (`ValueError` from `Kind(...)`) adds nothing.

**Writing walkthrough:** Copy the module docstring first. It is the format's quick reference, next to the code that implements it. Imports: `ast`, `re`, `shlex`, `textwrap`, `tomllib` and `Path`, then `Card`, `Kind`, `Question` and `Topic`.

Three module constants: `FENCE` as explained, `CHOICE_ITEM` for `- [x] text` lines (group 1 is the box content, group 2 the text), and `CARD_KINDS`, the block kinds that are cards rather than questions.

Write `PackError` next, because every helper raises it.

Write the public `load_topic(path)` before the helpers, so you read the file top-down. It reads the lines, gets the metadata and the index where the body starts from `_front_matter`, and loops over `_blocks`. Each block is either a card (`Card(kind, text)`) or a question (`Card("question", question=...)`). Return the `Topic`, with `requires` converted to a tuple.

`_front_matter(path, lines)`: if line 1 is not `+++`, raise. Find the closing `+++` with `next(<generator expression>, None)`. That is the first index from 1 on whose stripped line is `+++`, or `None`. Parse the lines between, and convert `TOMLDecodeError` to `PackError` with `from exc`. Then check the three required keys: each must be a non-empty `str`. `requires` must contain only strings. Return the dict and `end + 1`, the index of the first body line.

`_blocks(path, lines, start)` is the small example's generator with three additions. `enumerate(lines[start:], start + 1)` keeps the numbers equal to file line numbers. Outside a block, blank lines are skipped and any other line that does not start with `:::` is an error. An empty kind after `:::` is an error. Inside a block, test the fence regex first. If a fence is open, check whether this line closes it with the same character, at least the same length and an empty info string. If no fence is open and the line opens one, remember its marker. Only with no fence open does a `:::` line close the block. Every line that does not close the block, fence lines included, goes into the body. After the loop, an open block is an error that names the line where it **started**.

`_attributes(words)` is the partition idea as a dict.

`_card_text(kind, body)`: an example keeps only the non-fence lines and strips blank lines at both ends. An explain card keeps the Markdown as written.

`_question(...)` is the longest function. Look up the kind and require an `id`. Convert `difficulty` with `int()`, and turn a non-number into a clear error. Then walk through the body once with the same fence logic as `_blocks`, sorting each line:

- inside a fence → `code`;
- a fence line → open the (only) code block; a second one is an error;
- `>` → explanation;
- `docs:` → link;
- `answers:` → split at `|`;
- a choice item → append, remembering the index of the `[x]` one (a second `[x]` is an error);
- anything else → prompt.

After the loop, move the correct choice to the front. The checker and `solution()` rely on "first choice is correct", and the choice bar shuffles before showing them. Build the `Question` with the id `f"{topic_id}.{local_id}"` and the line number. Finally call `_problem()` and raise if it found something.

`_problem(question, correct)` returns a message or `None`. Returning a string, instead of raising inside, keeps each rule one short `return`. Difficulty first. Then per kind with `match`: typed and output need answers, and output needs code; choice needs two or more choices and one `[x]`; blank and line need blanks, line needs exactly one, and unless `fragment` is set, the filled-in solution must be valid Python. That last rule catches typos in content *at load time*, not when a player is stuck on an unsolvable question.

**CODE TO ADD (complete new file):**

````python
"""Read one topic file: TOML front matter between +++ lines, then ::: blocks.

    +++
    id = "lexer.regex"
    title = "Regex tokenizers"
    track = "lexer"
    requires = ["lexer.tokens"]
    +++

    ::: explain
    Markdown text.
    :::

    ::: blank id=finditer difficulty=2
    The prompt.
    ```python
    for match in TOKEN_RE.{?finditer?}(source):
    ```
    > The explanation.
    docs: https://docs.python.org/3/library/re.html
    :::
"""
import ast
import re
import shlex
import textwrap
import tomllib
from pathlib import Path

from core.question import Card, Kind, Question, Topic

FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
CHOICE_ITEM = re.compile(r"^- \[([ xX])\] (.+)$")
CARD_KINDS = ("explain", "example")


class PackError(Exception):
    """A problem in a content file, with the place where it is."""

    def __init__(self, path: Path, line: int, message: str):
        super().__init__(f"{path.name}:{line}: {message}")
        self.path, self.line, self.message = path, line, message


def load_topic(path: Path) -> Topic:
    lines = path.read_text(encoding="utf-8").splitlines()
    meta, first_body_line = _front_matter(path, lines)
    cards = []
    for number, kind, attributes, body in _blocks(path, lines, first_body_line):
        if kind in CARD_KINDS:
            cards.append(Card(kind, _card_text(kind, body)))
        else:
            question = _question(path, number, kind, attributes, body, meta["id"], meta["track"])
            cards.append(Card("question", question=question))
    return Topic(meta["id"], meta["title"], meta["track"], tuple(meta.get("requires", ())),
                 tuple(cards), path)


def _front_matter(path: Path, lines: list[str]) -> tuple[dict, int]:
    """Parse the TOML between the first two +++ lines. Returns (data, index of the next line)."""
    if not lines or lines[0].strip() != "+++":
        raise PackError(path, 1, "a topic file must start with a +++ line")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "+++"), None)
    if end is None:
        raise PackError(path, 1, "the front matter is not closed with +++")
    try:
        meta = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as exc:
        raise PackError(path, 2, f"front matter: {exc}") from exc
    for key in ("id", "title", "track"):
        if not isinstance(meta.get(key), str) or not meta[key]:
            raise PackError(path, 1, f"the front matter needs a text value for {key!r}")
    if not all(isinstance(item, str) for item in meta.get("requires", [])):
        raise PackError(path, 1, "requires must be a list of topic ids")
    return meta, end + 1


def _blocks(path: Path, lines: list[str], start: int):
    """Yield (line number, kind, attributes, body lines) for every ::: block."""
    current, fence = None, None
    for number, line in enumerate(lines[start:], start + 1):
        if current is None:
            if not line.strip():
                continue
            if not line.startswith(":::"):
                raise PackError(path, number, "text outside a ::: block")
            words = shlex.split(line[3:])
            if not words:
                raise PackError(path, number, "::: needs a block kind, e.g. ::: explain")
            current = (number, words[0], _attributes(words[1:]), [])
            continue
        match = FENCE.match(line)
        if fence:
            # A fence closes only with the same character, at least as long, without info text
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                    and not match.group(2).strip():
                fence = None
        elif match:
            fence = match.group(1)
        elif line.strip() == ":::":
            yield current
            current = None
            continue
        current[3].append(line)
    if current is not None:
        raise PackError(path, current[0], "this block is not closed with :::")


def _attributes(words: list[str]) -> dict[str, str | bool]:
    """id=finditer difficulty=2 ignore_case -> {"id": "finditer", "difficulty": "2", "ignore_case": True}"""
    attributes = {}
    for word in words:
        key, sep, value = word.partition("=")
        attributes[key] = value if sep else True
    return attributes


def _card_text(kind: str, body: list[str]) -> str:
    if kind == "example":
        # The code inside the fence, without the fence lines
        code = [line for line in body if not FENCE.match(line)]
        return "\n".join(code).strip("\n")
    return "\n".join(body).strip()


def _question(path, number, kind_name, attributes, body, topic_id, track) -> Question:
    try:
        kind = Kind(kind_name)
    except ValueError:
        raise PackError(path, number, f"unknown block kind {kind_name!r}") from None
    local_id = attributes.get("id")
    if not isinstance(local_id, str) or not local_id:
        raise PackError(path, number, "a question needs id=...")
    try:
        difficulty = int(attributes.get("difficulty", 1))
    except ValueError:
        raise PackError(path, number, "difficulty must be 1, 2 or 3") from None

    prompt, explanation, answers, choices, docs, code = [], [], [], [], [], []
    correct, fence, has_code = None, None, False
    for line in body:
        match = FENCE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                    and not match.group(2).strip():
                fence = None
            else:
                code.append(line)
            continue
        if match:
            if has_code:
                raise PackError(path, number, "a question can have only one code block")
            fence, has_code = match.group(1), True
        elif line.startswith(">"):
            explanation.append(line[1:].removeprefix(" "))
        elif line.startswith("docs:"):
            docs.append(line[5:].strip())
        elif line.startswith("answers:"):
            answers += [answer.strip() for answer in line[8:].split("|") if answer.strip()]
        elif item := CHOICE_ITEM.match(line):
            if item.group(1) != " ":
                if correct is not None:
                    raise PackError(path, number, "only one choice can be marked [x]")
                correct = len(choices)
            choices.append(item.group(2).strip())
        else:
            prompt.append(line)
    if correct is not None:
        choices.insert(0, choices.pop(correct))  # the correct choice is stored first

    question = Question(
        id=f"{topic_id}.{local_id}", kind=kind, topic=topic_id, track=track,
        difficulty=difficulty, prompt="\n".join(prompt).strip(),
        explanation="\n".join(explanation).strip(), answers=tuple(answers),
        code="\n".join(code), choices=tuple(choices), docs=tuple(docs),
        ignore_case=bool(attributes.get("ignore_case")),
        fragment=bool(attributes.get("fragment")), line=number)
    problem = _problem(question, correct)
    if problem:
        raise PackError(path, number, f"{question.id}: {problem}")
    return question


def _problem(question: Question, correct: int | None) -> str | None:
    """What is wrong with a question, or None if it is playable."""
    if question.difficulty not in (1, 2, 3):
        return "difficulty must be 1, 2 or 3"
    match question.kind:
        case Kind.TYPED | Kind.OUTPUT:
            if not question.answers:
                return "needs an 'answers:' line"
            if question.kind is Kind.OUTPUT and not question.code:
                return "an output question needs a code block"
        case Kind.CHOICE:
            if len(question.choices) < 2 or correct is None:
                return "needs at least two '- [ ]' choices and one '- [x]'"
        case Kind.BLANK | Kind.LINE:
            blanks = question.template.blanks
            if not blanks:
                return "the code needs at least one {?...?} blank"
            if question.kind is Kind.LINE and len(blanks) != 1:
                return "a line question has exactly one blank"
            if not question.fragment:
                try:
                    ast.parse(textwrap.dedent(question.template.fill()))
                except SyntaxError as exc:
                    return f"the solution is not valid Python ({exc.msg}); add 'fragment' if intended"
    return None
````

(The outer fence above uses four backticks only so this guide can show the docstring's inner ```` ``` ```` lines. Your file contains the Python code between the fences.)

**AFTER:** `core/pack_markdown.py` contains exactly the Python code above.

**Explanation:** Inside `_blocks`, the fence lines themselves are appended to the body, because `_question` and `_card_text` need them to find the code. The variable named `match` in `_blocks` and `_question` is a local name and does not interfere with the `match` statement in `_problem`, since `match` is a soft keyword. `"\n".join(code)` without a trailing newline is important: `Template.display()` offsets are computed on exactly this text.

**Verify:** `.\.venv\Scripts\python.exe -c "import core.pack_markdown as m; print(m.FENCE.match('~~~python').groups(), m._attributes(['id=q', 'fragment']))"`
**Expected:** `('~~~', 'python') {'id': 'q', 'fragment': True}`. The complete parser is exercised by the tests of Step 4.2.
**Actual:** Not run on your machine. The reference file is identical; the 8 test cases of Step 4.2 passed there, and the 6 real topic files of Chapter 6 load with 0 errors.
**Common failure:** `text outside a ::: block` at the line after a code block. The closing fence had an info string (```` ```python ````) or was shorter than the opening one, so the fence never closed and swallowed the `:::`.

---

### IMPLEMENTATION STEP 4.2 — Create `tests/test_pack_markdown.py`

**Operation:** CREATE
**File:** `tests/test_pack_markdown.py`
**Where:** New file in `tests/`.
**Why:** It checks the happy path, the fence rule, and that each error message names its problem.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Three pytest features are new here.

```text
tmp_path                                  (fixture: a pathlib.Path)
@pytest.mark.parametrize(argnames, argvalues)
pytest.raises(expected_exception, *, match=None)
```

- [`tmp_path`](https://docs.pytest.org/en/stable/how-to/tmp_path.html) is a fixture. A test asks for it by naming it as a parameter, and pytest passes a fresh temporary directory unique to that test invocation.
- [`@pytest.mark.parametrize`](https://docs.pytest.org/en/stable/how-to/parametrize.html#pytest-mark-parametrize-parametrizing-test-functions) runs one test function once per tuple in `argvalues`. `argnames` is a comma-separated string of parameter names. Six broken inputs become six reported test cases.
- [`pytest.raises`](https://docs.pytest.org/en/stable/reference/reference.html#pytest.raises) is a context manager. The test passes only if the block raises `expected_exception`. `match` is a regular expression searched in `str(exception)` with `re.search`, so a plain substring such as `"not closed"` works.

**Original method and explanation:** Fixtures are requested by argument name: `def test_x(tmp_path):`. A parametrized test can combine its own parameters with fixtures: `def test_errors_name_the_problem(tmp_path, broken, message)`.

**Writing walkthrough:** Import `pytest`, `PackError`, `load_topic` and `Kind`.

Write the `TOPIC` constant: a complete topic with an explain card, an example, a two-blank question with explanation and docs, and a choice question whose correct answer is **second** (so the test proves the reordering). Use a triple-single-quoted string, because the content contains double quotes.

`write(tmp_path, text)` saves text to `tmp_path / "topic.md"` and returns the path. Every test uses it.

The first test loads `TOPIC` and checks the metadata, the card order, the example text without fence lines, and every field of the blank question, including `steps == 2`. It also checks that the correct choice moved to index 0.

The second test inserts a `:::` line **inside** the example's fence. The topic must still load, and the line must be part of the example code.

The third test is parametrized. Each case is a broken variant of `TOPIC`, made with `str.replace`, plus a word that must appear in the error: wrong front matter type, missing id, two `[x]`, an unknown kind, a blank question without blanks, and a missing final `:::`.

**CODE TO ADD (complete new file):**

````python
import pytest

from core.pack_markdown import PackError, load_topic
from core.question import Kind

TOPIC = '''+++
id = "lexer.regex"
title = "Regex tokenizers"
track = "lexer"
requires = ["lexer.tokens"]
+++

::: explain
Some **Markdown**.
:::

::: example
```python
print(1)
```
:::

::: blank id=finditer difficulty=2
Loop over the matches.
```python
for match in TOKEN_RE.{?finditer?}(source):
    kind = match.{?lastgroup?}
```
> finditer yields matches.
docs: https://docs.python.org/3/library/re.html
:::

::: choice id=group
What does group() return?
- [ ] The name
- [x] The matched text
:::
'''


def write(tmp_path, text):
    path = tmp_path / "topic.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_topic_reads_cards_and_questions(tmp_path):
    topic = load_topic(write(tmp_path, TOPIC))
    assert (topic.id, topic.track, topic.requires) == ("lexer.regex", "lexer", ("lexer.tokens",))
    assert [card.kind for card in topic.cards] == ["explain", "example", "question", "question"]
    assert topic.cards[1].text == "print(1)"
    blank, choice = topic.questions
    assert blank.id == "lexer.regex.finditer" and blank.kind is Kind.BLANK
    assert blank.difficulty == 2 and blank.steps == 2
    assert blank.explanation == "finditer yields matches."
    assert blank.docs == ("https://docs.python.org/3/library/re.html",)
    assert choice.choices[0] == "The matched text"


def test_closing_marker_inside_code_fence_is_code(tmp_path):
    text = TOPIC.replace("print(1)", "print(1)\n:::")
    topic = load_topic(write(tmp_path, text))
    assert topic.cards[1].text == "print(1)\n:::"


@pytest.mark.parametrize("broken, message", [
    ("+++\nid = 1\n+++\n", "text value for 'id'"),
    (TOPIC.replace("::: choice id=group", "::: choice"), "needs id="),
    (TOPIC.replace("- [ ] The name", "- [x] The name"), "only one choice"),
    (TOPIC.replace("::: explain", "::: explian"), "unknown block kind"),
    (TOPIC.replace("{?lastgroup?}", "lastgroup").replace("{?finditer?}", "finditer"), "blank"),
    (TOPIC.rstrip().removesuffix(":::"), "not closed"),
])
def test_errors_name_the_problem(tmp_path, broken, message):
    with pytest.raises(PackError, match=message):
        load_topic(write(tmp_path, broken))
````

**AFTER:** `tests/test_pack_markdown.py` contains exactly the Python code above.

**Explanation:** The fourth case misspells `explain` as `explian`. The block is then treated as a question, and `Kind("explian")` fails. The message says "unknown block kind", which is exactly what an author needs to see.

**Verify:** `.\.venv\Scripts\python.exe -m pytest tests -q`
**Expected:** `19 passed` (4 + 7 + 8).
**Actual:** Not run on your machine. In the reference build these 8 cases passed.
**Common failure:** The `"text value for 'id'"` case fails with a `re.error`. In `match=`, characters such as `(`, `[` or `?` are regex syntax. Keep the expected texts free of them or escape them with `re.escape`.

### 6. Expected behavior and debugging

- Run `pytest -v tests/test_pack_markdown.py`. The parametrized cases appear as `test_errors_name_the_problem[broken0-text value for 'id']` and so on.
- To debug a real topic file, call `load_topic(Path("packs/core/topics/..."))` in the REPL. The `PackError` message starts with `file:line`.

### 7. Checkpoint

- **Taught:** `tomllib`, `shlex.split`, `str.partition`, generator functions, the fence rule, custom exceptions with location, `raise ... from`, and pytest's `tmp_path`, `parametrize` and `raises(match=...)`.
- **Implemented:** Not yet: Steps 4.1–4.2 are ready to apply.
- **Verified:** The small example ran with the shown output on 2026-12-09. The project files passed in the reference build only.
- **Pending:** Chapter 5 saves progress; Chapter 6 loads whole packs.
