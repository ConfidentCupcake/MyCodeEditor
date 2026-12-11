# CHAPTER 3: Deciding whether an answer is right

## LESSON 3: Compare programs, not characters

**Behavior:** The player types an answer, and the game decides whether it is correct. The decision must be fair:

- `json.dumps( x )` and `json.dumps(x)` are the same code. So are `'a'` and `"a"`.
- `["1","22"]` and `['1', '22']` are the same output.
- `Split()` is accepted for a typed answer `split` if the question allows any case.
- `True` is **not** accepted when the expected output is `1`, although `True == 1` in Python.
- A blank answer must not be able to comment out the rest of the line and so "win" with any text.

**Baseline:** Chapter 2 is done: `core/blanks.py` and `core/question.py` exist, and 4 tests pass.

### 1. From the behavior to the API

"The same program regardless of spacing, quotes and comments" means: compare what Python *understands*, not what was typed. Python's own parser is available as the **`ast`** module (*Abstract Syntax Trees*). `ast.parse` turns source code into a tree; `ast.dump` turns the tree into a string. Comments and spacing never enter the tree, and both quote styles produce the same `Constant`. Two programs with equal dumps are the same program.

"The same Python value" for output questions means: evaluate the text as a literal, safely. `eval` would run arbitrary code. `ast.literal_eval` accepts only literals (strings, numbers, tuples, lists, dicts, sets, booleans, `None`) and refuses calls.

