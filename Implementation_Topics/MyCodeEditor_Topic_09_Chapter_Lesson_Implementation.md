# CHAPTER 09: Code Folding for Python and Markdown

**Project:** MyCodeEditor  
**Teaching method:** Learning, Coding & Implementing v2  
**Scope:** *Topic 09 only*, extracted from the uploaded `MyCodeEditor_63_Topic(4).md`  
**Target repository:** https://github.com/ConfidentCupcake/MyCodeEditor  
**Source checked:** GitHub `main` at commit [`96fbb16fc47ea6d5c3899c33f7c5028a5b4b7ae9`](https://github.com/ConfidentCupcake/MyCodeEditor/commit/96fbb16fc47ea6d5c3899c33f7c5028a5b4b7ae9), dated 2026-11-10.  
**Guide baseline:** Uploaded 63-topic document declares an earlier source reference `ab36e38802c61d3b0d7de0bced032428d94a0eed`.  
**Status:** Instructional guide produced, selected pure-model tests executed; **changes not committed or installed in your repository**. GUI testing not performed.

> **How to use this guide:** Work from implementation step 09.01 onward. Every newly created file includes its full code at the step where you create it. Every existing-file edit shows verified neighboring source (**BEFORE**), the **entire code to add or replace**, and the resulting **AFTER**. Do not paste both the new-code block and the AFTER block. The AFTER block is what the edited area must look like, not a second insertion.

## Before starting: What the feature adds

Code folding lets the editor hide the *body* of a block while retaining the opening line. A folded Python function can be opened and closed from the gutter; a Markdown heading can hide subordinate sections; a Markdown fenced code block can be folded without treating `# text` inside the fence as an actual heading. Folding is visual: it does **not** remove text from the document or change its saved bytes.

This chapter follows the uploaded Topic 09 architecture: **pure fold models** (`fold_model.py`) → **QScintilla controller** (`folding_controller.py`) → **two editor widgets** → **MainWindow menu commands** → **tests**.

### Learning objectives

You will learn how indentation and Markdown structure become fold depths, how `@dataclass` and tokenization help represent structure, why Scintilla stores fold metadata as integer flags, how Qt timers debounce recalculation, how an editor widget owns its controller, why `shutdown()` stops pending work, how menu `QAction` objects connect to the active tab, and how to test pure logic separately from GUI behavior.

### Important differences between the uploaded guide and the current repository

| Observation | Uploaded Topic 09 | GitHub `main` checked for this guide | Action |
|---|---|---|---|
| Python package path | `code_inteligence` | `code_intelligence` | Use **actual** path `code_intelligence` in every file and import |
| Topic 08 snippets | Earlier topic assumed applied, existing snippets referenced by OLD/NEW | No `snippet_catalog.py`, `snippet_parser.py`, or `snippet_controller.py` in inspected package | **Do not insert Topic 08 references** into this topic's replacement blocks |
| `main.py` methods | Long earlier snapshots of constructors and settings | Additional document state, file watcher, palette, and other services | Insert only at verified, short anchors, not complete constructor replacement |
| `pyproject.toml` | Older package name | Still contains `code_inteligence*` include | Correct packaging discovery in its own explicit step |
| File loading | Guide focuses on `textChanged` timer | Both editors' `setTextSafely()` suppress `textChanged` while loading | Add explicitly labeled reload scheduling to make integration reliable |

**Source fidelity:** `fold_model.py` and the controller's central algorithm are retained from Topic 09, with the package import updated to match GitHub. The two `setTextSafely()` refresh calls and package-discovery fix are **repository-alignment additions**, not code supplied by the original Topic 09. They are separately identified so source and adaptation cannot be confused.

**Prerequisite clarification:** The uploaded guide lists Topic 06 as a prerequisite and places Topic 09 after Topic 08 in the cumulative order. The live repository already has Topic 06-style document state and editors, but not the Topic 08 snippet modules. This Chapter 09 implementation is deliberately independent of snippets.

### Files you will touch

```text
MyCodeEditor/
├── code_intelligence/
│   ├── fold_model.py                  [CREATE: 09.01]
│   └── folding_controller.py          [CREATE: 09.03]
├── tests/
│   └── test_fold_model.py             [CREATE: 09.02]
├── python_editor/
│   └── pythoneditor.py                [MODIFY: 09.04–09.07]
├── markdown_editor/
│   └── markdowneditor.py              [MODIFY: 09.08–09.11]
├── main.py                             [MODIFY: 09.12–09.14]
└── pyproject.toml                      [MODIFY: 09.15]
```

| Operation | File | Why |
|---|---|---|
| CREATE | `code_intelligence/fold_model.py` | Pure Python and Markdown structure model, without PyQt |
| CREATE | `tests/test_fold_model.py` | Regression tests for indentation, headings, fences and empty files |
| CREATE | `code_intelligence/folding_controller.py` | Translate model depths into QScintilla fold flags |
| MODIFY | `python_editor/pythoneditor.py` | Import, construct, refresh and stop a Python folding controller |
| MODIFY | `markdown_editor/markdowneditor.py` | Import, construct, refresh and stop a Markdown folding controller |
| MODIFY | `main.py` | Add Fold menu commands, initialize them, recalculate after theme changes |
| MODIFY | `pyproject.toml` | Include the real package in builds |

**Do not edit:** the existing lexers, tab model, command registry, snippet files, or future Topic 39 large-file mode for this chapter. If your local source already contains the feature, inspect first rather than duplicating it.

**Sequence:** pure model → pure tests → controller → Python editor → Markdown editor → menu handlers → menu call → theme refresh → packaging. This means no call is introduced before its definition.

---

## LESSON 09.01: What folding levels actually mean

### 1. Problem and mental model

A text editor cannot fold a function merely because it sees the word `def`. It must know which line *opens* a region and which lines are *inside* it. The code therefore calculates an ordered list of `FoldLine` values for the document, one per logical line.

### 2. Concepts and terminology

- **Depth:** an integer identifying how many blocks are currently open, with `0` at the outermost level.
- **Header:** a Boolean flag indicating a line that can be collapsed.
- **Model:** a representation of the document's structure, separate from its appearance.
- **Pure function:** a function that returns a result from its input, without modifying a GUI or global state.

### 3. Tiny example

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class FoldLine:
    depth: int
    header: bool = False

print(FoldLine(0, True))
```

Expected output: `FoldLine(depth=0, header=True)`.

### 4. Line-by-line explanation

`@dataclass` generates an initializer and useful representation automatically. `frozen=True` prevents accidental modification of a model entry after it has been computed. `depth: int` records nesting level; `header: bool = False` says ordinary lines do not open a fold unless explicitly marked.

### 5–7. Why this design, alternatives and project connection

A tuple such as `(0, True)` would be shorter, but is harder to read and easy to mix up. A visual widget could calculate folds directly, but would make testing much harder. Keeping the model independent of PyQt lets us run deterministic tests without a graphical environment.

### Knowledge check

For `def f():` followed by an indented `return`, what depth and header flag should each line have? Why might an incomplete Python file still need fold data?

---

## LESSON 09.02: Calculating Python and Markdown fold regions

### 1. Python: indentation, a stack and tokenization

The source Topic 09 uses indentation as a resilient approximation of Python's block structure. Its `_indent_columns()` helper expands tabs to **8-column boundaries**, consistent with Python indentation rules. `python_fold_lines()` collects significant nonblank lines, remembers the next significant line, and maintains an indentation stack. A line such as `def calculate():` becomes a fold header only when its next significant line is more deeply indented.

A complete multiline string is special: it may span multiple lines without following the usual indentation pattern. `tokenize.generate_tokens()` locates those strings; the source model gives their interior lines an extra fold level. When tokenization fails during incomplete editing, the code retains the indentation-derived result rather than throwing away the entire fold model.

**Why a stack?** Consider `def outer():` → `if ready:` → `print(...)`. The stack records boundaries for both indentation levels; when later text dedents, a `while` loop pops levels until the stack matches the new indentation.

**Alternatives and limitations:** Python's AST is excellent for syntactically complete code but cannot always parse text while the learner is mid-keystroke. The regex `_PYTHON_HEADER` is deliberately a heuristic, not a perfect Python parser. It does not claim to recognize every possible Python construct such as `async for`.

### 2. Markdown: headings, fences, lists and quotations

Markdown uses **structural markers**, not Python indentation. The source algorithm recognizes ATX headings (`#` through `######`), fenced code blocks opened by at least three backticks or tildes, nested list markers, and `>` blockquotes. Heading rank controls a stack of parent headings; fences take priority so `# not a heading` inside a code block stays ordinary content. It precomputes the next nonblank line to avoid repeatedly searching forward.

A simple visualization:

```text
# Project                  FoldLine(depth=0, header=True)
Intro                      FoldLine(depth=1, header=False)
## Installation            FoldLine(depth=1, header=True)
Instructions               FoldLine(depth=2, header=False)
# API                      FoldLine(depth=0, header=True)
```

**Important limitation:** Lists/quotes use a practical editor nesting rule, not a complete CommonMark parser. Setext headings, nested-language syntax and complex list semantics are not all represented by this implementation. Do not assume a fold depth is a full syntax tree.

### 3. Key code to understand

```python
following = next_significant.get(index)
header = bool(
    following is not None
    and indents[following] > indents[index]
    and _PYTHON_HEADER.match(stripped)
)
```

`next_significant.get(index)` returns the next nonblank line index, or `None`. The `and` chain requires a real following line, greater indentation and a recognized block-opening statement. `bool(...)` normalizes the result to a Boolean, even though `re.match()` itself returns a match object or `None`.

### 4. Implementation: CREATE the complete model module

### IMPLEMENTATION STEP 09.01: Create the pure Python/Markdown fold model

**Operation:** CREATE  
**File:** `code_intelligence/fold_model.py` (relative to repository root `MyCodeEditor/`)  
**Where:** Create this file inside the existing `code_intelligence/` directory.  
**BEFORE:** File is absent from GitHub `main` at commit `96fbb16`; do not replace an existing local file if you already implemented the topic.

**CODE TO ADD: Complete contents of `code_intelligence/fold_model.py`**

```python
"""Pure fold-level models for incomplete Python and Markdown documents."""
from __future__ import annotations

from dataclasses import dataclass
from io import StringIO
import re
import tokenize


_PYTHON_HEADER = re.compile(
    r"^(?:async\s+def|def|class|if|elif|else|for|while|try|except|finally|with|match|case)\b.*:\s*(?:#.*)?$"
)
_ATX_HEADING = re.compile(r"^(#{1,6})\s+")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^(\s*)(?:[-+*]|[0-9]+[.)])\s+")
_BLOCKQUOTE = re.compile(r"^\s*((?:>\s*)+)")


@dataclass(frozen=True)
class FoldLine:
    """Fold depth and whether a line opens a collapsible region."""

    depth: int
    header: bool = False


def _indent_columns(line: str) -> int:
    """Expand leading tabs to Python-compatible eight-column boundaries."""
    width: int = 0
    for character in line:
        if character == " ":
            width += 1
        elif character == "\t":
            width += 8 - width % 8
        else:
            break
    return width


def python_fold_lines(text: str) -> list[FoldLine]:
    """Infer resilient indentation folds without requiring valid Python syntax."""
    lines = text.splitlines() or [""]
    significant = [index for index, line in enumerate(lines) if line.strip()]
    next_significant = {
        current: following for current, following in zip(significant, significant[1:])
    }
    indents = [_indent_columns(line) for line in lines]
    indentation_stack = [0]
    result: list[FoldLine] = []

    for index, line in enumerate(lines):
        if line.strip():
            indent = indents[index]
            while len(indentation_stack) > 1 and indent < indentation_stack[-1]:
                indentation_stack.pop()
            if indent > indentation_stack[-1]:
                indentation_stack.append(indent)
            depth = len(indentation_stack) - 1
        else:
            depth = result[-1].depth if result else 0

        following = next_significant.get(index)
        stripped = line.strip()
        header = bool(
            following is not None
            and indents[following] > indents[index]
            and _PYTHON_HEADER.match(stripped)
        )
        result.append(FoldLine(depth, header))
    # A complete multiline string is a useful fold even when indentation does
    # not change. Tokenization may fail for temporarily incomplete source, so
    # preserve the resilient indentation result when it does.
    try:
        for token in tokenize.generate_tokens(StringIO(text).readline):
            start = token.start[0] - 1
            end = token.end[0] - 1
            if token.type != tokenize.STRING or start >= end:
                continue
            base_depth = result[start].depth
            result[start] = FoldLine(base_depth, True)
            for line_number in range(start + 1, min(end + 1, len(result))):
                current = result[line_number]
                result[line_number] = FoldLine(
                    max(current.depth, base_depth + 1), current.header
                )
    except (tokenize.TokenError, IndentationError):
        pass
    return result


def markdown_fold_lines(text: str) -> list[FoldLine]:
    """Calculate heading hierarchy and fenced-block folds for Markdown."""
    lines = text.splitlines() or [""]
    heading_stack: list[int] = []
    active_fence: str | None = None
    fence_depth: int = 0
    previous_list_level: int = 0
    previous_quote_depth: int = 0
    fence_length: int = 0
    result: list[FoldLine] = []
    following = [""] * len(lines)
    next_text: str = ""
    for number in range(len(lines) - 1, -1, -1):
        following[number] = next_text
        if lines[number].strip():
            next_text = lines[number]

    def next_significant(index: int) -> str:
        """Return the precomputed next nonblank line in constant time."""
        return following[index]

    for index, line in enumerate(lines):
        fence_match = _FENCE.match(line)
        if active_fence is not None:
            is_close = bool(fence_match and fence_match.group(1)[0] == active_fence
                            and len(fence_match.group(1)) >= fence_length
                            and not line[fence_match.end():].strip())
            result.append(FoldLine(fence_depth + (0 if is_close else 1), False))
            if is_close:
                active_fence = None
            continue

        heading = _ATX_HEADING.match(line)
        if heading:
            rank = len(heading.group(1))
            while heading_stack and heading_stack[-1] >= rank:
                heading_stack.pop()
            depth = len(heading_stack)
            heading_stack.append(rank)
            result.append(FoldLine(depth, True))
            previous_list_level: int = 0
            previous_quote_depth: int = 0
            continue

        depth = len(heading_stack)
        if fence_match:
            active_fence = fence_match.group(1)[0]
            fence_length = len(fence_match.group(1))
            fence_depth = depth
            result.append(FoldLine(depth, True))
            previous_list_level: int = 0
            previous_quote_depth: int = 0
            continue

        quote = _BLOCKQUOTE.match(line)
        if quote:
            quote_depth = quote.group(1).count(">")
            starts_nested_block = quote_depth > previous_quote_depth
            following_quote = _BLOCKQUOTE.match(next_significant(index))
            following_depth = following_quote.group(1).count(">") if following_quote else 0
            quote_level = quote_depth - 1 if starts_nested_block else quote_depth
            result.append(FoldLine(
                depth + quote_level,
                starts_nested_block and following_depth >= quote_depth,
            ))
            previous_quote_depth = quote_depth
            previous_list_level: int = 0
            continue

        list_item = _LIST_ITEM.match(line)
        if list_item:
            # Two indentation columns form one visual nesting level here. This
            # is an editor policy, not part of the CommonMark specification.
            list_level = len(list_item.group(1).expandtabs(2)) // 2 + 1
            starts_nested_list = list_level > previous_list_level
            following_item = _LIST_ITEM.match(next_significant(index))
            following_level = (
                len(following_item.group(1).expandtabs(2)) // 2 + 1
                if following_item else 0
            )
            result.append(FoldLine(
                depth + (list_level - 1 if starts_nested_list else list_level),
                starts_nested_list and following_level >= list_level,
            ))
            previous_list_level = list_level
            previous_quote_depth: int = 0
            continue

        result.append(FoldLine(depth, False))
        if not line.strip():
            previous_list_level: int = 0
            previous_quote_depth: int = 0
    return result
```

**AFTER:** The new file contains exactly the entire source block above, from its first import or module docstring through its last line.

**Explanation:** The module contains a frozen `FoldLine` dataclass, five regex patterns, `_indent_columns`, `python_fold_lines`, and `markdown_fold_lines`. These functions never call Qt and do not mutate the editor; they return values a controller can apply later. `tokenize` handles multiline Python strings, while the Markdown `active_fence` state suppresses heading interpretation inside code fences.

**Verify:** From the repo root run `python -m py_compile code_intelligence/fold_model.py`. Optionally import the functions in a Python REPL.  
**Expected:** Compile succeeds without requiring `PyQt5`. A matching source example returns fold entries with header flags.  
**Actual status:** The supplied new module was syntax-checked locally; GitHub remains unchanged.

### 5. Debugging and practice for Lesson 09.02

**Common errors:** Putting the file in `code_inteligence/` will not satisfy imports from the real repository. Accidentally adding a heading inside a fenced block usually means the `active_fence` check is happening too late. Forgetting `frozen=True` permits mutation of model entries and makes tests harder to reason about.

**Beginner exercise:** Explain why the line after `def f():` has a greater depth. **Hint:** Compare the two indentation values.

**Intermediate exercise:** Add sample Markdown text with two nested headings and manually predict the depth list before running the parser. **Hint:** Watch `heading_stack` grow and shrink.

**Challenge exercise:** Design an additional test case for an incomplete multiline Python string. **Hint:** The tokenizer can raise `TokenError`; what should the fallback do?

**Lesson checkpoint:** The pure model's code is fully supplied. It has not been added to your GitHub repository. We will test the model in the next step.

---

## LESSON 09.03: Testing the pure model before touching the GUI

### 1–7. Why isolated tests come first

A GUI test can fail for dozens of reasons unrelated to folding: theme loading, background workers, platform plugins or Qt lifecycle. Pure parser tests isolate structural correctness. The repository already has a `tests/` directory. `pytest` discovers functions named `test_*` and produces clear failures for any violated assertion.

For example, `assert model[0].header` states that the first line must open a fold. It is a verifiable contract rather than a visual guess. A test cannot prove that a click in the gutter works; it proves only the model logic it asserts.

### 8. Implementation: CREATE the test module

### IMPLEMENTATION STEP 09.02: Create model regression tests

**Operation:** CREATE  
**File:** `tests/test_fold_model.py` (relative to repository root `MyCodeEditor/`)  
**Where:** Create this file inside the existing `tests/` directory.  
**BEFORE:** File is absent from GitHub `main` at commit `96fbb16`; do not replace an existing local file if you already implemented the topic.

**CODE TO ADD: Complete contents of `tests/test_fold_model.py`**

```python
"""Pure fold-model tests for Topic 09; no GUI or QScintilla required."""

from code_intelligence.fold_model import FoldLine, markdown_fold_lines, python_fold_lines


def test_python_function_and_nested_if():
    source = "def greet():\n    name = 'Ada'\n    if name:\n        print(name)\n"
    model = python_fold_lines(source)
    assert model[:4] == [
        FoldLine(0, True), FoldLine(1), FoldLine(1, True), FoldLine(2)
    ]


def test_python_multiline_string():
    source = 'def f():\n    value = """first\nsecond\nthird"""\n    return value\n'
    model = python_fold_lines(source)
    assert model[1].header
    assert model[2].depth >= 2
    assert model[3].depth >= 2


def test_python_incomplete_source_is_tolerated():
    source = 'def unfinished():\n    text = """unterminated\n'
    model = python_fold_lines(source)
    assert len(model) == len(source.splitlines())
    assert model[0].header


def test_python_tabs_expand_to_eight_columns():
    assert python_fold_lines('if True:\n\tpass\n')[1].depth == 1


def test_markdown_heading_hierarchy():
    source = '# First\nbody\n## Child\ntext\n# Second\nmore\n'
    model = markdown_fold_lines(source)
    assert model[0] == FoldLine(0, True)
    assert model[2] == FoldLine(1, True)
    assert model[4] == FoldLine(0, True)


def test_markdown_fence_does_not_create_fake_heading():
    source = '# Page\n```python\n# not a heading\n```\n# Next\n'
    model = markdown_fold_lines(source)
    assert model[1].header
    assert not model[2].header
    assert model[4] == FoldLine(0, True)


def test_markdown_list_nesting():
    source = '- parent\n  - child\n  - sibling\n- next\n'
    model = markdown_fold_lines(source)
    assert model[0].header
    assert model[1].depth > model[0].depth


def test_empty_documents_produce_one_model_line():
    assert python_fold_lines('') == [FoldLine(0)]
    assert markdown_fold_lines('') == [FoldLine(0)]
```

**AFTER:** The new file contains exactly the entire source block above, from its first import or module docstring through its last line.

**Explanation:** These eight tests cover Python nested blocks, multiline strings, incomplete input, tabs, Markdown headings, fences, lists and empty files. All tests import the newly created module by its repository package path. Tests remain separate from application code.

**Verify:** Run `python -m pytest -q tests/test_fold_model.py` from the repository root.  
**Expected:** 8 passing tests if the model is installed unchanged from Step 09.01.  
**Actual status:** The supplied new module was syntax-checked locally; GitHub remains unchanged.

### 9–12. Verification, practice and checkpoint

When a test fails, first print the returned `FoldLine` values and compare the expected line numbering. Python indexing begins at `0`. Write one additional test for a heading-like line inside a fenced code block. The pure tests are independently executable even when PyQt is not installed.

**Checkpoint:** Pure model validation is local evidence; GUI folding is still unimplemented until the next lessons.

---

## LESSON 09.04: Connecting fold depths to QScintilla

### 1. Problem

Our model is merely Python data. QScintilla cannot display it until each line's depth and header flag are translated into the integer representation expected by Scintilla.

### 2–4. Concepts and small example

```python
SC_FOLDLEVELBASE = 0x400
SC_FOLDLEVELHEADERFLAG = 0x2000

level = SC_FOLDLEVELBASE + 2
level |= SC_FOLDLEVELHEADERFLAG
```

`0x400` and `0x2000` are hexadecimal integer constants defined by Scintilla. `+ 2` records nesting depth two. `|=` is bitwise OR assignment: it turns on the header bit without overwriting the depth bits. `SCI_SETFOLDLEVEL` (`2222`) publishes the encoded value for a specific line. These values are verified against [Scintilla's folding documentation](https://www.scintilla.org/ScintillaDoc.html).

### 5–7. Why a controller with a timer?

`FoldingController(QObject)` owns one editor's timer. Every text change calls `schedule()`, which restarts a single-shot `QTimer`. With a 180 ms quiet period, typing several characters quickly requests one recalculation instead of one full-document scan for every keystroke. `hashlib.blake2b` skips rebuilding when the text is unchanged. `set_all(False)` and `set_all(True)` explicitly collapse or expand fold headers.

The controller calls `editor.setFolding(QsciScintilla.BoxedTreeFoldStyle, margin=2)` via positional arguments, which draws the gutter in margin 2 and leaves the existing line numbers in margin 0 and Ruff indicators in margin 1. When the editor is retired, the controller's timer is stopped so it cannot run against a shutting-down widget.

**Trade-offs:** Recalculating after a quiet period is simpler than incremental parsing, but still costs O(document length) for a whole-document rebuild. The uploaded topic explicitly defers large-file suspension until Topic 39. Fold-state preservation is expected when levels are updated on the same live editor and headers remain structurally stable, but must be checked in GUI tests; the controller does not implement a separate persistent fold-state map.

### 8. Implementation: CREATE the complete controller module

### IMPLEMENTATION STEP 09.03: Create the folding controller

**Operation:** CREATE  
**File:** `code_intelligence/folding_controller.py` (relative to repository root `MyCodeEditor/`)  
**Where:** Create this file inside the existing `code_intelligence/` directory.  
**BEFORE:** File is absent from GitHub `main` at commit `96fbb16`; do not replace an existing local file if you already implemented the topic.

**CODE TO ADD: Complete contents of `code_intelligence/folding_controller.py`**

```python
"""Debounce and apply pure fold models to QScintilla."""
from __future__ import annotations
from typing import Any

import hashlib

from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import QObject, QTimer

from code_intelligence.fold_model import markdown_fold_lines, python_fold_lines


SCI_SETFOLDLEVEL: int = 2222
SC_FOLDLEVELBASE: int = 0x400
SC_FOLDLEVELHEADERFLAG: int = 0x2000


class FoldingController(QObject):
    """Own folding configuration and incremental scheduling for one editor."""

    def __init__(self, editor: Any, language: str, margin: int = 2) -> None:
        """Configure the folding margin and debounce model recalculation after text changes."""
        super().__init__(editor)
        self.editor = editor
        self.language = language
        self._last_digest = b""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self.recalculate)
        self.editor.setFolding(QsciScintilla.BoxedTreeFoldStyle, margin)
        self.editor.textChanged.connect(self.schedule)
        self.schedule()

    def schedule(self) -> None:
        """Restart the short quiet-period timer after an edit."""
        self._timer.start()

    def recalculate(self) -> None:
        """Compute and publish fold metadata when document text changed."""
        text = self.editor.text()
        digest = hashlib.blake2b(text.encode("utf-8"), digest_size=16).digest()
        if digest == self._last_digest:
            return
        self._last_digest = digest
        model = python_fold_lines(text) if self.language == "python" else markdown_fold_lines(text)
        for line_number in range(self.editor.lines()):
            item = model[line_number] if line_number < len(model) else type(model[0])(0)
            level = SC_FOLDLEVELBASE + item.depth
            if item.header:
                level |= SC_FOLDLEVELHEADERFLAG
            self.editor.SendScintilla(SCI_SETFOLDLEVEL, line_number, level)

    def set_all(self, expanded: Any) -> None:
        """Set all fold headers explicitly; do not interpret foldAll's children flag as state."""
        self.recalculate()
        for line in range(self.editor.lines()):
            level = self.editor.SendScintilla(self.editor.SCI_GETFOLDLEVEL, line)
            if level & SC_FOLDLEVELHEADERFLAG:
                current = bool(self.editor.SendScintilla(self.editor.SCI_GETFOLDEXPANDED, line))
                if current != expanded:
                    self.editor.foldLine(line)
