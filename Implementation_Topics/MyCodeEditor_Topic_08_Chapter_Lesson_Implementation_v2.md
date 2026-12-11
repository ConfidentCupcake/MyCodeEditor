# MyCodeEditor — Topic 08: Snippets and reusable templates

> **Learning, Coding & Implementing, revised source-anchored implementation edition.**  
> **Topic scope:** Topic 08 only (the uploaded 63-topic guide).  
> **Language:** Python 3.11+, PyQt5, QScintilla.  
> **Repository:** https://github.com/ConfidentCupcake/MyCodeEditor  
> **Live source checked:** `main`, commit `96fbb16fc47ea6d5c3899c33f7c5028a5b4b7ae9` (November 17, 2026).  
> **Uploaded source guide:** `MyCodeEditor_63_Topic(3).md`, section `Topic 08`, whose OLD reference is `ab36e38802c61d3b0d7de0bced032428d94a0eed`.  
> **Status:** **Instructional changes only.** This file does not claim the repository has been modified or that GUI tests passed.

## Chapter overview

**What problem are we solving?** Writing repetitive Python and Markdown structures line by line is slow. Snippets insert predefined text containing editable placeholders. For example, `Markdown: Link` inserts `[label](url)`, selects `label`, and allows Tab to select `url`. A `New From Template` action creates an unsaved document in the correct editor mode before inserting the snippet.

**Learning objectives:** Understand snippet grammar, immutable catalog data, regex parsing, coordinate systems (Unicode characters versus UTF-8 bytes), event handling in QScintilla, Qt menu actions, safe widget lifecycle, and regression testing.

**Dependencies:** Topic 06 (shared document state), Python 3.11+, PyQt5 and QScintilla installed in your project environment, the existing `MainWindow`, `MarkdownEditor`, and `PythonEditor` classes. Do not introduce any changes from other topics as part of this chapter.

**Expected milestone:** With one Python or Markdown editor active, the Snippets menu inserts a built-in snippet; Tab and Shift+Tab move through editable fields, Escape cancels the session, and a template action creates a new unsaved document in the right editor type.

### Critical source reconciliation (read before editing)

The uploaded Topic 08 chapter uses the package name **`code_inteligence`** (missing the second 'l'), while the inspected GitHub `main` branch contains **`code_intelligence`** and imports from it. The uploaded code is preserved below except that imports and target paths use the **actual repository folder**. This is an explicit adaptation, not a silent correction. **If your local PyCharm project really uses `code_inteligence`, stop and reconcile your checkout** before applying this `main`-anchored edition.

The inspected `pyproject.toml` still lists `code_inteligence*` in package discovery. An explicit small packaging fix is provided as Step 08.16 so newly created modules are discoverable when distributing the application. This change is required by the live repository state, not shown in the uploaded Topic 08 chapter.

The *main* branch currently does **not** contain the three `snippet_*.py` modules in `code_intelligence/`. `MainWindow.__init__` already runs `_install_file_watching`, `_install_document_tabs`, `_install_references`, `_install_problems`, and `_install_command_palette`; the new snippet installer belongs next to them. Both editor classes use `QsciScintilla`, and their existing keyboard handlers, theme setup, and shutdown behavior must be preserved.

