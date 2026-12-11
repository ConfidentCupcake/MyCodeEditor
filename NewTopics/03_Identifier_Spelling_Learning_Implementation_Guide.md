# CHAPTER 03: Separate identifier spelling and explicit project vocabulary

**Starting state:** Chapter 02 applied after Chapter 01 on `main` commit `0972546b247e2a24babfa9b603050977fc11e210`. Python source only. This chapter is cumulative; its BEFORE blocks include the earlier health fields and unused-code policy.

**Milestone:** a misspelled component in a declared variable, parameter, function, class or `self`/`cls` attribute gets an informational finding under provider `identifier-spelling`. Right-clicking that finding in Problems offers **Add to project dictionary**. Typing a name never silently approves it.

## 1. Understanding the problem

Your prose spellchecker intentionally ignores Python identifiers. That reduced false positives in comments and technical strings, but it also means a consistent typo such as `custmer_name` can remain undetected. Ruff and Basedpyright cannot call it undefined when you declared and used exactly that name.

A dictionary inspection answers “does this name contain an unrecognised word?” A semantic inspection answers “does this symbol exist and can this operation be performed?” Keep both. `widget.setVisibly()` belongs to Basedpyright when `widget` has a known type. The dictionary cannot decide whether an English word is a valid method of that class.

Automatically adding every typed variable to the dictionary would make the first typo suppress its own warning. This guide uses explicit acceptance instead. The existing `.markdowneditor-spelling.txt` remains the project vocabulary, with English and German accepted together. It is the only file this action writes; source files are never saved by spellchecking.

The existing worker scans immutable source after a 650 ms quiet period. We reuse that worker and carry two distinct result collections. A separate inspection does not require a separate thread per provider. We keep separate diagnostic identities and indicator IDs so one provider cannot erase the other's ranges.

## 2. Learn the concepts

### LESSON 01 — Find declarations semantically

```python
# Illustrative input.
import package as libraryAlias
customer_nmae = "Alice"
print(customer_nmae)
```

The import alias names an external dependency and is excluded. The assignment declares a binding and is inspected. The reference inside `print` is not inspected again, avoiding a warning at every use of a misspelled declaration. Undefined references remain the type checker's job.

The AST distinguishes `Name` nodes with a `Store` context from reads. Parameters are `ast.arg`; function/class declarations have their own nodes. Attribute writes are inspected only when the receiver is literally `self` or `cls`, because arbitrary receivers may belong to external libraries.

Supported declarations include ordinary assignment targets, loop/comprehension targets represented as Name(Store), parameters, function/class names and self/cls attribute assignments. This first implementation does not claim coverage of every syntax-specific binding such as exception aliases, pattern-capture names or `type` statement aliases. Dynamic `setattr` strings are also excluded. Extending those cases requires explicit AST handling and range tests, not broad text searching.

A regular expression cannot reliably tell a declaration from a string, comment, imported alias or reference. The AST provides meaning, while tokens provide exact spelling and source coordinates.

### LESSON 02 — AST bytes and token characters are different

AST column offsets count UTF-8 bytes. Tokenizer columns count Python characters. Scintilla stores UTF-8 bytes, but your generic diagnostic model deliberately uses character columns. Mixing these systems produces underlines shifted after umlauts or emoji.

```python
# Runnable concept example.
line = 'text = "😀"; nmae = 1'
byte_column = len('text = "😀"; '.encode('utf-8'))
character_column = len(line.encode('utf-8')[:byte_column].decode('utf-8'))
assert line[character_column:character_column + 4] == 'nmae'
```

Encoding creates bytes; slicing uses a verified AST boundary; decoding returns complete characters; `len` then gives the character column. Do not decode with `errors='ignore'`: that would conceal invalid boundaries.

`declared_tokens()` uses AST location to find the corresponding NAME token on that line. It records token starts in `seen` to avoid duplicate ranges. Attribute writes use the AST end position because a receiver and its final attribute may be on different lines. The resulting token contains the original spelling and exact character start/end positions.

### LESSON 03 — Split names without losing ranges

The existing `pieces()` function splits underscores, digits and camel transitions. It can turn `customerNmae` into `customer` and `Nmae`; acronym boundaries are also supported. Each piece carries offsets relative to the full identifier.

The final underline starts at `token.start[1] + piece_start`. That addition connects the word's position inside the identifier to its position inside the source line. Keep the original spelling for display, but use `casefold()` for dictionary lookup. Casefolding is more appropriate than a simple ASCII lowercase assumption for German/Unicode text.

The scanner ignores one-letter components, `self`, `cls`, the bare `_`, and magic names such as `__init__`. These exclusions reduce noise; they are not evidence that every ignored word is linguistically correct. A whole-name allow-list entry accepts that identifier; a component entry accepts that word in other names too.

### LESSON 04 — Invalid Python is not permission to guess

While typing `def custmer(`, the AST cannot be built. Return an incomplete result and wait for a parseable snapshot. Do not publish guessed declaration locations. Existing revision gating prevents an old result from being applied after the document changes.

Cancellation is different from parse failure. It raises `CancelledError`, allowing the owner to discard obsolete work. It must not become an empty successful result, because that would falsely erase valid diagnostics.