```

**AFTER:** The new file contains exactly the entire source block above, from its first import or module docstring through its last line.

**Explanation:** `QObject` parenting ensures Qt ownership follows the editor. `QTimer` is configured as a single-shot debounce. `SendScintilla(SCI_SETFOLDLEVEL, line_number, level)` applies each computed fold. The `set_all()` method checks the current expanded state before toggling; using QScintilla's `foldAll()` without distinguishing state can have different behavior than the explicit set requested by Topic 09. The sole change from the uploaded module is the corrected `code_intelligence.fold_model` import.

**Verify:** Run `python -m py_compile code_intelligence/folding_controller.py`. The module is not importable here without PyQt5 and QScintilla installed.  
**Expected:** Python syntax compiles; the GUI behavior still requires the editor integration steps and an installed Qt runtime.  
**Actual status:** The supplied new module was syntax-checked locally; GitHub remains unchanged.

### 9–12. Practice and checkpoint

**Beginner:** Compute the integer `0x400 + 3`, then explain why OR-ing `0x2000` marks a header. **Intermediate:** Explain why `self._timer.start()` on every edit is less expensive than recomputing all line levels on each keypress. **Challenge:** Investigate how a dedicated stable-header identifier could make fold state persist across major structural rewrites.

**Common failure:** A `ModuleNotFoundError: No module named 'PyQt5'` means the GUI dependency is unavailable, not that the pure fold parser is broken.

---

## LESSON 09.05: Integrating the Python editor

### 1–7. Understanding the editor lifecycle

The actual `python_editor/pythoneditor.py` defines `PythonEditor(QsciScintilla)`. It already owns lexer styling, autocomplete, Ruff diagnostics, helper workers, a gutter (margin 0), and a marker gutter (margin 1). Folding should be added **after** the existing margin setup, so margin 2 is free. The controller must exist before `MainWindow` can call `editor.folding_controller`. It must also be stopped in the editor's existing shutdown lifecycle.

A second important detail comes from inspecting `setTextSafely`: it calls `blockSignals(True)` while loading text. This deliberately suppresses signals to avoid unrelated work. But that also suppresses `textChanged`, so an explicit fold refresh ensures a programmatically loaded document acquires correct fold levels. This is an additional repository-alignment edit, not a change specified in the original Topic 09 chapter.

### 8. Four exact implementation steps

### IMPLEMENTATION STEP 09.04: Import FoldingController into PythonEditor

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** At the top of the module; insert immediately **AFTER** the existing `DefinitionFinder` import and **BEFORE** `DocumentationPopup`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
from code_intelligence.autocompleter import AutoCompleter
from code_intelligence.definition_finder import DefinitionFinder
from code_intelligence.documentation_popup import DocumentationPopup
```