**Source links:** [main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/main.py), [pythoneditor.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/python_editor/pythoneditor.py), [markdowneditor.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/markdown_editor/markdowneditor.py), [pyproject.toml](https://github.com/ConfidentCupcake/MyCodeEditor/blob/main/pyproject.toml). The source code blocks in the steps are quoted from that inspected branch or from the Topic 08 code blocks, as labeled.

### File inventory and dependency order

| Step(s) | Operation | Exact repository-relative file | Purpose |
|---|---|---|---|
| 08.01 | CREATE | `code_intelligence/snippet_catalog.py` | Define built-in templates and language filtering |
| 08.02 | CREATE | `code_intelligence/snippet_parser.py` | Parse fields and produce plain text + character spans |
| 08.03 | CREATE | `code_intelligence/snippet_controller.py` | Track actual editable positions in QScintilla |
| 08.04–08.07 | MODIFY | `markdown_editor/markdowneditor.py` | Imports, constructor, keyboard, shutdown |
| 08.08–08.11 | MODIFY | `python_editor/pythoneditor.py` | Imports, constructor, keyboard, shutdown |
| 08.12–08.15 | MODIFY | `main.py` | Catalog imports, helper methods, editor switch, startup |
| 08.16 | MODIFY | `pyproject.toml` | Match package discovery to actual source folder |
| 08.17 | CREATE | `tests/test_snippet_parser.py` | Repeatable isolated parser verification |

**Leave unchanged:** `code_intelligence/command_palette.py`, `code_intelligence/command_registry.py`, `code_intelligence/document_state.py`, `code_intelligence/multi_tab_view.py`, other topic modules and tests. The command palette already discovers menu actions; no duplicate command palette integration is necessary for Topic 08.

**Before starting:** Use a clean branch or commit and back up uncommitted changes. In PyCharm, treat all paths below as relative to the MyCodeEditor project root, not your virtual environment. Do not replace entire large constructors. If any BEFORE block does not match your local source, reconcile it instead of blindly pasting code.

---

## LESSON 01: The problem and snippet grammar

**Problem:** A user wants to insert common structures without rewriting every token, while retaining control over the parts that vary.

**Supported grammar in the uploaded guide:** `${number:default}`. An ordinary number (`1`, `2`, …) identifies an editable placeholder. `${0:...}` is the final field, navigated to after numbered fields. The parser removes the marker syntax and leaves each default value in the resulting text.

**Small example:**

```python
source = "[${1:label}](${2:url})"
# Rendered text: [label](url)
```

For the rendered string, the half-open character ranges are `label = [1,6)` and `url = [8,11)`. A half-open range includes its start and excludes its end, making `text[start:end]` natural in Python.

**Why three modules?** The catalog knows *which* snippets exist, the parser knows *what* text and fields mean, and the controller knows *how* to edit and navigate within a QScintilla widget. This separation lets us test parsing without launching the GUI.

**Supported limits:** This is a deliberately small grammar, not the complete VS Code/LSP snippet grammar. There is no escaped-brace syntax, numbered mirrors, choices, variables, or recursive placeholders in the uploaded code. Do not assume those features work.

## LESSON 02: Define reusable snippets in a catalog

**Theory:** A `@dataclass(frozen=True)` creates a compact immutable record. Each `Snippet` has a stable ID, display title, tuple of supported languages, and insertion body. A tuple is used instead of a mutable list to make the built-in catalog predictable.

**Mini-experiment:** `snippet.languages` is a tuple such as `("python",)`. The trailing comma matters: `( "python" )` is only a parenthesized string. The catalog's `for_language()` uses a generator expression inside `tuple()` to return only matching entries.

**Design alternative:** A JSON file could eventually support user-defined snippets, but it also needs validation, conflict handling and secure storage. The source guide explicitly defers that work. We'll use the built-ins first.

### IMPLEMENTATION STEP 08.01 — Create the complete built-in catalog

**Operation:** CREATE  
**File:** `code_intelligence/snippet_catalog.py`  
**Where:** From the MyCodeEditor repository root, create `code_intelligence/snippet_catalog.py` inside the existing `code_intelligence/` directory.  
**Why:** Provide one immutable list of Python and Markdown snippets for menus and insertion.

**Directory placement:**

```text
MyCodeEditor/
└── code_intelligence/
    └── snippet_catalog.py  # CREATE
```

**BEFORE (inspected source):** This file does not exist on the inspected `main` branch. Do not overwrite an unrelated file with the same name if your checkout has advanced.

**CODE TO ADD (entire file, first line to last):**

```python
"""Small built-in catalog; later merge a validated user JSON file into it."""
from __future__ import annotations
from typing import Any

from dataclasses import dataclass


@dataclass(frozen=True)
class Snippet:
    """Named insertion available to the palette and editor menu."""

    identifier: str
    title: str
    languages: tuple[str, ...]
    body: str


class SnippetCatalog:
    """Query immutable snippets by editor language."""

    def __init__(self) -> None:
        """Create immutable built-in Markdown and Python snippets with numbered fields."""
        self._items = (
            Snippet("markdown.link", "Markdown: Link", ("markdown",), "[${1:label}](${2:url})"),
            Snippet("markdown.image", "Markdown: Image", ("markdown",),
                    "![${1:alt text}](${2:image path})"),
            Snippet("markdown.table", "Markdown: Table", ("markdown",),
                    "| ${1:Column A} | ${2:Column B} |\n| --- | --- |\n| ${3:value} | ${4:value} |"),
            Snippet("markdown.frontmatter", "Markdown: Front Matter", ("markdown",),
                    "---\ntitle: ${1:title}\ndate: ${2:date}\n---\n\n${0:body}"),
            Snippet("markdown.fence", "Markdown: Fenced Code", ("markdown",),
                    "\u0060\u0060\u0060 ${1:language}\n${0:code}\n\u0060\u0060\u0060"),
            Snippet("markdown.admonition", "Markdown: Admonition", ("markdown",),
                    "> [!${1:NOTE}]\n> ${0:text}"),
            Snippet("python.function", "Python: Function", ("python",),
                    "def ${1:name}(${2:arguments}):\n    \"\"\"${3:summary}\"\"\"\n    ${0:pass}"),
            Snippet("python.class", "Python: Class", ("python",),
                    "class ${1:Name}:\n    \"\"\"${2:Summary}.\"\"\"\n\n    ${0:pass}"),
            Snippet("python.docstring", "Python: Docstring", ("python",),
                    "\"\"\"${1:Summary}.\n\n${2:Details}\n\"\"\""),
            Snippet("python.main", "Python: Main Guard", ("python",),
                    "if __name__ == \"__main__\":\n    ${0:main()}"),
        )

    def for_language(self, language: str) -> tuple[Snippet, ...]:
        """Return snippets whose declared language matches exactly."""
        return tuple(item for item in self._items if language in item.languages)

    def all(self) -> Any:
        """Expose the immutable built-in catalog to menus without private-field access."""
        return self._items
```

**AFTER:** The complete and exact contents of `code_intelligence/snippet_catalog.py` are the code block immediately above. No additional code from another section is required.

**Explanation:** `Snippet` is an immutable dataclass. `SnippetCatalog.__init__` builds ten built-in records. `for_language()` filters without changing `_items`. `all()` exposes the catalog to the main window. The module import `typing.Any` and method annotations are kept faithful to Topic 08 rather than refactored.

**Verify:** From the repository root run `python -c "from code_intelligence.snippet_catalog import SnippetCatalog; print(len(SnippetCatalog().all()))"`.  
**Expected:** Prints `10` without importing Qt.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** Use the physical package name `code_intelligence` on the inspected branch, not the spelling in the uploaded source guide.

#### Code walkthrough: `snippet_catalog.py`

| Source element | What it does | Why it matters |
|---|---|---|
| `@dataclass(frozen=True)` | Generates an initializer and prohibits reassignment of fields | Built-in snippet definitions remain stable |
| `languages: tuple[str, ...]` | Stores one or more supported language identifiers | Python and Markdown can share a catalog |
| `self._items = (...)` | Builds ten built-in records | Menus use one authoritative list |
| `for_language(self, language)` | Returns only matching snippets | Prevents inserting Python templates into Markdown |
| `all(self)` | Returns the complete catalog | Both insertion and new-template menus use it |

**Example after Step 08.01:**

```python
catalog = SnippetCatalog()
print(len(catalog.all()))               # 10
print(len(catalog.for_language("python")))   # 4
print(len(catalog.for_language("markdown"))) # 6
```

The catalog is deliberately independent of Qt widgets. That separation lets you add snippets or test language filtering without starting the application. When you implement a new snippet, make sure its `identifier` remains unique and its language matches the keys used by the editor menu.

## LESSON 03: Parse placeholders into text and ranges

**Theory:** The parser uses Python's `re` module and a regular expression to detect `${number:default}` markers. The `finditer()` loop copies literal text and default values into `chunks`, while recording how long the rendered text has become. The output is `ParsedSnippet(text, placeholders)`.

**Key expression:** `r"\$\{([0-9]+):([^}]*)\}"` means: the literal `${`, one or more digits (group 1), colon, any number of characters other than `}` (group 2), and a closing `}`.

**Why sort after parsing?** Snippet fields are navigated by their **numbers**, not necessarily by their order of appearance. `(item.number == 0, item.number, item.start)` puts placeholder `0` last and orders other fields numerically. The controller later calculates byte offsets based on the rendered text.

**Pitfall:** Placeholder ranges are **Python character offsets**, not QScintilla byte offsets. We must convert them when inserting into an editor.

### IMPLEMENTATION STEP 08.02 — Create the complete snippet parser

**Operation:** CREATE  
**File:** `code_intelligence/snippet_parser.py`  
**Where:** From the MyCodeEditor repository root, create `code_intelligence/snippet_parser.py` inside the existing `code_intelligence/` directory.  
**Why:** Convert the catalog grammar into marker-free text and ordered character ranges.

**Directory placement:**

```text
MyCodeEditor/
└── code_intelligence/
    └── snippet_parser.py  # CREATE
```

**BEFORE (inspected source):** This file does not exist on the inspected `main` branch. Do not overwrite an unrelated file with the same name if your checkout has advanced.

**CODE TO ADD (entire file, first line to last):**

```python
"""Parse the supported `${number:default}` snippet syntax."""
from __future__ import annotations

from dataclasses import dataclass
import re


_PLACEHOLDER = re.compile(r"\$\{([0-9]+):([^}]*)\}")


@dataclass(frozen=True)
class Placeholder:
    """One editable half-open character range in rendered snippet text."""

    number: int
    start: int
    end: int


@dataclass(frozen=True)
class ParsedSnippet:
    """Marker-free insertion text and its ordered placeholder ranges."""

    text: str
    placeholders: tuple[Placeholder, ...]


def parse_snippet(source: str) -> ParsedSnippet:
    """Remove markers and calculate spans against the resulting Unicode text."""
    chunks: list[str] = []
    placeholders: list[Placeholder] = []
    rendered_length: int = 0
    source_end: int = 0

    for match in _PLACEHOLDER.finditer(source):
        literal = source[source_end:match.start()]
        default = match.group(2)
        chunks.extend((literal, default))
        rendered_length += len(literal)
        start = rendered_length
        rendered_length += len(default)
        placeholders.append(Placeholder(int(match.group(1)), start, rendered_length))
        source_end = match.end()

    chunks.append(source[source_end:])
    placeholders.sort(key=lambda item: (item.number == 0, item.number, item.start))
    return ParsedSnippet("".join(chunks), tuple(placeholders))
```

**AFTER:** The complete and exact contents of `code_intelligence/snippet_parser.py` are the code block immediately above. No additional code from another section is required.

**Explanation:** `_PLACEHOLDER` is compiled once. `Placeholder` captures an editable half-open span. `ParsedSnippet` groups the output. `parse_snippet()` walks marker matches, preserves literal text, appends the default, and sorts fields by their numeric navigation order. This is pure Python and should be tested before GUI integration.

**Verify:** Run `python -c "from code_intelligence.snippet_parser import parse_snippet; print(parse_snippet('[${1:label}](${2:url})').text)"`.  
**Expected:** Prints `[label](url)`.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the parser returns literal markers, check that `_PLACEHOLDER` is exactly the regular expression shown and the code was copied into the correct package.

#### Code walkthrough: `parse_snippet()` line by line

The parser's four local variables each have a different responsibility: `chunks` accumulates literal text and default values; `placeholders` collects editable spans; `rendered_length` tracks the length of the *rendered* Python string; and `source_end` identifies where the previous marker ended in the input.

On each `_PLACEHOLDER.finditer(source)` match, `literal = source[source_end:match.start()]` extracts text *between* markers, and `match.group(2)` extracts the default. The parser appends both to `chunks`. It records the start just after the literal and the end just after the default. The placeholder number comes from `match.group(1)`, converted to `int`. Finally, `source_end = match.end()` advances past the current marker.

After the loop, `chunks.append(source[source_end:])` preserves trailing text. Sorting by `(item.number == 0, item.number, item.start)` means fields `1`, `2`, and `3` are visited first, while field `0` comes last. `ParsedSnippet` then contains **plain insertion text** and an immutable tuple of field positions.

For `[${1:label}](${2:url})`, the text is `[label](url)` and the spans are `(1,1,6)` and `(2,8,11)`. Those offsets are Python character indices. A non-ASCII character changes the byte offsets used by Scintilla but not those parser character indices.

**Failure to recognize:** Literal `${name}` and nested braces inside a default do not belong to the restricted source grammar. The parser does not implement the entire snippet syntax of other editors.

## LESSON 04: Coordinate systems and the QScintilla snippet controller

**Theory:** Python string indices count Unicode code points, but Scintilla positions are UTF-8 byte offsets. For example, the character `ä` counts as one Python character and two UTF-8 bytes; `😀` counts as one Python character and four bytes. A raw Python slice offset cannot be passed directly to Scintilla for non-ASCII text.

**Mental model of a session:**

1. Parse the snippet before touching the editor.
2. Save the current caret/selection starting byte position using `SCI_GETANCHOR` and `SCI_GETCURRENTPOS`.
3. Replace the selection in one grouped undo action.
4. Convert every character span into a byte span relative to the insertion point.
5. Select the first numbered field.
6. On edits, update byte spans using `SCN_MODIFIED` position and length.
7. On Tab/Shift+Tab, navigate the stored fields; Escape cancels without removing inserted text.

**Important interaction:** Scintilla's `SCN_MODIFIED` uses flags for insert and delete notifications. The guide uses `(kind & 3)` and `(kind & 2)` to distinguish them, so the controller only responds to relevant text mutations. Out-of-field changes cancel navigation rather than risk selecting the wrong text.

**Trade-off:** A controller holding absolute byte positions is fast and avoids repeatedly reparsing a document, but makes event ordering, undo/redo and overlapping edits important regression cases. The implementation here follows the uploaded Topic 08 logic and these caveats are explicitly tested later.

### IMPLEMENTATION STEP 08.03 — Create the complete snippet controller

**Operation:** CREATE  
**File:** `code_intelligence/snippet_controller.py`  
**Where:** From the MyCodeEditor repository root, create `code_intelligence/snippet_controller.py` inside the existing `code_intelligence/` directory.  
**Why:** Connect parser output to a real QScintilla editor and manage navigation state.

**Directory placement:**

```text
MyCodeEditor/
└── code_intelligence/
    └── snippet_controller.py  # CREATE
```

**BEFORE (inspected source):** This file does not exist on the inspected `main` branch. Do not overwrite an unrelated file with the same name if your checkout has advanced.

**CODE TO ADD (entire file, first line to last):**

```python
"""Maintain snippet fields in absolute UTF-8 byte coordinates."""
from __future__ import annotations
from typing import Any
from PyQt5.QtCore import QObject
from code_intelligence.snippet_parser import Placeholder, parse_snippet


class SnippetController(QObject):
    """Navigate supported fields and cancel on edits outside the active field."""

    def __init__(self, editor: Any) -> None:
        """Observe modification positions rather than guessing from total text length."""
        super().__init__(editor)
        self.editor = editor
        self.spans = []
        self.index = -1
        self.inserting = False
        editor.SCN_MODIFIED.connect(self._modified)

    @property
    def active(self) -> Any:
        """Return whether a field is currently available for Tab navigation."""
        return 0 <= self.index < len(self.spans)

    def cancel(self) -> None:
        """Forget navigation ranges while retaining all inserted text."""
        self.spans = []
        self.index = -1

    def insert(self, source: Any) -> None:
        """Replace the selection once and convert character fields to byte ranges."""
        if self.editor.isReadOnly():
            return
        parsed = parse_snippet(source)
        editor = self.editor
        start = min(editor.SendScintilla(editor.SCI_GETANCHOR), editor.SendScintilla(editor.SCI_GETCURRENTPOS))
        self.cancel()
        self.inserting = True
        editor.beginUndoAction()
        try:
            editor.replaceSelectedText(parsed.text)
        finally:
            editor.endUndoAction()
            self.inserting = False
        self.spans = [Placeholder(field.number, start + len(parsed.text[:field.start].encode("utf-8")),
                                  start + len(parsed.text[:field.end].encode("utf-8")))
                      for field in parsed.placeholders]
        self.index = 0 if self.spans else -1
        self._select_active()

    def _modified(self, position: Any, kind: Any, text: Any, length: Any, *unused: Any) -> None:
        """Update fields by actual edit position; reject edits outside the active field."""
        if self.inserting or not self.active or not (kind & 3):
            return
        field = self.spans[self.index]
        deleted = length if kind & 2 else 0
        if position < field.start or position + deleted > field.end:
            self.cancel()
            return
        delta = -length if kind & 2 else length
        old_end = field.end
        self.spans[self.index] = Placeholder(field.number, field.start, field.end + delta)
        # Numeric navigation order is not spatial order: compare byte positions.
        for index, other in enumerate(self.spans):
            if index != self.index and other.start >= old_end:
                self.spans[index] = Placeholder(other.number, other.start + delta, other.end + delta)

    def handle_tab(self, backwards: bool=False) -> bool:
        """Move to the previous/next field, or finish after the final field."""
        if not self.active:
            return False
        self.index += -1 if backwards else 1
        if not self.active:
            self.cancel()
        else:
            self._select_active()
        return True

    def _select_active(self) -> None:
        """Select the active byte span through QScintilla's Unicode-aware conversion."""
        if self.active:
            field = self.spans[self.index]
            self.editor.setSelection(*self.editor.lineIndexFromPosition(field.start),
                                     *self.editor.lineIndexFromPosition(field.end))
```

**AFTER:** The complete and exact contents of `code_intelligence/snippet_controller.py` are the code block immediately above. No additional code from another section is required.

**Explanation:** `SnippetController(QObject)` is parented to each editor widget. `insert()` wraps the text replacement in a single undo action, converts character offsets using `.encode("utf-8")`, then calls `_select_active()`. `_modified()` updates ranges for supported edits. `handle_tab()` consumes Tab only while a snippet session is active. `cancel()` clears navigation state, not document content. `lineIndexFromPosition()` translates byte positions back into the `(line, index)` format accepted by `setSelection()`.

**Verify:** Run `python -m compileall -q code_intelligence/snippet_catalog.py code_intelligence/snippet_parser.py code_intelligence/snippet_controller.py`.  
**Expected:** No output if the files parse. GUI insertion requires installing PyQt5 and QScintilla and completing subsequent steps.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** `SnippetController` imports PyQt5. If PyQt5 is unavailable, use the same interpreter/venv in which MyCodeEditor runs.

#### Code walkthrough: `SnippetController`

**Constructor:** `super().__init__(editor)` gives the controller a Qt parent that owns its lifetime. `spans` is a list of absolute UTF-8 byte ranges, `index` identifies the currently selected field, and `inserting` prevents initial insertion notifications from being mistaken for subsequent user edits. `editor.SCN_MODIFIED.connect(self._modified)` subscribes to editor modification events.

**`active` and `cancel()`:** A snippet session is active only when `0 <= index < len(spans)`. Cancelling clears that navigation state. It deliberately leaves the inserted document text untouched.

**`insert(source)`:** The read-only guard prevents editing an unwritable buffer. The parser runs before any mutation. `SCI_GETANCHOR` and `SCI_GETCURRENTPOS` obtain the current selection's absolute byte positions; taking `min()` identifies the replacement start regardless of selection direction. `beginUndoAction()` and `endUndoAction()` group the text replacement. For each field, `len(parsed.text[:field.start].encode("utf-8"))` translates a character offset into a byte count, which is added to the absolute insertion start. The controller then selects its first field.

**`_modified(...)`:** Only relevant insert/delete notifications are processed while a session is active. Changes outside the active range cancel navigation; changes within it adjust its length and move later ranges by the same byte delta. Notice that later ranges are identified by their *byte positions*, not the placeholder's numerical navigation order.

**`handle_tab(backwards=False)` and `_select_active()`:** Tab advances the field index, Shift+Tab goes backward, and reaching the end cancels the session. `lineIndexFromPosition()` converts absolute Scintilla byte positions into the `(line, index)` coordinates required by `setSelection()`.

This division of labor matters: the parser doesn't import Qt, and the controller doesn't need to know whether the inserted snippet originated in Python or Markdown.

### Lesson 04 knowledge checkpoint

Predict what happens if `${2:url}` occurs before `${1:label}` in the source. The rendered text follows the source order, but placeholder navigation follows field number (`1`, then `2`, then `0`). Explain why these orders can differ.

---

## LESSON 05: Integrate snippets into MarkdownEditor

**Existing architecture:** `MarkdownEditor` subclasses `QsciScintilla`. Its constructor configures indentation, lexer, margins and wrapping; `keyPressEvent()` currently handles Ctrl+Space completion; `shutdown()` sets `_shutting_down`. We will add only the required controller import, constructor ownership, keyboard handling and cancellation. No unrelated styling or lexer changes.

### IMPLEMENTATION STEP 08.04 — Import the snippet controller into the Markdown editor

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** At module scope, immediately BEFORE `from markdown_editor.markdowncustomlexer import MarkdownCustomLexer`.  
**Why:** This import makes the `SnippetController` name available when the widget constructor executes. It does not instantiate a controller or change the editor yet.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
from PyQt5.QtGui import QColor, QKeyEvent

from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
 

class MarkdownEditor(QsciScintilla):
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
from code_intelligence.snippet_controller import SnippetController
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
from PyQt5.QtGui import QColor, QKeyEvent

from code_intelligence.snippet_controller import SnippetController
from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
 

class MarkdownEditor(QsciScintilla):
```

**Explanation:** This import makes the `SnippetController` name available when the widget constructor executes. It does not instantiate a controller or change the editor yet.

**Verify:** Run `python -m compileall -q markdown_editor/markdowneditor.py`.  
**Expected:** The source parses without errors.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.05 — Instantiate a controller for each Markdown editor

**Operation:** INSERT  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Inside `MarkdownEditor.__init__()`, immediately AFTER `self.setWrapMode(QsciScintilla.WrapNone)` and BEFORE `_apply_theme_editor_style()`.  
**Why:** Every Markdown tab owns an independent controller. Passing `self` as the QObject parent binds the controller lifetime to the editor. This code must be inside the constructor (8 spaces indentation), not at class scope.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
        self.setMarginWidth(0, "000")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setWrapMode(QsciScintilla.WrapNone)

    def _apply_theme_editor_style(self):
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
        self.snippets = SnippetController(self)
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
        self.setMarginWidth(0, "000")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setWrapMode(QsciScintilla.WrapNone)
        self.snippets = SnippetController(self)

    def _apply_theme_editor_style(self):
```

**Explanation:** Every Markdown tab owns an independent controller. Passing `self` as the QObject parent binds the controller lifetime to the editor. This code must be inside the constructor (8 spaces indentation), not at class scope.

**Verify:** Run `python -m compileall -q markdown_editor/markdowneditor.py`.  
**Expected:** The source parses; actual widget construction is verified after the whole chapter is wired.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.06 — Replace the complete Markdown keyboard handler

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Inside class `MarkdownEditor`, replace ONLY its existing `keyPressEvent` definition and the immediately preceding comment.  
**Why:** `Tab` and `Backtab` are intercepted only when the controller reports an active field; otherwise normal editing reaches `super().keyPressEvent(event)`. `Escape` cancels an active session. Ctrl+Space retains the original completion path. The method is replaced in full because its event priority is crucial.

**BEFORE / OLD (exact original code to replace):**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))

    # No need to assign any function to handle key press, this overloads the function from base class
    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.modifiers() == Qt.KeyboardModifier.ControlModifier and e.key() == Qt.Key.Key_Space:
            self.autoCompleteFromAll()
        else:
            return super().keyPressEvent(e)
            
    def setTextSafely(self, text:str):