Search terms that lead there: *python compare code ignore whitespace ast*, *python safely evaluate literal string*.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Source code → tree | `ast.parse(source)` | `ast.Module`; `SyntaxError` on invalid code | [ast.parse](https://docs.python.org/3/library/ast.html#ast.parse) |
| Tree → comparable string | `ast.dump(node)` | No line numbers by default | [ast.dump](https://docs.python.org/3/library/ast.html#ast.dump) |
| Text → Python value, safely | `ast.literal_eval(text)` | The value, or an exception | [ast.literal_eval](https://docs.python.org/3/library/ast.html#ast.literal_eval) |
| Indented snippet → parseable code | `textwrap.dedent(text)` | Removes common leading whitespace | [textwrap.dedent](https://docs.python.org/3/library/textwrap.html#textwrap.dedent) |
| Accept `split()` for `split` | `str.removesuffix("()")` | Removes the suffix if present | [str.removesuffix](https://docs.python.org/3/library/stdtypes.html#str.removesuffix) |
| One branch per question kind | `match` / `case` | Structural pattern matching | [The match statement](https://docs.python.org/3/reference/compound_stmts.html#the-match-statement) |

**Original declaration: `ast.parse`**

```text
ast.parse(source, filename='<unknown>', mode='exec', *, type_comments=False,
          feature_version=None, optimize=-1, module=None)
```

**Documentation:** [ast.parse](https://docs.python.org/3/library/ast.html#ast.parse).
**Use case:** Turn the solution and the player's filled-in code into trees.
**Parameters:** `source` is the code string. `filename` appears only in error messages, so the default is fine. `mode='exec'` parses a sequence of statements, which is what a code snippet is. The keyword-only options are not needed.
**Return value / effects:** An `ast.Module`. It raises `SyntaxError` for invalid code, and the checker treats that as "not the same".
**Connections:** `same_code()` parses both strings and compares their dumps. The topic parser (Chapter 4) also uses `ast.parse` to reject content whose *solution* is not valid Python.
**Our call:** `ast.parse(textwrap.dedent(a))`.

**Original declaration: `ast.dump`**

```text
ast.dump(node, annotate_fields=True, include_attributes=False, *, color=False,
         indent=None, show_empty=False)
```

**Documentation:** [ast.dump](https://docs.python.org/3/library/ast.html#ast.dump).
**Use case:** A tree cannot be compared with `==` (nodes compare by identity), but its dump string can.
**Parameters:** `node` is the tree. `include_attributes=False` (the default) is essential: it leaves out `lineno` and `col_offset`, so `json.dumps( x )` and `json.dumps(x)` produce identical dumps although the columns differ. `annotate_fields`, `indent`, `color` and `show_empty` only change formatting.
**Return value / effects:** A string such as `Module(body=[Assign(targets=[Name(id='x', ctx=Store())], value=Constant(value='a'))])`.
**Our call:** `ast.dump(tree_a) == ast.dump(tree_b)`.

**Original declaration: `ast.literal_eval`**

```text
ast.literal_eval(node_or_string)
```

**Documentation:** [ast.literal_eval](https://docs.python.org/3/library/ast.html#ast.literal_eval).
**Use case:** Output questions. The expected answer `['1', '22', '333']` and the player's `["1","22","333"]` evaluate to equal lists.
**Parameters:** `node_or_string` is the player's text after `strip()`.
**Return value / effects:** The Python value. It raises `ValueError` for non-literals such as `print(1)`. The documentation also lists `TypeError`, `SyntaxError`, `MemoryError` and `RecursionError` for some malformed or deeply nested input. The checker catches all five, because a player's typo must never crash the game.
**Connections:** `_literal()` wraps it and returns `repr(value)`. Comparing `repr` strings rather than values makes `True` and `1` different (`'True'` versus `'1'`), while `["1","22"]` and `['1', '22']` both have the `repr` `['1', '22']`.
**Our call:** `repr(ast.literal_eval(text.strip()))`.

**Original declaration: `textwrap.dedent`**

```text
textwrap.dedent(text)
```

**Documentation:** [textwrap.dedent](https://docs.python.org/3/library/textwrap.html#textwrap.dedent).
**Use case:** A line question may be inside a function body, for example `    kind = match.{?lastgroup?}`. A filled-in snippet that starts with indentation is a `SyntaxError` for `ast.parse`. `dedent` removes the common leading whitespace first.
**Our call:** `textwrap.dedent(a)`.

**Pattern matching on enum members.** In `match question.kind:` a `case Kind.BLANK | Kind.LINE:` is a *value pattern*: dotted names are compared with `==`. A bare name such as `case BLANK:` would instead be a *capture pattern*. It would match everything and bind the value to a new variable named `BLANK`, so the following cases would never run. Always write the enum class in front.

### 2. Writing the small example, from the first line

`playground/compare_code.py` shows the three tools and their edge cases.

Import `ast` and `textwrap`. Put two versions of the same assignment into `a` and `b`: one with single quotes and a comment, one with double quotes. Print the dump of `a`, so you see what a tree looks like as text. Then print whether both dumps are equal.

Next, `literal_eval`. Evaluate a list written with double quotes and no spaces, and print its `repr`. It comes back in Python's canonical form. Print the `repr` of `True` and of `1` to see why `repr` keeps them apart. Then pass a function call inside `try`/`except ValueError` to see the refusal.

Finally, dedent an indented two-line snippet and print it.

### 3. Complete small runnable example

`playground/compare_code.py`:

```python
import ast
import textwrap

a = "x = 'a'  # a comment"
b = 'x = "a"'
print(ast.dump(ast.parse(a)))
print("same program:", ast.dump(ast.parse(a)) == ast.dump(ast.parse(b)))

print(repr(ast.literal_eval('["1","22"]')))
print(repr(ast.literal_eval("True")), repr(ast.literal_eval("1")))
try:
    ast.literal_eval("print(1)")
except ValueError as exc:
    print("not a literal:", exc)

print(textwrap.dedent("    if x:\n        y = 1"))
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\compare_code.py
```

**Expected (and actual, 2026-12-09, Python 3.14.10):**

```text
Module(body=[Assign(targets=[Name(id='x', ctx=Store())], value=Constant(value='a'))])
same program: True
['1', '22']
True 1
not a literal: malformed node or string on line 1: Call(func=Name(id='print', ctx=Load()), args=[Constant(value=1, kind=None)], keywords=[])
if x:
    y = 1
```

**Trace:** The comment is gone from the dump, and the quote style is gone from `Constant(value='a')`. The two dumps are therefore equal. `literal_eval` found a `Call` node and refused it with `ValueError`.

### 4. Applying the example to the project

| Example | Project function | Added in the project |
|---|---|---|
| `ast.dump(...) == ast.dump(...)` | `same_code(a, b)` | `dedent`; a `SyntaxError` on either side returns `False` |
| `repr(ast.literal_eval(...))` | `_literal(text)` | Returns `None` on any of the five exceptions |
| — | `check_blank()` | Exact alias match first (fast, and the only way for fragments), then the forbidden-character check, then `same_code` of the **whole filled snippet** |
| — | `check_output()` | Exact text match first, then literal comparison |
| — | `check_typed()` | Whitespace squashing, optional `()` suffix, optional case folding |
| — | `is_correct()`, `solution()` | Dispatch per `Kind` |

**Why compare the whole snippet and not only the blank?** The blank `{?json?}` in `payload = {?json?}.dumps(...)` should also accept ` json ` with spaces. More interesting, a line question `{?NUMBER = re.compile(r"\d+")?}` should accept `NUMBER = re.compile( '\\d+' )`. Only parsing the complete program decides that correctly, because a blank alone (`.dumps(` …) is usually not parseable.

**Why the forbidden characters?** Think about blank 0 of the `json.dumps` question. The answer `json.dumps(self.editor.text())#` turns the snippet into

```text
payload = json.dumps(self.editor.text())#.dumps(self.editor.text())
```

The `#` comments out the rest, and that program is **the same program as the solution**. The AST comparison alone would accept it. The same trick works with `;` (end the statement) and with a newline. So `check_blank` refuses any answer containing `#`, `;` or a newline before it compares programs. The exact alias check runs *before* that test, so authors can still use such characters in an alias if they ever need one.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 3.1 | CREATE | `core/checker.py` | `squash`, `same_code`, `check_*`, `is_correct`, `solution` | Answer decisions | new |
| 3.2 | CREATE | `tests/test_checker.py` | 7 tests | Proves 3.1 | new |

**Source baseline:** Chapter 2 files.

---

### IMPLEMENTATION STEP 3.1 — Create `core/checker.py`

**Operation:** CREATE
**File:** `core/checker.py`
**Where:** New file in `core/`.
**Why:** The lesson screen (Chapter 9) calls `is_correct(question, given, step)` on every submit and `solution(question, index)` when the player presses **Show answer**. Arcade (M4) will call the same two functions.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── question.py
    └── checker.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `ast.parse`, `ast.dump`, `ast.literal_eval`, `textwrap.dedent` and the `match` statement are explained in section 1. `re.compile(r"[#;\n]")` is a character class: one of the three characters ([Regular expression syntax](https://docs.python.org/3/library/re.html#regular-expression-syntax)). `Pattern.search` finds it anywhere in the answer ([Pattern.search](https://docs.python.org/3/library/re.html#re.Pattern.search)). `str.split()` without an argument splits at runs of any whitespace and drops empty strings ([str.split](https://docs.python.org/3/library/stdtypes.html#str.split)), so `" ".join(text.split())` collapses all spacing.

**Original method and explanation:** Already covered above. One more detail: `squash(given) in {squash(alias) for alias in ...}` builds a **set** with a comprehension and tests membership in it.

**Writing walkthrough:** Write the docstring and the imports: `ast`, `re` and `textwrap` from the standard library, then `Kind` and `Question`.

Define `FORBIDDEN` at module level with a comment saying *why* it exists. Without the comment, a future reader might "simplify" it away.

Write the two helpers next, because every check uses them. `squash()` is one line. `same_code()` parses both strings inside **one** `try`. If either is invalid, the programs cannot be "the same", so return `False`. Otherwise compare the dumps.

Now `check_blank(question, index, given)`. Take the template from the question; that is the `cached_property` from Chapter 2. Strip the answer. Step 1: if the squashed answer is one of the squashed aliases of **this** blank, return `True`. Step 2: an empty answer, a forbidden character or a fragment question cannot go further, so return `False`. Step 3: fill only this blank with the answer (`fill({index: given})`) and compare with the full solution (`fill()`). The other blanks use their solutions in both programs, so only this blank can make a difference.

`_literal(text)` wraps `literal_eval` as described. It returns `str | None`.

`check_output()`: exact squashed match against any listed answer first. Then compute the literal `repr` of the **first** answer. If it is not a literal at all (plain text output such as `rexel`), only the exact match counts. Otherwise compare the two `repr`s.

`check_typed()` defines a local `norm()`, because the normalization depends on `question.ignore_case`. Squash, remove a trailing `()`, and lowercase if allowed. An empty answer is never right; `bool(given.strip())` guards that.

`is_correct()` dispatches with `match`. Blank and line share one branch. Choice compares exactly, because the button sends the stored choice text. The default `case _:` is typed. `solution()` mirrors it: the first alias of the blank, the first choice, or the first answer.

**CODE TO ADD (complete new file):**

```python
"""Decide whether an answer is correct. One function per question kind. No Qt."""
import ast
import re
import textwrap

from core.question import Kind, Question

# An answer containing one of these could comment out or end the rest of the line
FORBIDDEN = re.compile(r"[#;\n]")


def squash(text: str) -> str:
    """Collapse all runs of whitespace to one space and trim both ends."""
    return " ".join(text.split())


def same_code(a: str, b: str) -> bool:
    """True if a and b are the same Python program, ignoring spacing, quote style and comments."""
    try:
        tree_a = ast.parse(textwrap.dedent(a))
        tree_b = ast.parse(textwrap.dedent(b))
    except SyntaxError:
        return False
    return ast.dump(tree_a) == ast.dump(tree_b)


def check_blank(question: Question, index: int, given: str) -> bool:
    template = question.template
    given = given.strip()
    if squash(given) in {squash(alias) for alias in template.blanks[index]}:
        return True
    if not given or FORBIDDEN.search(given) or question.fragment:
        return False
    # Any answer that turns the whole snippet into the same program as the solution is right
    return same_code(template.fill({index: given}), template.fill())


def _literal(text: str) -> str | None:
    """repr() of a Python literal, or None. repr keeps True and 1 different."""
    try:
        return repr(ast.literal_eval(text.strip()))
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def check_output(question: Question, given: str) -> bool:
    if squash(given) in {squash(answer) for answer in question.answers}:
        return True
    expected = _literal(question.answers[0])
    return expected is not None and _literal(given) == expected


def check_typed(question: Question, given: str) -> bool:
    def norm(text: str) -> str:
        text = squash(text).removesuffix("()")
        return text.lower() if question.ignore_case else text

    return bool(given.strip()) and norm(given) in {norm(answer) for answer in question.answers}


def is_correct(question: Question, given: str, index: int = 0) -> bool:
    """index is the blank number for blank and line questions."""
    match question.kind:
        case Kind.BLANK | Kind.LINE:
            return check_blank(question, index, given)
        case Kind.OUTPUT:
            return check_output(question, given)
        case Kind.CHOICE:
            return given == question.choices[0]
        case _:
            return check_typed(question, given)


def solution(question: Question, index: int = 0) -> str:
    """The answer shown when the player gives up."""
    match question.kind:
        case Kind.BLANK | Kind.LINE:
            return question.template.blanks[index][0]
        case Kind.CHOICE:
            return question.choices[0]
        case _:
            return question.answers[0]
```

**AFTER:** `core/checker.py` contains exactly the block above.

**Explanation:** `check_output` with an empty answer: `squash("")` is `""`, which is normally not in the answers, and `_literal("")` raises `SyntaxError` inside and returns `None`, so the result is `False`. The lesson screen ignores empty submissions anyway. For typed questions, `"(?P<NUMBER>"` is not valid Python, but `check_typed` never parses, so such answers work.

**Verify:** `.\.venv\Scripts\python.exe -c "from core.checker import same_code; print(same_code('x = 1', 'x=1  # c'), same_code('x = 1', 'x = 2'))"`
**Expected:** `True False`
**Actual:** Not run on your machine. The reference file is identical; the 7 tests of Step 3.2 passed there.
**Common failure:** All blank answers are accepted. `case BLANK:` was written without `Kind.` and became a capture pattern; see section 1.

---

### IMPLEMENTATION STEP 3.2 — Create `tests/test_checker.py`

**Operation:** CREATE
**File:** `tests/test_checker.py`
**Where:** New file in `tests/`.
**Why:** Every rule from the lesson's behavior list becomes one assertion. The comment trick gets its own test, so a later "simplification" cannot reintroduce it.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Plain pytest functions as in Chapter 2. A small factory function `make()` builds questions with only the fields a test needs. The constructor's required fields (`id`, `kind`, `topic`, `track`) are filled once, and `**fields` passes the rest through as keyword arguments.

**Original method and explanation:** No new library API.

**Writing walkthrough:** Import `is_correct`, `same_code` and `solution`, then `Kind` and `Question`. Write `make(kind, **fields)`.

Build the shared `BLANK` question at module level with the `json.dumps` code. Then write one test per rule, in the order of the behavior list:

1. Aliases and surrounding spaces are accepted for blank 0 and blank 1, and a wrong module is refused.
2. The comment trick is refused.
3. A line question accepts different quotes and spacing, but a different regex is refused. Note the escaping. In the Python test source, `'... r"\\d+" ...'` is the text `r"\d+"`, and `"NUMBER = re.compile( '\\\\d+' )"` is the text `'\\d+'`. In the program, those are the same string value.
4. An output question compares literals, and `True` is not `1`.
5. A typed answer ignores case and `()`, and an empty answer is refused.
6. A choice question accepts only the first choice, and `solution()` works for both kinds.
7. `same_code` ignores quotes and comments and refuses a syntax error.

**CODE TO ADD (complete new file):**

```python
from core.checker import is_correct, same_code, solution
from core.question import Kind, Question


def make(kind, **fields):
    return Question(id="t.q", kind=kind, topic="t", track="python", **fields)


BLANK = make(Kind.BLANK, code="payload = {?json?}.dumps(self.editor.{?text|toPlainText?}())")


def test_blank_accepts_solution_and_alias():
    assert is_correct(BLANK, "json", 0)
    assert is_correct(BLANK, " json ", 0)
    assert is_correct(BLANK, "toPlainText", 1)
    assert not is_correct(BLANK, "pickle", 0)


def test_blank_rejects_comment_trick():
    assert not is_correct(BLANK, "json.dumps(self.editor.text())#", 0)


def test_line_uses_ast_comparison():
    question = make(Kind.LINE, code='import re\n{?NUMBER = re.compile(r"\\d+")?}')
    assert is_correct(question, "NUMBER = re.compile( '\\\\d+' )")
    assert not is_correct(question, 'NUMBER = re.compile(r"\\w+")')


def test_output_compares_literals():
    question = make(Kind.OUTPUT, answers=("['1', '22', '333']",))
    assert is_correct(question, '["1","22","333"]')
    assert not is_correct(question, "['1', '22']")
    assert not is_correct(make(Kind.OUTPUT, answers=("1",)), "True")


def test_typed_ignores_case_and_call_parentheses():
    question = make(Kind.TYPED, answers=("split",), ignore_case=True)
    assert is_correct(question, "Split()")
    assert not is_correct(question, "")


def test_choice_and_solution():
    question = make(Kind.CHOICE, choices=("OP", "PLUS"))
    assert is_correct(question, "OP")
    assert not is_correct(question, "PLUS")
    assert solution(question) == "OP"
    assert solution(BLANK, 1) == "text"


def test_same_code_ignores_quotes_and_comments():
    assert same_code("x = 'a'  # note", 'x = "a"')
    assert not same_code("x = (", "x = 1")
```

**AFTER:** `tests/test_checker.py` contains exactly the block above.

**Explanation:** `BLANK` is created at import time of the test module. A broken `Question` constructor therefore fails collection with a clear traceback rather than inside a single test.

**Verify:** `.\.venv\Scripts\python.exe -m pytest tests -q`
**Expected:** `11 passed` (4 blanks + 7 checker).
**Actual:** Not run on your machine. In the reference build all 7 passed.
**Common failure:** `test_line_uses_ast_comparison` fails. Print both filled programs with `print(question.template.fill({0: given}))`; an escaping mistake in the test string is the usual cause.

### 6. Expected behavior and debugging

To see why an answer is refused, reproduce the checker's steps in the REPL:

```powershell
.\.venv\Scripts\python.exe -c "from core.blanks import parse; t = parse('payload = {?json?}.dumps(x)'); print(t.fill({0: 'json '})); print(t.fill())"
```

Then call `core.checker.same_code` on both lines. If one of them is a `SyntaxError`, `same_code` returns `False`.

### 7. Checkpoint

- **Taught:** `ast.parse`/`ast.dump` for program equality, `ast.literal_eval` with `repr` for value equality, `textwrap.dedent`, value patterns versus capture patterns in `match`, and the comment-trick guard.
- **Implemented:** Not yet: Steps 3.1–3.2 are ready to apply.
- **Verified:** The small example ran with the shown output on 2026-12-09. The project files passed in the reference build only.
- **Pending:** Chapter 4 reads questions from topic files.