**CODE TO INSERT (complete for this step)**

```python
from code_intelligence.folding_controller import FoldingController
```

**AFTER: Literal resulting section**

```python
from code_intelligence.autocompleter import AutoCompleter
from code_intelligence.definition_finder import DefinitionFinder
from code_intelligence.folding_controller import FoldingController
from code_intelligence.documentation_popup import DocumentationPopup
```

**Explanation:** The import makes the real controller class accessible to the editor widget. No duplicate `FoldingController` class is created inside this editor.

**Verify:** Run `python -m py_compile python_editor/pythoneditor.py`.  
**Expected:** Import line appears exactly once and syntax remains valid.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.05: Construct the Python folding controller

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside `PythonEditor.__init__`, **AFTER** the final `_apply_theme_editor_style()` and **BEFORE** `self.references_finder = ReferencesFinder()`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        if getattr(self, "py_lexer", None) is not None:
            self._apply_theme_editor_style()

        self.references_finder = ReferencesFinder()
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller = FoldingController(self, "python")
```

**AFTER: Literal resulting section**

```python
        if getattr(self, "py_lexer", None) is not None:
            self._apply_theme_editor_style()

        self.folding_controller = FoldingController(self, "python")

        self.references_finder = ReferencesFinder()
```

**Explanation:** `self` is the `PythonEditor` widget; `"python"` selects the Python fold algorithm. The controller creates margin 2 without replacing the existing margins 0 and 1. It also connects its timer to `textChanged`.

**Verify:** Create a Python file and confirm the editor initializes without `AttributeError`. Test GUI only after all steps are finished.  
**Expected:** Folding controller is available on every fully initialized PythonEditor instance.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.06: Schedule folding after blocked Python file loads

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside `PythonEditor.setTextSafely`, insert **AFTER** its `finally` block and **BEFORE** the existing Ruff sync comment.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        finally:
            self.blockSignals(False)
            self._loading_text = False

        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller.schedule()
```