```

**CODE TO REPLACE WITH (copy the complete replacement below):**

```python
    # No need to assign any function to handle key press, this overloads the function from base class
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Consume active snippet navigation keys, then preserve existing completion and editing behavior."""
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            return
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Space:
            self.autoCompleteFromAll()
        else:
            return super().keyPressEvent(event)
```

**AFTER (resulting code with original surrounding lines):**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))

    # No need to assign any function to handle key press, this overloads the function from base class
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Consume active snippet navigation keys, then preserve existing completion and editing behavior."""
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            return
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Space:
            self.autoCompleteFromAll()
        else:
            return super().keyPressEvent(event)
            
    def setTextSafely(self, text:str):
```

**Explanation:** `Tab` and `Backtab` are intercepted only when the controller reports an active field; otherwise normal editing reaches `super().keyPressEvent(event)`. `Escape` cancels an active session. Ctrl+Space retains the original completion path. The method is replaced in full because its event priority is crucial.

**Verify:** After all main-window steps, type in a Markdown tab and press Tab outside a snippet, then insert a snippet and press Tab inside it.  
**Expected:** Ordinary Tab retains previous behavior; inside a snippet Tab advances fields and Ctrl+Space still requests completion.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the exact OLD code is absent, stop and reconcile your current version instead of force-pasting.

### IMPLEMENTATION STEP 08.07 — Cancel snippet state during Markdown editor shutdown

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** At the very end of class `MarkdownEditor`, replace its existing `shutdown()` method.  
**Why:** Qt may retain queued events briefly while a widget is closing. Cancelling navigation avoids future key handling relying on spans that belong to a closed tab. The original `_shutting_down` flag is preserved.

**BEFORE / OLD (exact original code to replace):**

```python
    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit(self)
        
    def shutdown(self):
        self._shutting_down = True
