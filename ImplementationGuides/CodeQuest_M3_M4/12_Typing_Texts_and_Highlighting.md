# CHAPTER 12: Texts from `.py` files and a `tokenize` highlighter

## LESSON 12: Your first lexer-driven feature

**Behavior:**

- Typing texts live in the packs as ordinary Python files: `packs/<pack>/typing/*.py`. Every **top-level function or class** (with its decorators) becomes one typing text, a *snippet*. Imports and constants in those files are not typed. To add texts, drop a `.py` file into the folder; no code changes.
- Texts are cleaned up for typing: Unix line ends, tabs expanded to 4-space tab stops, no trailing spaces, no blank lines at the end.
- A file with a syntax error does not stop the game: it becomes a content error with file name and line, like a broken topic file.
- **Snippet** mode types one random snippet. **Time** mode gets a long text of shuffled snippets separated by blank lines, long enough for 120 s.
- Untyped code is shown **syntax-coloured**. The colour of every character comes from a small highlighter that you write on top of Python's own tokenizer: keywords, builtins, the name after `def`/`class`, decorators, strings (including f-strings), numbers and comments. Incomplete code is coloured up to the first error.
- The validator prints how many snippets it found.

**Baseline:** Chapter 11 is done. `settings.py`, `core/packs.py` and `tools/validate_bank.py` are as created in the M1 + M2 guide.

### 1. From the behavior to the API