**AFTER: Literal resulting section**

```python
        finally:
            self.blockSignals(False)
            self._loading_text = False

        self.folding_controller.schedule()

        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
```

**Explanation:** **Repository-alignment addition.** Without an explicit schedule, the text-change signal used by the fold controller is blocked during `setTextSafely()`. This mirrors the existing manual Ruff synchronization but does not change that Ruff lifecycle.

**Verify:** Open an existing `.py` document with multiple functions; inspect the folding gutter once the timer runs.  
**Expected:** Fold levels reflect the loaded text, not the empty initial buffer.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.07: Stop pending folding updates at PythonEditor shutdown

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside `PythonEditor.shutdown`, immediately **AFTER** `self._autocomplete_timer.stop()` and **BEFORE** `if self.is_python_file:`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        self._shutting_down = True
        self._loading_text = True
        self._autocomplete_timer.stop()
        if self.is_python_file:
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller._timer.stop()
```

**AFTER: Literal resulting section**

```python
        self._shutting_down = True
        self._loading_text = True
        self._autocomplete_timer.stop()
        self.folding_controller._timer.stop()
        if self.is_python_file:
```

**Explanation:** This is the exact shutdown behavior from Topic 09. `_timer` is internal to the controller; a public `stop()` method would improve encapsulation in a later refactor, but this step retains the source behavior and makes no unrelated lifecycle changes.

**Verify:** Close a Python tab after typing into it, especially during the 180 ms debounce period.  
**Expected:** No queued folding callback tries to operate on a retired view.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### 9–12. Debugging, practice and checkpoint

**Common mistakes:** placing the controller before the editor's margin setup; adding a constructor call but forgetting its import; connecting a new `textChanged` lambda in multiple places; replacing the full constructor from the uploaded guide and thereby deleting newer Ruff or document-state code.

**Beginner exercise:** Identify which existing line-number gutter stays untouched. **Intermediate:** Explain why a Python file loaded with blocked signals still needs `schedule()`. **Challenge:** Write a manual test for a collapsed function, then insert a line above it and check whether the collapsed state remains correct.

**Knowledge check:** When exactly is the new controller instantiated? Why is there one controller per editor tab rather than one global singleton?

**Checkpoint:** Python editor wiring is specified, not applied to GitHub. Continue to Markdown integration before starting the GUI.

---

## LESSON 09.06: Integrating the Markdown editor

### 1–7. Understanding the Markdown widget

The live repository's `MarkdownEditor` also subclasses `QsciScintilla`, but has fewer services than PythonEditor. Its margin 0 displays line numbers. The new folding controller adds a second gutter at margin 2 and selects `markdown_fold_lines`. It needs the same lifecycle protection around programmatic text loads and shutdown.

Do not replace the entire `MarkdownEditor.__init__` with the older guide snapshot; it would be needlessly risky and is contrary to the exact-edit skill contract.

### 8. Four exact implementation steps

### IMPLEMENTATION STEP 09.08: Import FoldingController into MarkdownEditor

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Module imports; insert **AFTER** `from PyQt5.QtGui import QColor, QKeyEvent` and **BEFORE** `from markdown_editor.markdowncustomlexer import MarkdownCustomLexer`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
from PyQt5.QtGui import QColor, QKeyEvent

from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
```