```

**CODE TO REPLACE WITH (copy the complete replacement below):**

```python
    def shutdown(self) -> None:
        """Cancel snippet navigation before shutting down this widget."""
        self.snippets.cancel()
        self._shutting_down = True
```

**AFTER (resulting code with original surrounding lines):**

```python
    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit(self)
        
    def shutdown(self) -> None:
        """Cancel snippet navigation before shutting down this widget."""
        self.snippets.cancel()
        self._shutting_down = True
```

**Explanation:** Qt may retain queued events briefly while a widget is closing. Cancelling navigation avoids future key handling relying on spans that belong to a closed tab. The original `_shutting_down` flag is preserved.

**Verify:** After the menu is integrated, open a Markdown tab, insert a snippet, and close the tab.  
**Expected:** No exception or stale snippet selection appears.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the exact OLD code is absent, stop and reconcile your current version instead of force-pasting.

#### Markdown editor integration walkthrough

The import introduces the `SnippetController` name; the constructor line creates **one independent controller per Markdown tab**. The revised `keyPressEvent()` checks active-snippet navigation first, then preserves the existing Ctrl+Space behavior and passes ordinary keys to `QsciScintilla`. `shutdown()` cancels navigation before marking the widget as closing. The controller must be initialized inside `__init__`, not as a class attribute, or several editor tabs could accidentally share a single editing session.

## LESSON 06: Integrate snippets into PythonEditor

**Existing architecture:** `PythonEditor` already has autocomplete, a Ruff language-server connection, a signature-help timer, Python indentation, and custom keyboard handling. The new snippet checks belong *at the start* of `keyPressEvent()`, so they are applied only when a snippet session is active and do not overwrite the later behaviors. We will not rewrite the full constructor, only insert one line near the end of its editor setup.

### IMPLEMENTATION STEP 08.08 — Import the controller in PythonEditor

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** At module scope, immediately AFTER `from code_intelligence.signature_helper import SignatureHelper`.  
**Why:** The Python editor imports its own instance of the shared controller type. There is no global snippet session; each tab handles its own placeholders.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
from code_intelligence.signature_helper import SignatureHelper
from python_editor.custompythonlexer import PyCustomLexer
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
from code_intelligence.snippet_controller import SnippetController
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
from code_intelligence.signature_helper import SignatureHelper
from code_intelligence.snippet_controller import SnippetController
from python_editor.custompythonlexer import PyCustomLexer
```

**Explanation:** The Python editor imports its own instance of the shared controller type. There is no global snippet session; each tab handles its own placeholders.

