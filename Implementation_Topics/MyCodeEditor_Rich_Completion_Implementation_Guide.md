# CHAPTER 01: Rich Python completion, documentation and parameter hints

**A standalone implementation course for MyCodeEditor — 24 November 2026**

This chapter builds the feature shown in your PyCharm screenshot: a scrollable list of suggestions, a documentation panel for the selected suggestion, and parameter help for the call you are writing. The chapter includes the complete installation path, including construction, signal connections, keyboard handling, theme updates, file loading and shutdown. It does not end after creating unused helper files.

These chapter/lesson numbers belong only to this document. They do not renumber your existing Topic 43/47/etc. guides.

## Source baseline and scope

The exact BEFORE blocks were taken from [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor/tree/0ebbd65cfbff77e9521f21b5ac744e13995acb36), branch `main`, commit **`0ebbd65cfbff77e9521f21b5ac744e13995acb36`**. The checked-out validation copy matched that commit. No repository AGENTS.md was present in its file tree; your supplied project instructions were respected.

**Status:** this is an instructional proposal. The edits were applied and tested in an isolated copy, not pushed to your repository or installed in your local Windows checkout. If a BEFORE block differs from your working copy, stop that replacement and reconcile the difference; do not overwrite newer code to force a match. In particular, keep any additional Topic 37 repair lines you already added to `setTextSafely()`.

**Prerequisites:** the inspected repository already contains Jedi, PyQt5, QScintilla, its global Jedi serialization guard, snippets and asynchronous editor shutdown. No new runtime package is required. This chapter does **not** require Topics 47, 43, 44, 48 or 49. It changes neither the lexer nor syntax colours, Ruff diagnostics, spelling checks or Basedpyright.

**Acceptance milestone:** after implementing every step, open a Python tab, type `self.` inside a class method, select a method in the list, read its signature/docstring, accept it, type `(`, and see the inferred parameters with the current one emphasized. Close the tab during a lookup without destroying a running QThread.

| What you will see | Exact behavior implemented here |
| --- | --- |
| Automatic suggestions | After `.` or a name prefix of at least two characters, following a 180 ms quiet period. Jedi supplies the context-sensitive matches. |
| Manual suggestions | `Ctrl+Space`, including short prefixes. |
| Scrollable rows | Type badge, name initially, then a lazily loaded signature and qualified symbol name for visible rows. |
| Documentation | A pane beside the list, updated for the selected item. Source/docstrings are displayed as text rather than executed markup. |
| Acceptance | Enter, Tab or a row click inserts the suggestion. Up/Down and PageUp/PageDown navigate. Escape dismisses pending and visible results. |
| Parameter help | Updates after edits/caret changes, including commas, keyword arguments and multiline calls. `Ctrl+Shift+Space` requests it explicitly. |
| Overloads | Every signature returned by Jedi is available in a scrollable parameter panel. |
| Active parameter | The full original signature is shown, followed by a bold **Current argument** line for that overload. This avoids reconstructing signatures and losing `/`, `*`, defaults or return annotations. |
| Existing snippets | An active snippet keeps Tab/Backtab/Escape navigation. |

This provides the requested interaction, not an exact copy of every PyCharm inspection, ranking heuristic or popup style. Method signatures only contain information Jedi can infer. Unknown runtime-generated members and arbitrary keyword names hidden behind `**kwargs` cannot be guaranteed. C-extension APIs may need appropriate stubs in your selected interpreter.

The list is intentionally allowed to appear before it has parameter previews. Resolving every imported candidate before painting the first row would undermine that behavior. A visible batch contains at most eight candidates; only the selected one requests a docstring.

## What exists now, and what changes

The inspected `code_intelligence/autocompleter.py` converts Jedi completion objects into strings:

```python
names = [item.name for item in Script(
    code=text, path=self.file_path
).complete(line, index)]
```

That discards the data needed by a rich list. `PythonEditor._apply_completions()` then rebuilds `QsciAPIs`; the native completion window cannot display our separate documentation pane. `SignatureHelper` similarly keeps only the first signature and combines it with a docstring as plain text.

This chapter replaces the **active wiring** of both helpers with one combined `CompletionWorker`, a `CompletionController` and custom widgets. The old helper files remain on disk for comparison, but PythonEditor no longer constructs them. Right-click documentation continues to use your existing `HoverHelper` and `DocumentationPopup`. The new selected-suggestion documentation is a separate pane, so its selection state cannot overwrite right-click documentation.

The earlier proposal suggested extending AutoCompleter and SignatureHelper separately. Here their jobs are combined because they share the same source snapshot and lifetime. This is a deliberate architecture choice, not a hidden dependency on another topic.

## File inventory, in installation order

| Operation | Exact repository-relative path | Responsibility |
| --- | --- | --- |
| CREATE | `code_intelligence/completion_data.py` | Plain records, UTF-8 conversion, insertion bounds, safe signature formatting. |
| CREATE | `code_intelligence/completion_worker.py` | Bounded queued Jedi work; list, detail and signature results. |
| CREATE | `code_intelligence/completion_popup.py` | Qt model, delegate, list/docs window and parameter window. |
| CREATE | `code_intelligence/completion_controller.py` | Complete request/UI/edit/lifecycle coordination. |
| MODIFY | `python_editor/pythoneditor.py` | Activate controller; replace old completion/signature paths; preserve snippets and indentation. |
| MODIFY | `main.py` | Remove obsolete native API-list recreation during a theme swap. |
| CREATE | `tests/test_rich_completion.py` | Real Jedi/Qt tests and actual PythonEditor integration tests. |
| KEEP | `code_intelligence/jedi_guard.py` | Existing shared lock around Jedi parser work. |
| KEEP | `code_intelligence/autocompleter.py`, `code_intelligence/signature_helper.py` | Retired from PythonEditor's active path; no imports or instances remain there. |
| KEEP | `code_intelligence/documentation_popup.py`, `code_intelligence/hover_helper.py` | Existing right-click documentation behavior. |
| KEEP | `code_intelligence/snippet_controller.py` | Existing placeholder ownership and Tab behavior. |
| KEEP | `pyproject.toml` | Existing dependency ranges and `code_intelligence*` package discovery already cover this feature. |
| KEEP | Lexer, minimap, folding and Ruff files | No implementation changes needed for this feature. |

The new files go directly inside the existing `code_intelligence` package. The test goes directly inside the existing `tests` directory. Do not create another nested package or rename `code_intelligence`.

## LESSON 01: Keep useful completion data without sharing parser objects

### Problem and concept

A string such as `"setVisible"` tells a list what to print. It does not tell insertion code how much of `setVi` to replace, and it does not carry a signature. A **record** groups related values under meaningful field names.

**Conceptual example — run separately; do not paste this into the project:**

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    name: str
    prefix_length: int

candidate = Candidate("setVisible", 5)
print(candidate.name, candidate.prefix_length)
```

Expected output: `setVisible 5`. The decorator generates a constructor and value-based comparison. `frozen=True` prevents accidental assignment to the fields after construction. `: str` and `: int` are type annotations, not conversion operations. `candidate.name` accesses one field.

In our implementation, `Suggestion` adds an ordinal, insertion text and symbol kind. `Details` contains the expensive information loaded later. This separation lets the GUI paint names without waiting for docstrings.

`Snapshot` represents the input used to compute a result. It contains unsaved source, the caret, file path, project/interpreter context and a token. A frozen dataclass is suitable because every request should describe one moment in time. It does not make arbitrary nested mutable objects safe; our fields are strings, numbers, booleans, tuples or None.

### Why a request token matters

Imagine request 7 starts for `self.se`. You type `self.set`, creating token 8. Request 7 might finish first or last. Neither ordering makes its result correct for token 8.

```python
current_token = 8
result_token = 7
print(result_token == current_token)  # False: discard the result.
```

Checking only text length is insufficient: replacing `cat` with `dog` has the same length. Checking only the cursor is insufficient: a file can be reloaded while the caret stays at byte 20. We increment the token on all observed changes and explicitly invalidate before blocked-signal loading. We also compare path/interpreter metadata and the caret before accepting an item.

### Three coordinate systems

| API | Line numbering | Horizontal position |
| --- | --- | --- |
| Jedi | Starts at 1 | Unicode character column |
| QScintilla high-level line/index methods | Starts at 0 | Use that binding's line/index API consistently |
| Scintilla messages used in this feature | Absolute document positions | UTF-8 byte offset, because the editor is in UTF-8 mode |

We avoid guessing how a high-level index maps to Jedi. The controller reads `SCI_GETCURRENTPOS`, decodes the UTF-8 prefix, then counts newlines and characters.

```python
prefix = 'ä = "😀"\nfü'
print(len(prefix), len(prefix.encode("utf-8")))
print(prefix.count("\n") + 1, len(prefix.rsplit("\n", 1)[-1]))
```

Expected output is `10 15`, then `2 2`. The two columns are characters, not five bytes. `rsplit("\n", 1)` splits at most once from the right and preserves an empty final line. A CRLF file still has LF as the line separator; the CR precedes it and does not become part of the next line's column.

### Replacement is a range, not append

With `obj.setVi|sible`, the caret is in the middle of the name. Appending `setVisible` would duplicate text. `replacement_range()` calculates the start from Jedi's prefix length and scans the identifier tail to the right. The whole span becomes `setVisible`. For a keyword argument it also avoids turning `timeout=` into `timeout==`.

A Scintilla target replacement edits exactly that span. It does not call `setText()` and does not replace the whole document. `beginUndoAction()`/`endUndoAction()` make the change one undo operation.

**Alternative:** using only `Completion.complete` can append the missing suffix at the end of a token. It is less suitable for this implementation's explicit middle-of-token replacement behavior.

## LESSON 02: Make analysis asynchronous and bounded

### The thread boundary

The GUI thread owns widgets, reads the editor and makes changes. The worker receives an immutable snapshot, calls Jedi and emits plain results. It never reads `editor.text()` or creates a popup.

```python
# Conceptual mailbox example, independent of Qt:
pending = {}
pending["analysis"] = "old source"
pending["analysis"] = "new source"
print(pending.pop("analysis"))
```

Expected output: `new source`. Assignment under the same dictionary key replaces queued work rather than adding an unlimited backlog. Our worker keeps at most one pending analysis job and one pending detail job. Analysis has priority. There can additionally be one currently executing job.

`QThread.start()` begins execution of `run()` in a worker thread. The QThread object itself still belongs to the GUI thread. Therefore our `submit()`, `_launch()` and `_finished()` methods manipulate queue state on the GUI thread, while `run()` reads the assigned job. Signal delivery back to the controller is queued by Qt.

The `_busy` flag is deliberately different from `isRunning()`: it remains true until the GUI processes `finished`. Otherwise a request could restart the thread in the interval before an older queued `finished` handler runs.

### Cancellation does not mean killing Python

`invalidate()` increments an epoch and clears queued jobs. `_obsolete()` checks it between Jedi operations. An already running Jedi call must return before the worker can check again. `requestInterruption()` is advisory; it does not stop `Script.complete()` midway through execution. The controller's token check is the final defense against stale output.

Never replace this lifecycle with `QThread.terminate()`, or call `wait()` in the typing path. This feature reuses your editor's asynchronous shutdown: keep the tab/worker alive until the worker naturally finishes.

### Why the existing Jedi guard stays

Your project already serializes Jedi operations because its parser state is shared. The new worker uses the same `@serialized_jedi` decorator. Its decoration wraps the entire `_evaluate()` call, including creation, use and release of Jedi objects.

The implementation intentionally **does not retain Jedi Completion objects across separate jobs**. Another tab or navigation helper may use the shared parser between jobs. Detail lookup recreates a Script from the original snapshot, recomputes that candidate list, and resolves only requested ordinals. This costs another completion lookup per batch, but keeps parser-backed objects out of the GUI and avoids a stale object cache. It caches only plain `Details` records in the GUI model.

A process-based shared analysis service could provide stronger isolation and hard cancellation later. It is a larger architectural change; this chapter uses the real transport and lifetime patterns already present in your editor. Background threads reduce direct GUI work, but Python's GIL and the shared Jedi lock still exist. We do not claim a measured cure for every source of main.py typing lag.

### Cheap first, expensive second

For an analysis job, `_evaluate()` creates a project-aware Script, emits the suggestion records, then queries current call signatures. For a details job, it resolves at most eight selected/visible candidates. Only the selected row calls `docstring(raw=True, fast=True)`.

`Project(root, environment_path=interpreter)` gives Jedi your selected project context. This is not executing the edited file. The selected interpreter must still exist and have the packages/stubs needed for analysis. The request context is read again on each new snapshot, so Save As or switching project interpreters cannot silently reuse an old result.

## LESSON 03: Separate storage, painting and documentation

### Model, view and delegate

The **model** stores rows; the **view** handles scrolling/selection; the **delegate** draws each row. This avoids constructing hundreds of independent row widgets.

`Qt.DisplayRole` asks for a text representation. `Qt.UserRole` carries our `(Suggestion, Details | None)` pair to the custom delegate. `Qt.AccessibleTextRole` gives assistive technology meaningful row text.

**Conceptual example:**

```python
row = {"name": "open", "kind": "function", "signature": None}
print(row["signature"] or row["name"])
row["signature"] = 'open(path, mode="r")'
print(row["signature"] or row["name"])
```

Expected output: first `open`, then `open(path, mode="r")`. This is the same progressive behavior as our model; a missing signature does not prevent a useful row.

`reset_items()` uses `beginResetModel()` and `endResetModel()` when an entirely new result arrives. `put_details()` instead emits `dataChanged` for one row. Resetting the entire model for every docstring would move selection and reset scroll position.

The delegate draws a small letter badge for the symbol kind (F for function, C for class, etc.). This requires no new icon assets. The first line is a name or signature; the second line is a qualified symbol name when known. Long text is elided in the list, while the documentation pane contains the full signature.

### Keep typing focus

The popup is a `Qt.ToolTip` top-level window with `WA_ShowWithoutActivating`; its child views have `Qt.NoFocus`. The editor remains the keyboard target. `PythonEditor.keyPressEvent()` delegates navigation/acceptance to the controller before normal Enter indentation. Mouse wheel scrolling and row clicking still work.

`place_popup()` uses the screen containing the caret and clamps the window to its available geometry. Negative screen coordinates are valid on multi-monitor desktops. If the window would extend below the screen, it is placed above the caret instead.

### Documentation and safe formatting

A docstring containing `<widget>` should display those characters. For rich text we call `html.escape()` before insertion, and documentation browsers do not open links. Rendering text as HTML without escaping would corrupt examples or interpret tags.

All overloads stay available in the parameter window. We retain Jedi's original signature text and show the inferred active parameter separately in bold. For example:

```text
f(a, b=2, *, flag=True)
Current argument: flag=True
```

This is preferable to splitting the signature on commas: a default such as `items=(1, 2)` contains a comma that is not a parameter boundary. The `CallSignature.parameters` sequence comes directly from Jedi, and `active` is Jedi's parameter index rather than a naive comma count.

When the completion list is visible, parameter help is temporarily hidden so the two windows do not cover each other. Closing/accepting the completion or requesting `Ctrl+Shift+Space` allows call help to appear. Right-click documentation remains a separate existing feature.

## LESSON 04: Connect the feature to the editor's complete lifetime

`CompletionController.__init__()` is the single connection point. It connects source/caret changes, worker results, list selection, acceptance, scrolling and application interaction. Creating this class is necessary, but the feature is only installed once `PythonEditor.__init__()` constructs it.

```mermaid
flowchart TD
    E["PythonEditor: text and caret"] --> C["Controller: debounce and snapshot"]
    C --> W["Worker: serialized Jedi"]
    W --> G{"Still current?"}
    G -->|No| X["Discard"]
    G -->|Yes| P["List, docs or parameters"]
    P -->|Selection| C
    P -->|Accept| A["One UTF-8 range edit"]
    A --> E