**CODE TO INSERT (complete for this step)**

```python
from code_intelligence.folding_controller import FoldingController
```

**AFTER: Literal resulting section**

```python
from PyQt5.QtGui import QColor, QKeyEvent

from code_intelligence.folding_controller import FoldingController
from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
```

**Explanation:** Imports the new controller from the real `code_intelligence` package rather than the guide-only spelling.

**Verify:** Run `python -m py_compile markdown_editor/markdowneditor.py`.  
**Expected:** Syntax compiles and import name is correct.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.09: Construct the Markdown folding controller

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Inside `MarkdownEditor.__init__`, immediately **AFTER** `self.setWrapMode(QsciScintilla.WrapNone)` and **BEFORE** `def _apply_theme_editor_style`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setWrapMode(QsciScintilla.WrapNone)

    def _apply_theme_editor_style(self):
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller = FoldingController(self, "markdown")
```

**AFTER: Literal resulting section**

```python
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setWrapMode(QsciScintilla.WrapNone)

        self.folding_controller = FoldingController(self, "markdown")

    def _apply_theme_editor_style(self):
```

**Explanation:** This instantiates the same reusable controller but chooses the Markdown heading/fence/list/quote algorithm. It is inside `__init__` because of its eight-space indentation; the `def _apply_theme_editor_style` line is dedented to four spaces and is a separate class method.

**Verify:** Open a Markdown test document with nested headings.  
**Expected:** Fold markers should appear for structural headings and fences after the debounce.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.10: Schedule folding after blocked Markdown loads

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Inside `MarkdownEditor.setTextSafely`, **AFTER** `self._loading_text = False` and **BEFORE** `def focusInEvent`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        finally:
            self.blockSignals(False)
            self._loading_text = False

    def focusInEvent(self, event):
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller.schedule()
```