**Verify:** Run `python -m compileall -q python_editor/pythoneditor.py`.  
**Expected:** No syntax errors.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.09 — Create one snippet controller in PythonEditor.__init__

**Operation:** INSERT  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside `PythonEditor.__init__()`, immediately AFTER the final `_apply_theme_editor_style()` conditional and BEFORE `self.references_finder = ReferencesFinder()`.  
**Why:** Instantiating after the lexer and margins are set keeps the constructor initialization order intact. The code remains inside `__init__()` at 8-space indentation and before references infrastructure is attached.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
        if getattr(self, "py_lexer", None) is not None:
            self._apply_theme_editor_style()

        self.references_finder = ReferencesFinder()
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
        self.snippets = SnippetController(self)
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
        if getattr(self, "py_lexer", None) is not None:
            self._apply_theme_editor_style()

        self.snippets = SnippetController(self)

        self.references_finder = ReferencesFinder()
```

**Explanation:** Instantiating after the lexer and margins are set keeps the constructor initialization order intact. The code remains inside `__init__()` at 8-space indentation and before references infrastructure is attached.

**Verify:** Run `python -m compileall -q python_editor/pythoneditor.py`.  
**Expected:** The Python file parses; widget behavior is checked after menu wiring.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.10 — Replace the complete Python keyboard handler

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside class `PythonEditor`, replace the ENTIRE existing `keyPressEvent(self, event)` method (and only that method), located between `_has_callable_before_parenthesis` and `_dismiss_signature`.  
**Why:** The first three checks handle active snippet navigation; all original behaviors for `F12`, Ctrl+Space completion, Ctrl+X selection, Enter acceptance, Python indentation and signature-help scheduling are retained. The replacement fixes only the original method body indentation and adds the snippet checks shown in Topic 08. Key order is deliberate: a snippet-active Tab goes to the next field before any ordinary Tab behavior.

**BEFORE / OLD (exact original code to replace):**

```python
        previous = text[match.start() - 1]
        return not (previous.isalnum() or previous in "_.")

    def keyPressEvent(self, event: QKeyEvent) -> None:
            """Handle editor shortcuts, indentation, and signature scheduling."""
            # Do this before early returns for completion acceptance/indentation.
            if self.is_python_file and event.key() in (
                    Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
                self._dismiss_signature()

            if event.key() == Qt.Key.Key_F12:
                self.goto_definition()
                return

            if (
                    event.modifiers() == Qt.KeyboardModifier.ControlModifier
                    and event.key() == Qt.Key.Key_Space
                    and self.is_python_file
            ):
                line, column = self.getCursorPosition()
                self._manual_completion_generation = self.auto_completer.get_completions(
                    line + 1,
                    column,
                    self.text(),
                )
                return

            if (
                    event.modifiers() == Qt.KeyboardModifier.ControlModifier
                    and event.key() == Qt.Key.Key_X
                    and not self.hasSelectedText()
            ):
                line, _column = self.getCursorPosition()
                self.setSelection(line, 0, line, self.lineLength(line))
                self.cut()
                return

            if (
                    event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                    and self.SendScintilla(SCI_AUTOCACTIVE)
            ):
                return super().keyPressEvent(event)

            if (
                    self.is_python_file
                    and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                    and event.modifiers() == Qt.KeyboardModifier.NoModifier
                    and not self.hasSelectedText()
            ):
                self._handle_python_return()
                return

            if event.text() == "(" and self.is_python_file and not self._shutting_down:
                line, column = self.getCursorPosition()
                before = self.text(line)[:column]
                if self._has_callable_before_parenthesis(before):
                    # Let the base handler insert '(' first. The delayed lookup then
                    # sees the cursor/source state Jedi expects.
                    self._signature_timer.start()

            return super().keyPressEvent(event)

    def _dismiss_signature(self):
```

**CODE TO REPLACE WITH (copy the complete replacement below):**

```python
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Handle editor shortcuts, indentation, and signature scheduling."""
        # Do this before early returns for completion acceptance/indentation.
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            return
        if self.is_python_file and event.key() in (
                Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self._dismiss_signature()

        if event.key() == Qt.Key.Key_F12:
            self.goto_definition()
            return

        if (
                event.modifiers() == Qt.KeyboardModifier.ControlModifier
                and event.key() == Qt.Key.Key_Space
                and self.is_python_file
        ):
            line, column = self.getCursorPosition()
            self._manual_completion_generation = self.auto_completer.get_completions(
                line + 1,
                column,
                self.text(),
            )
            return

        if (
                event.modifiers() == Qt.KeyboardModifier.ControlModifier
                and event.key() == Qt.Key.Key_X
                and not self.hasSelectedText()
        ):
            line, _column = self.getCursorPosition()
            self.setSelection(line, 0, line, self.lineLength(line))
            self.cut()
            return

        if (
                event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and self.SendScintilla(SCI_AUTOCACTIVE)
        ):
            return super().keyPressEvent(event)

        if (
                self.is_python_file
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() == Qt.KeyboardModifier.NoModifier
                and not self.hasSelectedText()
        ):
            self._handle_python_return()
            return

        if event.text() == "(" and self.is_python_file and not self._shutting_down:
            line, column = self.getCursorPosition()
            before = self.text(line)[:column]
            if self._has_callable_before_parenthesis(before):
                # Let the base handler insert '(' first. The delayed lookup then
                # sees the cursor/source state Jedi expects.
                self._signature_timer.start()

        return super().keyPressEvent(event)
```

**AFTER (resulting code with original surrounding lines):**

```python
        previous = text[match.start() - 1]
        return not (previous.isalnum() or previous in "_.")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Handle editor shortcuts, indentation, and signature scheduling."""
        # Do this before early returns for completion acceptance/indentation.
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            return
        if self.is_python_file and event.key() in (
                Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self._dismiss_signature()

        if event.key() == Qt.Key.Key_F12:
            self.goto_definition()
            return

        if (
                event.modifiers() == Qt.KeyboardModifier.ControlModifier
                and event.key() == Qt.Key.Key_Space
                and self.is_python_file
        ):
            line, column = self.getCursorPosition()
            self._manual_completion_generation = self.auto_completer.get_completions(
                line + 1,
                column,
                self.text(),
            )
            return

        if (
                event.modifiers() == Qt.KeyboardModifier.ControlModifier
                and event.key() == Qt.Key.Key_X
                and not self.hasSelectedText()
        ):
            line, _column = self.getCursorPosition()
            self.setSelection(line, 0, line, self.lineLength(line))
            self.cut()
            return

        if (
                event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and self.SendScintilla(SCI_AUTOCACTIVE)
        ):
            return super().keyPressEvent(event)

        if (
                self.is_python_file
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() == Qt.KeyboardModifier.NoModifier
                and not self.hasSelectedText()
        ):
            self._handle_python_return()
            return

        if event.text() == "(" and self.is_python_file and not self._shutting_down:
            line, column = self.getCursorPosition()
            before = self.text(line)[:column]
            if self._has_callable_before_parenthesis(before):
                # Let the base handler insert '(' first. The delayed lookup then
                # sees the cursor/source state Jedi expects.
                self._signature_timer.start()

        return super().keyPressEvent(event)

    def _dismiss_signature(self):
```

**Explanation:** The first three checks handle active snippet navigation; all original behaviors for `F12`, Ctrl+Space completion, Ctrl+X selection, Enter acceptance, Python indentation and signature-help scheduling are retained. The replacement fixes only the original method body indentation and adds the snippet checks shown in Topic 08. Key order is deliberate: a snippet-active Tab goes to the next field before any ordinary Tab behavior.

**Verify:** After full integration, check snippet Tab/Backtab/Escape, then check Ctrl+Space, Enter indentation, and F12 navigation in a Python tab.  
**Expected:** Only snippet-active Tab/Backtab/Escape are consumed; the existing Python key behavior remains functional.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If `self.snippets` is missing, Step 08.09 was not inserted inside the constructor or you are running an older PythonEditor class.

### IMPLEMENTATION STEP 08.11 — Cancel snippets before Python editor shutdown

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** Inside `PythonEditor.shutdown`, replace ONLY the first method lines shown below; keep the rest of shutdown (worker retirement and `shutdown_complete`) untouched.  
**Why:** `self.snippets.cancel()` clears placeholder state before the existing early-return and worker shutdown logic. Nothing about Ruff/Jedi or worker ownership is changed.

**BEFORE / OLD (exact original code to replace):**

```python
        return [getattr(self, name) for name in names if hasattr(self, name)]

    def shutdown(self):
        """Stop producing results annd emit when all workers naturally finish."""
        if self._shutting_down:
            return
        self._shutting_down = True
```

**CODE TO REPLACE WITH (copy the complete replacement below):**

```python
    def shutdown(self) -> None:
        """Stop producing results annd emit when all workers naturally finish."""
        self.snippets.cancel()
        if self._shutting_down:
            return
```

**AFTER (resulting code with original surrounding lines):**

```python
        return [getattr(self, name) for name in names if hasattr(self, name)]

    def shutdown(self) -> None:
        """Stop producing results annd emit when all workers naturally finish."""
        self.snippets.cancel()
        if self._shutting_down:
            return
        self._shutting_down = True
        self._loading_text = True
        self._autocomplete_timer.stop()
```

**Explanation:** `self.snippets.cancel()` clears placeholder state before the existing early-return and worker shutdown logic. Nothing about Ruff/Jedi or worker ownership is changed.

**Verify:** After the window has been wired, insert a Python snippet, close its tab, and reopen another.  
**Expected:** Tab closure completes without stale snippet navigation state.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the exact OLD code is absent, stop and reconcile your current version instead of force-pasting.

#### Python editor integration walkthrough

`PythonEditor.keyPressEvent()` already routes F12, Ctrl+Space completion, Ctrl+X, Enter/Return indentation, autocomplete acceptance and signature help. The snippet checks belong at the start of the handler because a Tab press must navigate placeholders *only when the controller is active*. Otherwise the original handler must continue untouched. The constructor creates the controller after lexer/margin initialization and before references analysis. `shutdown()` cancels snippet state before the existing background-worker retirement logic.

**Regression mindset:** Compare behavior before and after the changes using the same Python sample file. A successful snippet insertion is not sufficient if ordinary indentation or completion acceptance stops working.

## LESSON 07: Connect the application menus and verify the finished feature

**Existing architecture:** `MainWindow` creates editor tabs through `get_editor()`/`new_file()`, switches visible editors via `_on_current_editor_changed()`, and installs the command palette during startup. Topic 08 adds a language-sensitive Snippets menu without creating a competing tab or editor-management system.

**Why put methods before the installer call?** Python makes all class methods available after class creation, but teaching them first ensures every referenced name has been shown and makes it easier to debug a missing method.

**Qt signal pitfall:** In a menu-building loop, writing `lambda: self._insert_snippet(snippet)` would capture the final loop variable. The guide intentionally uses `lambda checked=False, item=snippet: ...` to bind the correct snippet to each action.

**Template behavior:** `new=True` temporarily selects the language for the new unsaved tab, then restores the old `python_editor_active` flag. It uses the existing `new_file` path instead of creating a second document ownership mechanism.

### IMPLEMENTATION STEP 08.12 — Import the snippet catalog in MainWindow

**Operation:** INSERT  
**File:** `main.py`  
**Where:** At the top-level import block, insert immediately AFTER `from code_intelligence.document_state import DirtyViews, DocumentStateStore`.  
**Why:** `MainWindow` needs the catalog to create its menu actions. The existing `Any` import and both editor classes are already available, so do not add duplicates or reorder unrelated imports.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
from code_intelligence.command_palette import CommandPaletteDialog
from code_intelligence.command_registry import CommandRegistry
from code_intelligence.document_state import DirtyViews, DocumentStateStore
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
from code_intelligence.snippet_catalog import SnippetCatalog
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
from code_intelligence.command_palette import CommandPaletteDialog
from code_intelligence.command_registry import CommandRegistry
from code_intelligence.document_state import DirtyViews, DocumentStateStore
from code_intelligence.snippet_catalog import SnippetCatalog
```

**Explanation:** `MainWindow` needs the catalog to create its menu actions. The existing `Any` import and both editor classes are already available, so do not add duplicates or reorder unrelated imports.

**Verify:** Run `python -m compileall -q main.py`.  
**Expected:** No Python syntax errors.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.13 — Add all three complete MainWindow snippet methods

**Operation:** INSERT  
**File:** `main.py`  
**Where:** At the end of the `MainWindow` class, immediately BEFORE the top-level `def main() -> int:` entrypoint, AFTER the existing `_resolve_external()` method returns `False`. The three methods must have FOUR spaces of class-method indentation.  
**Why:** `_install_snippets()` creates the catalog, Insert Snippet and New From Template submenus, and binds each Qt action. `_insert_snippet()` uses the active tab or creates a language-correct untitled tab; it delegates actual insertion to `editor.snippets.insert()`. `_update_snippet_actions()` disables insertion commands when the current editor is absent, read-only, or the wrong language. All methods are included here in full.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
                owner = document.analysis_owner
                if isinstance(owner, PythonEditor) and owner.ruff_lsp:
                    owner.ruff_lsp.sync_from_editor()
            return False
            
    
    
def main() -> int:
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
    def _install_snippets(self) -> None:
        """Expose language-aware snippet insertion and new-document templates."""
        self.snippet_catalog = SnippetCatalog()
        self.snippet_actions = []
        menu = self.menuBar().addMenu("Snippets")
        insert_menu = menu.addMenu("Insert Snippet")
        template_menu = menu.addMenu("New From Template")
        for snippet in self.snippet_catalog.all():
            action = insert_menu.addAction(snippet.title)
            action.setObjectName("snippet." + snippet.identifier)
            # Bind the current item now; a bare loop variable would use the last item.
            action.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item))
            self.snippet_actions.append((action, snippet))
            template = template_menu.addAction(snippet.title)
            template.setObjectName("template." + snippet.identifier)
            template.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item, new=True))
        self._update_snippet_actions(self.current_editor())

    def _insert_snippet(self, snippet: Any, new: bool=False) -> None:
        """Insert into the active editor or create an unsaved template of the right type."""
        if new:
            previous = self.python_editor_active
            self.python_editor_active = "python" in snippet.languages
            try:
                editor = self.new_file()
            finally:
                self.python_editor_active = previous
        else:
            editor = self.current_editor()
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        if editor is not None and language in snippet.languages:
            editor.snippets.insert(snippet.body)

    def _update_snippet_actions(self, editor: Any) -> None:
        """Update language-specific command enablement for the selected view."""
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        for action, snippet in self.snippet_actions:
            action.setEnabled(editor is not None and not editor.isReadOnly() and language in snippet.languages)
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
                owner = document.analysis_owner
                if isinstance(owner, PythonEditor) and owner.ruff_lsp:
                    owner.ruff_lsp.sync_from_editor()
            return False

    def _install_snippets(self) -> None:
        """Expose language-aware snippet insertion and new-document templates."""
        self.snippet_catalog = SnippetCatalog()
        self.snippet_actions = []
        menu = self.menuBar().addMenu("Snippets")
        insert_menu = menu.addMenu("Insert Snippet")
        template_menu = menu.addMenu("New From Template")
        for snippet in self.snippet_catalog.all():
            action = insert_menu.addAction(snippet.title)
            action.setObjectName("snippet." + snippet.identifier)
            # Bind the current item now; a bare loop variable would use the last item.
            action.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item))
            self.snippet_actions.append((action, snippet))
            template = template_menu.addAction(snippet.title)
            template.setObjectName("template." + snippet.identifier)
            template.triggered.connect(lambda checked=False, item=snippet: self._insert_snippet(item, new=True))
        self._update_snippet_actions(self.current_editor())

    def _insert_snippet(self, snippet: Any, new: bool=False) -> None:
        """Insert into the active editor or create an unsaved template of the right type."""
        if new:
            previous = self.python_editor_active
            self.python_editor_active = "python" in snippet.languages
            try:
                editor = self.new_file()
            finally:
                self.python_editor_active = previous
        else:
            editor = self.current_editor()
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        if editor is not None and language in snippet.languages:
            editor.snippets.insert(snippet.body)

    def _update_snippet_actions(self, editor: Any) -> None:
        """Update language-specific command enablement for the selected view."""
        language = "python" if isinstance(editor, PythonEditor) else "markdown"
        for action, snippet in self.snippet_actions:
            action.setEnabled(editor is not None and not editor.isReadOnly() and language in snippet.languages)