```

The code `self.auto_completer = self.completion.worker` is a **compatibility alias**, not a second worker. Your MainWindow already assigns `auto_completer.file_path` after Save As and rename, and your worker shutdown inventory uses that attribute. We preserve those access points. New requests use `editor.full_path` directly; the compatibility field is not trusted as a separate source of truth.

A theme change calls `_apply_theme_editor_style()` already. We add a guarded controller refresh there and remove the old MainWindow QsciAPIs rebuild. The popup uses the existing font, foreground and paper; no syntax style table is modified.

A normal text edit emits `textChanged`. `setTextSafely()` deliberately blocks that signal while loading a file, so it needs an explicit dismissal before loading. This is why wiring just `textChanged` would be incomplete.

For shutdown, the controller stops its timers, removes its application event filter and asks the worker to stop. PythonEditor's existing worker inventory then observes `isRunning()` and emits `shutdown_complete` when all workers finish. There is no new process or external service to start.

## Practice exercises — attempt before installing the full code

The following exercises are learning examples. They are not missing pieces of the production implementation, which is supplied in full afterward.

### Beginner: explain a stale result

**Objective:** implement a predicate that accepts a result only when its token equals the current token and the editor is not closing. **Constraints:** no Qt, no threads. **Expected result:** `(7, 8, False)` is rejected; `(8, 8, False)` is accepted; `(8, 8, True)` is rejected. **Success criterion:** all three assertions pass and you can explain why a matching token alone is insufficient at shutdown.

<details><summary>Hint</summary>

Combine equality with a boolean guard using `and` and `not`.

</details>

<details><summary>Solution and explanation</summary>

```python
def accept_result(result_token, current_token, closing):
    return result_token == current_token and not closing

assert not accept_result(7, 8, False)
assert accept_result(8, 8, False)
assert not accept_result(8, 8, True)
```

`==` compares values. `not closing` rejects even a current result during teardown. Our real `_current()` adds focus, caret, path and interpreter checks.

</details>

### Intermediate: convert a Unicode caret

**Objective:** convert the byte caret after `fü` in `ä = "😀"\nfü` into Jedi line/column coordinates. **Constraints:** do not assume one byte equals one character and do not use `errors="ignore"`. **Expected result:** `(2, 2)`. **Success criterion:** repeat the exercise with CRLF and with a trailing empty line.

<details><summary>Hint</summary>

Encode the complete text, slice at a valid byte boundary, decode, then count LF and the final line's characters.

</details>

<details><summary>Solution and explanation</summary>

```python
def coordinates(code, byte_caret):
    prefix = code.encode("utf-8")[:byte_caret].decode("utf-8")
    return prefix.count("\n") + 1, len(prefix.rsplit("\n", 1)[-1])

text = 'ä = "😀"\nfü'
assert coordinates(text, len(text.encode("utf-8"))) == (2, 2)
assert coordinates("x\r\n", 3) == (2, 0)
```

Strict decoding reveals an invalid boundary. Silently dropping bytes would hide a coordinate bug. The final empty part after LF is intentionally retained.

</details>

### Challenge: bound the request backlog

**Objective:** model a latest-request mailbox with analysis priority. **Constraints:** at most two pending entries, no list that grows for every keystroke. **Expected result:** submitting analysis A, details D and analysis B yields analysis B first and details D second. **Success criterion:** explain why invalidation must also clear D when it belongs to source A.

<details><summary>Hint</summary>

Use a dictionary keyed by job kind, then choose `analysis` if it exists.

</details>

<details><summary>Solution and explanation</summary>

```python
pending = {}
pending["analysis"] = "A"
pending["details"] = "D"
pending["analysis"] = "B"

kind = "analysis" if "analysis" in pending else "details"
assert pending.pop(kind) == "B"
assert pending.pop("details") == "D"
assert not pending
```

This demonstrates replacement and priority only. In the real worker, `invalidate()` clears the mailbox when the editor changes, and the epoch check rejects the executing job. Without that second rule, details D could refer to the wrong source.

</details>

## Step-by-step implementation

Complete the whole installation sequence before launching the editor. Individual syntax/import checks are provided, but the editor is temporarily between old and new wiring during the PythonEditor edits. Use a feature branch if desired; this guide does not commit or push anything.

```powershell
git status --short
git rev-parse HEAD
python -c "import sys, importlib.metadata as m; print(sys.executable); print({n: m.version(n) for n in ('jedi', 'PyQt5', 'QScintilla')})"
```

Compare the commit and each source anchor. A newer commit can be compatible, but it must not be assumed identical. Run these commands in your existing activated project virtual environment.


### IMPLEMENTATION STEP 01 — CREATE `code_intelligence/completion_data.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_data.py`. **Where:** directly in the existing `code_intelligence` directory, at module scope.

**Why:** Define the plain data boundary before either the worker or GUI imports it.

**BEFORE:** This file does not exist in the inspected baseline. Create it; do not replace a similarly named legacy file.

**Code to ADD — complete file contents:**


```python
"""Plain records and Unicode-safe helpers shared by completion workers and UI.

No Qt or Jedi objects cross this boundary. Positions named ``byte_*`` use
Scintilla's UTF-8 offsets; ``column`` and ``prefix_length`` count characters.
"""
from dataclasses import dataclass
from html import escape
import re


@dataclass(frozen=True)
class Snapshot:
    """One immutable request, captured on the GUI thread after debounce.

    token identifies the editor state; code includes unsaved changes. path may
    be None for an untitled buffer. root/interpreter select the Jedi project.
    byte_caret is also checked before accepting a result or inserting text.
    """
    token: int
    code: str
    path: str | None
    root: str | None
    interpreter: str | None
    byte_caret: int
    line: int
    column: int
    offer_completions: bool


@dataclass(frozen=True)
class Suggestion:
    """Cheap list entry; ordinal identifies its position in Jedi's result.

    insertion includes Jedi's punctuation (for example ``timeout=``).
    prefix_length counts the already typed characters to replace, not bytes.
    """
    ordinal: int
    name: str
    insertion: str
    kind: str
    prefix_length: int


@dataclass(frozen=True)
class Details:
    """Lazily resolved signatures, owner name and optional raw docstring.

    documented distinguishes 'not requested' from an actually empty docstring.
    """
    ordinal: int
    signatures: tuple[str, ...]
    owner: str
    documentation: str
    documented: bool


@dataclass(frozen=True)
class CallSignature:
    """One overload, with Jedi's parameter index (None means unknown)."""
    text: str
    name: str
    parameters: tuple[str, ...]
    active: int | None


def cursor_coordinates(code: str, byte_caret: int) -> tuple[int, int]:
    """Convert a valid UTF-8 byte boundary to Jedi's 1-based line/character column.

    Split on LF rather than splitlines(): a final empty line is meaningful.
    Strict decoding exposes a bad boundary instead of silently shifting it.
    """
    prefix = code.encode('utf-8')[:byte_caret].decode('utf-8')
    return prefix.count('\n') + 1, len(prefix.rsplit('\n', 1)[-1])


def should_complete(line_prefix: str) -> bool:
    """Automatically offer members after '.' or names with at least 2 characters.

    Jedi decides whether the surrounding Python context has valid candidates;
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
    match = re.search(r'[^\W\d]\w*$', line_prefix, re.UNICODE)
    return line_prefix.endswith('.') or bool(match and len(match.group()) >= 2)


def replacement_range(snapshot: Snapshot, item: Suggestion) -> tuple[int, int]:
    """Return UTF-8 bounds replacing a prefix AND any identifier tail to its right.

    Example: ``obj.setVi|sible`` becomes ``obj.setVisible`` once, not twice.
    Callers must first verify that snapshot still matches the live editor.
    """
    raw = snapshot.code.encode('utf-8')
    left = raw[:snapshot.byte_caret].decode('utf-8')
    if not 0 <= item.prefix_length <= snapshot.column:
        raise ValueError('Completion prefix is outside the current line')
    start = snapshot.byte_caret - len(left[len(left) - item.prefix_length:].encode('utf-8')) if item.prefix_length else snapshot.byte_caret
    right = raw[snapshot.byte_caret:].decode('utf-8')
    tail = ''
    for character in right:
        if not ('a' + character).isidentifier():
            break
        tail += character
    end = snapshot.byte_caret + len(tail.encode('utf-8'))
    # A keyword argument completion must not duplicate an existing '='.
    if item.insertion.endswith('=') and right[len(tail):].startswith('='):
        end += 1
    return start, end


def signature_html(signatures: tuple[CallSignature, ...]) -> str:
    """Render all overloads, escaping source text and emphasizing the active param.

    The original Jedi signature retains separators, defaults and return type.
    A separate active-parameter line avoids guessing offsets inside that text.
    """
    blocks = []
    for number, signature in enumerate(signatures, 1):
        active = signature.active
        current = (signature.parameters[active]
                   if active is not None and 0 <= active < len(signature.parameters)
                   else 'No active parameter inferred')
        blocks.append(f'<p><b>Overload {number}/{len(signatures)}</b><br>'
                      f'<code>{escape(signature.text)}</code><br>'
                      f'Current argument: <b>{escape(current)}</b></p>')
    return ''.join(blocks)
```


**AFTER:** The complete file is exactly the code block above; there is no additional hidden appendix code.


### Code walkthrough: records and coordinate helpers

The imports are intentionally small. `dataclass` creates record boilerplate; `escape` is the HTML encoder; `re` is used only for a cheap prefix trigger. None imports Qt or Jedi, so this module can be tested without a running application.

| Class/function | Inputs, output and why it exists |
| --- | --- |
| `Snapshot` | Stores one source string and request context. `token` belongs to the controller; `byte_caret` belongs to Scintilla; `line`/`column` belong to Jedi. Keeping both coordinate forms prevents accidental reuse of the wrong unit. |
| `Suggestion` | Contains the cheap information needed to paint and accept an item. `ordinal` identifies its position in the current Jedi result; it is not a permanent symbol ID. `insertion` may include `=` for a keyword parameter. |
| `Details` | Holds resolved signatures, the qualified symbol name, and a raw docstring. `documented=False` means the row has only a preview; `documented=True` with an empty string means a lookup genuinely found no docstring. |
| `CallSignature` | Keeps the original complete signature string and structured parameters. `active=None` means Jedi could not select an argument; the renderer must not index the tuple with None. |
| `cursor_coordinates()` | Takes the complete source and a valid UTF-8 caret offset. It returns a 1-based line and a character column. Strict decoding makes malformed boundaries visible instead of hiding them. |
| `should_complete()` | Inspects only text before the caret on its current line. A dot triggers member lookup; a name needs two characters for automatic lookup. Manual Ctrl+Space bypasses this gate. |
| `replacement_range()` | Uses the snapshot and selected suggestion to compute absolute byte bounds. It validates prefix length, converts the left prefix to bytes, scans a Unicode identifier tail, and optionally includes an existing equals sign. It never edits the widget itself. |
| `signature_html()` | Accepts all inferred overloads and returns escaped HTML. It guards the parameter index before reading it, renders the original signature, then emphasizes the active parameter separately. |

`tuple[str, ...]` means any number of string values in a tuple; the ellipsis here is Python type syntax, not omitted implementation. `str | None` means a string or no value. `@dataclass(frozen=True)` makes reassignment an error, which helps expose accidental mutation after emission.

The prefix regex `[^\W\d]\w*$` matches a word prefix whose first character is not a digit. `$` anchors it to the end of the line prefix. It is a trigger, not the Python parser; Jedi still decides which suggestions are valid in context. Unusual combining-mark identifiers may require explicit Ctrl+Space when the cheap trigger does not recognize them.

The middle-of-token range uses character counts to find text and encoded byte lengths to edit Scintilla. It deliberately special-cases zero prefix length: `left[-0:]` means the entire string, not an empty suffix. The explicit branch prevents erasing everything to the left of a dot.

In `signature_html()`, the `and` conditions short-circuit: Python never attempts `parameters[None]` or reads beyond the tuple. `escape()` turns a default value containing `<tag>` into `&lt;tag&gt;`. Only our own `<b>` tags are interpreted by the browser.

**Boundary examples:** at `self.|` a zero-length prefix inserts after the dot; at `f(tim|=3)` the selected `timeout=` replaces both the prefix and the existing `=`; at a trailing newline the next line's column is zero.


**Verify this step:**

```powershell
python -m py_compile code_intelligence/completion_data.py
```

Expected: no output and a successful exit. This checks syntax only. Run the full runtime tests after the editor integration steps.


### IMPLEMENTATION STEP 02 — CREATE `code_intelligence/completion_worker.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_worker.py`. **Where:** directly in the existing `code_intelligence` directory, at module scope.

**Why:** Implement background jobs before connecting any editor signals to them.

**BEFORE:** This file does not exist in the inspected baseline. Create it; do not replace a similarly named legacy file.

**Code to ADD — complete file contents:**


```python
"""Bounded asynchronous Jedi analysis: plain inputs in, plain results out."""
from PyQt5.QtCore import QThread, pyqtSignal
from jedi import Script, Project

from code_intelligence.jedi_guard import serialized_jedi
from code_intelligence.completion_data import Suggestion, Details, CallSignature


class CompletionWorker(QThread):
    """Run one Jedi job at a time with a latest-request mailbox per job type.

    Public methods are called on the GUI thread. Only run/_evaluate execute on
    the worker thread. _busy remains true until Qt delivers finished, avoiding
    a restart race when isRunning() becomes false before that queued signal.
    Jedi objects are created, used and released inside the existing global
    guard; no parser-backed object is retained between jobs or sent to widgets.
    """
    completed = pyqtSignal(object, object)
    signatures = pyqtSignal(object, object)
    detailed = pyqtSignal(object, object)
    failed = pyqtSignal(object, str)

    def __init__(self):
        """Create a stopped worker; the editor owns its shutdown lifetime."""
        super().__init__(None)
        self.file_path = None  # Existing MainWindow Save As compatibility.
        self._pending = {}
        self._job = None
        self._busy = False
        self._epoch = 0
        self._closing = False
        self.finished.connect(self._finished)

    def submit(self, kind, snapshot, ordinals=(), selected=-1):
        """Queue analysis or at most eight detail rows; replace older queued work.

        Analysis has priority over details. An executing Jedi call cannot be
        forcibly interrupted; invalidation prevents its result being applied.
        """
        if self._closing:
            return
        self._pending[kind] = (self._epoch, kind, snapshot, tuple(ordinals)[:8], selected)
        self._launch()

    def invalidate(self):
        """Cancel queued jobs and make executing work obsolete without waiting."""
        self._epoch += 1
        self._pending.clear()

    def _launch(self):
        """Move the highest-priority pending job into the worker's immutable input."""
        if self._busy or self._closing or not self._pending:
            return
        kind = 'analysis' if 'analysis' in self._pending else 'details'
        self._job = self._pending.pop(kind)
        self._busy = True
        self.start()

    def _finished(self):
        """Release the GUI-side busy flag after run has really finished."""
        self._busy = False
        self._launch()

    def _obsolete(self, epoch):
        """Cheap cooperative check between Jedi operations, never a hard cancel."""
        return self._closing or epoch != self._epoch

    def run(self):
        """Evaluate one job; report errors with its snapshot for stale filtering."""
        job = self._job
        try:
            self._evaluate(job)
        except Exception as error:
            if not self._obsolete(job[0]):
                self.failed.emit(job[2], f'{type(error).__name__}: {error}')

    @serialized_jedi
    def _evaluate(self, job):
        """Keep every Jedi operation inside the project's shared parser lock.

        Recreate the cheap Script facade for detail jobs. Keeping old completion
        objects would be unsafe when another editor reuses Jedi's fast parser.
        Only the selected row receives a docstring; visible rows get signatures.
        """
        epoch, kind, snapshot, ordinals, selected = job
        if self._obsolete(epoch):
            return
        project = (Project(snapshot.root, environment_path=snapshot.interpreter)
                   if snapshot.root else None)
        script = Script(code=snapshot.code, path=snapshot.path, project=project)
        if kind == 'analysis':
            entries = []
            if snapshot.offer_completions:
                for ordinal, item in enumerate(script.complete(snapshot.line, snapshot.column)):
                    if self._obsolete(epoch):
                        return
                    entries.append(Suggestion(ordinal, item.name, item.name_with_symbols,
                                              item.type, item.get_completion_prefix_length()))
            if self._obsolete(epoch):
                return
            self.completed.emit(snapshot, tuple(entries))
            calls = tuple(CallSignature(s.to_string(), s.name,
                                        tuple(p.to_string() for p in s.params), s.index)
                          for s in script.get_signatures(snapshot.line, snapshot.column))
            if not self._obsolete(epoch):
                self.signatures.emit(snapshot, calls)
        else:
            candidates = script.complete(snapshot.line, snapshot.column)
            for ordinal in ordinals:
                if self._obsolete(epoch):
                    return
                if not 0 <= ordinal < len(candidates):
                    continue
                item = candidates[ordinal]
                signatures = tuple(s.to_string() for s in item.get_signatures())
                owner = item.full_name or item.module_name or ''
                documented = ordinal == selected
                doc = item.docstring(raw=True, fast=True) if documented else ''
                if not self._obsolete(epoch):
                    self.detailed.emit(snapshot, Details(ordinal, signatures, owner, doc, documented))

    def shutdown(self):
        """Stop queueing/results; existing editor shutdown waits asynchronously."""
        self._closing = True
        self.invalidate()
        self.requestInterruption()