**AFTER: Literal resulting section**

```python
        finally:
            self.blockSignals(False)
            self._loading_text = False

        self.folding_controller.schedule()

    def focusInEvent(self, event):
```

**Explanation:** **Repository-alignment addition.** Signal blocking prevents the normal text-changed timer from seeing a file load. Explicit scheduling refreshes Markdown folds after content replacement and keeps the existing signal-suppression behavior.

**Verify:** Open a saved `.md` containing at least two headings and one fenced block.  
**Expected:** Folding levels reflect the loaded text, not just edits made after opening.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.11: Stop pending folding updates at MarkdownEditor shutdown

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Inside `MarkdownEditor.shutdown`, immediately **AFTER** `self._shutting_down = True`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
    def shutdown(self):
        self._shutting_down = True
```

**CODE TO INSERT (complete for this step)**

```python
        self.folding_controller._timer.stop()
```

**AFTER: Literal resulting section**

```python
    def shutdown(self):
        self._shutting_down = True
        self.folding_controller._timer.stop()
```

**Explanation:** This retains Topic 09’s timer stop in the editor shutdown lifecycle. The controller belongs to the view and must not refresh after the view is retired.

**Verify:** Open and close several Markdown tabs; verify no stale callbacks or GUI exceptions.  
**Expected:** No use-after-close behavior from the folding timer.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### 9–12. Practice and checkpoint

**Beginner:** Explain the difference between `FoldingController(self, "python")` and `FoldingController(self, "markdown")`. **Intermediate:** Try a Markdown fenced block containing `# heading-looking code` and predict which line should be a fold header. **Challenge:** Describe how you would represent Setext (`===`) headings without breaking fenced-block detection.

**Knowledge check:** Why must a controller be constructed separately for each editor widget? Why does Qt ownership matter when closing tabs?

---

## LESSON 09.07: MainWindow menu commands and theme refresh

### 1–7. How the application connects it all

`MainWindow` does not parse Markdown or Python directly. It asks `current_editor()` which widget is active, then invokes its `folding_controller` or `foldLine()`. The `Folding` menu contains three `QAction` objects: **Toggle Fold**, **Fold All**, and **Unfold All**. Their signals are connected to defined methods rather than anonymous copies of folding logic.

The live repository already creates the command palette after initializing its menus. By installing Folding after the command palette, it still becomes discoverable when the palette refreshes on open. The controller and methods exist before the constructor calls `_install_folding()` at runtime.

A theme change recreates lexers and may disturb Scintilla's fold metadata even without a text change. The source Topic 09 explicitly invalidates the controller digest and schedules a recomputation after `_apply_editor_settings()` updates the lexer and preferences.

### 8. Three exact implementation steps

### IMPLEMENTATION STEP 09.12: Define the three MainWindow fold commands

**Operation:** INSERT  
**File:** `main.py`  
**Where:** Within `class MainWindow(QMainWindow)`, immediately **AFTER** `_install_command_palette` ends and **BEFORE** `def _install_problems` begins.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        # Discovery runs afain when opened, so rebuilt Recent Files entries stay valid.
        self.command_registry.refresh_menus(self.menuBar())

    def _install_problems(self) -> None:
```

**CODE TO INSERT (complete for this step)**

```python
    def _install_folding(self) -> None:
        """Add explicit fold commands without requiring a command palette."""
        menu = self.menuBar().addMenu("Folding")
        toggle = menu.addAction("Toggle Fold")
        toggle.setObjectName("view.fold.toggle")
        toggle.setShortcut("Ctrl+Shift+[")
        toggle.triggered.connect(self._toggle_fold)
        collapse = menu.addAction("Fold All")
        collapse.setObjectName("view.fold.all")
        collapse.triggered.connect(lambda: self._fold_all(False))
        expand = menu.addAction("Unfold All")
        expand.setObjectName("view.fold.none")
        expand.triggered.connect(lambda: self._fold_all(True))

    def _toggle_fold(self) -> None:
        """Toggle the active line using QScintilla's foldLine slot."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.recalculate()
            editor.foldLine(editor.getCursorPosition()[0])

    def _fold_all(self, expanded: Any) -> None:
        """Set every fold header to a specific expanded/collapsed state."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.set_all(expanded)