def main() -> int:
```

**Explanation:** `_install_snippets()` creates the catalog, Insert Snippet and New From Template submenus, and binds each Qt action. `_insert_snippet()` uses the active tab or creates a language-correct untitled tab; it delegates actual insertion to `editor.snippets.insert()`. `_update_snippet_actions()` disables insertion commands when the current editor is absent, read-only, or the wrong language. All methods are included here in full.

**Verify:** After completing the wiring steps, start `python main.py`; check the Snippets menu and new-document template actions.  
**Expected:** All ten built-in snippets appear, insert actions are language aware, and template actions create unsaved tabs.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If you see `NameError: SnippetCatalog`, Step 08.12 import is missing. If you see `AttributeError: _install_snippets`, check four-space method indentation and avoid nesting it inside `_resolve_external`.

### IMPLEMENTATION STEP 08.14 — Refresh snippet actions when switching tabs

**Operation:** INSERT  
**File:** `main.py`  
**Where:** Inside `MainWindow._on_current_editor_changed`, immediately AFTER its docstring and BEFORE `if editor is None:`.  
**Why:** The callback already runs when the selected editor changes. The `hasattr` check is a startup guard because the snippet menu is installed after the normal UI is created. Inserting here updates only existing actions and preserves outline, status bar and preview behavior.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
    def _on_current_editor_changed(self, editor):
        """Refresh MainWindow state when focus moved between editors."""
        if editor is None:
            self.current_file = None
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
        if hasattr(self, "snippet_actions"):
            self._update_snippet_actions(editor)
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
    def _on_current_editor_changed(self, editor):
        """Refresh MainWindow state when focus moved between editors."""
        if hasattr(self, "snippet_actions"):
            self._update_snippet_actions(editor)
        if editor is None:
            self.current_file = None
```