```


**AFTER:** The complete file is exactly the code block above; there is no additional hidden appendix code.


### Code walkthrough: the worker and its mailbox

`CompletionWorker` subclasses `QThread` to fit your repository's existing worker inventory and shutdown checks. The class-level `pyqtSignal(object, object)` declarations carry a snapshot and a tuple/record. They do not mean the UI receives a Jedi object: all emitted values are constructed from our plain dataclasses.

| Method | When it runs, what it changes, and why |
| --- | --- |
| `__init__()` | GUI thread, once per PythonEditor. Creates queue/state, preserves the MainWindow `file_path` compatibility field and connects `finished` before any job can start. It does not analyze or start a thread. |
| `submit()` | GUI thread, after the controller captures a snapshot or requests visible details. Copies ordinals into a tuple, caps them at eight, replaces the pending job of the same kind and asks `_launch()` to run it. |
| `invalidate()` | GUI thread, on change/dismissal/shutdown. Increments `_epoch` and empties pending jobs. Executing work becomes obsolete even though it may still be inside a Jedi call. |
| `_launch()` | GUI thread. Returns while busy/closing/empty; otherwise picks analysis before details, removes that pending job, sets `_busy` and starts `run()`. |
| `_finished()` | GUI thread after Qt delivers the thread's finished signal. Clears `_busy` and launches the most recent remaining job. This is the only normal place the busy flag becomes false. |
| `_obsolete()` | Called between worker operations. Compares the captured epoch with the current one and checks closing. It is a cooperative cancellation predicate. |
| `run()` | Worker thread. Copies its assigned job into a local variable and invokes guarded `_evaluate()`. An exception emits a current-request error; it never tries to show a widget from the worker. |
| `_evaluate()` | Worker thread while holding the existing global Jedi guard. Builds the Script, emits plain list/signature results, or resolves a bounded set of detail rows. All Jedi objects are local to this guarded call. |
| `shutdown()` | GUI thread. Marks closing, invalidates pending work and requests interruption. It does not wait or delete the thread; PythonEditor's existing retirement path keeps it alive. |

The job tuple is unpacked as `epoch, kind, snapshot, ordinals, selected`. Tuple unpacking makes each field's role explicit. The snapshot is immutable, and `_job` is not replaced while `_busy` is true. Public queue methods must remain GUI-thread methods; do not call `submit()` directly from another Python thread.

For a normal analysis, `enumerate()` assigns each Jedi candidate an ordinal. `name_with_symbols` is used instead of `name` for insertion because a keyword parameter can require `=`. `get_completion_prefix_length()` counts already typed characters. Do not change it to a byte count: the data helper handles that conversion at insertion time.

After emitting the list, `Script.get_signatures()` examines the actual Python call context. For each overload, `s.to_string()` preserves the displayed signature, `s.params` supplies structured parameters, and `s.index` identifies the active one. No substring heuristic counts commas.

For a detail job, the selected ordinal is requested first by the popup. Each candidate's `get_signatures()` is resolved, but only `ordinal == selected` fetches its docstring. The worker checks obsolescence between candidates and again before emission. A single expensive Jedi operation can still delay cancellation; the code never claims otherwise.

**Why recreate Script for details?** The shared guard prevents concurrent parser access, but does not make an old parser-backed Completion safe to retain indefinitely while other jobs mutate cached parser state. Recreating within the guard is a conservative trade-off. UI caching is safe because it contains only plain strings/tuples scoped to one snapshot.

**Error handling:** `except Exception` surrounds the third-party analysis boundary, reports exception type/message, and leaves worker lifetime valid. It is not a blanket silent ignore. A current failure hides the related UI and reports through the status bar; an obsolete failure is discarded.


**Verify this step:**

```powershell
python -m py_compile code_intelligence/completion_worker.py
```

Expected: no output and a successful exit. This checks syntax only. Run the full runtime tests after the editor integration steps.


### IMPLEMENTATION STEP 03 — CREATE `code_intelligence/completion_popup.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_popup.py`. **Where:** directly in the existing `code_intelligence` directory, at module scope.

**Why:** Provide all GUI classes used by the controller, with no background analysis in widgets.

**BEFORE:** This file does not exist in the inspected baseline. Create it; do not replace a similarly named legacy file.

**Code to ADD — complete file contents:**


```python
"""Non-activating, scrollable completion and signature widgets for PyQt5."""
from html import escape
from PyQt5.QtCore import Qt, QAbstractListModel, QModelIndex, QSize, pyqtSignal
from PyQt5.QtGui import QFont, QPalette
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QListView,
                             QStyledItemDelegate, QStyle, QTextBrowser, QVBoxLayout)

from code_intelligence.completion_data import signature_html


class CompletionModel(QAbstractListModel):
    """Store immutable suggestions plus a per-result cache of lazy details."""
    def __init__(self, parent=None):
        """Start empty; all mutations happen on the GUI thread."""
        super().__init__(parent)
        self.items = ()
        self.details = {}

    def rowCount(self, parent=QModelIndex()):
        """Flat list models have rows only at the root, never under an item."""
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role=Qt.DisplayRole):
        """Supply accessible text to Qt and structured records to our delegate."""
        if not index.isValid() or not 0 <= index.row() < len(self.items):
            return None
        item = self.items[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            detail = self.details.get(item.ordinal)
            return detail.signatures[0] if detail and detail.signatures else item.name
        if role == Qt.UserRole:
            return item, self.details.get(item.ordinal)
        return None

    def reset_items(self, items):
        """Replace one result set atomically and discard its old detail cache."""
        self.beginResetModel()
        self.items = items
        self.details = {}
        self.endResetModel()

    def put_details(self, detail):
        """Update one matching row without resetting selection or scroll position."""
        for row, item in enumerate(self.items):
            if item.ordinal == detail.ordinal:
                old = self.details.get(item.ordinal)
                if old and old.documented and not detail.documented:
                    return  # A row preview must not erase an already resolved docstring.
                self.details[item.ordinal] = detail
                index = self.index(row)
                self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.UserRole])
                return


class CompletionDelegate(QStyledItemDelegate):
    """Paint a type badge, name/signature and owner using the widget's palette."""
    ROW_HEIGHT = 46

    def sizeHint(self, option, index):
        """Keep uniform rows so keyboard paging and lazy visible-row bounds agree."""
        return QSize(390, self.ROW_HEIGHT)

    def paint(self, painter, option, index):
        """Draw only plain text; source text is never interpreted as rich markup."""
        item, detail = index.data(Qt.UserRole)
        selected = bool(option.state & QStyle.State_Selected)
        painter.save()
        background = QPalette.Highlight if selected else QPalette.Base
        foreground = QPalette.HighlightedText if selected else QPalette.Text
        painter.fillRect(option.rect, option.palette.brush(background))
        painter.setPen(option.palette.color(foreground))
        badge = option.rect.adjusted(6, 11, 0, -11)
        badge.setWidth(24)
        painter.drawRoundedRect(badge, 5, 5)
        painter.drawText(badge, Qt.AlignCenter, item.kind[:1].upper())
        rect = option.rect.adjusted(38, 3, -8, -3)
        first = detail.signatures[0] if detail and detail.signatures else item.name
        metrics = option.fontMetrics
        painter.drawText(rect.left(), rect.top() + metrics.ascent(),
                         metrics.elidedText(first, Qt.ElideRight, rect.width()))
        second = detail.owner if detail and detail.owner else item.kind
        painter.drawText(rect.left(), rect.bottom() - 2,
                         metrics.elidedText(second, Qt.ElideLeft, rect.width()))
        painter.restore()


def place_popup(widget, point, width, height):
    """Fit a top-level popup to the available screen near the caret.

    Prefer below the caret; use above it when the screen bottom would clip.
    The desktop coordinates may be negative on a monitor left of the primary.
    """
    screen = QApplication.screenAt(point) or QApplication.primaryScreen()
    area = screen.availableGeometry()
    width, height = min(width, area.width()), min(height, area.height())
    x = max(area.left(), min(point.x(), area.right() - width + 1))
    y = point.y()
    if y + height > area.bottom() + 1:
        y = point.y() - height - 24
    y = max(area.top(), min(y, area.bottom() - height + 1))
    widget.setGeometry(x, y, width, height)
    widget.show()
    widget.raise_()


class CompletionPopup(QFrame):
    """One window contains the list and its documentation; typing stays in editor."""
    selected = pyqtSignal()
    accepted = pyqtSignal()
    visible_rows_changed = pyqtSignal()

    def __init__(self, editor):
        """Build both panes and relay user actions, without calling Jedi."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.model = CompletionModel(self)
        self.list = QListView(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(CompletionDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.docs = QTextBrowser(self)
        self.docs.setFocusPolicy(Qt.NoFocus)
        self.docs.setOpenLinks(False)
        self.docs.setOpenExternalLinks(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.docs, 1)
        self.list.selectionModel().currentChanged.connect(lambda *_: self.selected.emit())
        self.list.clicked.connect(lambda _: self.accepted.emit())
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.visible_rows_changed.emit())

    def show_items(self, items, point):
        """Install the current result and select its first entry for documentation."""
        self.model.reset_items(items)
        self.docs.setPlainText('Select a suggestion to load its documentation.')
        place_popup(self, point, 820, 330)
        self.list.setCurrentIndex(self.model.index(0))

    def current_item(self):
        """Return the selected record, or None while the model is empty/resetting."""
        row = self.list.currentIndex().row()
        return self.model.items[row] if 0 <= row < len(self.model.items) else None

    def move_selection(self, offset):
        """Move/clamp keyboard selection and scroll it into view."""
        if not self.model.items:
            return
        row = max(0, min(len(self.model.items) - 1, self.list.currentIndex().row() + offset))
        index = self.model.index(row)
        self.list.setCurrentIndex(index)
        self.list.scrollTo(index)

    def wanted_rows(self):
        """Return selected row first, then uncached visible rows, capped at eight."""
        current = self.current_item()
        wanted = []
        if current:
            detail = self.model.details.get(current.ordinal)
            if detail is None or not detail.documented:
                wanted.append(current.ordinal)
        for row, item in enumerate(self.model.items):
            rect = self.list.visualRect(self.model.index(row))
            if rect.intersects(self.list.viewport().rect()) and item.ordinal not in self.model.details:
                if item.ordinal not in wanted:
                    wanted.append(item.ordinal)
            if len(wanted) >= 8:
                break
        return tuple(wanted)

    def show_details(self):
        """Render cached selected documentation safely; preserve its original spacing."""
        item = self.current_item()
        detail = self.model.details.get(item.ordinal) if item else None
        if not detail or not detail.documented:
            self.docs.setPlainText('Loading documentation…')
            return
        heading = '\n'.join(detail.signatures) or item.name
        self.docs.setHtml('<pre>' + escape(heading) + '</pre><p>' + escape(detail.owner)
                          + '</p><pre>' + escape(detail.documentation or 'No documentation available.') + '</pre>')

    def apply_editor_theme(self, editor):
        """Use the existing lexer font/paper/text; do not modify source styling."""
        font = QFont(editor.font())
        font.setPointSize(max(9, font.pointSize() - 1))
        self.setFont(font)
        palette = QPalette(editor.palette())
        lexer = getattr(editor, 'py_lexer', None)
        if lexer:
            palette.setColor(QPalette.Base, lexer.defaultPaper())
            palette.setColor(QPalette.Window, lexer.defaultPaper())
            palette.setColor(QPalette.Text, lexer.defaultColor())
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.list.setPalette(palette)
        self.docs.setPalette(palette)


class ParameterPopup(QFrame):
    """Scroll through all inferred call signatures and their active arguments."""
    def __init__(self, editor):
        """Create a persistent non-activating window; ownership belongs to editor."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.browser = QTextBrowser(self)
        self.browser.setFocusPolicy(Qt.NoFocus)
        self.browser.setOpenLinks(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.browser)

    def show_signatures(self, signatures, point, completion_popup):
        """Show safe HTML; the bold active parameter updates on the next analysis."""
        self.setFont(completion_popup.font())
        self.browser.setPalette(completion_popup.docs.palette())
        self.browser.setHtml(signature_html(signatures))
        place_popup(self, point, 620, 170)