```

**AFTER: Literal resulting section**

```python
        # Discovery runs afain when opened, so rebuilt Recent Files entries stay valid.
        self.command_registry.refresh_menus(self.menuBar())

    def _install_folding(self) -> None:
        """Add explicit fold commands without requiring a command palette."""
        menu = self.menuBar().addMenu("Folding")
        toggle = menu.addAction("Toggle Fold")
        toggle.setObjectName("view.fold.toggle")
        toggle.setShortcut("Ctrl+Shift+[")
        toggle.triggered.connect(self._toggle_fold)
        collapse = menu.addAction("Fold All")
        collapse.setObjectName("view.fold.all")
        collapse.triggered.connect(lambda: self._fold_all(False))
        expand = menu.addAction("Unfold All")
        expand.setObjectName("view.fold.none")
        expand.triggered.connect(lambda: self._fold_all(True))

    def _toggle_fold(self) -> None:
        """Toggle the active line using QScintilla's foldLine slot."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.recalculate()
            editor.foldLine(editor.getCursorPosition()[0])

    def _fold_all(self, expanded: Any) -> None:
        """Set every fold header to a specific expanded/collapsed state."""
        editor = self.current_editor()
        if editor is not None:
            editor.folding_controller.set_all(expanded)

    def _install_problems(self) -> None:
```

**Explanation:** `_install_folding` creates the menu and connects the three actions. `_toggle_fold` first forces model recalculation and then folds the current *header* line. `_fold_all(False)` contracts and `_fold_all(True)` expands all detected headers. `Any` is already imported in `main.py`, so no new import is required. The active editor guard prevents failure when no tab is open. The new class methods must line up at four spaces; they must **not** be accidentally nested inside `_install_command_palette`.

**Verify:** Inspect the menu after startup and test all three commands on a Python and Markdown file. Confirm the shortcut is not taken by another configured action.  
**Expected:** The Folding menu exists, and each action triggers its intended method.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.13: Initialize the folding menu in MainWindow

**Operation:** INSERT  
**File:** `main.py`  
**Where:** Inside `MainWindow.__init__`, immediately **AFTER** the existing `_install_command_palette()` call and **BEFORE** the `outline_empty` setup.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        self._install_problems()
        self._install_command_palette()

        self.outline_empty = EmptyState(self.outline_tree, 'No outline entries.\nOpen a document with headings or declarations.')
```

**CODE TO INSERT (complete for this step)**

```python
        self._install_folding()
```

**AFTER: Literal resulting section**

```python
        self._install_problems()
        self._install_command_palette()
        self._install_folding()

        self.outline_empty = EmptyState(self.outline_tree, 'No outline entries.\nOpen a document with headings or declarations.')
```

**Explanation:** Inserting one startup call is sufficient. Do **not** replace the entire constructor from the uploaded guide, as it would erase live file-watcher, tab-state, references and palette setup. `_install_folding()` itself was fully defined in Step 09.12.

**Verify:** Run `python main.py` from your activated project environment.  
**Expected:** The Folding menu appears once; no `AttributeError: _install_folding` occurs.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### IMPLEMENTATION STEP 09.14: Refresh fold levels after a theme/lexer change

**Operation:** INSERT  
**File:** `main.py`  
**Where:** At the very end of `MainWindow._apply_editor_settings`, **AFTER** `apply_preferences(editor, settings)` and **BEFORE** `def is_binary`.  
**Anchor verified against:** GitHub main at 96fbb16

**BEFORE: Original code around the insertion point**

```python
        editor.SendScintilla(4003, 0, -1)
        # Apply explicit overrides after the theme has supplied its defaults.
        apply_preferences(editor, settings)

    def is_binary(self, path):
```

**CODE TO INSERT (complete for this step)**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()
```

**AFTER: Literal resulting section**

```python
        editor.SendScintilla(4003, 0, -1)
        # Apply explicit overrides after the theme has supplied its defaults.
        apply_preferences(editor, settings)
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()

    def is_binary(self, path):
```

**Explanation:** This is directly specified by uploaded Topic 09. An unchanged text hash must not suppress fold reapplication after `editor.setLexer(...)` or colorization might alter or reset fold metadata. The empty `_last_digest` forces the next timer callback to reapply levels.

**Verify:** Change the editor theme in Settings while a function is collapsed, then inspect fold markers and toggle the fold.  
**Expected:** The folding metadata remains usable after a lexer/theme switch.  
**Actual status:** Proposed integration; not applied to GitHub. The quoted BEFORE block must match your local file before editing.

### 9–12. Practice and checkpoint

**Beginner:** Explain which function runs when clicking **Fold All**. **Intermediate:** Demonstrate why a menu `QAction` should trigger an existing handler rather than create a duplicate folding algorithm in `MainWindow`. **Challenge:** Investigate how a disabled menu state could follow whether the active editor is read-only or contains any fold headers.

**Knowledge check:** Which code runs at application startup and which runs only when the user clicks a menu entry? Why is it safe to install the menu after installing the command palette?

---

## LESSON 09.08: Packaging, verification and debugging

### 1–7. Why packaging can fail even after the GUI works

`pyproject.toml` controls which packages setuptools includes in distributions. The live repository uses `code_intelligence/`, but its `include` setting still contains `code_inteligence*`. Source-tree imports can succeed while a built wheel silently omits a package. Because the new fold modules live under that package, this issue is directly relevant to Topic 09 deployment. We correct the single name in an explicit, source-anchored step.

### 8. Implementation: one precise replacement

### IMPLEMENTATION STEP 09.15: Correct package discovery for code_intelligence

**Operation:** REPLACE  
**File:** `pyproject.toml`  
**Where:** `[tool.setuptools.packages.find]` → `include`, replace only the misspelled package pattern.  
**Baseline:** GitHub `main`, commit `96fbb16`.

**BEFORE / OLD (copied from the repository)**

```toml
[tool.setuptools.packages.find]
where = ["."]
include = [
    "code_inteligence*",
    "code_settings*",
```

**CODE TO REPLACE WITH / NEW (complete block)**

```toml
[tool.setuptools.packages.find]
where = ["."]
include = [
    "code_intelligence*",
    "code_settings*",
```

**AFTER: Resulting code with its surrounding lines**

```toml
[tool.setuptools.packages.find]
where = ["."]
include = [
    "code_intelligence*",
    "code_settings*",
```

**Explanation:** The spelling now matches the actual repository directory. This fixes package discovery for the existing intelligence modules as well as the new folding modules. It is a repository mismatch discovered during verification, not a separate feature.

**Verify:** Run `python -m build` in the project environment if the optional build dependency is installed, then inspect the wheel for `code_intelligence/fold_model.py` and `code_intelligence/folding_controller.py`.  
**Expected:** The built wheel contains both newly added files under the correct package name.  
**Actual status:** Proposed; repository has not been edited.

### 9. Running the checks in order

From the repository root (with its Python environment activated):

```bash
python -m py_compile code_intelligence/fold_model.py
python -m py_compile code_intelligence/folding_controller.py
python -m py_compile python_editor/pythoneditor.py
python -m py_compile markdown_editor/markdowneditor.py
python -m py_compile main.py
python -m pytest -q tests/test_fold_model.py
python main.py
```

`py_compile` checks Python syntax, not Qt runtime correctness. `pytest` checks the pure structural model. `python main.py` is the manual GUI acceptance step and requires installed dependencies, a working display, and the configuration expected by this project.

### 10. Manual GUI acceptance matrix

| Test | Action | Expected result | Claim in this delivered guide |
|---|---|---|---|
| Python function | Open a file containing a `def` with indented body; click its folding marker | Body hides; header stays visible | Not executed |
| Nested Python | Collapse an `if` inside a function, then unfold | Nested lines return correctly | Not executed |
| Python triple-quoted text | Open a complete multiline string | Header and interior get fold metadata | Pure model tested; GUI not executed |
| Markdown heading hierarchy | Open `# One`, `## Child`, `# Two` | Parent heading can hide subordinate sections | Pure model tested; GUI not executed |
| Markdown fence | Put `# misleading heading` inside triple backticks | Marker is for the fence, not the inner `#` | Pure model tested; GUI not executed |
| Menu commands | Folding → Fold All / Unfold All | All headers set to the requested visible state | Not executed |
| Toggle shortcut | Place caret on a fold header and use Ctrl+Shift+[ | Current fold toggles, if shortcut is available | Not executed |
| Theme switch | Change theme while file open | Fold levels refresh after lexer rebuild | Not executed |
| Open existing file | Open a saved `.py` and `.md` | Fold markers appear without an extra keystroke | Not executed |
| Close tab quickly | Type, then close before debounce fires | No stale timer callback crashes | Not executed |
| Empty document | Open untitled empty file | No fake folding header | Pure model tested; GUI not executed |
| Package wheel | Build wheel and inspect | Fold modules included in `code_intelligence` | Not executed |

### 11. Troubleshooting: specific causes and checks

**`ModuleNotFoundError: code_inteligence` or `code_intelligence`**: Inspect exact directory spelling and imports. Use only `code_intelligence` for this repository. Check that you launch from the repository root, or install the project properly.

**`AttributeError: 'PythonEditor' object has no attribute 'folding_controller'`**: Check Step 09.05 and verify its constructor completes before `MainWindow._apply_editor_settings` runs.

**No gutter markers**: Verify `setFolding(..., 2)` ran and the fold model returned at least one `FoldLine(header=True)`. Confirm that the code runs after the GUI enters the event loop and the 180 ms timer expires. Check for competing lexer folding behavior.

**The model returns matching depth but clicking has no effect**: The Scintilla header flag might not be set on that line, or the line is not the expected current header. Compare `SCI_GETFOLDLEVEL` before/after calculation. The Toggle command applies to the **active line**, not automatically the nearest surrounding block.

**A folded region expands after editing**: The uploaded design does not store fold state separately. It relies on existing fold expansion state remaining meaningful as line levels change. Test this explicitly after structural edits; a separate persistence algorithm is outside Topic 09's provided code.

**Large-file performance**: The current controller recomputes the full model after typing pauses. The uploaded chapter says large-file suspension is handled in **Topic 39**. Do not implement Topic 39 here or claim it has already been integrated.

**Markdown parser surprises**: This is a lightweight structure model, not a CommonMark-compliant parser. Inspect the pure model output before changing Qt code.

### 12. Chapter exercises (solutions deliberately not supplied)

**Beginner: Predict the model.** Write four Python lines with nested indentation; predict the `FoldLine` values, then run `python_fold_lines`. Success: all header/depth predictions match the output. *Hint:* A header requires a recognized opener and a more indented next significant line.

**Intermediate: Add a Markdown regression test.** Add a Markdown fenced block using tildes (`~~~`) and a `# fake heading` inside it. Success: fence opens a fold, fake heading does not. *Hint:* Inspect `_FENCE` and `active_fence`.

**Challenge: Verify collapse persistence.** In the GUI, collapse a function, insert lines above it, edit its body, change themes, and check expansion state. Record which exact actions preserve the collapse. Success: a reproducible test record; if an unexpected expansion occurs, identify whether the controller lost its model header or Scintilla reset the expanded state. *Hint:* Inspect `SCI_GETFOLDEXPANDED` at the header before and after recalculation.

### Knowledge check

1. Why are Python and Markdown fold calculations different functions?
2. What is a `FoldLine` and why is it frozen?
3. What does `0x2000` mean in a fold-level integer?
4. Why does the controller use a 180 ms single-shot timer?
5. Why must `setTextSafely()` explicitly call `schedule()` for this repository?
6. What is the difference between a model unit test and a GUI acceptance test?
7. Which package path must the project import, and which spelling appears in the uploaded guide?
8. Which unimplemented future topic is responsible for suspending folding on very large files?

### Progress checkpoint and final milestone

**Milestone:** Both Python and Markdown editors expose fold markers. Users can collapse/expand individual headers and use the Folding menu for all headers. Recalculation happens after edits, after loading saved text and after theme changes; controllers stop their pending timer when a tab shuts down.

**Verified locally in this artifact build:** Syntax parsing/compilation of the two new module files and pure-model tests (see validation record in final section).  
**Not verified:** End-to-end Qt/QScintilla behavior on Windows, installed project packaging, or actual learner installation.  
**Not applied:** No GitHub branches, commits, file writes or PRs were made.  
**Next chapter in uploaded source:** Topic 10: Document overview minimap.

---

## Reference links and source attribution

- **Primary implementation source:** Uploaded `MyCodeEditor_63_Topic(4).md`, Topic 09. The pure fold model and folding controller source were transcribed from its complete code sections, with live package-path spelling substituted.
- **Repository baseline:** [ConfidentCupcake/MyCodeEditor, commit 96fbb16](https://github.com/ConfidentCupcake/MyCodeEditor/commit/96fbb16fc47ea6d5c3899c33f7c5028a5b4b7ae9).
- [Live `python_editor/pythoneditor.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/python_editor/pythoneditor.py) for verified constructor, imports, `setTextSafely` and shutdown anchors.
- [Live `markdown_editor/markdowneditor.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/markdown_editor/markdowneditor.py) for verified imports, constructor and shutdown anchors.
- [Live `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/main.py) for live editor-setting, command palette and constructor context.
- [Live `pyproject.toml`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/pyproject.toml) for package discovery typo.
- [Scintilla folding reference](https://www.scintilla.org/ScintillaDoc.html).
- [Python tokenize documentation](https://docs.python.org/3/library/tokenize.html).

**If your working tree differs from a BEFORE anchor, stop at that step and reconcile the current local code. The presence of extra features in a newer branch is not permission to overwrite them.**