The result cap is 500 per inspection. Hitting it produces an explicit limited flag rather than an unbounded diagnostic allocation. Spelling already skips large-file mode and sources over 2 MiB. These are visible performance limits, not silent promises to scan every possible file size.

### LESSON 05 — Separate results, shared scheduling

`SpellingResult` gains an `identifier_findings` tuple with an empty default. Existing callers of `check_words()` keep their behavior. The project-level `scan()` combines prose and identifiers only for Python; Markdown remains prose-only.

`SpellingProvider.publish()` loops over two named collections. Each diagnostic contains a structured `{"word": word}` payload. This avoids extracting a word from a translated or reformatted message later. The manager retains distinct provider/URI keys, and identifier spelling owns indicator 29 while prose retains 28. The type and Ruff indicators remain untouched.

On buffer invalidation or closure, clear both collections. On a new split view, configure both styles. Forgetting either integration would cause stale Problems rows or missing underlines in the second view even if the scanner itself passed all unit tests.

### LESSON 06 — User intent is not worker output

A background finding is untrusted input to a possible file action. The context menu offers an action only for the clicked spelling row; it does not act on whatever row happened to be selected previously. It emits a request to MainWindow, which knows the active project and live document revisions.

`_add_spelling_word()` verifies provider, URI, revision and project root before writing. If a nested menu remains open while the document changes, that check rejects the stale action. The writer validates the word, preserves existing comments and avoids duplicate entries. An I/O failure produces a message and leaves the scanner's acceptance policy unchanged.

After an accepted append, `reload()` invalidates vocabulary-dependent results. Existing scheduling handles rescanning. No parsing or dictionary correction-candidate generation happens in the menu handler.

## 3. Explore documentation