```


**AFTER:** The complete file is exactly the code block above; there is no additional hidden appendix code.


### Code walkthrough: model, painting, geometry and the two windows

The Qt imports are divided by responsibility: QtCore supplies roles/signals/model types; QtGui supplies fonts and palettes; QtWidgets supplies the actual views and frames. `escape` and `signature_html` are the only rich-text construction helpers. The painter displays row labels as ordinary text.

#### CompletionModel

| Method | Explanation |
| --- | --- |
| `__init__()` | Starts with an empty tuple of suggestions and an empty details dictionary. A dictionary lookup uses the suggestion ordinal, so selection and details can be matched without name collisions. |
| `rowCount()` | Returns the number of top-level rows. For a valid parent index it returns zero, because this is a flat list rather than a tree. |
| `data()` | Validates the index before accessing a row. Display/accessibility roles return a readable signature or name. UserRole returns the structured pair for the delegate. Other roles return None so Qt can use its defaults. |
| `reset_items()` | Wraps replacement of rows and cache in model-reset notifications. Qt can then discard obsolete indexes safely. A new source snapshot must not retain old signatures. |
| `put_details()` | Finds the matching ordinal, updates its cache and emits dataChanged for that row. A preview-only response is forbidden from erasing a docstring already cached for the same row. |

For example, two candidates can both have the text `open` but different ordinals. Matching results by label alone would mix them. Ordinals are meaningful only within the current result; the controller's snapshot checks enforce that boundary.

#### CompletionDelegate

`__init__` is inherited from Qt; no custom initialization is needed. `sizeHint()` returns a uniform row size. The fixed 46-pixel height and two lines make paging predictable. `paint()` uses `option.state & QStyle.State_Selected` to test the selection flag. Bitwise `&` tests one flag without discarding other state bits.

`painter.save()`/`restore()` preserve the painter state for the next row. The palette supplies the selection background and text; `drawRoundedRect()` paints the small type badge. The first line chooses a resolved signature if available. The second chooses a qualified symbol name or a cheap kind label. `elidedText()` inserts an ellipsis to fit the row; the complete text remains in the docs pane. Larger custom fonts may warrant increasing `ROW_HEIGHT`; the existing 9–10 point popup size is the tested default.

#### Popup placement

`place_popup()` uses `screenAt(point)` and falls back to the primary screen. Width/height are clamped before position. The `+1` calculations account for QRect's inclusive right/bottom edges. Placing above the caret is a fallback when below would be clipped. Geometry is chosen only on the GUI thread.

#### CompletionPopup

| Method | Explanation |
| --- | --- |
| `__init__()` | Creates one list and one documentation browser inside a horizontal layout. Connects current selection, row click and scrolling to semantic signals. The popup knows nothing about Script or worker queues. |
| `show_items()` | Resets the model, clears the old document, places/shows the window and selects the first row. Selecting it emits the signal that schedules lazy documentation. |
| `current_item()` | Returns the selected Suggestion or None during an empty/reset state. Callers must handle None rather than assume row zero exists. |
| `move_selection()` | Clamps navigation to the first/last row and scrolls the chosen index into view. Moving selection triggers the same documentation path as a mouse action. |
| `wanted_rows()` | Puts an undocumented selected row first, then uncached rows whose visual rectangles intersect the viewport. Caps the batch at eight; cached offscreen entries are not repeatedly resolved. |
| `show_details()` | Shows a loading message until the selected row has a documented result. Then escapes signature, qualified name and raw docstring separately and displays them. Empty documentation gets an explicit fallback. |
| `apply_editor_theme()` | Copies the editor font and palette. If the Python lexer exists, reads its foreground and paper. It changes only popup presentation, not the lexer. |

The small `lambda` callbacks discard Qt's extra signal arguments and emit our simpler signals. In `currentChanged`, `*_` accepts both current and previous QModelIndex values without using them. This prevents UI internals from leaking into the controller API.

`wanted_rows()` can examine more than eight model rows while finding visible ones, but resolves at most eight candidates. It does not parse source, request docstrings or copy the editor buffer. Once a batch completes, the controller schedules a subsequent check; already cached entries are skipped.

#### ParameterPopup

`__init__()` creates a read-only scrollable rich-text browser in another non-activating frame. `show_signatures()` borrows the completion popup's font/palette and uses the pure renderer from Step 01. Every overload appears in the browser, so a long overload list scrolls rather than being silently truncated.

**Example interaction:** selecting `greet` first displays its name; the selected detail result adds `greet(name: str, count=1)` and the docstring. Typing `greet(` later shows the full signature and a bold current-argument line. Neither operation changes source syntax colours.


**Verify this step:**

```powershell
python -m py_compile code_intelligence/completion_popup.py
```

Expected: no output and a successful exit. This checks syntax only. Run the full runtime tests after the editor integration steps.


### IMPLEMENTATION STEP 04 — CREATE `code_intelligence/completion_controller.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_controller.py`. **Where:** directly in the existing `code_intelligence` directory, at module scope.

**Why:** Connect the worker and UI internally before PythonEditor constructs the feature.

**BEFORE:** This file does not exist in the inspected baseline. Create it; do not replace a similarly named legacy file.

**Code to ADD — complete file contents:**


```python
"""Wire the completion UI, editor signals and asynchronous Jedi worker together."""
from PyQt5.QtCore import QObject, QTimer, QPoint, QEvent, Qt
from PyQt5.QtWidgets import QApplication, QWidget

from code_intelligence.completion_data import (Snapshot, cursor_coordinates,
                                                should_complete, replacement_range)
from code_intelligence.completion_worker import CompletionWorker
from code_intelligence.completion_popup import CompletionPopup, ParameterPopup


class CompletionController(QObject):
    """Own one editor view's requests and popups; never analyze code on GUI thread.

    Editor owns this QObject and both widgets. Its existing asynchronous tab
    shutdown retains worker until finished. A monotonically increasing token
    invalidates results on edits, caret changes, dismissal and blocked loads.
    """
    def __init__(self, editor):
        """Connect all signals here, once; construction itself starts no analysis."""
        super().__init__(editor)
        self.editor = editor
        self.worker = CompletionWorker()
        self.popup = CompletionPopup(editor)
        self.parameters = ParameterPopup(editor)
        self._token = 0
        self._snapshot = None
        self._calls = ()
        self._inserting = False
        self._closing = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
        self.timer.timeout.connect(self._request)
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
        self.detail_timer.setInterval(90)
        self.detail_timer.timeout.connect(self._request_details)
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        self.worker.completed.connect(self._completed)
        self.worker.signatures.connect(self._signatures)
        self.worker.detailed.connect(self._detailed)
        self.worker.failed.connect(self._failed)
        self.popup.selected.connect(self._selection_changed)
        self.popup.visible_rows_changed.connect(self.detail_timer.start)
        self.popup.accepted.connect(self.accept)
        QApplication.instance().installEventFilter(self)
        self.apply_theme()

    def apply_theme(self):
        """Refresh popup appearance after the existing editor theme is applied."""
        self.popup.apply_editor_theme(self.editor)

    def dismiss(self, *unused):
        """Hide UI and invalidate queued/in-flight work, including before it appears."""
        self._token += 1
        self.timer.stop()
        self.detail_timer.stop()
        self.worker.invalidate()
        self.popup.hide()
        self.parameters.hide()
        self._calls = ()
        self._snapshot = None

    def changed(self, *unused):
        """Restart the quiet-period timer; do not copy the full source per keystroke."""
        if self._inserting:
            return
        self.dismiss()
        if self._available():
            self.timer.start()

    def _available(self):
        """Require a live focused Python view with no selected replacement region."""
        e = self.editor
        return (not self._closing and not e._shutting_down and not e._loading_text
                and e.is_python_file and e.hasFocus() and not e.isReadOnly()
                and not e.hasSelectedText())

    def _context(self):
        """Read only cheap metadata, including Save As and project interpreter changes."""
        e = self.editor
        window = e.window()
        root = getattr(window, '_workspace_root', None)
        runner = getattr(window, 'python_runner', None)
        return (str(e.full_path) if e.full_path else None,
                str(root) if root else None, getattr(runner, 'interpreter', None))

    def _request(self, manual=False, offer=None):
        """Capture source ONCE after debounce, then submit immutable coordinates.

        Scintilla's byte caret is converted explicitly; this works with umlauts,
        non-BMP characters before the caret, CRLF and a trailing empty line.
        """
        if not self._available():
            return
        e = self.editor
        code = e.text()
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line, column = cursor_coordinates(code, caret)
        prefix = code.encode('utf-8')[:caret].decode('utf-8').rsplit('\n', 1)[-1]
        path, root, interpreter = self._context()
        offer = (manual or should_complete(prefix)) if offer is None else offer
        snapshot = Snapshot(self._token, code, path, root, interpreter, caret,
                            line, column, offer)
        self._snapshot = snapshot
        self.worker.submit('analysis', snapshot)

    def _current(self, snapshot):
        """Reject results for stale text, caret, tab focus, path or environment."""
        return (self._available() and self._snapshot is snapshot
                and snapshot.token == self._token
                and self._context() == (snapshot.path, snapshot.root, snapshot.interpreter)
                and self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS) == snapshot.byte_caret)

    def _point(self):
        """Locate the caret in global screen coordinates using Scintilla messages."""
        e = self.editor
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        return e.mapToGlobal(QPoint(e.SendScintilla(e.SCI_POINTXFROMPOSITION, 0, caret),
                                   e.SendScintilla(e.SCI_POINTYFROMPOSITION, 0, caret) + 24))

    def _completed(self, snapshot, items):
        """Display names immediately; request expensive metadata only after selection."""
        if not self._current(snapshot):
            return
        if items:
            self.parameters.hide()
            self.popup.show_items(items, self._point())
            self.detail_timer.start()
        else:
            self.popup.hide()

    def _selection_changed(self):
        """Show cached docs immediately, otherwise debounce rapid arrow navigation."""
        self.popup.show_details()
        self.detail_timer.start()

    def _request_details(self):
        """Resolve at most eight uncached visible rows, selected candidate first."""
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
        wanted = self.popup.wanted_rows()
        item = self.popup.current_item()
        if wanted and item:
            self.worker.submit('details', snapshot, wanted, item.ordinal)

    def _detailed(self, snapshot, detail):
        """Update a row and only its matching documentation; ignore obsolete results."""
        if not self._current(snapshot) or not self.popup.isVisible():
            return
        self.popup.model.put_details(detail)
        current = self.popup.current_item()
        if current and current.ordinal == detail.ordinal:
            self.popup.show_details()
        self.detail_timer.start()

    def _signatures(self, snapshot, calls):
        """Cache all overloads; avoid covering the completion list with another popup."""
        if not self._current(snapshot):
            return
        self._calls = calls
        self._show_parameters()

    def _show_parameters(self):
        """Show current signatures only when no completion list is occupying the caret."""
        if self._calls and not self.popup.isVisible():
            self.parameters.show_signatures(self._calls, self._point(), self.popup)
        else:
            self.parameters.hide()

    def _failed(self, snapshot, message):
        """Report only current errors in the existing status bar, without modal dialogs."""
        if not self._current(snapshot):
            return
        self.popup.hide()
        self.parameters.hide()
        window = self.editor.window()
        if hasattr(window, 'statusBar'):
            window.statusBar().showMessage('Jedi completion: ' + message, 5000)
        else:
            print('Jedi completion:', message)

    def accept(self):
        """Replace the exact identifier span in one undo action, preserving surrounding code.

        Does not append parentheses or overwrite selected snippet placeholders.
        Uses UTF-8 target offsets, so replacing a non-ASCII prefix stays correct.
        """
        snapshot = self._snapshot
        item = self.popup.current_item()
        if snapshot is None or item is None or not self._current(snapshot):
            self.dismiss()
            return
        start, end = replacement_range(snapshot, item)
        raw = item.insertion.encode('utf-8')
        e = self.editor
        self.dismiss()
        self._inserting = True
        e.beginUndoAction()
        try:
            e.SendScintilla(e.SCI_SETTARGETSTART, start)
            e.SendScintilla(e.SCI_SETTARGETEND, end)
            e.SendScintilla(e.SCI_REPLACETARGET, len(raw), raw)
            e.SendScintilla(e.SCI_SETSEL, start + len(raw), start + len(raw))
        finally:
            e.endUndoAction()
            self._inserting = False
        self._request(offer=False)  # Refresh call hints without reopening accepted list.

    def handle_key(self, event):
        """Route popup keys before the editor's normal indentation/snippet handler.

        Active snippet Tab/Backtab wins. Enter accepts a visible completion;
        otherwise the existing editor newline logic runs. Escape cancels even
        a still-pending result. Ctrl+Shift+Space explicitly requests parameter help.
        """
        key, modifiers = event.key(), event.modifiers()
        if key in (Qt.Key_Tab, Qt.Key_Backtab) and self.editor.snippets.active:
            self.dismiss()
            return False
        if key == Qt.Key_Space and modifiers == Qt.ControlModifier:
            self.dismiss()
            self._request(manual=True)
            return True
        if key == Qt.Key_Space and modifiers == (Qt.ControlModifier | Qt.ShiftModifier):
            self.dismiss()
            self._request(offer=False)
            return True
        if key == Qt.Key_Escape:
            active = self._snapshot is not None or self.timer.isActive()
            self.dismiss()
            return active
        if self.popup.isVisible() and modifiers == Qt.NoModifier:
            offsets = {Qt.Key_Up: -1, Qt.Key_Down: 1, Qt.Key_PageUp: -6, Qt.Key_PageDown: 6}
            if key in offsets:
                self.popup.move_selection(offsets[key])
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
                self.accept()
                return True
        return False

    def eventFilter(self, watched, event):
        """Dismiss on outside interaction and window movement without eating the event.

        Clicking/scrolling inside either popup is permitted. Hide catches tab
        switches; ApplicationDeactivate prevents late results after Alt+Tab.
        """
        kind = event.type()
        if kind == QEvent.MouseButtonPress:
            inside = isinstance(watched, QWidget) and any(
                watched is popup or popup.isAncestorOf(watched)
                for popup in (self.popup, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate
              or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut))
              or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
        return False

    def shutdown(self):
        """Stop timers and requests; PythonEditor keeps the worker alive until finished."""
        self._closing = True
        self.dismiss()
        QApplication.instance().removeEventFilter(self)
        self.worker.shutdown()
```


**AFTER:** The complete file is exactly the code block above; there is no additional hidden appendix code.


### Code walkthrough: every connection in CompletionController

This class is the coordinator. It does not implement Jedi inference, draw rows or own the source document. Those responsibilities remain in the worker, popup and PythonEditor respectively. Its Qt parent is the editor, which controls its lifetime.

#### Construction and invalidation

`__init__()` creates the worker, both popups and two single-shot timers. The 180 ms timer batches source/caret activity; the 90 ms timer batches selection/scroll activity. These are independent quiet periods: moving through five suggestions should not request five full docstrings immediately.

`editor.textChanged.connect(self.changed)` covers edits including undo/redo and programmatic edits with signals enabled. `cursorPositionChanged` covers movement through an existing call. Scrollbar changes dismiss floating windows whose screen positions are now outdated. Worker result connections all target controller methods on the GUI thread. Popup signals request details or acceptance rather than reaching into the worker directly.

`QApplication.instance().installEventFilter(self)` lets this controller see outside clicks even when they occur in another dock. Shutdown removes it explicitly; normal QObject destruction would also remove it.

| Method | Input, responsibility and connection |
| --- | --- |
| `apply_theme()` | No arguments. Refreshes widget appearance from the current editor/lexer. Called during construction and by PythonEditor's theme hook. |
| `dismiss(*unused)` | Accepts optional Qt signal arguments. Increments the token, stops both timers, invalidates worker work, hides both windows and clears cached snapshot/calls. Escape can therefore cancel a result that has not appeared yet. |
| `changed(*unused)` | Connected to text/caret signals. Ignores signals generated during our own atomic insertion, otherwise dismisses obsolete state and restarts analysis only when the editor is available. |
| `_available()` | Returns whether the editor is live, focused, editable, Python, not loading and has no selected region. Selection is excluded so completion does not overwrite a selected snippet placeholder. |
| `_context()` | Returns path/root/interpreter metadata from the actual editor and MainWindow. getattr supplies a safe fallback for untitled/standalone test editors. No source copy occurs here. |

#### Capturing and accepting results

`_request(manual=False, offer=None)` is the only method that snapshots the whole document. Normal typing reaches it after the timer fires. Manual requests call it immediately. It converts the absolute byte caret to Jedi coordinates, evaluates the cheap completion trigger, creates Snapshot, stores that exact object as `_snapshot`, and submits an analysis job.

The expression `(manual or should_complete(prefix)) if offer is None else offer` distinguishes three cases: automatic trigger, explicit manual completion, and an explicit `offer=False` parameter-help-only request. Using only a boolean default would make those cases harder to distinguish.

`_current(snapshot)` checks **object identity** with `is`, token equality, current path/interpreter/root, current caret and editor availability. Identity ensures the result belongs to the exact outstanding snapshot, not a coincidentally similar dataclass. This works because queued object signals retain the Python snapshot object; the worker never reconstructs it.

| Method | Result handling |
| --- | --- |
| `_point()` | Reads caret pixel x/y using Scintilla messages, then maps the point to desktop coordinates. The 24-pixel offset leaves room below the source line. |
| `_completed()` | Rejects stale results; shows the list immediately for nonempty candidates; otherwise hides it. Starts detail debounce after the model/selection exists. |
| `_selection_changed()` | Shows cached documentation or loading text, then restarts the 90 ms timer. No Jedi call occurs in a selection signal handler. |
| `_request_details()` | Requires a still-current snapshot and visible list. Gets at most eight requested ordinals and submits them with the selected ordinal. |
| `_detailed()` | Rejects stale/hidden-list results, stores the plain Details record, and updates the docs pane only if that ordinal is currently selected. Restarts a short check for still-missing visible rows. |
| `_signatures()` | Stores the current tuple of overloads after validation and asks `_show_parameters()` to display them. |
| `_show_parameters()` | Shows call help when there are signatures and no completion list is visible. Otherwise hides it; two windows do not compete at the same caret. |
| `_failed()` | Displays current request errors using MainWindow's status bar, with a console fallback for standalone tests. Obsolete failures are ignored. |

Suppose you arrow from candidate 2 to candidate 5 while the detail job for 2 is running. The old detail can still be cached for row 2; `_detailed()` will not replace candidate 5's documentation with it. On the next detail request, candidate 5 is first in the requested batch.

#### Insertion and keyboard routing

`accept()` checks both the selected item and current snapshot before doing anything. It computes replacement bounds from the original snapshot, encodes the insertion once, then dismisses the popup so any pending result is obsolete. The `_inserting` flag prevents the resulting text/caret signals from launching duplicate requests mid-edit.

`SCI_SETTARGETSTART`/`SCI_SETTARGETEND` define the absolute UTF-8 byte range. `SCI_REPLACETARGET` receives the byte length and bytes. `SCI_SETSEL` places both selection ends after the insertion, leaving a caret rather than a selection. The `finally` block always ends the undo action and clears `_inserting`, even if an exception occurs. The final parameter-only request can update call help without immediately reopening the list that was just accepted.

`handle_key()` returns True only when it consumed the event. The editor must immediately return in that case. False lets normal indentation, text insertion and shortcuts proceed. Active snippet Tab/Backtab deliberately returns False after dismissal so the existing snippet path remains authoritative.

`Ctrl+Space` dismisses any previous request, then captures a manual completion snapshot. `Ctrl+Shift+Space` does the same with `offer=False`. The modifier comparison is exact: the feature must not accidentally steal unrelated shortcuts with extra modifiers.

The offsets dictionary maps four navigation keys to row changes. Enter/Tab acceptance is allowed only when the list is visible and no modifier is pressed. Escape also clears an in-flight request, so a slow lookup cannot reopen the popup after dismissal.

#### Outside events and shutdown

`eventFilter()` receives events across the application. A mouse press inside either popup is allowed; other presses invalidate the current state without consuming the event. Editor Hide covers tab switches, FocusOut covers focus moving into another panel, and application deactivation covers Alt+Tab. Window movement/resize dismisses popups rather than leaving them floating at obsolete coordinates. Returning False preserves normal Qt handling.

`shutdown()` marks the controller closed, dismisses all state, removes the event filter and requests worker shutdown. It does not delete the worker or block on it. Your existing `PythonEditor._analysis_workers()` and MainWindow retirement path provide the lifetime guarantee.

**Concrete connection example:** a keystroke edits Scintilla → text/caret signals invalidate token 12 and restart the timer → `_request()` captures token 14 after both notifications → worker emits rows for token 14 → `_current()` accepts them → list selection starts the detail timer → selected details arrive → Enter calls `accept()` → one UTF-8 range edit becomes one undo step. A token can advance more than once per user action; only equality, not consecutive numbering, matters.


**Verify this step:**

```powershell
python -m py_compile code_intelligence/completion_controller.py
```

Expected: no output and a successful exit. This checks syntax only. Run the full runtime tests after the editor integration steps.


### IMPLEMENTATION STEP 05 — Replace the QScintilla API-list import

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `module imports/constants`; locate the exact block below. These edits are cumulative.

**Why:** The custom model replaces the native QsciAPIs completion list. The lexer itself remains unchanged.

**BEFORE — copied source with immediate neighbours:**


```python
from typing import Any