- "Find the functions and classes in a source file, with their line ranges" → the **`ast`** module (Chapter 3 used it to compare code). Each statement node has **`lineno`** and **`end_lineno`**. Search *python ast end_lineno*.
- "Split source code into keywords, names, strings, comments" → that is exactly what a lexer does. Python ships its own: **`tokenize`**. Search *python tokenize source string*.
- "Is this name a keyword / a builtin?" → **`keyword.iskeyword`** and the **`builtins`** module with **`dir()`**.
- "Tabs to spaces" → **`str.expandtabs`**.
- "Random choice and shuffle, reproducible in tests" → a **`random.Random`** instance with a seed.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Parse a file | `ast.parse(source)` | Tree, or `SyntaxError` | [ast.parse](https://docs.python.org/3/library/ast.html#ast.parse) |
| Line range of a node | `node.lineno`, `node.end_lineno` | 1-based, inclusive | [ast.AST.end_lineno](https://docs.python.org/3/library/ast.html#ast.AST.end_lineno) |
| Decorators | `FunctionDef.decorator_list` | Their own `lineno` | [ast.FunctionDef](https://docs.python.org/3/library/ast.html#ast.FunctionDef) |
| Tokens of a string | `tokenize.generate_tokens(readline)` | Iterator of `TokenInfo` | [generate_tokens](https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens) |
| A `readline` for a string | `io.StringIO(text).readline` | Returns one line per call | [io.StringIO](https://docs.python.org/3/library/io.html#io.StringIO) |
| Broken source | `tokenize.TokenError` | Raised during iteration | [TokenError](https://docs.python.org/3/library/tokenize.html#tokenize.TokenError) |
| Token type constants | `token.NAME`, `token.STRING`, `token.FSTRING_START`, … | ints | [token](https://docs.python.org/3/library/token.html#token.FSTRING_START) |
| Keyword test | `keyword.iskeyword(s)` | `True` for `def`, `return`, … | [keyword.iskeyword](https://docs.python.org/3/library/keyword.html#keyword.iskeyword) |
| Builtin names | `dir(builtins)` | `len`, `print`, `int`, … | [builtins](https://docs.python.org/3/library/builtins.html), [dir](https://docs.python.org/3/library/functions.html#dir) |
| Optional attribute | `hasattr`, `getattr(obj, name)` | For names only some Python versions have | [getattr](https://docs.python.org/3/library/functions.html#getattr) |
| Tabs | `str.expandtabs(4)` | Spaces to the next tab stop | [str.expandtabs](https://docs.python.org/3/library/stdtypes.html#str.expandtabs) |
| Random | `random.Random(seed)`, `.choice(seq)`, `.sample(pop, k)` | Own generator | [random.Random](https://docs.python.org/3/library/random.html#random.Random), [choice](https://docs.python.org/3/library/random.html#random.choice), [sample](https://docs.python.org/3/library/random.html#random.sample) |

**Original declarations: `ast`**

```text
ast.parse(source, filename='<unknown>', mode='exec', *, type_comments=False, feature_version=None,
          optimize=-1, module=None)
lineno, col_offset, end_lineno, end_col_offset      (attributes of ast.stmt and ast.expr nodes)
```

**Documentation:** [ast.parse](https://docs.python.org/3/library/ast.html#ast.parse), [node attributes](https://docs.python.org/3/library/ast.html#ast.AST.end_lineno): "The lineno and end_lineno are the first and last line numbers of source text span (1-indexed so the first line is line 1)".
**Use case:** `tree.body` is the list of top-level statements. For each `FunctionDef`, `AsyncFunctionDef` or `ClassDef`, cut lines `first … end_lineno` out of the source.
**Parameters:** Only `source` is passed. The defaults parse a whole module.
**Two details that matter:**
- A decorated function's `lineno` is the line of `def`, **not** the line of `@decorator`. The small example prints `FunctionDef lineno 2` for a function decorated on line 1. So take the smallest of `node.lineno` and every `decorator.lineno`.
- `col_offset` and `end_col_offset` are **UTF-8 byte offsets**, as the documentation says. This code only uses the line numbers, so it is not affected. It is the same character-versus-byte trap as QScintilla in Chapter 8.

**Original declarations: `tokenize`**

```text
tokenize.generate_tokens(readline)
exception tokenize.TokenError
class tokenize.TokenInfo(type, string, start, end, line)
```

**Documentation:** [generate_tokens](https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens): "Tokenize a source reading unicode strings instead of bytes. Like tokenize(), the readline argument is a callable returning a single line of input."
**Use case:** One pass over the snippet; every token gets a colour category.
**Parameters:** `readline` is a function, not a string. `io.StringIO(source).readline` turns a string into such a function. Note there are no parentheses after `readline`: you pass the method, and the tokenizer calls it.
**Result:** An iterator of `TokenInfo`. `start` and `end` are `(row, column)` tuples. `row` is 1-based. For `generate_tokens` the column counts **characters**, because the input is a `str`. The test with `'größe'` checks this.
**Errors:** The iterator yields the tokens it could read and raises `TokenError` (in some cases `SyntaxError`) when it reaches the broken place. Wrap the whole `for` loop in `try`, and the colours found before the error are kept. The small example shows `x` and `=` being yielded before the error about the unterminated string.

**Version differences you must handle.** Before Python 3.12 an f-string was one `STRING` token. Since 3.12 it is split into `FSTRING_START`, `FSTRING_MIDDLE` and `FSTRING_END`, with the expressions inside as normal tokens; 3.14 added the same for t-strings (`TSTRING_*`). `pyproject.toml` allows 3.11, where these names do not exist. Collect them with `getattr(token, name)` only `if hasattr(token, name)`, and the code runs on every version.

**Original declarations: small helpers**

```text
keyword.iskeyword(s)
dir(object)              (with a module: the names it defines)
str.expandtabs(tabsize=8)
class random.Random([seed])
random.choice(seq)
random.sample(population, k, *, counts=None)
```

**Documentation:** [keyword.iskeyword](https://docs.python.org/3/library/keyword.html#keyword.iskeyword), [dir](https://docs.python.org/3/library/functions.html#dir), [str.expandtabs](https://docs.python.org/3/library/stdtypes.html#str.expandtabs): "Tab positions occur every tabsize characters". [random.Random](https://docs.python.org/3/library/random.html#random.Random) is the class behind the module functions; an instance has its own state.
**Use case and parameters:**
- `iskeyword(s)` is true for hard keywords only. Soft keywords such as `match` and `case` stay plain names, which is fine for colouring.
- `dir(builtins)` lists names such as `len`, `print` and `ValueError`; names starting with `_` are skipped.
- `expandtabs(4)` replaces each tab by 1–4 spaces, **up to the next multiple of 4**, not always 4. `"abcde\tx"` becomes `"abcde   x"`: three spaces. The test checks exactly this.
- `Random(seed)` with a seed makes a test repeatable. `choice(seq)` picks one element. `sample(pool, len(pool))` returns a shuffled **copy**, leaving the original list untouched (unlike `random.shuffle`).

### 2. Writing the small example, from the first line

`playground/tokens_demo.py` prints what the tokenizer and the parser see in a three-line function.

Import `ast`, `io`, `keyword` and `tokenize`. Write `source` as one string with a decorated function, a comment and a constant after a blank line.

Loop over `tokenize.generate_tokens(io.StringIO(source).readline)`. Print only `NAME`, `NUMBER`, `COMMENT` and `OP` tokens: the type name from `tokenize.tok_name`, the text, `start` and `end`, and "keyword" when `keyword.iskeyword` is true.

Parse the same source with `ast.parse` and loop over `tree.body`. For each node, compute `first` as the smallest of `node.lineno` and the decorators' line numbers. `getattr(node, "decorator_list", [])` covers the `Assign` node, which has no decorators. Print `node.lineno` next to `first`, so the difference is visible.

Finally, tokenize a broken line inside `try`. Print each token as it arrives, then catch `TokenError` and print its message.

### 3. Complete small runnable example

`playground/tokens_demo.py`:

```python
import ast
import io
import keyword
import tokenize

source = '@cache\ndef area(r):\n    return 3.14 * r ** 2  # circle\n\nPI = 3.14\n'

for tok in tokenize.generate_tokens(io.StringIO(source).readline):
    if tok.type in (tokenize.NAME, tokenize.NUMBER, tokenize.COMMENT, tokenize.OP):
        flag = "keyword" if keyword.iskeyword(tok.string) else ""
        print(f"{tokenize.tok_name[tok.type]:<8} {tok.string!r:<12} start={tok.start} end={tok.end} {flag}")

tree = ast.parse(source)
for node in tree.body:
    first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    print(type(node).__name__, "lineno", node.lineno, "-> with decorators: lines", first, "to", node.end_lineno)

try:
    for tok in tokenize.generate_tokens(io.StringIO('x = "open\n').readline):
        print("before the error:", tokenize.tok_name[tok.type], repr(tok.string))
except tokenize.TokenError as exc:
    print("TokenError:", exc.args[0])
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\tokens_demo.py
```

**Expected (and actual, 2026-12-10, Python 3.14.10):**

```text
OP       '@'          start=(1, 0) end=(1, 1) 
NAME     'cache'      start=(1, 1) end=(1, 6) 
NAME     'def'        start=(2, 0) end=(2, 3) keyword
NAME     'area'       start=(2, 4) end=(2, 8) 
OP       '('          start=(2, 8) end=(2, 9) 
NAME     'r'          start=(2, 9) end=(2, 10) 
OP       ')'          start=(2, 10) end=(2, 11) 
OP       ':'          start=(2, 11) end=(2, 12) 
NAME     'return'     start=(3, 4) end=(3, 10) keyword
NUMBER   '3.14'       start=(3, 11) end=(3, 15) 
OP       '*'          start=(3, 16) end=(3, 17) 
NAME     'r'          start=(3, 18) end=(3, 19) 
OP       '**'         start=(3, 20) end=(3, 22) 
NUMBER   '2'          start=(3, 23) end=(3, 24) 
COMMENT  '# circle'   start=(3, 26) end=(3, 34) 
NAME     'PI'         start=(5, 0) end=(5, 2) 
OP       '='          start=(5, 3) end=(5, 4) 
NUMBER   '3.14'       start=(5, 5) end=(5, 9) 
FunctionDef lineno 2 -> with decorators: lines 1 to 3
Assign lineno 5 -> with decorators: lines 5 to 5
before the error: NAME 'x'
before the error: OP '='
TokenError: unterminated string literal (detected at line 1)
```

Look at three things: `def` is a `NAME` token that is also a keyword, so the highlighter must check `iskeyword`; the name after `def` (`area`) is an ordinary `NAME`, so "definition" needs to remember the *previous* token; and the `FunctionDef` starts on line 2 although its text starts on line 1.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Print token types | `core/highlight.py`: `categories(source) -> list[str]` | One category per **character**, built from `start`/`end` |
| Remember nothing | `previous` = text of the last non-layout token | Detects the name after `def`/`class` and after `@` |
| Print the error | `except (TokenError, SyntaxError): pass` | Keep the colours found so far |
| Print line ranges | `core/typing_texts.py`: `chunks(source)` | Returns the texts; raises `SyntaxError` for the loader |
| — | `normalize`, `snippet_text`, `time_text` | Clean-up and the two modes |
| — | `core/packs.py` | Loads `typing/*.py` into `bank.snippets` and reports errors |

**From `(row, column)` to a character index.** `categories` builds `line_starts`: the index where each line begins (`0` and every index after a `"\n"`). A token position `(row, column)` is then `line_starts[row - 1] + column`. With `begin` and `end` known, `result[begin:end] = [category] * (end - begin)` colours the whole token. Slice assignment replaces exactly that range.

**Which tokens are ignored for `previous`.** `NEWLINE`, `NL`, `INDENT`, `DEDENT` and `COMMENT` only describe the layout. Skipping them means `previous` is always the last real word or operator, so the rules "after `def`" and "after `@`" look at the right token.

**Why `highlight.py` does not use QScintilla's lexer.** The typing widget paints characters itself (Chapter 13), and the Arcade panels (Chapter 16) too. Both need "a colour per character" as plain data. This tiny lexer is also the first place where you can later plug in *your own* lexer (Build-Along, M11).

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 12.1 | CREATE | `core/typing_texts.py` | `normalize`, `chunks`, `snippet_text`, `time_text`, `load_snippet_file` | Typing texts | new |
| 12.2 | CREATE | `core/highlight.py` | `categories` | Colour per character | new |
| 12.3 | CREATE | `packs/core/typing/python_basics.py` | 5 snippets | Content | new |
| 12.4 | CREATE | `packs/core/typing/lexer.py` | 4 snippets | Content | new |
| 12.5 | CREATE | `packs/core/typing/pyqt.py` | 4 snippets | Content | new |
| 12.6 | INSERT | `core/packs.py` | imports | `load_snippet_file` | existing |
| 12.7 | INSERT | `core/packs.py` | `Bank` fields | `snippets` list | existing |
| 12.8 | INSERT | `core/packs.py` | end of `_load_pack` | Load the files, collect errors | existing |
| 12.9 | INSERT | `tools/validate_bank.py` | `main()` | Print the snippet count | existing |
| 12.10 | INSERT | `settings.py` | after the colours | `SYNTAX` colours | existing |
| 12.11 | INSERT | `settings.py` | end of file | `TypingMode`, `TYPING_MODES` | existing |
| 12.12 | CREATE | `tests/test_typing_texts.py` | 14 tests | | new |

**Source baseline:** Chapter 11, and the M2 versions of `core/packs.py`, `tools/validate_bank.py` and `settings.py`.

---

### IMPLEMENTATION STEP 12.1 — Create `core/typing_texts.py`

**Operation:** CREATE
**File:** `core/typing_texts.py`
**Where:** New file in `core/`.
**Why:** Turns `.py` files into typing texts and builds the text for a run.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── typing_session.py
    └── typing_texts.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `ast.parse`, `lineno`/`end_lineno`/`decorator_list`, `str.expandtabs`, `random.Random.choice`/`sample` (section 1). `pathlib.Path.read_text(encoding="utf-8")` as in M1.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `ast`, `random` (for the type annotation `random.Random`) and `Path`. Define `FALLBACK`, a tiny function used when no snippet exists, so Typing mode never crashes on an empty pack.

`normalize(source)`. Replace `"\r\n"` with `"\n"` first: Windows files may have CRLF, and a typed Enter is one `"\n"`. Expand tabs to 4. Split into lines, `rstrip()` each (trailing spaces are invisible and frustrating to type), join, and `strip("\n")` to remove blank lines at both ends.

`chunks(source)`. Normalize first, so line numbers refer to the cleaned text. Parse with `ast.parse`; let a `SyntaxError` propagate, because the caller turns it into a content error. Split into lines. Loop over `tree.body`, keep the three definition node types, compute `first` with the decorators, and append the joined slice `lines[first - 1:node.end_lineno]`. The `- 1` converts the 1-based line number to a list index; `end_lineno` needs none because a slice end is exclusive.

`snippet_text(snippets, rng)` returns `rng.choice(snippets)`, or `FALLBACK` for an empty list.

`time_text(snippets, rng, min_chars=4000)`. 4000 characters is more than anyone types in 120 s (that would be 400 WPM). Use `pool = snippets or [FALLBACK]`. Start with an empty text. While it is shorter than `min_chars`, take a new shuffled order with `rng.sample(pool, len(pool))` and append it with `"\n\n"` separators. Joining `[text, *parts]` adds the separator between the old text and the new parts, and the conditional avoids a leading blank line on the first round.

`load_snippet_file(path)` reads the file and returns `chunks(...)`. It is the one function the pack loader calls.

**CODE TO ADD (complete new file):**

```python
"""Texts for Typing mode: top-level functions and classes cut out of .py files. No Qt."""
import ast
import random
from pathlib import Path

FALLBACK = 'def hello(name):\n    return f"Hello, {name}!"'


def normalize(source: str) -> str:
    """Unix line ends, tabs as 4 spaces, no trailing spaces, no blank lines at the end."""
    lines = source.replace("\r\n", "\n").expandtabs(4).split("\n")
    return "\n".join(line.rstrip() for line in lines).strip("\n")


def chunks(source: str) -> list[str]:
    """Every top-level def or class, with its decorators, as one text. Raises SyntaxError."""
    source = normalize(source)
    tree = ast.parse(source)
    lines = source.split("\n")
    result = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = min([node.lineno] + [decorator.lineno for decorator in node.decorator_list])
            result.append("\n".join(lines[first - 1:node.end_lineno]))
    return result


def snippet_text(snippets: list[str], rng: random.Random) -> str:
    return rng.choice(snippets) if snippets else FALLBACK


def time_text(snippets: list[str], rng: random.Random, min_chars: int = 4000) -> str:
    """Shuffled snippets separated by a blank line, long enough for any time limit."""
    pool = snippets or [FALLBACK]
    text = ""
    while len(text) < min_chars:
        parts = rng.sample(pool, len(pool))     # every snippet once, in a new order
        text = "\n\n".join([text, *parts]) if text else "\n\n".join(parts)
    return text


def load_snippet_file(path: Path) -> list[str]:
    return chunks(path.read_text(encoding="utf-8"))
```

**AFTER:** `core/typing_texts.py` contains exactly the block above.

**Explanation:** Every round of `time_text` uses each snippet once before any repeats. A plain `rng.choice` in a loop could repeat the same snippet three times in a row.

**Verify:** `.\.venv\Scripts\python.exe -c "from core.typing_texts import chunks; print(chunks('import os\n@d\ndef f():\n\tpass\n'))"`
**Expected:** `['@d\ndef f():\n    pass']`
**Actual:** Not run on your machine. The reference module gives this result.

---

### IMPLEMENTATION STEP 12.2 — Create `core/highlight.py`

**Operation:** CREATE
**File:** `core/highlight.py`
**Where:** New file in `core/`.
**Why:** A colour category for every character of a snippet or question.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── highlight.py   <-- CREATE
    └── typing_texts.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tokenize.generate_tokens`, `io.StringIO`, the `token` constants, `keyword.iskeyword`, `dir(builtins)`, `hasattr`/`getattr` (section 1).

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Imports: `builtins`, `io`, `keyword`, `token` and `tokenize`.

Three module constants, computed once at import. `BUILTINS` is a `frozenset` of the public names of `builtins`. `STRING_TYPES` is `token.STRING` plus the f-string and t-string token types that exist in the running Python, collected with `getattr` behind `hasattr`. `LAYOUT` is the set of token types that do not count as "previous token".

`_category(tok, previous)` returns a category name or `None`. Strings, comments and numbers by token type. For `NAME`: after `def` or `class` it is a `"definition"`, after `@` a `"decorator"`, then `"keyword"` or `"builtin"`, otherwise `None`. The `@` operator itself is also `"decorator"`. The order matters: `class Foo` must colour `Foo` as a definition even if a builtin had the same name.

`categories(source)`. Start with `"text"` for every character. Build `line_starts`. Set `previous = ""`. In `try`, loop over the tokens. Ask `_category`; if it returns a category, convert `start` and `end` to indexes and assign the slice. Update `previous` unless the token is layout. Catch `TokenError` and `SyntaxError` together, and `pass`: the comment says why.

**CODE TO ADD (complete new file):**

```python
"""A tiny Python highlighter: one colour category per character, found with tokenize. No Qt."""
import builtins
import io
import keyword
import token
import tokenize

BUILTINS = frozenset(name for name in dir(builtins) if not name.startswith("_"))
# Python 3.12 split f-strings into several tokens, 3.14 added t-strings; older versions lack the names
STRING_TYPES = frozenset({token.STRING} | {
    getattr(token, name) for name in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END",
                                      "TSTRING_START", "TSTRING_MIDDLE", "TSTRING_END")
    if hasattr(token, name)})
LAYOUT = frozenset({token.NEWLINE, token.NL, token.INDENT, token.DEDENT, token.COMMENT})


def _category(tok: tokenize.TokenInfo, previous: str) -> str | None:
    if tok.type in STRING_TYPES:
        return "string"
    if tok.type == token.COMMENT:
        return "comment"
    if tok.type == token.NUMBER:
        return "number"
    if tok.type == token.NAME:
        if previous in ("def", "class"):
            return "definition"
        if previous == "@":
            return "decorator"
        if keyword.iskeyword(tok.string):
            return "keyword"
        if tok.string in BUILTINS:
            return "builtin"
    if tok.type == token.OP and tok.string == "@":
        return "decorator"
    return None


def categories(source: str) -> list[str]:
    """One category per character of source: "text", "keyword", "string", ..."""
    result = ["text"] * len(source)
    line_starts = [0] + [i + 1 for i, char in enumerate(source) if char == "\n"]
    previous = ""
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            category = _category(tok, previous)
            if category is not None:
                begin = line_starts[tok.start[0] - 1] + tok.start[1]
                end = line_starts[tok.end[0] - 1] + tok.end[1]
                result[begin:end] = [category] * (end - begin)
            if tok.type not in LAYOUT:
                previous = tok.string
    except (tokenize.TokenError, SyntaxError):
        pass  # incomplete code: keep the colours found up to the error
    return result
```

**AFTER:** `core/highlight.py` contains exactly the block above.

**Explanation:** `categories` returns plain strings, not colours. The colours are in `settings.SYNTAX` (Step 12.10), so `core/` stays free of Qt and of design decisions.

**Verify:** `.\.venv\Scripts\python.exe -c "from core.highlight import categories; print(categories('def f(): pass')[:6])"`
**Expected:** `['keyword', 'keyword', 'keyword', 'text', 'definition', 'text']`
**Actual:** Not run on your machine. The reference module gives this list.

---

### IMPLEMENTATION STEP 12.3 — Create `packs/core/typing/python_basics.py`

**Operation:** CREATE
**File:** `packs/core/typing/python_basics.py`
**Where:** New folder `typing/` inside `packs/core/`.
**Why:** Everyday Python to type.

**Directory placement:**

```text
CodeQuest/
└── packs/
    └── core/
        ├── pack.toml
        ├── topics/
        └── typing/                <-- CREATE the folder
            └── python_basics.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Content, not API. The file must be **valid Python**, because `chunks` parses it. It is never run by the game.

**Original method and explanation:** No new API.

**Writing walkthrough:** A module docstring that says what the file is for. `import json`, because `save_json` uses it. A linter would otherwise report `json` as undefined, and keeping the files runnable keeps them honest. Then five short definitions, each a pattern you use all the time: counting with `dict.get`, reading lines with `with open`, a generator that cuts a list into chunks, a tiny class with three methods, and writing JSON. Keep each under about 12 lines; one snippet should take about 30–60 seconds.

**CODE TO ADD (complete new file):**

```python
"""Typing texts: everyday Python. Each top-level def or class is one snippet."""
import json


def word_count(text):
    counts = {}
    for word in text.lower().split():
        counts[word] = counts.get(word, 0) + 1
    return counts


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle]


def chunked(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        return self.items.pop()


def save_json(path, data):
    text = json.dumps(data, indent=2, sort_keys=True)
    path.write_text(text, encoding="utf-8")
```

**AFTER:** The file contains exactly the block above.

**Explanation:** The `Stack` class is **one** snippet (the whole class), because only top-level definitions are cut out.

**Verify:** After Step 12.8.

---

### IMPLEMENTATION STEP 12.4 — Create `packs/core/typing/lexer.py`

**Operation:** CREATE
**File:** `packs/core/typing/lexer.py`
**Where:** `packs/core/typing/`.
**Why:** Lexer and parser code to type: the subject of the game.

**Directory placement:**

```text
CodeQuest/
└── packs/core/typing/
    ├── lexer.py   <-- CREATE
    └── python_basics.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `re.compile` with named groups and `match.lastgroup` ([Match.lastgroup](https://docs.python.org/3/library/re.html#re.Match.lastgroup)) were taught in the `lexer.regex` topic of M1.

**Original method and explanation:** No new API.

**Writing walkthrough:** `import re` and a module-level `TOKEN_RE` with four named groups. It is not a snippet (it is an assignment), but the `tokenize` snippet uses it. Then four definitions: a regex tokenizer, a character test, a `Scanner` class with `peek` and `advance`, and a parser for `+`/`-` sums. Together they are a complete tiny lexer and parser.

**CODE TO ADD (complete new file):**

```python
"""Typing texts: lexers and parsers."""
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>\w+)|(?P<OP>[-+*/()])|(?P<SKIP>\s+)")


def tokenize(source):
    tokens = []
    for match in TOKEN_RE.finditer(source):
        kind = match.lastgroup
        if kind != "SKIP":
            tokens.append((kind, match.group()))
    return tokens


def is_identifier_start(char):
    return char.isalpha() or char == "_"


class Scanner:
    def __init__(self, text):
        self.text = text
        self.pos = 0

    def peek(self):
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def advance(self):
        char = self.peek()
        self.pos += 1
        return char


def parse_sum(tokens):
    value = int(tokens.pop(0))
    while tokens and tokens[0] in "+-":
        op = tokens.pop(0)
        right = int(tokens.pop(0))
        value = value + right if op == "+" else value - right
    return value
```

**AFTER:** The file contains exactly the block above.

**Explanation:** This file really works. In the reference build, `tokenize('12 + x')` returned `[('NUMBER', '12'), ('OP', '+'), ('NAME', 'x')]` and `parse_sum(['1', '+', '2', '-', '4'])` returned `-1`.

**Verify:** After Step 12.8.

---

### IMPLEMENTATION STEP 12.5 — Create `packs/core/typing/pyqt.py`

**Operation:** CREATE
**File:** `packs/core/typing/pyqt.py`
**Where:** `packs/core/typing/`.
**Why:** PyQt5 patterns to type.

**Directory placement:**

```text
CodeQuest/
└── packs/core/typing/
    ├── lexer.py
    ├── pyqt.py   <-- CREATE
    └── python_basics.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Only APIs from M2 and from Chapter 13 (`QTimer`).

**Original method and explanation:** No new API.

**Writing walkthrough:** The imports first, so every name is defined. Then four snippets: a widget class with a custom signal and a connection, a menu action with a standard shortcut, a list filled with `UserRole` data, and a 16 ms timer. That last one is the game loop you write in Chapter 13.

**CODE TO ADD (complete new file):**

```python
"""Typing texts: PyQt5. The game only parses this file; it never runs it."""
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QAction, QListWidget, QListWidgetItem, QPushButton, QWidget


class Counter(QWidget):
    clicked_twice = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.count = 0
        self.button = QPushButton("Click me")
        self.button.clicked.connect(self.on_click)


def build_menu(window):
    menu = window.menuBar().addMenu("&File")
    action = QAction("&Open", window)
    action.setShortcut(QKeySequence.Open)
    menu.addAction(action)
    return action


def make_list(names):
    widget = QListWidget()
    for name in names:
        item = QListWidgetItem(name)
        item.setData(Qt.UserRole, name.lower())
        widget.addItem(item)
    return widget


def start_timer(owner, slot):
    timer = QTimer(owner)
    timer.timeout.connect(slot)
    timer.start(16)
    return timer
```

**AFTER:** The file contains exactly the block above.

**Explanation:** The docstring says the game never runs this file. Nothing in it would open a window if you did; it only defines things.

**Verify:** After Step 12.8.

---

### IMPLEMENTATION STEP 12.6 — Import the snippet loader in `core/packs.py`

**Operation:** INSERT
**File:** `core/packs.py`
**Where:** The import block, immediately **AFTER** `from core.question import Question, Topic, Track`.
**Source baseline:** `core/packs.py` from Step 6.1 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
from core.pack_markdown import PackError, load_topic
from core.question import Question, Topic, Track


@dataclass
```

**Sources and API choice:** A normal import of Step 12.1.

**Original method and explanation:** No new API.

**Writing walkthrough:** One line, sorted after `core.question` (`question` < `typing_texts`).

**CODE TO INSERT (entire code for this step):**

```python
from core.typing_texts import load_snippet_file
```

**AFTER (the exact resulting surrounding code):**

```python
from core.pack_markdown import PackError, load_topic
from core.question import Question, Topic, Track
from core.typing_texts import load_snippet_file


@dataclass
```

**Explanation:** `core/packs.py` stays Qt-free: `typing_texts` only imports `ast`, `random` and `pathlib`.

**Verify:** `.\.venv\Scripts\python.exe -c "import core.packs; print('ok')"`
**Expected:** `ok`
**Actual:** Not run on your machine; the reference module imports.
**Do not change:** The other imports.

---

### IMPLEMENTATION STEP 12.7 — Add `snippets` to the `Bank`

**Operation:** INSERT
**File:** `core/packs.py`
**Where:** `class Bank`, immediately **AFTER** the `questions` field.
**Source baseline:** `core/packs.py` after Step 12.6.

**BEFORE (exact original neighboring lines copied from source):**

```python
    questions: dict[str, Question] = field(default_factory=dict)
    errors: list[PackError] = field(default_factory=list)
```

**Sources and API choice:** `field(default_factory=list)` (Chapter 11).

**Original method and explanation:** No new API.

**Writing walkthrough:** One field between `questions` and `errors`, with a comment. Every pack appends its snippets to the same list.

**CODE TO INSERT (entire code for this step):**

```python
    snippets: list[str] = field(default_factory=list)   # Typing mode texts
```

**AFTER (the exact resulting surrounding code):**

```python
    questions: dict[str, Question] = field(default_factory=dict)
    snippets: list[str] = field(default_factory=list)   # Typing mode texts
    errors: list[PackError] = field(default_factory=list)
```

**Explanation:** The bank is loaded once in `main.py` and reaches every screen through `self.game.bank`. Typing mode reads `self.game.bank.snippets`.

**Verify:** After Step 12.8.
**Do not change:** The other fields and their order.

---

### IMPLEMENTATION STEP 12.8 — Load `typing/*.py` in `_load_pack`

**Operation:** INSERT
**File:** `core/packs.py`
**Where:** The end of `_load_pack`, immediately **AFTER** the topic loop (the line `bank.questions[question.id] = question`) and **BEFORE** the two blank lines above `def _check_references`.
**Source baseline:** `core/packs.py` after Step 12.7.

**BEFORE (exact original neighboring lines copied from source):**

```python
            if question.id in bank.questions:
                message = f"question id {question.id!r} is used twice"
                bank.errors.append(PackError(path, question.line, message))
            else:
                bank.questions[question.id] = question


def _check_references(bank: Bank) -> None:
```

**Sources and API choice:** `Path.glob("*.py")` ([Path.glob](https://docs.python.org/3/library/pathlib.html#pathlib.Path.glob)), `sorted` for a stable order. `SyntaxError.lineno` and `.msg` ([SyntaxError](https://docs.python.org/3/library/exceptions.html#SyntaxError)).

**Original method and explanation:**

```text
Path.glob(pattern, *, case_sensitive=None, recurse_symlinks=False)
exception SyntaxError(message, details)     attributes: filename, lineno, offset, text, end_lineno, end_offset
```

`glob("*.py")` yields the `.py` files directly in the folder. A missing `typing/` folder yields nothing, so packs without typing texts need no special case. `lineno` is 1-indexed but can be `None` for some errors, hence `exc.lineno or 1`. For the text, the code uses `exc.msg`, the bare message. It is not in the documented attribute list, so it was checked: for `ast.parse("def f(:\n pass")`, `exc.msg` is `'invalid syntax'`, while `str(exc)` is `'invalid syntax (<unknown>, line 1)'`. The `PackError` already shows the file and line, so the bare message reads better.

**Writing walkthrough:** A `for` loop at the indentation of the topic loop, over `sorted((pack_dir / "typing").glob("*.py"))`. Inside, `try` to extend `bank.snippets` with `load_snippet_file(path)` (`+=` on a list extends it). Catch `SyntaxError` and append a `PackError` with the line and a message; catch `OSError` (an unreadable file) the same way with line 1.

**CODE TO INSERT (entire code for this step):**

```python
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            bank.snippets += load_snippet_file(path)
        except SyntaxError as exc:
            bank.errors.append(PackError(path, exc.lineno or 1, f"not valid Python: {exc.msg}"))
        except OSError as exc:
            bank.errors.append(PackError(path, 1, str(exc)))
```

**AFTER (the exact resulting surrounding code):**

```python
            if question.id in bank.questions:
                message = f"question id {question.id!r} is used twice"
                bank.errors.append(PackError(path, question.line, message))
            else:
                bank.questions[question.id] = question
    for path in sorted((pack_dir / "typing").glob("*.py")):
        try:
            bank.snippets += load_snippet_file(path)
        except SyntaxError as exc:
            bank.errors.append(PackError(path, exc.lineno or 1, f"not valid Python: {exc.msg}"))
        except OSError as exc:
            bank.errors.append(PackError(path, 1, str(exc)))


def _check_references(bank: Bank) -> None:
```

**Explanation:** The loop has the same indentation as `for path in sorted((pack_dir / "topics")...)`, one level inside the function, not inside the topic loop. Indent it one level too far and the snippet files would be loaded once per topic.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings; from core.packs import load_bank; b = load_bank(settings.PACK_DIRS); print(len(b.snippets), b.errors)"`
**Expected:** `13 []`
**Actual:** Not run on your machine. The reference build prints `13 []`.
**Do not change:** The topic loop.

---

### IMPLEMENTATION STEP 12.9 — Print the snippet count in the validator

**Operation:** INSERT
**File:** `tools/validate_bank.py`
**Where:** `main()`, immediately **AFTER** the `print("by kind: " ...)` line.
**Source baseline:** `tools/validate_bank.py` from Step 6.3 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
    print("by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())))
    for track in bank.sorted_tracks():
```

**Sources and API choice:** An f-string with `len`.

**Original method and explanation:** No new API.

**Writing walkthrough:** One `print` line at the same indentation.

**CODE TO INSERT (entire code for this step):**

```python
    print(f"typing: {len(bank.snippets)} snippets")
```

**AFTER (the exact resulting surrounding code):**

```python
    print("by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items())))
    print(f"typing: {len(bank.snippets)} snippets")
    for track in bank.sorted_tracks():
```

**Explanation:** Errors in snippet files are already printed by the existing `for error in bank.errors` loop, and they already make the exit code 1.

**Verify:** `.\.venv\Scripts\python.exe -m tools.validate_bank`
**Expected:** The first three lines are `3 tracks, 6 topics, 40 questions`, `by kind: blank 8, choice 9, line 3, output 8, typed 12` and `typing: 13 snippets`.
**Actual:** Not run on your machine. The reference build printed exactly these lines.
**Do not change:** The return value.

---

### IMPLEMENTATION STEP 12.10 — Add the syntax colours to `settings.py`

**Operation:** INSERT
**File:** `settings.py`
**Where:** Immediately **AFTER** `BLUE = "#58a6ff"`, **BEFORE** the two blank lines above `@dataclass(frozen=True)` / `class GameMode:`.
**Source baseline:** `settings.py` from Step 1.5 of the M1 + M2 guide.

**BEFORE (exact original neighboring lines copied from source):**

```python
YELLOW = "#e3b341"
BLUE = "#58a6ff"


@dataclass(frozen=True)
class GameMode:
```

**Sources and API choice:** A plain `dict` from category name to colour. The keys are exactly the categories that `core/highlight.py` produces. The values reuse the colours of `CodeView` (Chapter 8), so both views look alike.

**Original method and explanation:** No new API.

**Writing walkthrough:** One blank line, a comment, then `SYNTAX = {` with one entry per category: `"text"` uses `TEXT`, `"comment"` uses `DIM`, the others are hex strings. The names `TEXT` and `DIM` are defined above, so this block must come after them.

**CODE TO INSERT (entire code for this step):**

```python

# Typing mode: colour per category from core.highlight
SYNTAX = {
    "text": TEXT,
    "keyword": "#ff7b72",
    "builtin": "#79c0ff",
    "definition": "#d2a8ff",
    "decorator": "#d2a8ff",
    "string": "#a5d6ff",
    "number": "#79c0ff",
    "comment": DIM,
}
```

**AFTER (the exact resulting surrounding code):**

```python
YELLOW = "#e3b341"
BLUE = "#58a6ff"

# Typing mode: colour per category from core.highlight
SYNTAX = {
    "text": TEXT,
    "keyword": "#ff7b72",
    "builtin": "#79c0ff",
    "definition": "#d2a8ff",
    "decorator": "#d2a8ff",
    "string": "#a5d6ff",
    "number": "#79c0ff",
    "comment": DIM,
}


@dataclass(frozen=True)
class GameMode:
```

**Explanation:** A category without an entry would raise `KeyError` in the typing view. The test in Step 12.12 does not check this directly; if you add a category to `highlight.py`, add its colour here in the same change.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings; print(len(settings.SYNTAX))"`
**Expected:** `8`
**Actual:** Not run on your machine; the reference prints `8`.
**Do not change:** The existing colours.

---

### IMPLEMENTATION STEP 12.11 — Add `TypingMode` and `TYPING_MODES` to `settings.py`

**Operation:** INSERT
**File:** `settings.py`
**Where:** The end of the file, immediately **AFTER** the closing `)` of `MODES`.
**Source baseline:** `settings.py` after Step 12.10.

**BEFORE (exact original neighboring lines copied from source):**

```python
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.", "M7"),
)
```

**Sources and API choice:** A frozen dataclass, exactly like `GameMode`. The design document's `TypingMode` (section 11) has more fields (`source`, `memorize`, `stats`); M3 needs only `time_limit`, and the later fields can be added with defaults without breaking anything.

**Original method and explanation:** No new API.

**Writing walkthrough:** Two blank lines, `@dataclass(frozen=True)`, `class TypingMode:` with `key`, `title`, `blurb` and `time_limit: int | None = None` with a comment. Two blank lines, then the tuple `TYPING_MODES` with four time modes (15, 30, 60, 120 seconds) and `snippet` without a limit. The `key` is what progress stores, so never change it once you have played.

**CODE TO INSERT (entire code for this step):**

```python


@dataclass(frozen=True)
class TypingMode:
    key: str
    title: str
    blurb: str
    time_limit: int | None = None   # seconds; None = until the text ends


TYPING_MODES = (
    TypingMode("time15", "Time 15 s", "Code against the clock: 15 seconds.", 15),
    TypingMode("time30", "Time 30 s", "Code against the clock: 30 seconds.", 30),
    TypingMode("time60", "Time 60 s", "Code against the clock: one minute.", 60),
    TypingMode("time120", "Time 120 s", "Code against the clock: two minutes.", 120),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
)
```

**AFTER (the exact resulting surrounding code):**

```python
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.", "M7"),
)


@dataclass(frozen=True)
class TypingMode:
    key: str
    title: str
    blurb: str
    time_limit: int | None = None   # seconds; None = until the text ends


TYPING_MODES = (
    TypingMode("time15", "Time 15 s", "Code against the clock: 15 seconds.", 15),
    TypingMode("time30", "Time 30 s", "Code against the clock: 30 seconds.", 30),
    TypingMode("time60", "Time 60 s", "Code against the clock: one minute.", 60),
    TypingMode("time120", "Time 120 s", "Code against the clock: two minutes.", 120),
    TypingMode("snippet", "Snippet", "One complete function or class, start to end."),
)
```

**Explanation:** The menu still shows Typing as "coming in M3"; Chapter 14 enables it.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings; print([m.key for m in settings.TYPING_MODES])"`
**Expected:** `['time15', 'time30', 'time60', 'time120', 'snippet']`
**Actual:** Not run on your machine; the reference prints this list.
**Do not change:** `MODES`.

---

### IMPLEMENTATION STEP 12.12 — Create `tests/test_typing_texts.py`

**Operation:** CREATE
**File:** `tests/test_typing_texts.py`
**Where:** New file in `tests/`.
**Why:** Tests for normalizing, cutting, the two text builders, the highlighter and the loader.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_typing_session.py
    └── test_typing_texts.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `pytest.mark.parametrize` and `pytest.raises` (M1). One parametrized test covers each highlight category with a source, the word to look at and the expected category.

**Original method and explanation:** No new API.

**Writing walkthrough:** Imports, then a module-level `SOURCE` with a docstring, an import, a decorated function with a **tab** before a comment, a class and a constant. Then:

- `test_normalize`: CRLF, a tab and trailing blank lines, plus the tab-stop case `"abcde\tx"`.
- `test_chunks_…`: exactly two snippets; the tab after `def first(x):` (13 characters) becomes **3** spaces (to column 16).
- `test_chunks_reject_invalid_python`: `SyntaxError` propagates.
- `test_time_text_…`: long enough, contains both snippets, the fallback works.
- `test_highlight_categories`: 8 cases. The test finds the word with `source.index(word)` and checks that **every** character in its range has the expected category, by comparing the set of categories with a one-element set.
- `test_highlight_keeps_colours_before_an_error`: `for` stays a keyword, and the list still has one entry per character.
- `test_core_pack_has_typing_snippets`: the real pack loads 13 snippets without errors.

**CODE TO ADD (complete new file):**

```python
import random

import pytest

import settings
from core.highlight import categories
from core.packs import load_bank
from core.typing_texts import FALLBACK, chunks, normalize, snippet_text, time_text

SOURCE = '''"""Module docstring."""
import os


@cache
def first(x):\t# a tab before the comment
    return x


class Second:
    pass

VALUE = 1
'''


def test_normalize():
    assert normalize("a  \r\n\tb\n\n") == "a\n    b"
    assert normalize("abcde\tx") == "abcde   x"   # a tab jumps to the next multiple of 4


def test_chunks_are_the_top_level_definitions_with_decorators():
    assert chunks(SOURCE) == ["@cache\ndef first(x):   # a tab before the comment\n    return x",
                              "class Second:\n    pass"]


def test_chunks_reject_invalid_python():
    with pytest.raises(SyntaxError):
        chunks("def broken(:\n    pass")


def test_time_text_is_long_enough_and_uses_every_snippet():
    text = time_text(["aaa", "bbb"], random.Random(1), min_chars=20)
    assert len(text) >= 20 and "aaa" in text and "bbb" in text
    assert time_text([], random.Random(1), min_chars=10).startswith(FALLBACK)
    assert snippet_text([], random.Random(1)) == FALLBACK


@pytest.mark.parametrize(("source", "word", "category"), [
    ("def run(x):\n    return len(x)", "def", "keyword"),
    ("def run(x):\n    return len(x)", "run", "definition"),
    ("def run(x):\n    return len(x)", "len", "builtin"),
    ("x = 'größe'  # note", "'größe'", "string"),
    ("x = 'größe'  # note", "# note", "comment"),
    ("x = f'{y}!' + 12", "12", "number"),
    ("x = f'{y}!' + 12", "f'", "string"),
    ("@cached\ndef f(): pass", "cached", "decorator"),
])
def test_highlight_categories(source, word, category):
    start = source.index(word)
    assert set(categories(source)[start:start + len(word)]) == {category}


def test_highlight_keeps_colours_before_an_error():
    result = categories('for x in "open')
    assert result[:3] == ["keyword"] * 3 and len(result) == 14


def test_core_pack_has_typing_snippets():
    bank = load_bank(settings.PACK_DIRS)
    assert len(bank.snippets) == 13 and not bank.errors
```

**AFTER:** `tests/test_typing_texts.py` contains exactly the block above.

**Explanation:** The `'größe'` case checks that `generate_tokens` columns are characters. If they were bytes, the string would be coloured two characters too far.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `51 passed` (37 + 14).
**Actual:** Not run on your machine. The reference project at the end of this chapter gave `51 passed`.

### 6. Expected behavior and debugging

- `test_chunks_…` fails with 4 spaces instead of 3: you replaced `"\t"` with four spaces instead of calling `expandtabs(4)`.
- The `f'` case fails on Python 3.11: that is expected there, because 3.11 has no `FSTRING_START`; the whole f-string is one `STRING` token and still gets `"string"`. The test was run only on 3.14.10.
- The validator shows an error such as `lexer.py:12: not valid Python: ...`: fix that file; the other snippets still load.

### 7. Checkpoint

- **Taught:** `ast` line ranges and the decorator detail, `tokenize.generate_tokens` with a `readline` function, token positions to character indexes, error-tolerant lexing, version-dependent token types, `keyword`/`builtins`, `expandtabs` tab stops, a seeded `random.Random`, and extending the pack loader without breaking it.
- **Implemented:** Not yet: Steps 12.1–12.12 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build passed 51 tests at this stage, and the validator printed 13 snippets.
- **Pending:** Chapter 13 paints the text and reads the keyboard.