| Reference | Read for | Project connection |
|---|---|---|
| [Python ast](https://docs.python.org/3/library/ast.html) | `Name`, `Store`, `arg`, function/class/attribute nodes, UTF-8 offsets | Identify declarations rather than all words. |
| [Python tokenize](https://docs.python.org/3/library/tokenize.html) | TokenInfo, token types and start/end coordinates | Preserve exact original word ranges. |
| [Python str.casefold](https://docs.python.org/3/library/stdtypes.html#str.casefold) | Unicode caseless comparison | English/German allow-list membership. |
| [Qt custom context menus](https://doc.qt.io/qt-5/qwidget.html#customContextMenuRequested) | Local coordinates and signal emission | Use the clicked Problems row. |
| [Existing spelling implementation](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/ruff_implementation/spelling_core.py) | `pieces`, dictionary, limits and `scan` | Reuse actual infrastructure instead of inventing a second dictionary format. |

Reading exercise: inspect the AST for an assignment, an import alias and a `self.attribute` write. Explain which is a Name(Store), which needs a separate case and which this inspection excludes.

## 4. Plan your implementation

Create `ruff_implementation/identifier_spelling.py` first. It contains the pure scanner and explicit vocabulary writer. Extend the immutable result in `spelling_core.py`, call the scanner from the existing worker task, and publish a second provider from `spelling.py`. Reserve indicator 29 in `diagnostic_layer.py`.

Next add a context-menu signal to `side_bar_widgets/problems_panel.py`. Define the MainWindow handler and import, connect its signal, and allow `_open_problem()` to navigate either spelling provider. Add the new tests last. Existing scheduling, English/German dictionaries, service-health panel and ordinary prose exclusions remain in use.

| Method | Responsibility |
|---|---|
| `declared_tokens` | AST selection and exact token positions |
| `inspect_identifiers` | Word splitting, dictionary decisions, cancellation and limits |
| `add_project_word` | One explicitly approved append, with validation |
| `scan` | Combine independent results inside existing worker |
| `publish` | Convert ranges to provider-neutral diagnostics and paint |
| `_dictionary_menu` | Identify clicked row and emit intent |
| `_add_spelling_word` | Validate current identity and perform the approved action |

## 5. Write it yourself

1. Start with a pure declaration iterator. Use a small source containing a class, a function parameter, a local assignment and an imported alias. Print the selected token text and coordinates before adding spelling logic.
2. Add `pieces()` and a fake `known(word)` function. Testing with an injected dictionary makes tests deterministic and avoids relying on incidental vocabulary contents.
3. Test a line containing an emoji before a misspelled identifier. Slice the original source by the reported range and assert it equals the reported component.
4. Return incomplete for invalid syntax and raise on cancellation. Check these before wiring the worker.
5. Extend the result envelope with a default field so the prose-only helpers keep their API.
6. Publish separate collections, then add the separate indicator. Test that clearing prose does not clear identifier ranges.
7. Add the context menu and revision-checked dictionary handler. Do not call the writer from a typing or diagnostic callback.
8. Reload spelling after explicit acceptance and verify that the accepted component no longer appears.

## 6. Exercises and verification

### Beginner — A typo in a declaration versus a missing symbol

**Task:** explain why `custmer_name = 1` and `print(customer_name)` produce different kinds of findings. **Success:** identify identifier spelling on the declaration and an undefined-reference diagnostic on the read.

<details><summary>Hint</summary>Correct English does not imply that a Python variable was declared.</details>
<details><summary>Solution</summary>`custmer` is a dictionary candidate in a declared name. `customer_name` is a different binding and is undefined here; Ruff/Basedpyright should report that reference. Adding `custmer` to the dictionary cannot fix the undefined reference.</details>

### Intermediate — Preserve Unicode positions

**Task:** add German letters and an emoji before a camelCase typo, then validate the returned range. **Constraint:** use character slices for application diagnostics. **Success:** the slice equals the original misspelled component exactly.

<details><summary>Hint</summary>AST columns are bytes; TokenInfo columns are characters.</details>
<details><summary>Solution</summary>The supplied `test_unicode_ranges_match_exact_source_components` checks this with `größterNmae`. It verifies the source slice instead of merely asserting a guessed numeric column.</details>

### Challenge — Reject stale dictionary actions

**Task:** obtain a finding at revision 1, change the live document to revision 2, and invoke its dictionary action. **Success:** no vocabulary file is created or modified and a stale-result message appears.

<details><summary>Hint</summary>A context menu can outlive the snapshot that produced its row.</details>
<details><summary>Solution</summary>`_add_spelling_word()` checks `key[2] != diagnostic.revision` before reading the payload or calling `add_project_word`. The regression test constructs exactly that mismatch.</details>

**Knowledge check:** Why exclude imported aliases? Why not save every typed name? Why are prose and identifier results separate even though they share a worker? Which indicator must survive when prose is cleared?

```powershell
python -m pip install -e ".[test]"
python -m pytest tests/test_identifier_spelling.py -q
python -m pytest tests -q
```

**Executed:** **119 cumulative tests passed in 7.32 seconds** on Linux/offscreen. Ten new regressions cover declaration scope, Unicode ranges, whole-name/component acceptance, incomplete syntax, preserved prose behavior, explicit dictionary append/deduplication, no automatic dictionary writes, cancellation, independent indicators and stale dictionary actions. The real English/German scanner is exercised by the combined scan test. Native Windows context-menu appearance remains a manual check.

Manual check: declare `customerNmae`, wait for an informational underline, open Problems and right-click its `Nmae` finding. Accept it deliberately; verify the project vocabulary receives one `nmae` entry and the finding disappears after rescan. Undo that acceptance by removing the entry from the vocabulary and using Reload Spelling. Confirm an unrelated Ruff or Basedpyright error remains visible. Try incomplete Python and split views.

Known limits: informational findings can be false positives for domain vocabulary, abbreviations and compound German terms. Acceptance applies project-wide, not just to one declaration. No automatic source correction, rename or dictionary learning is performed. A simultaneous external edit of the vocabulary file is not transactionally coordinated; the append preserves existing contents but is intended for a single editor writer.

**Checkpoint:** separate inspection and explicit acceptance implemented/tested in the validation copy; learner exercises/native UI checks pending. Next: automatic and manually requested project inspection for unopened files, without source saves or fixes.

## 7. Complete reference implementation

Install in order after Chapters 01–02. New files are complete; existing changes show exact old text and surrounding context.

### IMPLEMENTATION STEP 03.01: CREATE `ruff_implementation/identifier_spelling.py`

**File / where:** `ruff_implementation/identifier_spelling.py`, new file in the existing `ruff_implementation` directory. **BEFORE:** this file does not exist in the chapter baseline. **Why:** provide the complete feature implementation before wiring its imports.

**Code to ADD; complete AFTER state:**

```python
"""Inspect declared Python names; never treat the dictionary as a symbol resolver."""
import ast
import io
from pathlib import Path
import tokenize

from ruff_implementation.spelling_core import IGNORED, SpellingResult, dictionary, pieces


def declared_tokens(source):
    """Yield unique NAME tokens associated with supported declarations.

    AST identifies writes, parameters, function/class names and self/cls
    attribute writes. Tokenize supplies exact character columns, avoiding AST's
    UTF-8 byte-column trap. Imported aliases and arbitrary object attributes
    are excluded: this inspection does not own external library vocabulary.
    An invalid Python snapshot raises SyntaxError; callers retire the result.
    """
    tree = ast.parse(source)
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline)
              if t.type == tokenize.NAME]
    lines = source.splitlines()
    by_line = {}
    for token in tokens:
        by_line.setdefault(token.start[0], []).append(token)
    seen = set()
    for node in ast.walk(tree):
        name = None
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            name = node.id
        elif isinstance(node, ast.arg):
            name = node.arg
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
        elif (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
              and isinstance(node.value, ast.Name) and node.value.id in ('self', 'cls')):
            # The final attribute token may be on a later line than the receiver.
            line = node.end_lineno
            end = len(lines[line-1].encode()[:node.end_col_offset].decode())
            candidates = [t for t in by_line.get(line, ()) if t.string == node.attr and t.end[1] == end]
            for token in candidates:
                if token.start not in seen:
                    seen.add(token.start)
                    yield token
            continue
        if name is None or name in ('self', 'cls', '_') or (name.startswith('__') and name.endswith('__')):
            continue
        column = len(lines[node.lineno-1].encode()[:node.col_offset].decode())
        candidates = [t for t in by_line.get(node.lineno, ())
                      if t.string == name and t.start[1] >= column]
        if candidates:
            token = candidates[0]
            if token.start not in seen:
                seen.add(token.start)
                yield token


def inspect_identifiers(source, allow=frozenset(), known=None, cancelled=None, limit=500):
    """Return informational misspelling ranges for declaration components.

    Whole-name allow entries and component entries both work, case-insensitively.
    A one-letter component is ignored. Words are checked against either language;
    an English/German dictionary cannot determine whether a method exists.
    Duplicate ranges are removed by declared_tokens. At most limit findings are
    returned; the caller exposes truncation. Cancellation never becomes success.
    """
    from concurrent.futures import CancelledError
    if known is None:
        spell = dictionary()
        known = lambda word: bool(spell.known([word]))
    accepted = IGNORED | {word.casefold() for word in allow}
    rows, cache = [], {}
    try:
        for token in declared_tokens(source):
            if cancelled is not None and cancelled.is_set():
                raise CancelledError()
            if token.string.casefold() in accepted:
                continue
            for start, end, word in pieces(token.string):
                folded = word.casefold()
                if len(word) < 2 or folded in accepted:
                    continue
                if folded not in cache:
                    cache[folded] = bool(known(folded))
                if not cache[folded]:
                    rows.append((token.start[0]-1, token.start[1]+start, token.start[1]+end, word))
                    if len(rows) >= limit:
                        return SpellingResult(tuple(rows), limited=True)
    except (SyntaxError, tokenize.TokenError, IndentationError):
        return SpellingResult((), complete=False)
    return SpellingResult(tuple(rows))


def add_project_word(root: Path, word: str) -> bool:
    """Append one explicitly approved word to the existing project vocabulary.

    This runs only after a current diagnostic is selected by the user. Reject
    line breaks/control characters so a diagnostic cannot inject extra entries.
    Preserve existing comments and words. Return False if already present.
    OSError is surfaced to the UI. No source file is saved or renamed here.
    """
    word = word.strip().casefold()
    if not word or any(not (c.isalpha() or c == '_') for c in word):
        raise ValueError('Dictionary entries must contain letters or underscores')
    path = Path(root) / '.markdowneditor-spelling.txt'
    old = path.read_text(encoding='utf-8') if path.exists() else ''
    if word in {line.strip().casefold() for line in old.splitlines()}:
        return False
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(('\n' if old and not old.endswith('\n') else '') + word + '\n')
    return True
```

**Verify:** run the focused tests in Section 6 after the integration steps. Each class and method is explained in the lessons and its docstring.

### IMPLEMENTATION STEP 03.02: REPLACE in `ruff_implementation/spelling_core.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling_core.py`. **Why and connection:** Carry identifier results separately while preserving existing prose-scanner callers and tests.

**Existing neighboring code (BEFORE):**

```python
    findings: tuple[tuple[int, int, int, str], ...]
    complete: bool = True
    limited: bool = False


@lru_cache(maxsize=1)
def dictionary():
```

**Exact OLD block:**

```python
    limited: bool = False


@lru_cache
```

**Code to REPLACE WITH:**

```python
    limited: bool = False
    identifier_findings: tuple[tuple[int, int, int, str], ...] = ()


@lru_cache
```

**Result with neighboring code (AFTER):**

```python
    findings: tuple[tuple[int, int, int, str], ...]
    complete: bool = True
    limited: bool = False
    identifier_findings: tuple[tuple[int, int, int, str], ...] = ()


@lru_cache(maxsize=1)
def dictionary():
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.03: REPLACE in `ruff_implementation/spelling_core.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling_core.py`. **Why and connection:** Use one existing background scan for two independent inspections and one dictionary. Invalid Python does not publish identifier guesses.

**Existing neighboring code (BEFORE):**

```python
    if path.exists():
        allow = frozenset(line.strip().casefold() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#"))
    return check_words(source, markdown, allow=allow, cancelled=cancelled)
```

**Exact OLD block:**

```python
    return check_words(source, markdown, allow=allow, cancelled=cancelled)
```

**Code to REPLACE WITH:**

```python
    prose = check_words(source, markdown, allow=allow, cancelled=cancelled)
    if markdown:
        return prose
    from ruff_implementation.identifier_spelling import inspect_identifiers
    identifiers = inspect_identifiers(source, allow=allow, cancelled=cancelled)
    return SpellingResult(prose.findings, prose.complete and identifiers.complete,
                          prose.limited or identifiers.limited, identifiers.findings)
```

**Result with neighboring code (AFTER):**

```python
    if path.exists():
        allow = frozenset(line.strip().casefold() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#"))
    prose = check_words(source, markdown, allow=allow, cancelled=cancelled)
    if markdown:
        return prose
    from ruff_implementation.identifier_spelling import inspect_identifiers
    identifiers = inspect_identifiers(source, allow=allow, cancelled=cancelled)
    return SpellingResult(prose.findings, prose.complete and identifiers.complete,
                          prose.limited or identifiers.limited, identifiers.findings)
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.04: REPLACE in `ruff_implementation/diagnostic_layer.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/diagnostic_layer.py`. **Why and connection:** Reserve indicator 29 for identifier spelling; clearing prose must not erase identifier ranges or type diagnostics.

**Existing neighboring code (BEFORE):**

```python
        """Configure only this provider's styles on one live QScintilla view."""
        self.editor = editor
        self.indicators = ({DiagnosticSeverity.ERROR: 24, DiagnosticSeverity.WARNING: 25, DiagnosticSeverity.INFORMATION: 26} if provider == "basedpyright" else {severity: 28 for severity in DiagnosticSeverity})
        colors =  {DiagnosticSeverity.ERROR: "#ff5c57", DiagnosticSeverity.WARNING: "#ffbd2e", DiagnosticSeverity.INFORMATION: "#55aaff"}
```

**Exact OLD block:**

```python
        self.indicators = ({DiagnosticSeverity.ERROR: 24, DiagnosticSeverity.WARNING: 25, DiagnosticSeverity.INFORMATION: 26} if provider == "basedpyright" else {severity: 28 for severity in DiagnosticSeverity})
```

**Code to REPLACE WITH:**

```python
        self.indicators = ({DiagnosticSeverity.ERROR: 24, DiagnosticSeverity.WARNING: 25, DiagnosticSeverity.INFORMATION: 26} if provider == "basedpyright" else {severity: (29 if provider == "identifier-spelling" else 28) for severity in DiagnosticSeverity})
```

**Result with neighboring code (AFTER):**

```python
        """Configure only this provider's styles on one live QScintilla view."""
        self.editor = editor
        self.indicators = ({DiagnosticSeverity.ERROR: 24, DiagnosticSeverity.WARNING: 25, DiagnosticSeverity.INFORMATION: 26} if provider == "basedpyright" else {severity: (29 if provider == "identifier-spelling" else 28) for severity in DiagnosticSeverity})
        colors =  {DiagnosticSeverity.ERROR: "#ff5c57", DiagnosticSeverity.WARNING: "#ffbd2e", DiagnosticSeverity.INFORMATION: "#55aaff"}
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.05: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Retire both collections when a buffer changes identity, closes or changes revision.

**Existing neighboring code (BEFORE):**

```python
            replacement = current.get(uri)
            if replacement is None or replacement[:2] != key[:2] or replacement[:4] != key[:4]:
                self.window.diagnostics_manager.clear_collection("spelling", uri)
                paint_document(key[0], "spelling", [])
                self.observed.pop(uri, None)
```

**Exact OLD block:**

```python
                self.window.diagnostics_manager.clear_collection("spelling", uri)
                paint_document(key[0], "spelling", [])
```

**Code to REPLACE WITH:**

```python
                for provider in ("spelling", "identifier-spelling"):
                    self.window.diagnostics_manager.clear_collection(provider, uri)
                    paint_document(key[0], provider, [])
```

**Result with neighboring code (AFTER):**

```python
            replacement = current.get(uri)
            if replacement is None or replacement[:2] != key[:2] or replacement[:4] != key[:4]:
                for provider in ("spelling", "identifier-spelling"):
                    self.window.diagnostics_manager.clear_collection(provider, uri)
                    paint_document(key[0], provider, [])
                self.observed.pop(uri, None)
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.06: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Configure each split view before painting the new provider indicator.

**Existing neighboring code (BEFORE):**

```python
        self.live = current
        for uri, key in current.items():
            configure_document(key[0], "spelling")
            if uri not in self.observed or self.observed[uri][0] != key:
                self.observed[uri] = (key, now + 0.650)
```

**Exact OLD block:**

```python
            configure_document(key[0], "spelling")
            if uri not in self.observed
```

**Code to REPLACE WITH:**

```python
            configure_document(key[0], "spelling")
            configure_document(key[0], "identifier-spelling")
            if uri not in self.observed
```

**Result with neighboring code (AFTER):**

```python
        self.live = current
        for uri, key in current.items():
            configure_document(key[0], "spelling")
            configure_document(key[0], "identifier-spelling")
            if uri not in self.observed or self.observed[uri][0] != key:
                self.observed[uri] = (key, now + 0.650)
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.07: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Keep Problems from retaining stale identifier rows while the updated scan is pending.

**Existing neighboring code (BEFORE):**

```python
            if uri not in self.observed or self.observed[uri][0] != key:
                self.observed[uri] = (key, now + 0.650)
                self.window.diagnostics_manager.clear_collection("spelling", uri)
        if self.job is not None:
            future, uri, key, cancelled = self.job
```

**Exact OLD block:**

```python
                self.window.diagnostics_manager.clear_collection("spelling", uri)
        if self.job is not None:
```

**Code to REPLACE WITH:**

```python
                for provider in ("spelling", "identifier-spelling"):
                    self.window.diagnostics_manager.clear_collection(provider, uri)
        if self.job is not None:
```

**Result with neighboring code (AFTER):**

```python
            if uri not in self.observed or self.observed[uri][0] != key:
                self.observed[uri] = (key, now + 0.650)
                for provider in ("spelling", "identifier-spelling"):
                    self.window.diagnostics_manager.clear_collection(provider, uri)
        if self.job is not None:
            future, uri, key, cancelled = self.job
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.08: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Publish distinct provider identities, exact character ranges and a structured word payload for the explicit dictionary action.

**Existing neighboring code (BEFORE):**

```python
            return
        doc, owner, revision, markdown, root, generation = key
        rows = [Diagnostic("spelling", uri, doc.path, SourceRange(Position(line,start), Position(line, end)), DiagnosticSeverity.INFORMATION, "spelling", f"Unknown word: {word}", revision) for line, start, end, word in result.findings] 
        self.window.diagnostics_manager.replace("spelling", uri, rows)
        paint_document(doc, "spelling", rows)
        if result.limited:
```

**Exact OLD block:**

```python
        rows = [Diagnostic("spelling", uri, doc.path, SourceRange(Position(line,start), Position(line, end)), DiagnosticSeverity.INFORMATION, "spelling", f"Unknown word: {word}", revision) for line, start, end, word in result.findings] 
        self.window.diagnostics_manager.replace("spelling", uri, rows)
        paint_document(doc, "spelling", rows)
```

**Code to REPLACE WITH:**

```python
        for provider, findings in (("spelling", result.findings),
                                   ("identifier-spelling", result.identifier_findings)):
            rows = [Diagnostic(provider, uri, doc.path,
                SourceRange(Position(line, start), Position(line, end)),
                DiagnosticSeverity.INFORMATION, provider, f"Unknown word: {word}",
                revision, {"word": word}) for line, start, end, word in findings]
            self.window.diagnostics_manager.replace(provider, uri, rows)
            paint_document(doc, provider, rows)
```

**Result with neighboring code (AFTER):**

```python
            return
        doc, owner, revision, markdown, root, generation = key
        for provider, findings in (("spelling", result.findings),
                                   ("identifier-spelling", result.identifier_findings)):
            rows = [Diagnostic(provider, uri, doc.path,
                SourceRange(Position(line, start), Position(line, end)),
                DiagnosticSeverity.INFORMATION, provider, f"Unknown word: {word}",
                revision, {"word": word}) for line, start, end, word in findings]
            self.window.diagnostics_manager.replace(provider, uri, rows)
            paint_document(doc, provider, rows)
        if result.limited:
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.09: REPLACE in `side_bar_widgets/problems_panel.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `side_bar_widgets/problems_panel.py`. **Why and connection:** Use a standard context menu on a specific diagnostic row.

**Existing neighboring code (BEFORE):**

```python
from typing import Any
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem
```

**Exact OLD block:**

```python
from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem
```

**Code to REPLACE WITH:**

```python
from PyQt5.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem
```

**Result with neighboring code (AFTER):**

```python
from typing import Any
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.10: REPLACE in `side_bar_widgets/problems_panel.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `side_bar_widgets/problems_panel.py`. **Why and connection:** Separate the user request from dictionary I/O and document ownership checks.

**Existing neighboring code (BEFORE):**

```python
    """Provider-neutral, navigable diagnostic list."""
    
    diagnosticActivated = pyqtSignal(object)
    
    def __init__(self, parent: Any=None) -> None:
        """Configure six columns and connect row activation to diagnostic navigation."""
```

**Exact OLD block:**

```python
    diagnosticActivated = pyqtSignal(object)
    
    def __init__
```

**Code to REPLACE WITH:**

```python
    diagnosticActivated = pyqtSignal(object)
    dictionaryRequested = pyqtSignal(object)
    
    def __init__
```

**Result with neighboring code (AFTER):**

```python
    """Provider-neutral, navigable diagnostic list."""
    
    diagnosticActivated = pyqtSignal(object)
    dictionaryRequested = pyqtSignal(object)
    
    def __init__(self, parent: Any=None) -> None:
        """Configure six columns and connect row activation to diagnostic navigation."""
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.11: REPLACE in `side_bar_widgets/problems_panel.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `side_bar_widgets/problems_panel.py`. **Why and connection:** Define the action handler before exposing its signal to MainWindow; clicking whitespace must not use a previously selected row.

**Existing neighboring code (BEFORE):**

```python
        self.setColumnCount(7)
        self.setHeaderLabels(("Severity", "Provider", "File", "Line", "Column", "Code", "Message"))
        self.itemActivated.connect(self._activate)
        
    def set_diagnostics(self, diagnostics: list[Diagnostic]) -> None:
        """Replace displayed rows with a complete provider-neutral snapshot."""
```

**Exact OLD block:**

```python
        self.itemActivated.connect(self._activate)
        
    def set_diagnostics
```

**Code to REPLACE WITH:**

```python
        self.itemActivated.connect(self._activate)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._dictionary_menu)

    def _dictionary_menu(self, point):
        """Offer a vocabulary action only on the clicked spelling diagnostic."""
        item = self.itemAt(point)
        diagnostic = item.data(0, Qt.UserRole) if item is not None else None
        if diagnostic is None or diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        menu = QMenu(self)
        action = menu.addAction("Add to project dictionary")
        if menu.exec_(self.viewport().mapToGlobal(point)) is action:
            self.dictionaryRequested.emit(diagnostic)
        
    def set_diagnostics
```

**Result with neighboring code (AFTER):**

```python
        self.setColumnCount(7)
        self.setHeaderLabels(("Severity", "Provider", "File", "Line", "Column", "Code", "Message"))
        self.itemActivated.connect(self._activate)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._dictionary_menu)

    def _dictionary_menu(self, point):
        """Offer a vocabulary action only on the clicked spelling diagnostic."""
        item = self.itemAt(point)
        diagnostic = item.data(0, Qt.UserRole) if item is not None else None
        if diagnostic is None or diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        menu = QMenu(self)
        action = menu.addAction("Add to project dictionary")
        if menu.exec_(self.viewport().mapToGlobal(point)) is action:
            self.dictionaryRequested.emit(diagnostic)
        
    def set_diagnostics(self, diagnostics: list[Diagnostic]) -> None:
        """Replace displayed rows with a complete provider-neutral snapshot."""
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.12: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Import the small explicit vocabulary operation.

**Existing neighboring code (BEFORE):**

```python
from ruff_implementation.ruff_lsp_controller import RuffLspController
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Exact OLD block:**

```python
from ruff_implementation.service_health import ServiceHealth
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.service_health import ServiceHealth
from ruff_implementation.identifier_spelling import add_project_word
```

**Result with neighboring code (AFTER):**

```python
from ruff_implementation.ruff_lsp_controller import RuffLspController
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
from ruff_implementation.identifier_spelling import add_project_word
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.13: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Wire the Problems action to a revision-checked owner, not directly to file I/O.

**Existing neighboring code (BEFORE):**

```python
        self.problems_dock.hide()
        self.diagnostics_manager.changed.connect(self.problems_panel.set_diagnostics)
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        menu = self.menuBar().addMenu("Diagnostics")
        menu.addAction(self.problems_dock.toggleViewAction())
```

**Exact OLD block:**

```python
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        menu = self.menuBar().addMenu("Diagnostics")
```

**Code to REPLACE WITH:**

```python
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        self.problems_panel.dictionaryRequested.connect(self._add_spelling_word)
        menu = self.menuBar().addMenu("Diagnostics")
```

**Result with neighboring code (AFTER):**

```python
        self.problems_dock.hide()
        self.diagnostics_manager.changed.connect(self.problems_panel.set_diagnostics)
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        self.problems_panel.dictionaryRequested.connect(self._add_spelling_word)
        menu = self.menuBar().addMenu("Diagnostics")
        menu.addAction(self.problems_dock.toggleViewAction())
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.14: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Validate identity, revision and project before dictionary writes. Errors remain visible, and successful changes invalidate both inspections.

**Existing neighboring code (BEFORE):**

```python
        self.diagnostics_manager.replace("ruff", controller.uri, values)
        
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
```

**Exact OLD block:**

```python
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
```

**Code to REPLACE WITH:**

```python
    def _add_spelling_word(self, diagnostic: Any) -> None:
        """Approve one current finding explicitly; never learn identifiers on typing."""
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers().get(diagnostic.uri)
        if key is None or key[2] != diagnostic.revision or key[4] != self._workspace_root:
            self.statusBar().showMessage("This spelling finding is no longer current.", 4000)
            return
        data = diagnostic.provider_data
        word = data.get("word") if isinstance(data, dict) else None
        if not isinstance(word, str):
            return
        try:
            added = add_project_word(self._workspace_root, word)
        except (OSError, UnicodeError, ValueError) as error:
            self.statusBar().showMessage(f"Could not update project dictionary: {error}", 8000)
            return
        self.spelling.reload()
        self.statusBar().showMessage(f"{word}: " + ("added to project dictionary" if added else "already accepted"), 4000)

    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
```

**Result with neighboring code (AFTER):**

```python
        self.diagnostics_manager.replace("ruff", controller.uri, values)
        
    def _add_spelling_word(self, diagnostic: Any) -> None:
        """Approve one current finding explicitly; never learn identifiers on typing."""
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers().get(diagnostic.uri)
        if key is None or key[2] != diagnostic.revision or key[4] != self._workspace_root:
            self.statusBar().showMessage("This spelling finding is no longer current.", 4000)
            return
        data = diagnostic.provider_data
        word = data.get("word") if isinstance(data, dict) else None
        if not isinstance(word, str):
            return
        try:
            added = add_project_word(self._workspace_root, word)
        except (OSError, UnicodeError, ValueError) as error:
            self.statusBar().showMessage(f"Could not update project dictionary: {error}", 8000)
            return
        self.spelling.reload()
        self.statusBar().showMessage(f"{word}: " + ("added to project dictionary" if added else "already accepted"), 4000)

    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.15: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Navigate identifier spelling using the same current-document revision contract as prose spelling.

**Existing neighboring code (BEFORE):**

```python
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider == "spelling":
            key = self.spelling.buffers().get(diagnostic.uri)
            if key is None or key[2] != diagnostic.revision:
```

**Exact OLD block:**

```python
        if diagnostic.provider == "spelling":
            key = self.spelling.buffers().get(diagnostic.uri)
```

**Code to REPLACE WITH:**

```python
        if diagnostic.provider in ("spelling", "identifier-spelling"):
            key = self.spelling.buffers().get(diagnostic.uri)
```

**Result with neighboring code (AFTER):**

```python
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider in ("spelling", "identifier-spelling"):
            key = self.spelling.buffers().get(diagnostic.uri)
            if key is None or key[2] != diagnostic.revision:
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 03.16: CREATE `tests/test_identifier_spelling.py`

**Where:** new test module under `tests/`. **BEFORE:** file does not exist. **Why:** protect the behavior introduced in this chapter. **Code to ADD / complete AFTER:**

```python
from threading import Event
from types import SimpleNamespace
from pathlib import Path

from PyQt5.Qsci import QsciScintilla

from ruff_implementation.identifier_spelling import inspect_identifiers, add_project_word
from ruff_implementation.spelling_core import check_words, scan
from ruff_implementation.diagnostic_layer import DiagnosticLayer
from ruff_implementation.diagnostics_model import Diagnostic, DiagnosticSeverity, Position, SourceRange


def test_declarations_not_references_or_imported_aliases():
    source = ('import os as importdTypo\nclass Custmer:\n'
              '    def getNmae(self, custmer_name):\n'
              '        self.custmerCount = custmer_name\n'
              '        return missingRefrence\n')
    result = inspect_identifiers(source, known=lambda w: w not in {'custmer', 'nmae', 'importd', 'refrence'})
    assert result.complete
    words = [row[3].casefold() for row in result.findings]
    assert words.count('custmer') == 3
    assert words.count('nmae') == 1
    assert 'importd' not in words and 'refrence' not in words


def test_unicode_ranges_match_exact_source_components():
    source = 'text = "😀"; größterNmae = 1\n'
    result = inspect_identifiers(source, known=lambda w: w != 'nmae')
    assert len(result.findings) == 1
    line, start, end, word = result.findings[0]
    assert source.splitlines()[line][start:end] == word == 'Nmae'


def test_dictionary_whole_identifier_and_components():
    source = 'custmer_name = 1\n'
    assert not inspect_identifiers(source, allow={'custmer_name'}, known=lambda w: False).findings
    assert not inspect_identifiers(source, allow={'custmer', 'name'}, known=lambda w: False).findings


def test_invalid_python_is_incomplete_and_not_guessed():
    result = inspect_identifiers('def custmer(', known=lambda w: False)
    assert not result.complete and not result.findings


def test_prose_scanner_still_ignores_identifiers():
    assert not check_words('custmer_name = 1\n', False, known=lambda w: False).findings


def test_explicit_dictionary_append_preserves_comments_and_deduplicates(tmp_path):
    p = tmp_path / '.markdowneditor-spelling.txt'
    p.write_text('# accepted project vocabulary\nPyQt', encoding='utf-8')
    assert add_project_word(tmp_path, 'Custmer')
    assert not add_project_word(tmp_path, 'custmer')
    assert p.read_text() == '# accepted project vocabulary\nPyQt\ncustmer\n'


def test_scan_has_separate_identifier_findings_without_writing_dictionary(tmp_path):
    result = scan('custmer_nmae = 1\n', False, tmp_path, Event())
    assert result.complete
    assert result.findings == ()
    assert result.identifier_findings
    assert not (tmp_path / '.markdowneditor-spelling.txt').exists()


def test_cancelled_identifier_scan_is_not_a_success():
    import pytest
    from concurrent.futures import CancelledError
    cancelled = Event(); cancelled.set()
    with pytest.raises(CancelledError):
        inspect_identifiers('custmer = 1', known=lambda w: False, cancelled=cancelled)


def test_identifier_indicator_does_not_share_prose_range(qtbot):
    e = QsciScintilla(); qtbot.addWidget(e); e.setUtf8(True); e.setText('nmae')
    identifiers = DiagnosticLayer(e, 'identifier-spelling')
    prose = DiagnosticLayer(e, 'spelling')
    row = Diagnostic('identifier-spelling', 'untitled:test', None,
                     SourceRange(Position(0, 0), Position(0, 4)),
                     DiagnosticSeverity.INFORMATION, 'identifier-spelling', 'Unknown word', 1)
    identifiers.render([row]); prose.clear()
    assert e.SendScintilla(e.SCI_INDICATORVALUEAT, 29, 0) != 0
    assert e.SendScintilla(e.SCI_INDICATORVALUEAT, 28, 0) == 0


def test_stale_dictionary_action_does_not_write(tmp_path):
    from main import MainWindow
    messages = []
    window = SimpleNamespace(_workspace_root=tmp_path,
        spelling=SimpleNamespace(buffers=lambda: {'uri': (None, None, 2, False, tmp_path, 0)}),
        statusBar=lambda: SimpleNamespace(showMessage=lambda *args: messages.append(args)))
    row = Diagnostic('identifier-spelling', 'uri', None,
        SourceRange(Position(0, 0), Position(0, 4)), DiagnosticSeverity.INFORMATION,
        'identifier-spelling', 'Unknown word', 1, {'word': 'nmae'})
    MainWindow._add_spelling_word(window, row)
    assert messages and not (tmp_path / '.markdowneditor-spelling.txt').exists()
```

**Verify:** run the exact pytest commands from Section 6; keep all existing tests.