from PyQt5.Qsci import QsciAPIs, QsciScintilla
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeyEvent, QMouseEvent
```


**Exact OLD block to replace:**


```python
from PyQt5.Qsci import QsciAPIs, QsciScintilla
```


**Code to REPLACE WITH — complete replacement:**

```python
from PyQt5.Qsci import QsciScintilla
```


**AFTER — literal combined result with neighbours:**

```python
from typing import Any

from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeyEvent, QMouseEvent
```


**Connection and reasoning:** The custom model replaces the native QsciAPIs completion list. The lexer itself remains unchanged.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 06 — Import the controller

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `module imports/constants`; locate the exact block below. These edits are cumulative.

**Why:** PythonEditor will construct the controller, which owns the new worker and popups.

**BEFORE — copied source with immediate neighbours:**


```python
from PyQt5.QtWidgets import QToolTip

from code_intelligence.autocompleter import AutoCompleter
from code_intelligence.definition_finder import DefinitionFinder
from code_intelligence.documentation_popup import DocumentationPopup
```


**Exact OLD block to replace:**


```python
from code_intelligence.autocompleter import AutoCompleter
```


**Code to REPLACE WITH — complete replacement:**

```python
from code_intelligence.completion_controller import CompletionController
```


**AFTER — literal combined result with neighbours:**

```python
from PyQt5.QtWidgets import QToolTip

from code_intelligence.completion_controller import CompletionController
from code_intelligence.definition_finder import DefinitionFinder
from code_intelligence.documentation_popup import DocumentationPopup
```


**Connection and reasoning:** PythonEditor will construct the controller, which owns the new worker and popups.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 07 — Remove the old signature-worker import

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `module imports/constants`; locate the exact block below. These edits are cumulative.

**Why:** Signature queries now share the completion worker. Running both would duplicate analysis.

**BEFORE — copied source with immediate neighbours:**


```python
from code_intelligence.locations_panel import SourceLocation
from code_intelligence.references_finder import ReferencesFinder
from code_intelligence.signature_helper import SignatureHelper
from code_intelligence.snippet_controller import SnippetController
from python_editor.custompythonlexer import PyCustomLexer
```


**Exact OLD block to remove:**


```python
from code_intelligence.signature_helper import SignatureHelper
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
from code_intelligence.locations_panel import SourceLocation
from code_intelligence.references_finder import ReferencesFinder
from code_intelligence.snippet_controller import SnippetController
from python_editor.custompythonlexer import PyCustomLexer
```


**Connection and reasoning:** Signature queries now share the completion worker. Running both would duplicate analysis.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 08 — Remove the obsolete native-popup constant

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `module imports/constants`; locate the exact block below. These edits are cumulative.

**Why:** Keyboard handling now asks the custom popup whether it is visible.

**BEFORE — copied source with immediate neighbours:**


```python
from side_bar_widgets.editor_minimap import EditorMinimap

SCI_AUTOCACTIVE = 2102

# A Unicode Python identifier or dotted identifier chain at the end of the
```


**Exact OLD block to remove:**


```python
SCI_AUTOCACTIVE = 2102
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
from side_bar_widgets.editor_minimap import EditorMinimap


# A Unicode Python identifier or dotted identifier chain at the end of the
```


**Connection and reasoning:** Keyboard handling now asks the custom popup whether it is visible.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 09 — Remove the old manual generation field

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** Snapshot tokens now cover both manual and automatic requests.

**BEFORE — copied source with immediate neighbours:**


```python
        self.full_path = self.path.absolute() if self.path else None
        self.is_python_file = is_python_file
        self.ruff_lsp = None
        self._manual_completion_generation = None

        self._ruff_hover_active = False
```


**Exact OLD block to replace:**


```python
        self.ruff_lsp = None
        self._manual_completion_generation = None
```


**Code to REPLACE WITH — complete replacement:**

```python
        self.ruff_lsp = None
```


**AFTER — literal combined result with neighbours:**

```python
        self.full_path = self.path.absolute() if self.path else None
        self.is_python_file = is_python_file
        self.ruff_lsp = None

        self._ruff_hover_active = False
```


**Connection and reasoning:** Snapshot tokens now cover both manual and automatic requests.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 10 — Remove the old debounce timer

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** CompletionController supplies one 180 ms timer; retaining both timers would run duplicate jobs. Keep the following cursorPositionChanged connection for navigation workers.

**BEFORE — copied source with immediate neighbours:**


```python
        self._loading_text = False
        self._shutting_down = False
        self._autocomplete_timer = QTimer(self)
        self._autocomplete_timer.setSingleShot(True)
        self._autocomplete_timer.setInterval(300)
        self._autocomplete_timer.timeout.connect(self._trigger_autocomplete)

        self._pending_line = 0
        self._pending_index = 0
        self.cursorPositionChanged.connect(self._cursorPositionChanged)
```


**Exact OLD block to remove:**


```python
        self._autocomplete_timer = QTimer(self)
        self._autocomplete_timer.setSingleShot(True)
        self._autocomplete_timer.setInterval(300)
        self._autocomplete_timer.timeout.connect(self._trigger_autocomplete)

        self._pending_line = 0
        self._pending_index = 0
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
        self._loading_text = False
        self._shutting_down = False
        self.cursorPositionChanged.connect(self._cursorPositionChanged)
```


**Connection and reasoning:** CompletionController supplies one 180 ms timer; retaining both timers would run duplicate jobs. Keep the following cursorPositionChanged connection for navigation workers.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 11 — Disable the native completion window

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** Only the custom completion UI should consume Enter and Tab. The threshold settings below become inert and may remain.

**BEFORE — copied source with immediate neighbours:**


```python
        self.setEolVisibility(False)

        self.setAutoCompletionSource(QsciScintilla.AcsAll)
        self.setAutoCompletionThreshold(2)
        self.setAutoCompletionCaseSensitivity(False)
```


**Exact OLD block to replace:**


```python
        self.setAutoCompletionSource(QsciScintilla.AcsAll)
```


**Code to REPLACE WITH — complete replacement:**

```python
        self.setAutoCompletionSource(QsciScintilla.AcsNone)
```


**AFTER — literal combined result with neighbours:**

```python
        self.setEolVisibility(False)

        self.setAutoCompletionSource(QsciScintilla.AcsNone)
        self.setAutoCompletionThreshold(2)
        self.setAutoCompletionCaseSensitivity(False)
```


**Connection and reasoning:** Only the custom completion UI should consume Enter and Tab. The threshold settings below become inert and may remain.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 12 — Remove the separate signature timer and worker

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** Every debounced snapshot asks Jedi for the current call, so hints update after commas, keyword arguments, Backspace and cursor movement, including multiline calls.

**BEFORE — copied source with immediate neighbours:**


```python
            self._ruff_hover_timer.timeout.connect(self._trigger_ruff_hover)
            
            # An owned timer can be stopped when Space/Enter dismisses help.
            self._signature_timer = QTimer(self)
            self._signature_timer.setSingleShot(True)
            self._signature_timer.setInterval(50)
            self._signature_timer.timeout.connect(self._trigger_signature_help)
            self.signature_helper = SignatureHelper()
            self.signature_helper.signature_ready.connect(self._on_signature_ready)
            self.signature_helper.signature_empty.connect(self._on_signature_empty)

            self.hover_helper = HoverHelper()
```


**Exact OLD block to remove:**


```python
            # An owned timer can be stopped when Space/Enter dismisses help.
            self._signature_timer = QTimer(self)
            self._signature_timer.setSingleShot(True)
            self._signature_timer.setInterval(50)
            self._signature_timer.timeout.connect(self._trigger_signature_help)
            self.signature_helper = SignatureHelper()
            self.signature_helper.signature_ready.connect(self._on_signature_ready)
            self.signature_helper.signature_empty.connect(self._on_signature_empty)
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
            self._ruff_hover_timer.timeout.connect(self._trigger_ruff_hover)
            

            self.hover_helper = HoverHelper()
```


**Connection and reasoning:** Every debounced snapshot asks Jedi for the current call, so hints update after commas, keyword arguments, Backspace and cursor movement, including multiline calls.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 13 — Remove the old name-only completion wiring

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** The new controller is constructed at the END of __init__, after snippets and the lexer are available. Do not construct it here.

**BEFORE — copied source with immediate neighbours:**


```python
            self._apply_theme_editor_style()

            self._api = QsciAPIs(self.py_lexer)
            self.auto_completer = AutoCompleter(
                str(self.full_path) if self.full_path else None, self._api
            )
            self.auto_completer.completions_ready.connect(self._apply_completions)
            self.auto_completer.error.connect(self._handle_completion_error)

            self.setLexer(self.py_lexer)
```


**Exact OLD block to remove:**


```python
            self._api = QsciAPIs(self.py_lexer)
            self.auto_completer = AutoCompleter(
                str(self.full_path) if self.full_path else None, self._api
            )
            self.auto_completer.completions_ready.connect(self._apply_completions)
            self.auto_completer.error.connect(self._handle_completion_error)
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
            self._apply_theme_editor_style()


            self.setLexer(self.py_lexer)
```


**Connection and reasoning:** The new controller is constructed at the END of __init__, after snippets and the lexer are available. Do not construct it here.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 14 — Install the complete feature in PythonEditor.__init__

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `__init__`; locate the exact block below. These edits are cumulative.

**Why:** This is the activation step: construction connects text/caret signals, result signals and popup actions. The compatibility alias is the same worker, not a second instance. All editor tabs created by MainWindow now receive this feature.

**BEFORE — copied source with immediate neighbours:**


```python
        self.references_finder.error.connect(self._references_error)
        # A result computed from older buffer contents must never be displayed.
        self.textChanged.connect(self.references_finder.invalidate)
        
    def _apply_theme_editor_style(self):
```


**Exact OLD block to replace:**


```python
        self.textChanged.connect(self.references_finder.invalidate)
```


**Code to REPLACE WITH — complete replacement:**

```python
        self.textChanged.connect(self.references_finder.invalidate)

        if self.is_python_file:
            self.completion = CompletionController(self)
            # Preserve MainWindow's Save As/rename and shutdown access point.
            self.auto_completer = self.completion.worker
```


**AFTER — literal combined result with neighbours:**

```python
        self.references_finder.error.connect(self._references_error)
        # A result computed from older buffer contents must never be displayed.
        self.textChanged.connect(self.references_finder.invalidate)

        if self.is_python_file:
            self.completion = CompletionController(self)
            # Preserve MainWindow's Save As/rename and shutdown access point.
            self.auto_completer = self.completion.worker
        
    def _apply_theme_editor_style(self):