**Explanation:** The callback already runs when the selected editor changes. The `hasattr` check is a startup guard because the snippet menu is installed after the normal UI is created. Inserting here updates only existing actions and preserves outline, status bar and preview behavior.

**Verify:** After Step 08.15, switch between Python and Markdown tabs and between an editor and no editor.  
**Expected:** Insert Snippet actions enable and disable according to the active tab language.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the original lines differ from BEFORE, stop and compare your checkout before editing.

### IMPLEMENTATION STEP 08.15 — Install the Snippets menu during MainWindow startup

**Operation:** INSERT  
**File:** `main.py`  
**Where:** Inside `MainWindow.__init__()`, immediately AFTER `self._install_command_palette()` and BEFORE `self.outline_empty = EmptyState(...)`. Do not replace the constructor.  
**Why:** `MainWindow.__init__()` calls each `_install_*` feature hook once after `init_ui()`. The new helper was defined in Step 08.13, so this call enables the menu for every launched window. It does not duplicate the menu or modify tab creation logic.

**BEFORE (exact neighboring lines in the inspected repository):**

```python
        self._install_references()
        self._install_problems()
        self._install_command_palette()
        
        self.outline_empty = EmptyState(self.outline_tree, 'No outline entries.\nOpen a document with headings or declarations.')
```

**CODE TO INSERT (copy this entire block at the stated position):**

```python
        self._install_snippets()
```

**AFTER (literal combined source, including unchanged neighbors):**

```python
        self._install_references()
        self._install_problems()
        self._install_command_palette()
        self._install_snippets()
        
        self.outline_empty = EmptyState(self.outline_tree, 'No outline entries.\nOpen a document with headings or declarations.')
```

**Explanation:** `MainWindow.__init__()` calls each `_install_*` feature hook once after `init_ui()`. The new helper was defined in Step 08.13, so this call enables the menu for every launched window. It does not duplicate the menu or modify tab creation logic.

**Verify:** From the project root, run `python main.py` in the active environment.  
**Expected:** An additional Snippets top-level menu appears, without a startup `AttributeError`.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** If the editor starts but shows no Snippets menu, confirm the line is in the live `MainWindow.__init__` and your launch command uses that `main.py`.

### IMPLEMENTATION STEP 08.16 — Align package discovery with the actual source folder

**Operation:** REPLACE  
**File:** `pyproject.toml`  
**Where:** Under `[tool.setuptools.packages.find]`, replace ONLY the include entry `"code_inteligence*",` with `"code_intelligence*",`.  
**Why:** The inspected repository has `code_intelligence/`, while this project metadata still uses the old spelling. This adjustment makes package discovery include the actual code directory and its new snippet modules during packaging. **Repository adaptation, not an instruction found in Topic 08 itself.**

**BEFORE / OLD (exact original code to replace):**

```toml
[tool.setuptools.packages.find]
where = ["."]
include = [
    "code_inteligence*",
    "code_settings*",
```

**CODE TO REPLACE WITH (copy the complete replacement below):**

```toml
    "code_intelligence*",
```

**AFTER (resulting code with original surrounding lines):**

```toml
[tool.setuptools.packages.find]
where = ["."]
include = [
    "code_intelligence*",
    "code_settings*",
```

**Explanation:** The inspected repository has `code_intelligence/`, while this project metadata still uses the old spelling. This adjustment makes package discovery include the actual code directory and its new snippet modules during packaging. **Repository adaptation, not an instruction found in Topic 08 itself.**

**Verify:** Run `python -m compileall -q code_intelligence` for source syntax. For packaging, run `python -m build` only if the project `build` dependency is installed.  
**Expected:** The new modules import from source; the packaging metadata points at the existing directory.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** Do not rename the actual code directory without auditing all imports; this step changes only one include pattern.

### IMPLEMENTATION STEP 08.17 — Create complete isolated parser tests

**Operation:** CREATE  
**File:** `tests/test_snippet_parser.py`  
**Where:** From the MyCodeEditor repository root, create `tests/test_snippet_parser.py` inside the existing `tests/` directory.  
**Why:** Exercise parsing independently from Qt and record repeatable behavior.

**Directory placement:**

```text
MyCodeEditor/
└── tests/
    └── test_snippet_parser.py  # CREATE
```

**BEFORE (inspected source):** This file does not exist on the inspected `main` branch. Do not overwrite an unrelated file with the same name if your checkout has advanced.

**CODE TO ADD (entire file, first line to last):**

```python
"""Pure-Python tests for Topic 08 placeholder parsing."""

import unittest

from code_intelligence.snippet_parser import parse_snippet


class SnippetParserTests(unittest.TestCase):
    def test_markdown_link_renders_and_tracks_ranges(self):
        result = parse_snippet("[${1:label}](${2:url})")
        self.assertEqual(result.text, "[label](url)")
        self.assertEqual(
            [(p.number, p.start, p.end) for p in result.placeholders],
            [(1, 1, 6), (2, 8, 11)],
        )

    def test_fields_follow_numeric_order_not_source_order(self):
        result = parse_snippet("${2:later} ${1:first} ${0:}")
        self.assertEqual(result.text, "later first ")
        self.assertEqual([p.number for p in result.placeholders], [1, 2, 0])

    def test_literal_text_is_preserved(self):
        result = parse_snippet("plain text")
        self.assertEqual(result.text, "plain text")
        self.assertEqual(result.placeholders, ())

    def test_zero_field_is_last(self):
        result = parse_snippet("${1:name} ${0:pass}")
        self.assertEqual(result.text, "name pass")
        self.assertEqual([p.number for p in result.placeholders], [1, 0])

    def test_unicode_character_positions_before_utf8_conversion(self):
        result = parse_snippet("é ${1:😀}")
        self.assertEqual(result.text, "é 😀")
        self.assertEqual(result.placeholders[0].start, 2)
        self.assertEqual(result.placeholders[0].end, 3)


if __name__ == "__main__":
    unittest.main()
```

**AFTER:** The complete and exact contents of `tests/test_snippet_parser.py` are the code block immediately above. No additional code from another section is required.

