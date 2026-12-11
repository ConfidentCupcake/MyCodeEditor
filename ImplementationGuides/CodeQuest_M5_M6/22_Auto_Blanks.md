# CHAPTER 22: Auto-blanks: which names can a player guess?

## LESSON 22: `ast` for the names a snippet defines, `dir()` for the names a library offers

**Behavior:**

- Many of your guide steps contain a **complete** piece of code (*Create this file*, *complete new file*, *full method*) with no OLD version to compare with. Chapter 23 turns some of them into blank questions. This chapter decides **which words become blanks**.
- A good blank is something you can know: an **API name** (`finditer`, `setSingleShot`, `QTimer`, `json.loads`), a **keyword that shapes the code** (`yield`, `with`, `lambda`), or a name the guide's prose explains in backticks.
- A bad blank is a name the snippet **chooses itself**: its function and class names, parameters, local variables and attributes it assigns (`self.timer = …`). Nobody can guess what the author called a variable.
- Priorities, best first:
  1. names that the topic's prose puts in backticks (`` `lastgroup` ``), because the guide explains them;
  2. names from the standard library modules the guides use (`re`, `ast`, `json`, `pathlib`, …), from PyQt5 and QScintilla, and builtins: an attribute after a `.` must be a member of one of their classes; a plain name must be a module-level name or builtin;
  3. the structural keywords `yield`, `with`, `lambda`, `async`, `await`, `nonlocal`, `global`.
- Only the **first** use of a name becomes a blank. At most **4** blanks; fewer than **2** good ones → no question. An attribute of `self` is never a blank, even when the name exists somewhere in Qt.
- Example from your guides: `self.timer = QTimer(self)` / `self.timer.setSingleShot(True)` / `self.timer.timeout.connect(self.save)` becomes `self.timer = {?QTimer?}(self)`, `self.timer.{?setSingleShot?}(True)`, `self.timer.{?timeout?}.{?connect?}(self.save)`. `timer` and `save` are never blanks.

**Baseline:** Chapter 21 is done. 76 tests pass.

### 1. From the behavior to the API

Two questions, two tools:

- "Which names does this code **define**?" → the syntax tree. **`ast.parse`** (Chapter 3) and **`ast.walk`**, which visits every node. Definitions are `FunctionDef`/`AsyncFunctionDef`/`ClassDef` (their `name`), `arg` (a parameter), and `Name`/`Attribute` nodes whose context is **`ast.Store`** (an assignment target).
- "Which names does a **library** offer?" → import the module by its name with **`importlib.import_module`**, then list its attributes with **`dir()`**; for each attribute that is a class (`isinstance(value, type)`), list the class's members with `dir()` too. Builtins come from the **`builtins`** module.
- "Is this a keyword?" → **`keyword.iskeyword`**. `True` or `None` are keywords and must not be counted as builtins.
- "Build the library table only once" → **`@functools.cache`**. Importing PyQt5's modules and running `dir()` on 14,000 members takes about 0.15 s; with the cache that happens once per run, not once per code block.
- "Where is each name in the text" → `tokenize` as in Chapter 21: a `NAME` token, the token before it (a `.`?) and the one before that (`self`?).

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Every node | `ast.walk(node)` | Generator over all nodes | [ast.walk](https://docs.python.org/3.14/library/ast.html#ast.walk) |
| Assignment target | `ast.Name(id, ctx)`, `ast.Store` | `ctx` is `Store()` on the left of `=` | [ast.Name](https://docs.python.org/3.14/library/ast.html#ast.Name), [ast.Store](https://docs.python.org/3.14/library/ast.html#ast.Store) |
| A parameter | `ast.arg(arg, annotation, type_comment)` | `arg` is the name | [ast.arg](https://docs.python.org/3.14/library/ast.html#ast.arg) |
| `x.attr` | `ast.Attribute(value, attr, ctx)` | `attr` is the name | [ast.Attribute](https://docs.python.org/3.14/library/ast.html#ast.Attribute) |
| Import by name | `importlib.import_module(name, package=None)` | The module object | [import_module](https://docs.python.org/3.14/library/importlib.html#importlib.import_module) |
| Attribute names | `dir(object)` | List of names | [dir](https://docs.python.org/3.14/library/functions.html#dir) |
| An attribute's value | `getattr(object, name, default)` | `default` instead of an error | [getattr](https://docs.python.org/3.14/library/functions.html#getattr) |
| Builtin names | `builtins` module | `dir(builtins)` | [builtins](https://docs.python.org/3.14/library/builtins.html#module-builtins) |
| Keywords | `keyword.iskeyword(s)` | `True` for `None`, `yield`, … | [keyword.iskeyword](https://docs.python.org/3.14/library/keyword.html#keyword.iskeyword) |
| Compute once | `@functools.cache` | Remembers the result | [functools.cache](https://docs.python.org/3.14/library/functools.html#functools.cache) |

**Original declarations**

```text
ast.walk(node)
class ast.Name(id, ctx)
class ast.Store
class ast.arg(arg, annotation, type_comment)
class ast.Attribute(value, attr, ctx)
importlib.import_module(name, package=None)
dir()
dir(object, /)
getattr(object, name, /)
getattr(object, name, default, /)
keyword.iskeyword(s)
@functools.cache(user_function)
```

**Documentation and use, one by one:**

- **`ast.walk`** ([docs](https://docs.python.org/3.14/library/ast.html#ast.walk)): "Recursively yield all descendant nodes in the tree starting at node (including node itself), in no specified order." The order does not matter: `defined_names` only collects a set.
- **`ast.Name` and `ast.Store`** ([Name](https://docs.python.org/3.14/library/ast.html#ast.Name), [Store](https://docs.python.org/3.14/library/ast.html#ast.Store)): "Variable references can be used to load the value of a variable, to assign a new value to it, or to delete it. Variable references are given a context to distinguish these cases." In `a = 1`, `a` is `Name(id='a', ctx=Store())`. `isinstance(node.ctx, ast.Store)` is the test. `ast.Attribute` has the same `ctx`, so `self.timer = …` marks `timer` as defined.
- **`ast.arg`** ([docs](https://docs.python.org/3.14/library/ast.html#ast.arg)): "A single argument in a list. arg is a raw string of the argument name". Every parameter of every function in the snippet.
- **`importlib.import_module`** ([docs](https://docs.python.org/3.14/library/importlib.html#importlib.import_module)): `name` is the module's full dotted name, such as `"PyQt5.QtWidgets"`; `package` is only for relative names and is not used. It raises `ImportError` if the module is missing, so a module you do not have installed is simply left out of the table.
- **`dir(object)`** ([docs](https://docs.python.org/3.14/library/functions.html#dir)): "With an argument, attempt to return a list of valid attributes for that object." For a PyQt class it includes the inherited C++ methods (`QTimer` lists `setSingleShot`, `start`, and `QObject`'s `deleteLater`).
- **`getattr(module, attribute, None)`** ([docs](https://docs.python.org/3.14/library/functions.html#getattr)): "If the named attribute does not exist, default is returned if provided, otherwise AttributeError is raised." A few names that `dir()` reports cannot be read on every platform; the default keeps the loop going.
- **`builtins`** ([docs](https://docs.python.org/3.14/library/builtins.html#module-builtins)): "This module provides direct access to all 'built-in' identifiers of Python". `dir(builtins)` contains `print`, `len`, `ValueError`, and also `True`, `None` and `False`, which `keyword.iskeyword` filters out again.
- **`keyword.iskeyword`** ([docs](https://docs.python.org/3.14/library/keyword.html#keyword.iskeyword)): "Return True if s is a Python keyword."
- **`functools.cache`** ([docs](https://docs.python.org/3.14/library/functools.html#functools.cache)): "Simple lightweight unbounded function cache … a thin wrapper around a dictionary lookup for the function arguments." `api_names()` has no arguments, so the first call computes the tables and every later call returns the same tuple.

**Why two tables.** `top` holds module-level names and builtins (`QTimer`, `compile`, `print`). `members` holds attribute names of classes (`setSingleShot`, `finditer`, `lastgroup`). A plain name like `connect` in `connect(...)` is a local function, not Qt's `connect`; only `.connect` after an object is the Qt method. Both tables keep only public names (no leading `_`) with at least 3 characters, so `x`, `id` and `os` are not blanks.

### 2. Writing the small example, from the first line

`playground/names_demo.py` separates the names a snippet defines from the names `re` offers.

Import `ast`, `builtins` and `re`. Put a four-line function in a string: `kinds(source)` loops over `re.finditer(...)` and yields `match.lastgroup`.

Parse it. Create an empty set `own` and walk the tree: a `FunctionDef` adds its `name`, an `arg` adds its `arg`, a `Name` with a `Store` context adds its `id`. The loop variable `match` is a `Store`, too. Print the sorted set.

Collect the attribute names (`node.attr` of every `Attribute`) and the plain names (`node.id` of every `Name`). Build `offered` from `dir(re)` and `dir(re.Match)`. Print the attributes that `re` offers, minus `own`; then the other plain names and which of them are builtins.

### 3. Complete small runnable example

`playground/names_demo.py`:

```python
"""Which names in a snippet are its own, and which come from a library?"""
import ast
import builtins
import re

CODE = '''
def kinds(source):
    for match in re.finditer(r"\\w+", source):
        yield match.lastgroup
'''

tree = ast.parse(CODE)
own = set()
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef):
        own.add(node.name)
    elif isinstance(node, ast.arg):
        own.add(node.arg)
    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        own.add(node.id)
print("defined here:", sorted(own))

attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
offered = set(dir(re)) | set(dir(re.Match))     # what the module and its match objects offer
print("attributes re offers:", sorted(attributes & offered - own))
print("other names:", sorted(names - own), "builtins:", sorted(names & set(dir(builtins))))
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\names_demo.py
```

**Expected (and actual, 2026-12-11):**

```text
defined here: ['kinds', 'match', 'source']
attributes re offers: ['finditer', 'lastgroup']
other names: ['re'] builtins: []
```

`finditer` and `lastgroup` are fair blanks. `kinds`, `match` and `source` are the author's choices. `re` is the module itself; the project gives it no blank because no module in the table has an attribute named `re` at the top level.

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| `re` only | `API_MODULES`: 16 modules | The modules your guides use |
| Two printouts | `autoblank(code, targets)` → template or `None` | Puts `{?…?}` around the chosen names |
| — | `defined_names(tree)` adds `ClassDef`, `AsyncFunctionDef` and assigned attributes | Every kind of definition |
| — | Priorities 1–3, first use only, at most 4 | Fair and short |
| — | `self.` attributes excluded | `self.start` is the snippet's own method |

**Where `targets` comes from.** Chapter 23 collects every backticked name in the topic's prose (`` `lastgroup` `` → `lastgroup`, `` `QTimer.start()` `` → `start`) and passes the set to `autoblank`. A name the guide explains in words gets priority 1, even if it is not in any module of the table.

**How the four blanks are chosen.** `found` maps each name to `(priority, begin, end)` for its first use. `sorted(found.values())` sorts by priority, then by position, so the four best come first; `[:max_blanks]` keeps them. A second `sorted(..., key=…[1])` puts the chosen ones back into text order, which is the order the template needs.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 22.1 | CREATE | `importers/autoblank.py` | `STRUCTURAL`, `API_MODULES`, `api_names`, `defined_names`, `autoblank` | Blanks in complete code | new |
| 22.2 | CREATE | `tests/test_autoblank.py` | 1 test | | new |

**Source baseline:** Chapter 21. No existing file changes.

---

### IMPLEMENTATION STEP 22.1 — Create `importers/autoblank.py`

**Operation:** CREATE
**File:** `importers/autoblank.py`
**Where:** New file in `importers/`.
**Why:** A blank template from a complete code block, or `None`.

**Directory placement:**

```text
CodeQuest/
└── importers/
    ├── autoblank.py   <-- CREATE
    └── diffquiz.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Section 1, and `tokenize` / line starts as in Chapter 21.

**Original method and explanation:** See section 1.

**Writing walkthrough:**

Module docstring. Imports: `ast`, `builtins`, `importlib`, `io`, `keyword`, `textwrap`, `tokenize`, and `cache` from `functools`.

`STRUCTURAL`: the set of seven keywords. `API_MODULES`: the module names as strings, including `"PyQt5.QtCore"`, `"PyQt5.QtGui"`, `"PyQt5.QtWidgets"` and `"PyQt5.Qsci"`. This is the only place in `importers/` that touches PyQt5, and it only *imports* the modules to read their names; it creates no widget and needs no `QApplication`.

`api_names()` with `@cache`: start `top` with `dir(builtins)` and `members` empty. For each module name, import it inside `try` (skip on `ImportError`), add every attribute name to `top`, and if the value is a class, add its `dir()` to `members`. Then keep only public names of 3+ characters and return both as `frozenset`s. `top & public` keeps the names of `top` that are also in `public`.

`defined_names(tree)`: the walk from the small example, extended by `AsyncFunctionDef`, `ClassDef` and stored `Attribute`s.

`autoblank(code, targets, max_blanks=4)`:

1. Dedent and strip newlines; return `None` if blank markers are already there.
2. Parse **and** tokenize inside one `try`; either error returns `None`.
3. `local = defined_names(tree)`; `top, members = api_names()`; build `starts` as in Chapter 21.
4. Loop over the tokens with `enumerate`. Skip non-`NAME` tokens, names already found, and local names. `before` is the previous token's text, `owner` the one before that. Decide the priority with the four branches from the behavior list; `continue` if none applies. Store `(priority, begin, end)`.
5. Choose and re-sort as in section 4. Fewer than 2 → `None`.
6. Build the result string exactly like `diff_template`.

**CODE TO ADD (complete new file):**

```python
"""Choose blanks in a code block that can be guessed: never names the snippet defines itself."""
import ast
import builtins
import importlib
import io
import keyword
import textwrap
import tokenize
from functools import cache

STRUCTURAL = {"yield", "with", "lambda", "async", "await", "nonlocal", "global"}
API_MODULES = ("re", "ast", "tokenize", "json", "os", "pathlib", "collections", "dataclasses",
               "functools", "itertools", "subprocess", "difflib", "PyQt5.QtCore", "PyQt5.QtGui",
               "PyQt5.QtWidgets", "PyQt5.Qsci")


@cache
def api_names() -> tuple[frozenset[str], frozenset[str]]:
    """(names a module offers, attribute names of their classes), for the modules above."""
    top, members = set(dir(builtins)), set()
    for name in API_MODULES:
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        for attribute in dir(module):
            top.add(attribute)
            value = getattr(module, attribute, None)
            if isinstance(value, type):
                members.update(dir(value))
    public = {name for name in top | members if not name.startswith("_") and len(name) >= 3}
    return frozenset(top & public), frozenset(members & public)


def defined_names(tree: ast.AST) -> set[str]:
    """Functions, classes, parameters and assigned names: local choices nobody can guess."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            names.add(node.attr)
    return names


def autoblank(code: str, targets: set[str], max_blanks: int = 4) -> str | None:
    """code with up to max_blanks {?...?} blanks, or None if fewer than two good ones exist."""
    code = textwrap.dedent(code).strip("\n")
    if "{?" in code or "?}" in code:
        return None
    try:
        tree = ast.parse(code)
        toks = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (SyntaxError, tokenize.TokenError):
        return None
    local = defined_names(tree)
    top, members = api_names()
    starts = [0]
    for line in code.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    found: dict[str, tuple[int, int, int]] = {}      # name -> (priority, begin, end); first use only
    for index, tok in enumerate(toks):
        if tok.type != tokenize.NAME or tok.string in found or tok.string in local:
            continue
        before = toks[index - 1].string if index else ""
        owner = toks[index - 2].string if index > 1 else ""
        if tok.string in targets:
            priority = 1
        elif before == "." and owner != "self" and tok.string in members:
            priority = 2
        elif before != "." and tok.string in top and not keyword.iskeyword(tok.string):
            priority = 2
        elif tok.string in STRUCTURAL:
            priority = 3
        else:
            continue
        begin = starts[tok.start[0] - 1] + tok.start[1]
        found[tok.string] = (priority, begin, begin + len(tok.string))
    chosen = sorted(sorted(found.values())[:max_blanks], key=lambda item: item[1])
    if len(chosen) < 2:
        return None
    out, last = [], 0
    for _priority, begin, end in chosen:
        out += [code[last:begin], "{?", code[begin:end], "?}"]
        last = end
    out.append(code[last:])
    return "".join(out)
```

**AFTER:** `importers/autoblank.py` contains exactly the block above.

**Explanation:** `found` uses the name as key, so the test `tok.string in found` makes every later use of the same name visible. Seeing `finditer` once filled in is a hint for the rest of the snippet, not a spoiler.

**Verify:**

```powershell
.\.venv\Scripts\python.exe -c "from importers.autoblank import autoblank; print(autoblank('self.timer = QTimer(self)\nself.timer.setSingleShot(True)\nself.timer.timeout.connect(self.save)\n', set()))"
```

**Expected:**

```text
self.timer = {?QTimer?}(self)
self.timer.{?setSingleShot?}(True)
self.timer.{?timeout?}.{?connect?}(self.save)
```

**Actual:** Not run on your machine. The reference build printed exactly these three lines.

---

### IMPLEMENTATION STEP 22.2 — Create `tests/test_autoblank.py`

**Operation:** CREATE
**File:** `tests/test_autoblank.py`
**Where:** New file in `tests/`.
**Why:** API names and keywords become blanks; the snippet's own names never do.

**Directory placement:**

```text
CodeQuest/
└── tests/
    ├── test_autoblank.py   <-- CREATE
    └── test_diffquiz.py
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** No new API.

**Original method and explanation:** No new API.

**Writing walkthrough:** A five-line function with `re.finditer` and `yield`. Assert that both are blanks and that the function name `kinds` and the parameter `source` are not.

**CODE TO ADD (complete new file):**

```python
"""Blanks in complete code: API names, never local names."""
from importers.autoblank import autoblank


def test_autoblank_never_blanks_local_names():
    code = "import re\n\ndef kinds(source):\n    for m in re.finditer('a', source):\n        yield m\n"
    template = autoblank(code, set())
    assert "{?finditer?}" in template and "{?yield?}" in template
    assert "{?kinds?}" not in template and "{?source?}" not in template
```

**AFTER:** `tests/test_autoblank.py` contains exactly the block above.

**Explanation:** The test passes an empty `targets` set, so it checks priorities 2 and 3 only.

**Verify:** `.\.venv\Scripts\python.exe -m pytest -q`
**Expected:** `77 passed`.
**Actual:** Not run on your machine. The reference build at this stage passed 77 tests.

### 6. Expected behavior and debugging

- **`ModuleNotFoundError: No module named 'PyQt5.Qsci'`:** the import in `api_names` is outside the `try`. QScintilla is installed in your project; the `try` is for other machines.
- **Variable names become blanks:** `defined_names` misses the `Store` check, or the token loop forgets `tok.string in local`.
- **`self.update` is a blank:** the `owner != "self"` test is missing. `update` is a `QWidget` member, so without it every `self.update()` would be a blank.
- **`None` or `True` is a blank:** `keyword.iskeyword` is missing in the `top` branch.
- **The import takes seconds:** `@cache` is missing and `api_names()` runs once per block.

### 7. Checkpoint

- **Taught:** Using the syntax tree to find what a snippet defines (`ast.walk`, `Store` contexts, `arg`); building a name table from real modules with `importlib` and `dir()`; caching an expensive table; ranking candidates with tuples; refusing to make a question when there are not enough good blanks.
- **Implemented:** Not yet: Steps 22.1–22.2 are ready to apply.
- **Verified:** The small example ran with the shown output. The reference build at this stage passed 77 tests; building the name table took 0.14 s.
- **Pending:** Chapter 23 puts everything together into draft topic files.