```


**Connection and reasoning:** This is the activation step: construction connects text/caret signals, result signals and popup actions. The compatibility alias is the same worker, not a second instance. All editor tabs created by MainWindow now receive this feature.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 15 — Connect theme refresh

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `_apply_theme_editor_style`; locate the exact block below. These edits are cumulative.

**Why:** This method also runs before the controller exists, hence hasattr. Later MainWindow theme swaps refresh the popup palette/font through the same hook.

**BEFORE — copied source with immediate neighbours:**


```python
        self.setUnmatchedBraceForegroundColor(QColor("#ffffff"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8b2028"))
        if hasattr(self, "documentation_popup") and self.documentation_popup:
            self.documentation_popup.set_documentation_font(f)

    def _cancel_documentation(self):
```


**Exact OLD block to replace:**


```python
        if hasattr(self, "documentation_popup") and self.documentation_popup:
            self.documentation_popup.set_documentation_font(f)
```


**Code to REPLACE WITH — complete replacement:**

```python
        if hasattr(self, "documentation_popup") and self.documentation_popup:
            self.documentation_popup.set_documentation_font(f)
        if hasattr(self, "completion"):
            self.completion.apply_theme()
```


**AFTER — literal combined result with neighbours:**

```python
        self.setUnmatchedBraceForegroundColor(QColor("#ffffff"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8b2028"))
        if hasattr(self, "documentation_popup") and self.documentation_popup:
            self.documentation_popup.set_documentation_font(f)
        if hasattr(self, "completion"):
            self.completion.apply_theme()

    def _cancel_documentation(self):
```


**Connection and reasoning:** This method also runs before the controller exists, hence hasattr. Later MainWindow theme swaps refresh the popup palette/font through the same hook.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 16 — Replace PythonEditor.keyPressEvent

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `keyPressEvent`; locate the exact block below. These edits are cumulative.

**Why:** Keep the original Ctrl+X whole-line behavior, F12 navigation and _handle_python_return. No callable-name regex is needed to guess signature context; Jedi now determines it from the snapshot.

**BEFORE — copied source with immediate neighbours:**


```python
        return not (previous.isalnum() or previous in "_.")

    def keyPressEvent(self, event: QKeyEvent) -> None:
            """Handle editor shortcuts, indentation, and signature scheduling."""
            # Do this before early returns for completion acceptance/indentation.
            if event.key() == Qt.Key.Key_Tab and self.snippets.handle_tab(False):
                return
            if event.key() == Qt.Key.Key_Backtab and self.snippets.handle_tab(True):
                return
            if event.key() == Qt.Key.Key_Escape and self.snippets.active:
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
        """Cancel scheduled annd in-flight signature help and hide its tooltip."""
```


**Exact OLD block to replace:**


```python
    def keyPressEvent(self, event: QKeyEvent) -> None:
            """Handle editor shortcuts, indentation, and signature scheduling."""
            # Do this before early returns for completion acceptance/indentation.
            if event.key() == Qt.Key.Key_Tab and self.snippets.handle_tab(False):
                return
            if event.key() == Qt.Key.Key_Backtab and self.snippets.handle_tab(True):
                return
            if event.key() == Qt.Key.Key_Escape and self.snippets.active:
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


**Code to REPLACE WITH — complete replacement:**

```python
    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Route snippets and completion before normal editor shortcuts/newlines.

        Snippet fields retain Tab/Backtab/Escape. A visible completion consumes
        Enter; when there is no list, the existing Python indentation runs.
        Text changes schedule analysis through the controller's signal wiring.
        """
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if hasattr(self, "completion") and self.completion.handle_key(event):
            return
        if event.key() == Qt.Key_F12:
            self.goto_definition()
            return
        if (event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_X
                and not self.hasSelectedText()):
            line, _column = self.getCursorPosition()
            self.setSelection(line, 0, line, self.lineLength(line))
            self.cut()
            return
        if (self.is_python_file and event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and event.modifiers() == Qt.NoModifier and not self.hasSelectedText()):
            self._handle_python_return()
            return
        super().keyPressEvent(event)
```


**AFTER — literal combined result with neighbours:**

```python
        return not (previous.isalnum() or previous in "_.")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Route snippets and completion before normal editor shortcuts/newlines.

        Snippet fields retain Tab/Backtab/Escape. A visible completion consumes
        Enter; when there is no list, the existing Python indentation runs.
        Text changes schedule analysis through the controller's signal wiring.
        """
        if event.key() == Qt.Key_Tab and self.snippets.handle_tab(False):
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if event.key() == Qt.Key_Backtab and self.snippets.handle_tab(True):
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if event.key() == Qt.Key_Escape and self.snippets.active:
            self.snippets.cancel()
            if hasattr(self, "completion"):
                self.completion.dismiss()
            return
        if hasattr(self, "completion") and self.completion.handle_key(event):
            return
        if event.key() == Qt.Key_F12:
            self.goto_definition()
            return
        if (event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_X
                and not self.hasSelectedText()):
            line, _column = self.getCursorPosition()
            self.setSelection(line, 0, line, self.lineLength(line))
            self.cut()
            return
        if (self.is_python_file and event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and event.modifiers() == Qt.NoModifier and not self.hasSelectedText()):
            self._handle_python_return()
            return
        super().keyPressEvent(event)

    def _dismiss_signature(self):
        """Cancel scheduled annd in-flight signature help and hide its tooltip."""
```


**Connection and reasoning:** Keep the original Ctrl+X whole-line behavior, F12 navigation and _handle_python_return. No callable-name regex is needed to guess signature context; Jedi now determines it from the snapshot.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 17 — Replace the old signature-help handlers and focus-out hook

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `_dismiss_signature`; locate the exact block below. These edits are cumulative.

**Why:** Remove _trigger_signature_help, _on_signature_ready and _on_signature_empty as part of this exact block. The application event filter now handles focus loss. Existing right-click documentation still calls _dismiss_signature safely.

**BEFORE — copied source with immediate neighbours:**


```python
        super().keyPressEvent(event)

    def _dismiss_signature(self):
        """Cancel scheduled annd in-flight signature help and hide its tooltip."""
        self._signature_timer.stop()
        self.signature_helper.invalidate()
        QToolTip.hideText()
        
    def focusOutEvent(self, event):
        """Prevent signature results from following focus into another panel."""
        if self.is_python_file:
            self._dismiss_signature()
        super().focusOutEvent(event)
        
    
    def _trigger_signature_help(self):
        """Run Jedi signature lookup at the current cursor position."""
        if self._shutting_down or self._loading_text:
            return
        line, index = self.getCursorPosition()
        text = self.text()
        if not text.strip():
            return
        file_path = str(self.full_path) if self.full_path else None
        self.signature_helper.get_signatures(line + 1, index, text, file_path)

    def _on_signature_ready(self, generation: int, signature: str):
        """Show the signature popup as a tooltip near the cursor."""
        if self._shutting_down or generation != self.signature_helper.generation:
            return

        # BUGFIX: self.cursorPos() does not exist in the PyQt5 QScintilla
        # binding -> AttributeError (hard crash inside a Qt slot) every time
        # a signature became ready. Query the caret's pixel position through
        # SendScintilla instead:
        #   2008 = SCI_GETCURRENTPOS (byte offset of the caret)
        #   2164 = SCI_POINTXFROMPOSITION, 2165 = SCI_POINTYFROMPOSITION
        from PyQt5.QtCore import QPoint

        caret = self.SendScintilla(2008)
        point = self.mapToGlobal(QPoint(
            self.SendScintilla(2164, 0, caret),
            self.SendScintilla(2165, 0, caret) - 20,  # slightly above the caret line
        ))
        QToolTip.showText(point, signature, self)

    def _on_signature_empty(self, generation: int):
        """No signature available -> hide tooltip."""
        if generation == self.signature_helper.generation:
            QToolTip.hideText()

    def setTextSafely(self, text: str):
        self._loading_text = True
```


**Exact OLD block to replace:**


```python
    def _dismiss_signature(self):
        """Cancel scheduled annd in-flight signature help and hide its tooltip."""
        self._signature_timer.stop()
        self.signature_helper.invalidate()
        QToolTip.hideText()
        
    def focusOutEvent(self, event):
        """Prevent signature results from following focus into another panel."""
        if self.is_python_file:
            self._dismiss_signature()
        super().focusOutEvent(event)
        
    
    def _trigger_signature_help(self):
        """Run Jedi signature lookup at the current cursor position."""
        if self._shutting_down or self._loading_text:
            return
        line, index = self.getCursorPosition()
        text = self.text()
        if not text.strip():
            return
        file_path = str(self.full_path) if self.full_path else None
        self.signature_helper.get_signatures(line + 1, index, text, file_path)

    def _on_signature_ready(self, generation: int, signature: str):
        """Show the signature popup as a tooltip near the cursor."""
        if self._shutting_down or generation != self.signature_helper.generation:
            return

        # BUGFIX: self.cursorPos() does not exist in the PyQt5 QScintilla
        # binding -> AttributeError (hard crash inside a Qt slot) every time
        # a signature became ready. Query the caret's pixel position through
        # SendScintilla instead:
        #   2008 = SCI_GETCURRENTPOS (byte offset of the caret)
        #   2164 = SCI_POINTXFROMPOSITION, 2165 = SCI_POINTYFROMPOSITION
        from PyQt5.QtCore import QPoint

        caret = self.SendScintilla(2008)
        point = self.mapToGlobal(QPoint(
            self.SendScintilla(2164, 0, caret),
            self.SendScintilla(2165, 0, caret) - 20,  # slightly above the caret line
        ))
        QToolTip.showText(point, signature, self)

    def _on_signature_empty(self, generation: int):
        """No signature available -> hide tooltip."""
        if generation == self.signature_helper.generation:
            QToolTip.hideText()
```


**Code to REPLACE WITH — complete replacement:**

```python
    def _dismiss_signature(self):
        """Dismiss completion/call help before right-click documentation or shutdown."""
        if hasattr(self, "completion"):
            self.completion.dismiss()
        QToolTip.hideText()
```


**AFTER — literal combined result with neighbours:**

```python
        super().keyPressEvent(event)

    def _dismiss_signature(self):
        """Dismiss completion/call help before right-click documentation or shutdown."""
        if hasattr(self, "completion"):
            self.completion.dismiss()
        QToolTip.hideText()

    def setTextSafely(self, text: str):
        self._loading_text = True
```


**Connection and reasoning:** Remove _trigger_signature_help, _on_signature_ready and _on_signature_empty as part of this exact block. The application event filter now handles focus loss. Existing right-click documentation still calls _dismiss_signature safely.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 18 — Invalidate results before blocked-signal file loading

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `setTextSafely`; locate the exact block below. These edits are cumulative.

**Why:** setTextSafely blocks textChanged; without this explicit dismissal an old result could survive a load at the same caret offset. Keep all existing Ruff, folding and minimap synchronization below.

**BEFORE — copied source with immediate neighbours:**


```python
        QToolTip.hideText()

    def setTextSafely(self, text: str):
        self._loading_text = True
        try:
            self.blockSignals(True)
```


**Exact OLD block to replace:**


```python
    def setTextSafely(self, text: str):
        self._loading_text = True
```


**Code to REPLACE WITH — complete replacement:**

```python
    def setTextSafely(self, text: str):
        if hasattr(self, "completion"):
            self.completion.dismiss()
        self._loading_text = True
```


**AFTER — literal combined result with neighbours:**

```python
        QToolTip.hideText()

    def setTextSafely(self, text: str):
        if hasattr(self, "completion"):
            self.completion.dismiss()
        self._loading_text = True
        try:
            self.blockSignals(True)
```


**Connection and reasoning:** setTextSafely blocks textChanged; without this explicit dismissal an old result could survive a load at the same caret offset. Keep all existing Ruff, folding and minimap synchronization below.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 19 — Remove old completion methods and preserve navigation invalidation

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `_cursorPositionChanged`; locate the exact block below. These edits are cumulative.

**Why:** This exact replacement also removes _trigger_autocomplete, _apply_completions and _handle_completion_error. No remaining signal calls them; the new controller owns their responsibilities.

**BEFORE — copied source with immediate neighbours:**


```python


    def _cursorPositionChanged(self, line: int, index: int) -> None:
        """Called when the cursor moves. Starts a debounce timer instead
        of immediately running Jedi analysis."""
        if not self.is_python_file or self._loading_text or self._shutting_down:
            return
        # Store the position and restart the timer
        # will fire 300ms after the LAST cursor movement
        # If the user keeps moving the cursor, the timer keeps resetting
        self._pending_line = line
        self._pending_index = index
        for helper_name in ("auto_completer", "signature_helper", "definition_finder", "references_finder"):
            helper = getattr(self, helper_name, None)
            if helper is not None:
                helper.invalidate()
        self._autocomplete_timer.start()

    def _trigger_autocomplete(self):
        """Called 300ms after the cursor stopped moving. Now run Jedi."""
        if self._shutting_down or self._loading_text:
            return
        text = self.text()
        if not text.strip():
            return
        self.auto_completer.get_completions(self._pending_line + 1, self._pending_index, text)

    def _apply_completions(self, generation, names):
        if self._shutting_down or generation != self.auto_completer.generation:
            return
        self._api.clear()
        for name in names:
            self._api.add(name)
        self._api.prepare()
        if generation == self._manual_completion_generation:
            self._manual_completion_generation = None
            self.autoCompleteFromAPIs()

    def _handle_completion_error(self, err: str):
        if not self._shutting_down:
            print("Autocomplete error:", err)

    def _analysis_workers(self):
        """Return every per-editor QThread that must outlive the tab."""
```


**Exact OLD block to replace:**


```python
    def _cursorPositionChanged(self, line: int, index: int) -> None:
        """Called when the cursor moves. Starts a debounce timer instead
        of immediately running Jedi analysis."""
        if not self.is_python_file or self._loading_text or self._shutting_down:
            return
        # Store the position and restart the timer
        # will fire 300ms after the LAST cursor movement
        # If the user keeps moving the cursor, the timer keeps resetting
        self._pending_line = line
        self._pending_index = index
        for helper_name in ("auto_completer", "signature_helper", "definition_finder", "references_finder"):
            helper = getattr(self, helper_name, None)
            if helper is not None:
                helper.invalidate()
        self._autocomplete_timer.start()

    def _trigger_autocomplete(self):
        """Called 300ms after the cursor stopped moving. Now run Jedi."""
        if self._shutting_down or self._loading_text:
            return
        text = self.text()
        if not text.strip():
            return
        self.auto_completer.get_completions(self._pending_line + 1, self._pending_index, text)

    def _apply_completions(self, generation, names):
        if self._shutting_down or generation != self.auto_completer.generation:
            return
        self._api.clear()
        for name in names:
            self._api.add(name)
        self._api.prepare()
        if generation == self._manual_completion_generation:
            self._manual_completion_generation = None
            self.autoCompleteFromAPIs()

    def _handle_completion_error(self, err: str):
        if not self._shutting_down:
            print("Autocomplete error:", err)
```


**Code to REPLACE WITH — complete replacement:**

```python
    def _cursorPositionChanged(self, line: int, index: int) -> None:
        """Invalidate navigation queries; completion has its own signal connection."""
        if not self.is_python_file or self._loading_text or self._shutting_down:
            return
        for helper_name in ("definition_finder", "references_finder"):
            helper = getattr(self, helper_name, None)
            if helper is not None:
                helper.invalidate()
```


**AFTER — literal combined result with neighbours:**

```python


    def _cursorPositionChanged(self, line: int, index: int) -> None:
        """Invalidate navigation queries; completion has its own signal connection."""
        if not self.is_python_file or self._loading_text or self._shutting_down:
            return
        for helper_name in ("definition_finder", "references_finder"):
            helper = getattr(self, helper_name, None)
            if helper is not None:
                helper.invalidate()

    def _analysis_workers(self):
        """Return every per-editor QThread that must outlive the tab."""
```


**Connection and reasoning:** This exact replacement also removes _trigger_autocomplete, _apply_completions and _handle_completion_error. No remaining signal calls them; the new controller owns their responsibilities.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 20 — Remove the retired worker from the shutdown inventory

**Operation:** REMOVE. **File:** `python_editor/pythoneditor.py`. **Where:** `_analysis_workers`; locate the exact block below. These edits are cumulative.

**Why:** The auto_completer alias already points to the combined worker. List it only once.

**BEFORE — copied source with immediate neighbours:**


```python
            "definition_finder",
            "hover_helper",
            "signature_helper",
            "references_finder",
        )
```


**Exact OLD block to remove:**


```python
            "signature_helper",
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
            "definition_finder",
            "hover_helper",
            "references_finder",
        )
```


**Connection and reasoning:** The auto_completer alias already points to the combined worker. List it only once.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 21 — Connect controller shutdown

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `shutdown`; locate the exact block below. These edits are cumulative.

**Why:** Stop timers before waiting on workers. Existing _analysis_workers and _check_shutdown_complete retain the tab until the running Jedi call returns; never call terminate or wait on the GUI thread.

**BEFORE — copied source with immediate neighbours:**


```python
        self.minimap.shutdown()
        self._loading_text = True
        self._autocomplete_timer.stop()
        self.folding_controller._timer.stop()
        if self.is_python_file:
```


**Exact OLD block to replace:**


```python
        self._autocomplete_timer.stop()
```


**Code to REPLACE WITH — complete replacement:**

```python
        if hasattr(self, "completion"):
            self.completion.shutdown()
```


**AFTER — literal combined result with neighbours:**

```python
        self.minimap.shutdown()
        self._loading_text = True
        if hasattr(self, "completion"):
            self.completion.shutdown()
        self.folding_controller._timer.stop()
        if self.is_python_file:
```


**Connection and reasoning:** Stop timers before waiting on workers. Existing _analysis_workers and _check_shutdown_complete retain the tab until the running Jedi call returns; never call terminate or wait on the GUI thread.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 22 — Remove the retired timer from cleanup

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `shutdown`; locate the exact block below. These edits are cumulative.

**Why:** The single-element tuple requires the trailing comma. The Ruff hover timer still needs cleanup.

**BEFORE — copied source with immediate neighbours:**


```python
            self.documentation_popup.dismiss()
            self._dismiss_signature()
        for timer_name in ("_signature_timer", "_ruff_hover_timer"):
            timer = getattr(self, timer_name, None)
            if timer is not None:
```


**Exact OLD block to replace:**


```python
        for timer_name in ("_signature_timer", "_ruff_hover_timer"):
```


**Code to REPLACE WITH — complete replacement:**

```python
        for timer_name in ("_ruff_hover_timer",):
```


**AFTER — literal combined result with neighbours:**

```python
            self.documentation_popup.dismiss()
            self._dismiss_signature()
        for timer_name in ("_ruff_hover_timer",):
            timer = getattr(self, timer_name, None)
            if timer is not None:
```


**Connection and reasoning:** The single-element tuple requires the trailing comma. The Ruff hover timer still needs cleanup.

**Verify this step:** Run `python -m py_compile python_editor/pythoneditor.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 23 — Remove native API-list rebuilding from MainWindow._apply_editor_settings

**Operation:** REMOVE. **File:** `main.py`. **Where:** `_apply_editor_settings`; locate the exact block below. These edits are cumulative.

**Why:** The preceding editor._apply_theme_editor_style() already updates the custom popup. Save As/rename assignments to auto_completer.file_path can stay: the alias exists, and actual request context always reads editor.full_path.

**BEFORE — copied source with immediate neighbours:**


```python
            editor._apply_theme_editor_style()

            # QsciAPIs is bound to the lexer instance it was created with,
            # so reattach a fresh one to the new lexer. The AutoCompleter
            # thread repopulates the word list as soon as the user types.
            from PyQt5.Qsci import QsciAPIs

            if getattr(editor, "_api", None) is not None:
                editor._api = QsciAPIs(editor.py_lexer)
                editor.auto_completer.api = editor._api

        # BUGFIX (phantom strings after theme switches): setLexer() does NOT
```


**Exact OLD block to remove:**


```python
            # QsciAPIs is bound to the lexer instance it was created with,
            # so reattach a fresh one to the new lexer. The AutoCompleter
            # thread repopulates the word list as soon as the user types.
            from PyQt5.Qsci import QsciAPIs

            if getattr(editor, "_api", None) is not None:
                editor._api = QsciAPIs(editor.py_lexer)
                editor.auto_completer.api = editor._api
```


**Code to REMOVE:** Delete exactly the OLD block above. Insert no replacement text; preserve the neighbouring lines shown in AFTER.


**AFTER — literal combined result with neighbours:**

```python
            editor._apply_theme_editor_style()


        # BUGFIX (phantom strings after theme switches): setLexer() does NOT
```


**Connection and reasoning:** The preceding editor._apply_theme_editor_style() already updates the custom popup. Save As/rename assignments to auto_completer.file_path can stay: the alias exists, and actual request context always reads editor.full_path.

**Verify this step:** Run `python -m py_compile main.py`. Expect successful syntax compilation. Do not launch the application between these cumulative integration edits; finish all steps, then run the runtime tests and acceptance sequence.


### IMPLEMENTATION STEP 24 — CREATE `tests/test_rich_completion.py`

**Operation:** CREATE. **Where:** directly inside the existing `tests` directory.

**Why:** Verify the worker/UI behavior and actual PythonEditor installation, not just isolated record formatting.

**BEFORE:** This test file does not exist in the inspected baseline.

**Code to ADD — complete file contents:**


```python
"""Focused regressions using real PyQt5/QScintilla and Jedi, without the main window.

Run from the repository root: python -m unittest discover -s tests -p test_rich_completion.py -v
Use QT_QPA_PLATFORM=offscreen only for headless CI. These tests do not prove
Windows window-manager behavior or the latency of your full main.py workload.
"""
import time
import unittest
from types import SimpleNamespace
from threading import Event

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from PyQt5.Qsci import QsciScintilla

from code_intelligence.completion_data import (Snapshot, Suggestion, CallSignature,
    cursor_coordinates, replacement_range, should_complete, signature_html)
from code_intelligence.completion_worker import CompletionWorker
from code_intelligence.completion_controller import CompletionController

APP = QApplication.instance() or QApplication([])


def pump_until(predicate, seconds=12):
    """Process queued Qt signals until an assertion condition or a bounded timeout."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError('Timed out waiting for Qt/Jedi')


def snapshot(code, caret=None, token=1, offer=True):
    """Build realistic immutable input without an editor widget."""
    caret = len(code.encode('utf-8')) if caret is None else caret
    line, column = cursor_coordinates(code, caret)
    return Snapshot(token, code, None, None, None, caret, line, column, offer)


class DataTests(unittest.TestCase):
    """Position and rendering rules should be independently reproducible."""
    def test_unicode_and_crlf(self):
        self.assertEqual(cursor_coordinates('ä = "😀"\r\nfü', len('ä = "😀"\r\nfü'.encode())), (2, 2))
        self.assertEqual(cursor_coordinates('x\r\n', 3), (2, 0))

    def test_trigger(self):
        self.assertTrue(should_complete('self.'))
        self.assertTrue(should_complete('    grö'))
        self.assertFalse(should_complete('f('))
        self.assertFalse(should_complete('a'))

    def test_replace_unicode_middle(self):
        code = 'ä = "😀"; größe'
        caret = len('ä = "😀"; grö'.encode())
        s = snapshot(code, caret)
        item = Suggestion(0, 'größer', 'größer', 'function', 3)
        a, b = replacement_range(s, item)
        result = code.encode()[:a] + item.insertion.encode() + code.encode()[b:]
        self.assertEqual(result.decode(), 'ä = "😀"; größer')

    def test_keyword_argument_does_not_duplicate_equal(self):
        s = snapshot('f(tim=3)', len('f(tim'.encode()))
        item = Suggestion(0, 'timeout', 'timeout=', 'param', 3)
        a, b = replacement_range(s, item)
        self.assertEqual((s.code.encode()[:a] + item.insertion.encode() + s.code.encode()[b:]).decode(), 'f(timeout=3)')

    def test_zero_prefix_does_not_erase_left_text(self):
        s = snapshot('self.')
        self.assertEqual(replacement_range(s, Suggestion(0, 'run', 'run', 'function', 0)), (5, 5))

    def test_signature_escapes_source_and_marks_active(self):
        html = signature_html((CallSignature('f(a="<tag>", **kwargs)', 'f', ('a="<tag>"', '**kwargs'), 1),))
        self.assertIn('&lt;tag&gt;', html)
        self.assertIn('<b>**kwargs</b>', html)
        self.assertNotIn('<tag>', html)


class WorkerTests(unittest.TestCase):
    """Exercise real Jedi results and queued Qt signal delivery."""
    def setUp(self):
        self.worker = CompletionWorker()
        self.addCleanup(self.close_worker)

    def close_worker(self):
        self.worker.shutdown()
        pump_until(lambda: not self.worker.isRunning())
        APP.processEvents()

    def test_list_then_selected_documentation(self):
        code = 'def greet(name: str, count=1, *args, **kwargs) -> str:\n    """A greeting."""\n    return name\ngre'
        s = snapshot(code)
        results, details, failures = [], [], []
        self.worker.completed.connect(lambda snap, rows: results.append((snap, rows)))
        self.worker.detailed.connect(lambda snap, row: details.append(row))
        self.worker.failed.connect(lambda snap, text: failures.append(text))
        self.worker.submit('analysis', s)
        pump_until(lambda: bool(results or failures))
        self.assertEqual(failures, [])
        item = next(item for item in results[0][1] if item.name == 'greet')
        self.assertEqual(item.prefix_length, 3)
        self.worker.submit('details', s, (item.ordinal,), item.ordinal)
        pump_until(lambda: bool(details or failures))
        self.assertEqual(failures, [])
        self.assertIn('A greeting.', details[0].documentation)
        self.assertIn('*args', details[0].signatures[0])
        self.assertIn('**kwargs', details[0].signatures[0])
        self.assertIn('count=1', details[0].signatures[0])

    def test_active_keyword_parameter(self):
        code = 'def f(a, b=2, *, flag=True):\n    pass\nf(1, flag='
        results = []
        self.worker.signatures.connect(lambda snap, calls: results.append(calls))
        self.worker.submit('analysis', snapshot(code, offer=False))
        pump_until(lambda: bool(results))
        call = results[0][0]
        self.assertEqual(call.parameters[call.active], 'flag=True')

    def test_all_overloads(self):
        code = ('from typing import overload\n@overload\ndef f(x: int) -> int: ...\n'
                '@overload\ndef f(x: str) -> str: ...\ndef f(x):\n    return x\nf(')
        results = []
        self.worker.signatures.connect(lambda snap, calls: results.append(calls))
        self.worker.submit('analysis', snapshot(code, offer=False))
        pump_until(lambda: bool(results))
        self.assertEqual(len(results[0]), 2)
        self.assertTrue(any('int' in call.text for call in results[0]))
        self.assertTrue(any('str' in call.text for call in results[0]))

    def test_invalidated_running_job_and_latest_mailbox(self):
        self.close_worker()
        entered, release = Event(), Event()
        class ControlledWorker(CompletionWorker):
            def _evaluate(inner, job):
                entered.set()
                release.wait(3)
                if not inner._obsolete(job[0]):
                    inner.completed.emit(job[2], ())
        self.worker = ControlledWorker()
        results = []
        self.worker.completed.connect(lambda snap, rows: results.append(snap.token))
        self.worker.submit('analysis', snapshot('a', token=1))
        pump_until(entered.is_set)
        self.worker.invalidate()
        self.worker.submit('analysis', snapshot('ab', token=2))
        self.worker.submit('analysis', snapshot('abc', token=3))
        release.set()
        pump_until(lambda: bool(results))
        self.assertEqual(results, [3])


class EditorHarness(QsciScintilla):
    """Minimal real Scintilla host; unrelated app services are intentionally absent."""
    def __init__(self):
        super().__init__()
        self.setUtf8(True)
        self.setAutoCompletionSource(self.AcsNone)
        self.is_python_file = True
        self._loading_text = False
        self._shutting_down = False
        self.full_path = None
        self.snippets = SimpleNamespace(active=False)
        self.completion = CompletionController(self)

    def keyPressEvent(self, event):
        if not self.completion.handle_key(event):
            super().keyPressEvent(event)


class ControllerTests(unittest.TestCase):
    """Validate focus, insertion, stale replies and lifetime with actual widgets."""
    def setUp(self):
        self.editor = EditorHarness()
        self.editor.resize(700, 500)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)
        self.c = self.editor.completion
        self.addCleanup(self.close_editor)

    def close_editor(self):
        self.c.shutdown()
        pump_until(lambda: not self.c.worker.isRunning())
        self.editor.close()
        APP.processEvents()

    def install_result(self, code='pri', caret=None, item=None):
        e = self.editor
        e.setText(code)
        e.SendScintilla(e.SCI_EMPTYUNDOBUFFER)
        caret = len(code.encode()) if caret is None else caret
        e.SendScintilla(e.SCI_SETSEL, caret, caret)
        self.c.dismiss()
        s = snapshot(code, caret, self.c._token)
        self.c._snapshot = s
        item = item or Suggestion(0, 'print', 'print', 'function', 3)
        self.c._completed(s, (item,))
        return s

    def test_accept_and_one_undo(self):
        self.install_result()
        self.assertTrue(self.c.popup.isVisible())
        self.assertTrue(self.editor.hasFocus())
        self.c.accept()
        self.assertEqual(self.editor.text(), 'print')
        self.editor.undo()
        self.assertEqual(self.editor.text(), 'pri')

    def test_unicode_middle_accept(self):
        code = 'ä = "😀"; größe'
        self.install_result(code, len('ä = "😀"; grö'.encode()),
                            Suggestion(0, 'größer', 'größer', 'function', 3))
        self.c.accept()
        self.assertEqual(self.editor.text(), 'ä = "😀"; größer')

    def test_escape_rejects_late_list(self):
        s = self.install_result()
        QTest.keyClick(self.editor, Qt.Key_Escape)
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())

    def test_same_length_edit_invalidates(self):
        s = self.install_result()
        self.editor.setText('abs')
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())

    def test_path_change_rejects_old_result(self):
        s = self.install_result()
        self.editor.full_path = '/tmp/renamed.py'
        self.assertFalse(self.c._current(s))

    def test_snippet_tab_takes_precedence(self):
        self.install_result()
        self.editor.snippets.active = True
        from PyQt5.QtGui import QKeyEvent
        event = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Tab, Qt.NoModifier)
        self.assertFalse(self.c.handle_key(event))
        self.assertEqual(self.editor.text(), 'pri')

    def test_real_end_to_end_list_details(self):
        self.editor.setText('class A:\n    def method(self, count=1):\n        """Method docs."""\n        pass\na = A()\na.met')
        end = len(self.editor.text().encode())
        self.editor.SendScintilla(self.editor.SCI_SETSEL, end, end)
        self.c.dismiss()
        self.c._request(manual=True)
        pump_until(lambda: self.c.popup.isVisible())
        pump_until(lambda: 'Method docs.' in self.c.popup.docs.toPlainText())
        self.assertIn('count=1', self.c.popup.docs.toPlainText())
        QTest.keyClick(self.editor, Qt.Key_Return)
        self.assertTrue(self.editor.text().endswith('a.method'))

    def test_shutdown_rejects_late_result(self):
        s = self.install_result()
        self.c.shutdown()
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())


class RealEditorTests(unittest.TestCase):
    """Check the actual repository PythonEditor constructor and integration edits."""
    def setUp(self):
        from python_editor.pythoneditor import PythonEditor
        self.editor = PythonEditor()
        self.editor.resize(900, 600)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)
        self.addCleanup(self.close_editor)

    def close_editor(self):
        self.editor.shutdown()
        pump_until(lambda: not any(w.isRunning() for w in self.editor._analysis_workers()))
        self.editor.close()
        APP.processEvents()

    def test_constructor_wires_one_worker_and_real_key_acceptance(self):
        e = self.editor
        self.assertIs(e.auto_completer, e.completion.worker)
        self.assertEqual(e._analysis_workers().count(e.completion.worker), 1)
        self.assertFalse(hasattr(e, 'signature_helper'))
        e.setTextSafely('def hello(name):\n    """Hello docs."""\n    return name\nhel')
        e.setCursorPosition(3, 3)
        QTest.keyClick(e, Qt.Key_Space, Qt.ControlModifier)
        pump_until(lambda: e.completion.popup.isVisible())
        pump_until(lambda: 'Hello docs.' in e.completion.popup.docs.toPlainText())
        QTest.keyClick(e, Qt.Key_Return)
        self.assertTrue(e.text().endswith('hello'))
        self.assertFalse(e.text().endswith('hello\n'))

    def test_blocked_load_invalidates_snapshot(self):
        e = self.editor
        e.setTextSafely('pri')
        e.setCursorPosition(0, 3)
        e.completion.dismiss()
        e.completion._request(manual=True)
        old = e.completion._snapshot
        e.setTextSafely('abs')
        self.assertFalse(e.completion._current(old))

    def test_return_without_completion_preserves_indentation(self):
        e = self.editor
        e.setTextSafely('if True:')
        e.setCursorPosition(0, 8)
        e.completion.dismiss()
        QTest.keyClick(e, Qt.Key_Return)
        self.assertEqual(e.text().replace('\r\n', '\n'), 'if True:\n    ')

    def test_snippet_tab_uses_actual_controller(self):
        e = self.editor
        e.setTextSafely('')
        e.snippets.insert('${1:first} ${2:second} $0')
        self.assertEqual(e.selectedText(), 'first')
        QTest.keyClick(e, Qt.Key_Tab)
        self.assertEqual(e.selectedText(), 'second')
        self.assertFalse(e.completion.popup.isVisible())

    def test_parameter_popup_updates_current_keyword(self):
        e = self.editor
        e.setTextSafely('def f(a, b=2, *, flag=True):\n    pass\nf(1, flag=')
        e.setCursorPosition(2, len('f(1, flag='))
        QTest.keyClick(e, Qt.Key_Space, Qt.ControlModifier | Qt.ShiftModifier)
        pump_until(lambda: e.completion.parameters.isVisible())
        self.assertIn('Current argument: flag=True', e.completion.parameters.browser.toPlainText())


if __name__ == '__main__':
    unittest.main()
```


**AFTER:** The complete test file is the block above.

**Verify:** Run `python -m unittest discover -s tests -p test_rich_completion.py -v`. Expected: 23 passing tests. The next lesson explains every test group and the remaining manual checks.

## LESSON 05: Verify the feature and understand what the tests prove

### Run the supplied tests

From the repository root, using the same environment you use to launch the editor:

```powershell
python -m unittest discover -s tests -p test_rich_completion.py -v
python -m py_compile code_intelligence/completion_data.py code_intelligence/completion_worker.py code_intelligence/completion_popup.py code_intelligence/completion_controller.py python_editor/pythoneditor.py main.py
python main.py
```

No lexer build is needed for these Python-only changes. The test runner uses `unittest`, already included with Python. Your existing runtime dependencies provide Jedi, Qt and QScintilla. Do not install PyQt6; this code uses your repository's PyQt5 API.

For **headless Linux CI only**, use:

```bash
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -p test_rich_completion.py -v
```

Do not set offscreen mode for normal desktop use. Offscreen tests can emit warnings about raising windows or propagating size hints; those warnings do not establish how your Windows window manager behaves.

### What was actually executed

| Check | Observed result |
| --- | --- |
| Source baseline | GitHub `main` and isolated checkout matched commit `0ebbd65cfbff77e9521f21b5ac744e13995acb36`. |
| Exact source edits | All 19 replacements matched once, applied sequentially, with their literal before/after context verified. |
| Python compilation | New modules, test module and changed editor/main files compiled successfully. |
| Runtime tests with Jedi 0.20.1 | **23 tests passed**, using PyQt5 5.15.11 and QScintilla 2.14.1 on Linux/Python 3.12. |
| Compatibility with Jedi 0.19.2 | The same **23 tests passed** with the older version cited in the original proposal. |
| Actual PythonEditor integration | Constructor, worker alias/lifetime, Ctrl+Space, Enter acceptance, blocked loading, existing snippets, existing indentation and the parameter popup ran in the real repository editor class. |
| Popup rendering | A popup captured from the actual PythonEditor displayed a resolved signature and docstring; its rendered output was visually inspected. |
| Full application / Windows | Not executed as a complete MainWindow session on your Windows machine. The manual acceptance checks below remain necessary. |
| Large-file latency | No before/after benchmark on your actual main.py workload was performed. This guide does not claim a numerical performance improvement. |

Both Jedi versions are inside your existing dependency range. This is compatibility evidence for those tested versions, not a guarantee for every future release allowed by the manifest.

### Test code walkthrough

`APP` ensures only one QApplication exists. `pump_until()` processes queued Qt events and waits briefly until a condition becomes true, with a deadline to turn a stuck worker into a visible test failure. This wait belongs in tests, never in the production typing path.

The `snapshot()` helper builds realistic immutable test requests using the same Unicode conversion as production. `DataTests` isolates conversion, triggering, insertion ranges and HTML safety so a failure can be localized without investigating widgets.

`WorkerTests.setUp()` creates a fresh worker and registers cleanup immediately. `close_worker()` requests shutdown and waits through the test event pump for natural completion. The tests use real Jedi for completions, documentation and signatures. Only the mailbox-race test substitutes `_evaluate()` with an event-controlled delay so the order of jobs is deterministic. It does not pretend that a sleeping fake is a Jedi performance measurement.

`EditorHarness` is a real QScintilla widget with only the minimal host attributes needed by the controller. Its `keyPressEvent()` follows the controller's consume-or-forward contract. This lets `ControllerTests` exercise widgets and signals independently of unrelated editor services. Its placeholder snippet state tests controller routing, while `RealEditorTests` separately verifies the actual SnippetController.

`ControllerTests.install_result()` constructs a deterministic current completion list for insertion/staleness tests, clearing the undo buffer first so the one-step undo assertion is meaningful. The real end-to-end test obtains its list and docs from Jedi instead. Cleanup always requests shutdown before closing the widget.

`RealEditorTests` imports and constructs the actual patched `PythonEditor`. No fake lexer, folding controller or snippet controller replaces those components. Ruff is omitted because the constructor permits `ruff_lsp_client=None` and this feature does not depend on it. `close_editor()` uses the production shutdown method and waits for the actual worker inventory.

| Test | Behavior protected |
| --- | --- |
| `test_unicode_and_crlf` | Umlauts, an emoji before the caret, CRLF and a final empty line use correct Jedi coordinates. |
| `test_trigger` | Dot and two-character prefixes trigger automatic lookup; a lone character/parenthesis does not request a completion list. |
| `test_replace_unicode_middle` | A non-ASCII identifier tail is replaced rather than duplicated. |
| `test_keyword_argument_does_not_duplicate_equal` | Accepting `timeout=` before an existing equals sign leaves one `=`. |
| `test_zero_prefix_does_not_erase_left_text` | A zero-length completion prefix after `self.` does not erase the left side. |
| `test_signature_escapes_source_and_marks_active` | Source-like HTML remains literal; the active parameter is emphasized. |
| `test_list_then_selected_documentation` | Real Jedi preserves signatures, defaults, `*args`, `**kwargs` and the selected docstring. |
| `test_active_keyword_parameter` | A keyword argument highlights the correct formal parameter rather than a comma-count guess. |
| `test_all_overloads` | Both typed overloads are returned. |
| `test_invalidated_running_job_and_latest_mailbox` | Obsolete running work is rejected and only the latest queued analysis survives. |
| `test_accept_and_one_undo` | A completion inserts correctly and one undo restores the previous text. |
| `test_unicode_middle_accept` | Actual Scintilla target replacement works with UTF-8 text. |
| `test_escape_rejects_late_list` | Escape prevents a late response from reopening the list. |
| `test_same_length_edit_invalidates` | Same-length edits still invalidate the old result. |
| `test_path_change_rejects_old_result` | A renamed/saved-as document rejects the old path's result. |
| `test_snippet_tab_takes_precedence` | The controller does not consume an active snippet's Tab. |
| `test_real_end_to_end_list_details` | Real Jedi results populate the GUI and keyboard acceptance inserts the method. |
| `test_shutdown_rejects_late_result` | Shutdown cannot be followed by a late visible list. |
| `test_constructor_wires_one_worker_and_real_key_acceptance` | The actual PythonEditor constructs one combined worker and routes Ctrl+Space/Enter. |
| `test_blocked_load_invalidates_snapshot` | Actual setTextSafely invalidates even with signals blocked. |
| `test_return_without_completion_preserves_indentation` | Enter still creates the correctly indented line when no completion is visible. |
| `test_snippet_tab_uses_actual_controller` | Existing snippet placeholder navigation remains functional in PythonEditor. |
| `test_parameter_popup_updates_current_keyword` | Actual Ctrl+Shift+Space displays the inferred current keyword parameter. |

### Manual acceptance sequence on your Windows editor

Use a temporary Python file in the selected workspace. This file is a test fixture, not an addition to the application package:

```python
from typing import overload

class Preview:
    def greet(self, name: str, count: int = 1, *args, loud: bool = False, **kwargs) -> str:
        """Build a greeting.

        name: Person to address.
        count: Number of greetings.
        args: Optional extra values.
        loud: Whether the result should be uppercase.
        kwargs: Additional application options.
        """
        result = " ".join([name] * count)
        return result.upper() if loud else result

    def try_completion(self):
        self.greet("Ada")

@overload
def convert(value: int) -> int: ...

@overload
def convert(value: str) -> str: ...

def convert(value):
    return value

preview = Preview()
preview.greet("Ada")
```

The `...` in the overload bodies is valid Python typing syntax for this fixture, not a missing feature implementation.

1. Inside `try_completion()`, type `self.` on a new indented line. Expect a list after the quiet period. Typing an incomplete expression is normal while editing; do not run the fixture in that state.
2. Select `greet` using arrows. Expect a signature preview and the docstring beside the list. Inspect `name`, `count`, `*args`, `loud` and `**kwargs` when Jedi exposes them. A bound method may omit `self`, which is appropriate.
3. Scroll through a large member list and confirm newly visible row previews load without moving selection unexpectedly. Click a row and confirm it inserts once.
4. Type `preview.gr`, invoke Ctrl+Space and accept `greet` with Enter. Expect no newline to be inserted by that Enter.
5. Type `(` after the method name. Expect the parameter panel. Type a string, then a comma; move among arguments and verify the active parameter updates after the quiet period. Use Ctrl+Shift+Space to view hints without a completion list covering them.
6. Try `preview.greet("Ada", loud=`. Expect the keyword parameter `loud` to be the current argument when inferred. Try a multiline call as well.
7. Type `convert(` and verify that both overloads appear in the scrollable parameter panel.
8. Accept a completion in the middle of a partially written identifier; press Ctrl+Z once. Expect only that acceptance to be undone.
9. Put an umlaut or emoji in a string before the completion on the same line. Verify insertion does not corrupt neighbouring characters.
10. Start a lookup, press Escape immediately, then wait. Expect no late popup. Repeat while switching tabs, focusing the terminal, and Alt+Tabbing to another application.
11. Insert an existing snippet and use Tab/Backtab through its placeholders. Expect snippet navigation, not accidental completion acceptance.
12. Change theme, then request a completion. Expect readable popup text and no second native completion list.
13. Use Save As/rename, then request completion in the new path. Confirm imports resolve in the selected project environment. Change the selected interpreter and make a fresh request; results from the old context must not be applied.
14. Reload a file while a lookup is running, then close a tab during another lookup. Expect no QThread-destroyed-while-running error and no obsolete popup after the load.
15. Open your large `main.py`, type continuously and compare typing responsiveness with a representative import/member completion. Record what you observe separately from the small-fixture results.

### Debugging by symptom

| Symptom | What to inspect first |
| --- | --- |
| No list at all | Check the controller construction step at the end of PythonEditor.__init__; confirm `hasattr(editor, 'completion')` and that the Python tab has focus. Try Ctrl+Space. |
| Two completion windows | Ensure `AcsAll` became `AcsNone` and the old QsciAPIs/AutoCompleter construction was removed. |
| Name list appears but no docs | Check detail timer/result signal wiring, then look for the `Jedi completion:` status message. A missing docstring is legitimate and should show its fallback. |
| Wrong project imports | Verify the chosen interpreter exists and has the expected dependencies/stubs; check MainWindow `_workspace_root` and `python_runner.interpreter`. A stale interpreter path is not fixed by rebuilding the lexer. |
| Enter creates a newline instead of accepting | Ensure the new `keyPressEvent()` calls `completion.handle_key()` before `_handle_python_return()`. |
| Tab inserts a completion instead of moving a snippet | Keep the explicit snippet checks before completion handling. |
| Popup reappears after Escape | Ensure dismissal increments the token, stops the timer and invalidates the worker; hiding only the widget is insufficient. |
| Wrong characters replaced | Inspect UTF-8 target bounds and Jedi character prefix length. Never substitute an LSP UTF-16 column here. |
| Underlines still absent | This chapter adds suggestions and hints, not a diagnostic provider. Basedpyright/Ruff diagnostic integration is a separate feature. |
| GUI still lags | Confirm no old completion/signature workers are constructed. Profile lexer, minimap, folding and analysis separately. Debounce and stale checks do not prove those other subsystems are fast. |
| Closing a tab crashes | Ensure the combined worker is present once in `_analysis_workers`, controller shutdown runs and existing MainWindow worker retirement is intact. |
| Hints seem to disappear while typing a name argument | The completion list temporarily takes priority; use Ctrl+Shift+Space to request parameter help explicitly. |
| Some member names are absent | Jedi depends on available source/types/stubs. `**kwargs` does not provide the names of all runtime-accepted options. |

### Performance choices and remaining limits

The production keystroke path invalidates a token, clears at most two pending jobs, hides outdated UI and restarts a timer. The whole document snapshot is copied after debounce, not on every textChanged notification. No `QsciAPIs.prepare()` runs for each new candidate list.

Details are resolved for at most eight requested rows per job, with selected-row documentation only. An offscreen result can be cached without replacing the currently selected documentation. Rapid source changes clear both pending job kinds. These bound unnecessary queued work, but do not put a hard upper bound on the time one Jedi inference call can take.

There is one combined worker per PythonEditor view, not one global process. Existing navigation/hover workers also share the Jedi lock. Split views can therefore still create separate requests. Introducing a workspace-wide scheduler or separate analysis process would be a different, larger topic; this guide does not silently add one.

No source file is executed to discover arbitrary runtime members. No automatic parentheses or snippet-style argument placeholders are inserted when accepting a method name. Typing `(` explicitly requests the call information. This avoids unrequested changes to the current editor's insertion behavior.

## Knowledge check

1. Why is `generation == current_generation` necessary but not sufficient when the file path or interpreter changes?
2. Why does a completed detail result for row 2 not automatically replace documentation while row 5 is selected?
3. Why are the source/caret read on the GUI thread, but `Script.complete()` called in the worker?
4. Why is `QThread.requestInterruption()` not a promise that a running Jedi call has stopped?
5. Why does `setTextSafely()` need an explicit dismissal even though textChanged is connected?
6. Why does this design cache Details but not Jedi Completion objects?
7. What is the observable difference between `documented=False` and an empty docstring with `documented=True`?
8. Which exact line activates the feature for a Python tab?

<details><summary>Answer check</summary>

1. Context can change without a text edit; the controller also validates path/root/interpreter and the snapshot identity/caret.
2. It is cached under its ordinal, but only a matching selected ordinal refreshes the documentation pane.
3. Qt widgets belong to the GUI thread; inference is expensive and should not run in a GUI callback.
4. Jedi does not periodically consult Qt's interruption flag inside every inference operation. Cancellation here is cooperative plus stale-result rejection.
5. It deliberately blocks textChanged while loading, so the usual invalidation signal does not run.
6. Details consists of detached plain values. Completion objects retain parser/inference state that other serialized jobs can change between uses.
7. False means documentation has not been requested yet. True plus empty means the lookup completed but no docstring is available.
8. `self.completion = CompletionController(self)` at the end of PythonEditor.__init__, after the required editor components exist.

</details>

## Lesson checkpoint

- **Taught:** structured results, request identity, Unicode coordinates, bounded background work, model/view/delegate UI, lazy documentation, call signatures and complete editor lifecycle wiring.
- **Implemented for verification:** all proposed modules and exact edits in an isolated copy of the specified repository commit. Your GitHub and Windows working copy were not changed.
- **Verified:** 23 tests on each of two Jedi versions, including actual PythonEditor integration; Python compilation; source-anchor reconstruction; rendered popup inspection.
- **Learner practiced:** not yet confirmed. Exercises and dropdown solutions are provided above the implementation.
- **Still pending on your machine:** applying the guide, running the tests in your environment and completing the Windows/full-application/large-file acceptance checks.

The next sensible improvement is based on those acceptance results: measure any remaining slow request before choosing a shared scheduler or process isolation. It is not necessary to implement Basedpyright first to use this completion feature.

## Primary references and inspected source

These links explain library contracts; the implementation and editor integration above were adapted to the inspected repository and verified as described.

- [Jedi 0.20.1 API overview](https://jedi.readthedocs.io/en/v0.20.1/docs/api.html): Script, Project, completion/signature requests and shared parser considerations.
- [Jedi 0.20.1 API result classes](https://jedi.readthedocs.io/en/v0.20.1/docs/api-classes.html): completion metadata, signatures, docstrings and parameter indexes.
- [Jedi 0.19.2 result classes](https://jedi.readthedocs.io/en/v0.19.2/docs/api-classes.html): the earlier documented API used in the original proposal; compatibility was separately tested.
- [Qt 5 QThread](https://doc.qt.io/archives/qt-5.15/qthread.html): thread execution, object affinity and interruption/lifecycle APIs.
- [Qt 5 QAbstractItemModel](https://doc.qt.io/archives/qt-5.15/qabstractitemmodel.html): data roles and model notifications.
- [Scintilla documentation](https://www.scintilla.org/ScintillaDoc.html): UTF-8 positions, target replacement, caret pixels and undo grouping. The used constants were also exercised with QScintilla 2.14.1, rather than assuming every API in the current Scintilla reference exists in your binding.
- [Inspected PythonEditor](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/python_editor/pythoneditor.py)
- [Inspected MainWindow](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/main.py)
- [Inspected Jedi guard](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/code_intelligence/jedi_guard.py)