**Explanation:** `unittest.TestCase` groups test methods. Each test runs a concrete input through `parse_snippet()` and checks the resulting text or field ranges. The Unicode test explicitly verifies that parsing is in character space; byte conversion is the controller’s responsibility. This file is an **added verification aid**, not a module specified by the uploaded Topic 08 chapter.

**Verify:** Run `python -m unittest discover -s tests -p "test_snippet_parser.py" -v` from the MyCodeEditor project root.  
**Expected:** Five tests pass on a correct implementation. A failure shows which behavior deviated from the source grammar.  
**Actual:** Not run against the user's Windows checkout.  
**Common failure:** Use the repository root as your working directory so `code_intelligence` is importable.

---

## Expected behavior and debugging: complete acceptance walkthrough

### Manual UI verification (do this after all steps)

1. Start from a configured environment: `python main.py` from the repository root.
2. Open a **Markdown** tab. Choose **Snippets → Insert Snippet → Markdown: Link**. Expect `[label](url)` inserted, with `label` selected.
3. Press **Tab**. Expect `url` selected. Press **Shift+Tab** to return to `label`. Press **Escape** to stop snippet navigation while keeping inserted text.
4. Insert **Markdown: Table**, **Fenced Code**, **Admonition**, and **Front Matter**; check newlines and placeholder order.
5. Open a **Python** tab. Choose **Snippets → Insert Snippet → Python: Function**. Expect a function skeleton. Tab between `name`, `arguments`, `summary`, and the last `${0:pass}` position.
6. Use **Snippets → New From Template → Python: Class** while a Markdown tab is active. Expect a **new unsaved Python editor**, with the class template inserted. Use Markdown: Image while a Python tab is active; expect a new unsaved Markdown editor.
7. Verify language restrictions: Markdown insertion actions are disabled while Python is active and vice versa. Both template submenus can create an appropriate new tab.
8. Check ordinary editor behavior **outside** a snippet: Tab, Shift+Tab, Ctrl+Space completion, Enter indentation, F12 navigation, Undo, Save and closing tabs.
9. Test Unicode before a snippet (e.g. `ä` or `😀`), replacing a selected range, editing the active field, and typing outside it. Placeholder selections should not move to the wrong bytes; out-of-field edits should cancel navigation.
10. Test reopening/swapping tabs and an external disk reload. Inspect the existing cancellation behavior in `MainWindow._on_disk_result` and `_resolve_external`, which already calls `view.snippets.cancel()` where applicable. Those earlier code paths should remain unchanged.

### Console checks

```bash
python -m compileall -q code_intelligence/snippet_catalog.py code_intelligence/snippet_parser.py code_intelligence/snippet_controller.py markdown_editor/markdowneditor.py python_editor/pythoneditor.py main.py
python -m unittest discover -s tests -p "test_snippet_parser.py" -v
python main.py
```

`compileall` checks syntax, **not** GUI interaction. The unit tests check parsing, **not** Scintilla event coordinates. GUI checks require running the application on a configured desktop, which was not possible in this environment. Do not call Topic 08 fully tested until those checks pass.

### Limitations inherited from the uploaded Topic 08 design

- Snippet grammar supports only `${number:default}`; nested expressions, mirrored placeholders and escaping are not implemented.
- The controller listens to `SCN_MODIFIED`; Qt signal argument behavior, undo/redo and replacement boundaries need tests with the installed PyQt5/QScintilla versions.
- The original guide handles Tab/Shift+Tab before the normal completion/indentation handling. Verify that Tab acceptance in a live autocomplete popup behaves as desired while a snippet session is active.
- Placeholder session state belongs to an **editor view**. When the application shares a document across multiple split views, test that editing through another view either invalidates or safely updates the active session. The uploaded Topic 08 code doesn't promise a cross-view synchronization policy.
- Editing an active field adjusts later ranges; complex same-offset, deletion boundary and undo scenarios require additional integration tests. Do not interpret syntax-check success as proof these interactions are correct.

---

## Practice exercises

### Beginner — Add one Markdown snippet

**Objective:** Add a new Markdown snippet `Markdown: Quote` in `SnippetCatalog.__init__()` that inserts `> ${1:quote text}`. **Constraint:** Preserve tuple entries and the existing language filtering. **Hint:** Copy the shape of `markdown.admonition` and use a new unique identifier. **Success:** The Snippets menu displays the new action in Markdown mode and selecting it highlights `quote text`.

### Intermediate — Test placeholder order

**Objective:** Write a new parser test using `${3:third} ${1:first} ${2:second} ${0:}`. **Constraint:** Predict resulting text and placeholder order before execution. **Hint:** Inspect the sort key `(item.number == 0, item.number, item.start)`. **Success:** Your predicted `[1, 2, 3, 0]` order matches the `ParsedSnippet` result and the test passes.

### Challenge — Investigate stale spans during undo

**Objective:** Create a disposable Python or Markdown tab, insert a snippet, modify a field, undo, and observe navigation. **Constraint:** Do not change production files during investigation. **Hint:** Trace `SCN_MODIFIED` flags, positions and span updates, then compare against the editor's buffer state. **Success:** Document a reproducible observed result and propose a test that catches incorrect selection offsets. Do not claim a fix without demonstrating it.

**Hints are separated from solutions:** Exercises above provide hints but not full final answers. Try each exercise before requesting a worked solution.

## Knowledge check

1. Why are snippets defined in an immutable catalog instead of directly as hard-coded menu callbacks?
2. What does `@dataclass(frozen=True)` do for `Snippet`, `Placeholder`, and `ParsedSnippet`?
3. What is the difference between a Python character offset and a UTF-8 byte position?
4. Why does `_PLACEHOLDER.finditer(source)` make it possible to preserve text between markers?
5. Why are the Qt menu lambdas written with `item=snippet` default arguments?
6. Why does the controller call `cancel()` before inserting a new snippet and when an edit occurs outside a field?
7. Why do `MarkdownEditor` and `PythonEditor` each get their own controller instance?
8. Which checks can pass without a GUI, and which require manual editor interaction?

## Lesson checkpoint and chapter integration

| State | Truthful status |
|---|---|
| Taught | All Topic 08 concepts and complete source-anchored edits documented in this guide |
| Implemented | Proposed only; no writes to GitHub or the user's PyCharm checkout |
| Verified | Local isolated checks: 5 parser unit tests passed; Python source compilation passed for the three new modules and parser test file. PyQt5/QScintilla GUI integration not verified |
| Learner practiced | Not yet confirmed |
| Still pending | Apply changes on the matching repository version, run tests, and perform GUI/regression checks |

**Executed verification evidence:** In a disposable local folder containing the three new module files and `tests/test_snippet_parser.py`, I ran `python -m compileall -q` and `python -m unittest discover -s tests -p "test_snippet_parser.py" -v`. The five tests passed. `PyQt5` is not installed in this test environment, so importing/running `SnippetController` against a real `QsciScintilla` widget and testing menu behavior remain pending. No tests were run in your Windows environment.

**Chapter completion criteria:** (1) Catalog and parser modules exist; (2) controller is instantiated once per editor; (3) `MainWindow` exposes both submenus; (4) insertion and placeholder navigation behave correctly; (5) existing editing shortcuts still work; (6) parser tests pass; (7) packaging recognizes the actual package; (8) new/closed/swapped tabs do not leave stale session state.

**Next topic:** Topic 09, *Code folding for Python and Markdown*. This guide does not implement or modify it.

---

### Source provenance

- User-provided guide: `MyCodeEditor_63_Topic(3).md`, **Topic 08** section, including full modules, OLD→NEW changes, prerequisites and suggested checks.
- Live repository read through GitHub: `ConfidentCupcake/MyCodeEditor`, `main` at commit `96fbb16fc47ea6d5c3899c33f7c5028a5b4b7ae9`; relevant file anchors listed above.
- Adaptations explicitly indicated: actual package path `code_intelligence/` (vs source guide `code_inteligence/`), targeted packaging include correction, new pure parser test file, and smaller source-anchored edits rather than full constructors.
- No command in this guide edits the user's remote repository. All implementation snippets are instructions for the learner to apply or adapt deliberately.

