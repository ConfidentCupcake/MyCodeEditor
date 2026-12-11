# CHAPTER 37: Incremental syntax highlighting — preserve colors, reduce repeated work

**Prerequisite:** Apply the rewritten Topic 34 first. This chapter is anchored to commit [9e709f8f274d](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813), followed by the exact Topic 34 edits. It does not assume the old 63-topic guide's cumulative scheduler or differently spelled package exists. Proposed implementation only; the repository has not been changed remotely.

**Milestone:** Warm Python styling resumes from a valid nearby prefix checkpoint; Markdown resumes from valid fence/comment line state. Edits invalidate affected state. Existing theme values and style IDs stay unchanged. Cached scans must agree with fresh scans of the same backend.

## What this fixes, and what remains

The current Python styleText copies and encodes the document, converts Scintilla byte positions to character positions and back, and scans from byte zero on every request. The Cython extension also starts the prefix scan at zero. A compiled scanner can therefore still do progressively more work near the end of main.py.

This chapter removes the redundant position conversions, reads one source snapshot per text revision, and caches complete prefix-scanner state. It also removes Markdown's repeated prefix parsing by retaining line state. A revision still requires an O(n) text copy, and prefix comparison can copy O(n log n) bytes in the worst case. This is a conservative improvement to your existing scanner, not a fully incremental text-buffer engine.

**Cold work still exists.** Opening a document, discarding old checkpoints, or changing an early delimiter can require a long scan. Seeding Python checkpoints scans state through the painted region, adding cold work in exchange for cheaper later requests. The full editor may also be delayed by folding, outline updates, preview synchronization and diagnostics. Keep the Topic 34 measurement enabled only for short comparisons.

**Correctness boundary:** Cached state is checked against the current scanner's uncached result. That proves cache equivalence for covered cases, not that the existing scanner implements all Python grammar correctly. Its packed styling flags and style_chunk parser have existing limitations. Topic 45 addresses quote-delimiter correctness. This chapter adds no semantic name resolution or spelling engine; Basedpyright and spelling remain separate providers.

## LESSON 37.01: Byte positions are already the right coordinate system

Scintilla positions and styling lengths count bytes. Python string indexing counts Unicode code points. With UTF-8, these differ:

```python
text = "Größe 😀"
encoded = text.encode("utf-8")
assert len(text) == 7
assert len(encoded) == 12
```

`ö` and `ß` each take two UTF-8 bytes; the emoji takes four. styleText receives byte offsets, and both Python/Cython scanners already consume bytes. Converting to characters and immediately encoding prefixes back into bytes only repeats work. The replacement clamps the byte offsets against len(source) and passes them directly to the existing scanner.

This rule does not mean that LSP character offsets are bytes: diagnostic coordinate conversion is a separate topic. Do not reuse these byte offsets directly as UTF-16 LSP positions.

## LESSON 37.02: A snapshot must contain all resumable state

Imagine pausing a parser halfway through a multiline definition. Knowing only “not inside a string” does not tell you whether the next colon ends a definition or an unrelated expression. The complete prefix snapshot contains fifteen fields:

| Fields | Responsibility |
| --- | --- |
| i | Next UTF-8 byte to inspect. |
| in_string, in_comment, triple_string, string_delim | Whether text is being treated as a string/comment, and which quote delimiter belongs to it. |
| in_fstring, escape_next, in_fexpr, fexpr_depth | F-string and escape context. |
| is_docstring | The scanner's current docstring classification. |
| bracket_depth | Pending bracket nesting used while recognizing definitions. |
| pending_def, pending_class | An unfinished definition header. |
| expect_docstring, at_class_body | Context used by the existing docstring rules. |

The existing packed integer omits some of these fields. It remains the return type expected by style_chunk, but it is not a resumable checkpoint. Python and Cython snapshots are kept separate: their delimiter representations differ.

The new optional arguments preserve two-argument calls as a reference path. Passing snapshot restores locals; passing checkpoints lets the scanner record safe positions while it scans. Checkpoints are roughly 4 KiB apart, at LF boundaries, outside nested f-expression skip routines. That routine has its own local variables, so a midpoint inside it is not safe to resume.

### Code walkthrough: invalidation and bounded ownership

`common_prefix_length(left, right)` uses binary search over prefix equality. Each comparison runs over bytes in C instead of a Python loop per byte. It still allocates slices, so this is a measured tradeoff, not a constant-time claim.

`PrefixCache.__init__` creates one immutable source and a checkpoint dictionary for one lexer. `replace` finds the unchanged prefix, rewinds four bytes for delimiter lookahead and then to a line boundary, and discards all checkpoints at or after that boundary. It handles insertion/deletion without shifting stale states. `nearest` chooses the largest valid offset at or before the request. `trim` bounds retained entries and always keeps zero as a correct fallback.

For example, changing a triple quote near the top can alter the interpretation of every following line. Keeping checkpoints after that edit would make scrolling display stale colors. Conservative invalidation deliberately gives up that speed benefit until the affected region is scanned again.

`PythonCheckpointCache.state_before` resumes the selected scanner and trims newly captured entries. It returns the old packed flags for the existing style_chunk function. An old extension receives only two arguments through resumable=False. This avoids a runtime TypeError while clearly requiring a rebuild to gain compiled checkpoint reuse.

## LESSON 37.03: Connect text revisions to styling without doing work on every signal

Each lexer owns `_source_dirty`. Its textChanged slot only sets this flag. The next styleText call reads and encodes editor.text once, installs the snapshot, and clears the flag. Subsequent scrolling calls reuse the immutable bytes until another edit.

For Python, styleText selects the current backend, obtains prefix state, calls its existing style_chunk, and paints the resulting runs. Finally it seeds checkpoints through the range just painted. `_prev_state` is retained for compatibility but is never treated as a complete checkpoint. The Topic 34 `@timed("lexer.total")` decorator remains immediately above styleText.

For Markdown, `MarkdownLineCache.replace` builds byte line offsets once per changed source. `line_at` locates the containing line by binary search. `lines_to` yields complete line bodies and exact LF information. The lexer resumes the existing `_style_line_with_comments` parser from an incoming line state, styles complete lines and saves the outgoing state before the next line. CRLF retains its CR byte as before; LF gets its own default-style byte. No EOF checkpoint is stored in the middle of a line.

Styling the whole containing line is intentional: inline constructs need the earlier characters on that line. Markdown requests are therefore allowed to repaint a small prefix before start and finish the containing line beyond end. A cached state is only a parser checkpoint; it does not mean that skipped output is freshly painted.

## Step-by-step implementation

Apply steps in order. The cache definitions come first, scanner capabilities next, then editor wiring and tests. If an anchor differs, reconcile the source version before editing. Do not replace constructors wholesale.

| File | Operation |
| --- | --- |
| code_intelligence/lexer_cache.py | CREATE: shared pure cache primitives. |
| python_editor/custompythonlexer.py | MODIFY: optional scanner snapshots, backend detection, per-editor cache and styleText. |
| python_editor/lexer_fast.pyx | MODIFY: optional compiled snapshots and API marker. |
| markdown_editor/markdowncustomlexer.py | MODIFY: line-state ownership and incremental styleText. |
| tests/test_incremental_lexers.py | CREATE: real-source regression tests with a byte-style recorder. |
| python_editor/setup.py | KEEP: inspected existing build script; run it to rebuild. |
| Themes, lexer style IDs, Ruff, Git, Basedpyright | KEEP: no changes in this chapter. |

New files live at `code_intelligence/lexer_cache.py` and `tests/test_incremental_lexers.py`, alongside their existing package/test directories. The inspected setup.py comment misspells “setup”; use the command in the verification section, not that comment.

### IMPLEMENTATION STEP 37.01 — Create the source and checkpoint caches.

**File:** `code_intelligence/lexer_cache.py`. **Operation:** CREATE. New file in `code_intelligence/`.

**BEFORE:** This file is absent from the pinned checkout and Topic 34. If a local file already has this name, reconcile it first.

**Code to ADD / AFTER — complete file:**

```python
"""Bounded prefix checkpoints for GUI-owned Python and Markdown lexers.

Positions are UTF-8 byte offsets. These caches are used only by the GUI thread;
they must never be shared between editor documents or different scanner backends.
"""
from bisect import bisect_left, bisect_right


def common_prefix_length(left: bytes, right: bytes) -> int:
    """Return the number of identical leading bytes using C-level comparisons.

    A binary search avoids a Python iteration per source byte. Prefix slices do
    allocate memory; this is a transitional snapshot cache, not a rope or an
    edit-delta buffer. The worst case still copies O(n log n) bytes per revision.
    It does no work on individual keystrokes until styling requests a snapshot.
    """
    low, high = 0, min(len(left), len(right))
    while low < high:
        middle = (low + high + 1) // 2
        if left[:middle] == right[:middle]:
            low = middle
        else:
            high = middle - 1
    return low


class PrefixCache:
    """Own one immutable source snapshot and resumable incoming states.

    A state at p describes the scanner immediately BEFORE byte p. Entries are
    backend-specific opaque values. Zero is always a safe fallback. Changed
    suffixes are discarded rather than shifted or guessed to remain valid.
    """

    def __init__(self, initial_state=None, limit: int = 512):
        """Create an empty cache; limit includes the permanent zero entry."""
        if limit < 2:
            raise ValueError("limit must include zero and at least one checkpoint")
        self.source = b""
        self.initial_state = initial_state
        self.states = {0: initial_state}
        self.limit = limit

    def replace(self, source: bytes) -> None:
        """Install a snapshot and discard states possibly affected by its edit.

        Keep only checkpoints strictly before the changed line and four bytes
        of lookahead. This conservative rewind covers quote/prefix recognition
        in the current scanner. Insertion, deletion and replacement use the same
        rule, so no notification-order assumptions or edit-position shifts are
        required. Equal snapshots leave all checkpoints intact.
        """
        if source == self.source:
            return
        matched = common_prefix_length(self.source, source)
        safe = source.rfind(b"\n", 0, max(0, matched - 4)) + 1
        self.states = {p: state for p, state in self.states.items() if p < safe}
        self.states[0] = self.initial_state
        self.source = source

    def nearest(self, target: int):
        """Return (position, state) for the closest checkpoint at/before target."""
        position = max(p for p in self.states if p <= max(0, target))
        return position, self.states[position]

    def trim(self) -> None:
        """Keep zero plus the highest offsets within the configured capacity.

        Eviction affects speed, never correctness: an evicted range is rescanned
        from an earlier checkpoint. This policy favors continued downward edits.
        """
        excess = len(self.states) - self.limit
        if excess > 0:
            for position in sorted(self.states)[1:excess + 1]:
                del self.states[position]


class PythonCheckpointCache(PrefixCache):
    """Resume the existing prefix scanner without changing token style IDs."""

    def state_before(self, target: int, scanner, *, resumable: bool = True):
        """Return packed style flags at target and retain complete checkpoints.

        scanner(source, target, snapshot, checkpoints) restores every live
        prefix-scanner variable. Its return value remains the original packed
        flags expected by style_chunk. Old compiled extensions accept only two
        arguments: resumable=False keeps that path correct until rebuilt.
        """
        target = min(max(0, target), len(self.source))
        if not resumable:
            return scanner(self.source, target)
        _, snapshot = self.nearest(target)
        result = scanner(self.source, target, snapshot, self.states)
        self.trim()
        return result


class MarkdownLineCache(PrefixCache):
    """Index LF-delimited Markdown lines and cache incoming fence/comment state."""

    def __init__(self, limit: int = 512):
        """Use the existing Markdown scanner's four-value initial state."""
        super().__init__((False, None, 0, False), limit)
        self.starts = [0]

    def replace(self, source: bytes) -> None:
        """Rebuild byte line offsets only when the immutable snapshot changes.

        LF and CRLF are preserved exactly. CR remains part of a line body, as in
        the previous lexer. A trailing LF creates an empty final line at EOF.
        """
        if source == self.source:
            return
        super().replace(source)
        self.starts = [0]
        position = source.find(b"\n")
        while position >= 0:
            self.starts.append(position + 1)
            position = source.find(b"\n", position + 1)

    def line_at(self, position: int) -> int:
        """Map a clamped byte position to its zero-based containing line."""
        return bisect_right(self.starts, min(max(position, 0), len(self.source))) - 1

    def lines_to(self, start: int, end: int):
        """Yield (begin, next_begin, body, has_lf) for complete affected lines.

        start must be a cached line boundary. Including the whole final line
        preserves inline token context when QScintilla requests a partial range.
        The generator does not style or mutate states; the owning lexer does.
        """
        first = bisect_left(self.starts, start)
        last = self.line_at(max(start, end - 1))
        for index in range(first, last + 1):
            begin = self.starts[index]
            next_begin = (self.starts[index + 1] if index + 1 < len(self.starts)
                          else len(self.source))
            raw = self.source[begin:next_begin]
            has_lf = raw.endswith(b"\n")
            body = raw[:-1] if has_lf else raw
            yield begin, next_begin, body.decode("utf-8"), has_lf
```

**Why and verify:** Read the method walkthrough below. `python -m py_compile code_intelligence/lexer_cache.py` verifies Python syntax; the regression commands follow installation. No Qt widget is accessed by the cache module.

### IMPLEMENTATION STEP 37.02 — Extend the Python scanner with an optional complete snapshot contract.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python


def _py_compute_state(text, target_pos):
    """Scan from byte 0 to target_pos and return the packed lexer state.
    `text` must be a bytes object; all positions/lengths are byte-based."""
    target_pos = min(target_pos, len(text))
```

**Exact block to remove:**

```python
def _py_compute_state(text, target_pos):
    """Scan from byte 0 to target_pos and return the packed lexer state.
    `text` must be a bytes object; all positions/lengths are byte-based."""
```

**Code to REPLACE WITH — complete edit:**

```python
def _py_compute_state(text, target_pos, snapshot=None, checkpoints=None):
    """Return legacy packed flags after scanning a UTF-8 byte prefix.

    snapshot is an internal 15-field tuple captured by this same backend at a
    safe LF boundary. It restores every live prefix-scanner local, including
    pending definitions and bracket depth which packed style flags omit.
    checkpoints optionally receives sparse resumable tuples keyed by byte offset.
    Passing neither argument preserves the original full-prefix reference scan.
    Nested f-expression skip routines are never checkpointed midway through.
    The style_chunk API and its existing palette remain unchanged.
    """
```

**AFTER — literal combined neighboring source:**

```python


def _py_compute_state(text, target_pos, snapshot=None, checkpoints=None):
    """Return legacy packed flags after scanning a UTF-8 byte prefix.

    snapshot is an internal 15-field tuple captured by this same backend at a
    safe LF boundary. It restores every live prefix-scanner local, including
    pending definitions and bracket depth which packed style flags omit.
    checkpoints optionally receives sparse resumable tuples keyed by byte offset.
    Passing neither argument preserves the original full-prefix reference scan.
    Nested f-expression skip routines are never checkpointed midway through.
    The style_chunk API and its existing palette remain unchanged.
    """
    target_pos = min(target_pos, len(text))
```

**Why:** Extend the Python scanner with an optional complete snapshot contract. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.03 — Restore scanner locals and capture safe sparse checkpoints.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
    in_fstring = escape_next = in_fexpr = fexpr_depth = is_docstring = 0
    bracket_depth = pending_def = pending_class = 0
    expect_docstring = at_class_body = 0

    while i < target_pos:
        c = text[i:i + 1].decode("latin-1")
```

**Exact block to remove:**

```python
    expect_docstring = at_class_body = 0

    while i < target_pos:
        c = text[i:i + 1].decode("latin-1")
```

**Code to REPLACE WITH — complete edit:**

```python
    expect_docstring = at_class_body = 0

    if snapshot is not None:
        (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body) = snapshot
    next_checkpoint = i + 4096

    while i < target_pos:
        if (checkpoints is not None and i >= next_checkpoint
                and not in_fexpr and text[i - 1] == 10):
            checkpoints[i] = (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body)
            next_checkpoint = i + 4096
        c = text[i:i + 1].decode("latin-1")
```

**AFTER — literal combined neighboring source:**

```python
    in_fstring = escape_next = in_fexpr = fexpr_depth = is_docstring = 0
    bracket_depth = pending_def = pending_class = 0
    expect_docstring = at_class_body = 0

    if snapshot is not None:
        (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body) = snapshot
    next_checkpoint = i + 4096

    while i < target_pos:
        if (checkpoints is not None and i >= next_checkpoint
                and not in_fexpr and text[i - 1] == 10):
            checkpoints[i] = (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body)
            next_checkpoint = i + 4096
        c = text[i:i + 1].decode("latin-1")
```

**Why:** Restore scanner locals and capture safe sparse checkpoints. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.04 — Version the compiled snapshot API without breaking two-argument callers.

**File:** `python_editor/lexer_fast.pyx`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```cython
# we are inside a docstring or inside an f-string {expr}.

def compute_state_before(bytes text, int target_pos):
    cdef int length = len(text)
    if target_pos > length:
```

**Exact block to remove:**

```cython
def compute_state_before(bytes text, int target_pos):
    cdef int length = len(text)
```

**Code to REPLACE WITH — complete edit:**

```cython
CHECKPOINT_API_VERSION = 1


def compute_state_before(bytes text, int target_pos, snapshot=None, checkpoints=None):
    """Scan a byte prefix from a complete backend-local snapshot.

    The optional tuple restores all fifteen prefix-scanner locals. The caller
    invalidates tuples after edits and never mixes Python/Cython snapshots.
    checkpoints receives sparse safe LF-boundary states; the returned packed
    style flags and style_chunk contract are unchanged. Two-argument calls
    remain the uncached reference implementation for regression comparisons.
    """
    cdef int next_checkpoint
    cdef int length = len(text)
```

**AFTER — literal combined neighboring source:**

```cython
# we are inside a docstring or inside an f-string {expr}.

CHECKPOINT_API_VERSION = 1


def compute_state_before(bytes text, int target_pos, snapshot=None, checkpoints=None):
    """Scan a byte prefix from a complete backend-local snapshot.

    The optional tuple restores all fifteen prefix-scanner locals. The caller
    invalidates tuples after edits and never mixes Python/Cython snapshots.
    checkpoints receives sparse safe LF-boundary states; the returned packed
    style flags and style_chunk contract are unchanged. Two-argument calls
    remain the uncached reference implementation for regression comparisons.
    """
    cdef int next_checkpoint
    cdef int length = len(text)
    if target_pos > length:
```

**Why:** Version the compiled snapshot API without breaking two-argument callers. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Rebuild the Cython extension after completing both scanner edits; a Python syntax checker cannot validate .pyx syntax. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.05 — Use the same complete state contract in the compiled scanner.

**File:** `python_editor/lexer_fast.pyx`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```cython
    cdef int pending_class = 0
    cdef int expect_docstring = 0
    cdef int at_class_body = 0

    while i < target_pos:
        c = text[i]
```

**Exact block to remove:**

```cython
    cdef int at_class_body = 0

    while i < target_pos:
        c = text[i]
```

**Code to REPLACE WITH — complete edit:**

```cython
    cdef int at_class_body = 0

    if snapshot is not None:
        (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body) = snapshot
    next_checkpoint = i + 4096

    while i < target_pos:
        if (checkpoints is not None and i >= next_checkpoint
                and not in_fexpr and text[i - 1] == 10):
            checkpoints[i] = (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body)
            next_checkpoint = i + 4096
        c = text[i]
```

**AFTER — literal combined neighboring source:**

```cython
    cdef int pending_class = 0
    cdef int expect_docstring = 0
    cdef int at_class_body = 0

    if snapshot is not None:
        (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body) = snapshot
    next_checkpoint = i + 4096

    while i < target_pos:
        if (checkpoints is not None and i >= next_checkpoint
                and not in_fexpr and text[i - 1] == 10):
            checkpoints[i] = (i, in_string, in_comment, triple_string, string_delim, in_fstring, escape_next, in_fexpr, fexpr_depth, is_docstring, bracket_depth, pending_def, pending_class, expect_docstring, at_class_body)
            next_checkpoint = i + 4096
        c = text[i]
```

**Why:** Use the same complete state contract in the compiled scanner. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Rebuild the Cython extension after completing both scanner edits; a Python syntax checker cannot validate .pyx syntax. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.06 — Import the cache alongside the Topic 34 timing decorator.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
from pathlib import Path

from code_intelligence.performance import timed

from PyQt5.Qsci import QsciLexerCustom
```

**Exact block to remove:**

```python
from code_intelligence.performance import timed
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed
from code_intelligence.lexer_cache import PythonCheckpointCache
```

**AFTER — literal combined neighboring source:**

```python
from pathlib import Path

from code_intelligence.performance import timed
from code_intelligence.lexer_cache import PythonCheckpointCache

from PyQt5.Qsci import QsciLexerCustom
```

**Why:** Import the cache alongside the Topic 34 timing decorator. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.07 — Detect stale compiled extensions explicitly instead of passing unsupported arguments.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
from markdowneditor_assets import asset_path

try:
    from lexer_fast import compute_state_before as _cython_state, style_chunk as _cython_style
    _HAS_CYTHON = True
except ImportError:
    _HAS_CYTHON = False
```

**Exact block to remove:**

```python
try:
    from lexer_fast import compute_state_before as _cython_state, style_chunk as _cython_style
    _HAS_CYTHON = True
except ImportError:
    _HAS_CYTHON = False
```

**Code to REPLACE WITH — complete edit:**

```python
try:
    import lexer_fast as _fast
    _cython_state = _fast.compute_state_before
    _cython_style = _fast.style_chunk
    _HAS_CYTHON = True
    _CYTHON_CHECKPOINTS = getattr(_fast, "CHECKPOINT_API_VERSION", 0) == 1
except ImportError:
    _HAS_CYTHON = False
    _CYTHON_CHECKPOINTS = False
```

**AFTER — literal combined neighboring source:**

```python
from markdowneditor_assets import asset_path

try:
    import lexer_fast as _fast
    _cython_state = _fast.compute_state_before
    _cython_style = _fast.style_chunk
    _HAS_CYTHON = True
    _CYTHON_CHECKPOINTS = getattr(_fast, "CHECKPOINT_API_VERSION", 0) == 1
except ImportError:
    _HAS_CYTHON = False
    _CYTHON_CHECKPOINTS = False
```

**Why:** Detect stale compiled extensions explicitly instead of passing unsupported arguments. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.08 — Give each Python lexer its own cache and cheap edit invalidation slot.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
            "__name__", "__doc__", "__dict__", "__module__",
        }
        self._prev_state = 0

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
```

**Exact block to remove:**

```python
        self._prev_state = 0

    @timed("lexer.total")
```

**Code to REPLACE WITH — complete edit:**

```python
        self._prev_state = 0
        self._checkpoints = PythonCheckpointCache()
        self._source_dirty = True
        self.editor.textChanged.connect(self._invalidate_source)

    def _invalidate_source(self) -> None:
        """Mark the source snapshot stale after an actual text modification.

        This slot does no scanning or editor.text() copy. The next style request
        reads one fresh snapshot and conservatively invalidates changed states.
        Cursor movement and styling changes do not emit textChanged.
        """
        self._source_dirty = True

    @timed("lexer.total")
```

**AFTER — literal combined neighboring source:**

```python
            "__name__", "__doc__", "__dict__", "__module__",
        }
        self._prev_state = 0
        self._checkpoints = PythonCheckpointCache()
        self._source_dirty = True
        self.editor.textChanged.connect(self._invalidate_source)

    def _invalidate_source(self) -> None:
        """Mark the source snapshot stale after an actual text modification.

        This slot does no scanning or editor.text() copy. The next style request
        reads one fresh snapshot and conservatively invalidates changed states.
        Cursor movement and styling changes do not emit textChanged.
        """
        self._source_dirty = True

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
```

**Why:** Give each Python lexer its own cache and cheap edit invalidation slot. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.09 — Replace repeated full-prefix work while preserving token painting and timing.

**File:** `python_editor/custompythonlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
        text_bytes = full_text.encode('utf-8')

        start_char = self._byte_pos_to_char_index(full_text, start)
        end_char = self._byte_pos_to_char_index(full_text, end)

        start_byte = len(full_text[:start_char].encode('utf-8'))
        end_byte = len(full_text[:end_char].encode('utf-8'))

        # Compute the correct lexer state at start_byte by scanning from byte 0.
        # This is necessary because QScintilla may call styleText for
        # non-contiguous regions (e.g. when the user scrolls).
        if _HAS_CYTHON:
            prev_state = _cython_state(text_bytes, start_byte)
            final_state, styled_tokens = _cython_style(
                text_bytes,
                start_byte,
                end_byte,
                prev_state,
                self._keyword_set,
                self._builtin_set,
                self._magic_set,
            )
        else:
            # Pure-Python fallback - identical logic to lexer_fast.pyx
            prev_state = _py_compute_state(text_bytes, start_byte)
            final_state, styled_tokens = _py_style_chunk(
                text_bytes,
                start_byte,
                end_byte,
                prev_state,
                self._keyword_set,
                self._builtin_set,
                self._magic_set,
            )

        self.startStyling(start)
        for byte_len, style_id in styled_tokens:
            self.setStyling(byte_len, style_id)

        self._prev_state = final_state
```

**Exact block to remove:**

```python
    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
        text_bytes = full_text.encode('utf-8')

        start_char = self._byte_pos_to_char_index(full_text, start)
        end_char = self._byte_pos_to_char_index(full_text, end)

        start_byte = len(full_text[:start_char].encode('utf-8'))
        end_byte = len(full_text[:end_char].encode('utf-8'))

        # Compute the correct lexer state at start_byte by scanning from byte 0.
        # This is necessary because QScintilla may call styleText for
        # non-contiguous regions (e.g. when the user scrolls).
        if _HAS_CYTHON:
            prev_state = _cython_state(text_bytes, start_byte)
            final_state, styled_tokens = _cython_style(
                text_bytes,
                start_byte,
                end_byte,
                prev_state,
                self._keyword_set,
                self._builtin_set,
                self._magic_set,
            )
        else:
            # Pure-Python fallback - identical logic to lexer_fast.pyx
            prev_state = _py_compute_state(text_bytes, start_byte)
            final_state, styled_tokens = _py_style_chunk(
                text_bytes,
                start_byte,
                end_byte,
                prev_state,
                self._keyword_set,
                self._builtin_set,
                self._magic_set,
            )

        self.startStyling(start)
        for byte_len, style_id in styled_tokens:
            self.setStyling(byte_len, style_id)

        self._prev_state = final_state
```

**Code to REPLACE WITH — complete edit:**

```python
    def styleText(self, start: int, end: int) -> None:
        """Style the requested UTF-8 byte range using cached prefix state.

        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. A document snapshot is copied once
        per text revision, not once per scrolling/style callback. Cold scans
        and edits near the top may still require a long forward scan.
        Keep all token styles and the existing compiled/fallback choice.
        """
        if self._source_dirty:
            self._checkpoints.replace(self.editor.text().encode("utf-8"))
            self._source_dirty = False
        source = self._checkpoints.source
        start = min(max(0, start), len(source))
        end = min(max(start, end), len(source))
        if start == end:
            return
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
        styler = _cython_style if _HAS_CYTHON else _py_style_chunk
        resumable = not _HAS_CYTHON or _CYTHON_CHECKPOINTS
        previous = self._checkpoints.state_before(start, scanner, resumable=resumable)
        final_state, tokens = styler(source, start, end, previous,
                                    self._keyword_set, self._builtin_set, self._magic_set)
        self.startStyling(start)
        for byte_length, style_id in tokens:
            self.setStyling(byte_length, style_id)
        self._prev_state = final_state
        if resumable:
            # Seed checkpoints through the painted region for later scrolling.
            # This is a prefix-state scan, not a second style/paint operation.
            self._checkpoints.state_before(end, scanner)
```

**AFTER — literal combined neighboring source:**

```python

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
        """Style the requested UTF-8 byte range using cached prefix state.

        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. A document snapshot is copied once
        per text revision, not once per scrolling/style callback. Cold scans
        and edits near the top may still require a long forward scan.
        Keep all token styles and the existing compiled/fallback choice.
        """
        if self._source_dirty:
            self._checkpoints.replace(self.editor.text().encode("utf-8"))
            self._source_dirty = False
        source = self._checkpoints.source
        start = min(max(0, start), len(source))
        end = min(max(start, end), len(source))
        if start == end:
            return
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
        styler = _cython_style if _HAS_CYTHON else _py_style_chunk
        resumable = not _HAS_CYTHON or _CYTHON_CHECKPOINTS
        previous = self._checkpoints.state_before(start, scanner, resumable=resumable)
        final_state, tokens = styler(source, start, end, previous,
                                    self._keyword_set, self._builtin_set, self._magic_set)
        self.startStyling(start)
        for byte_length, style_id in tokens:
            self.setStyling(byte_length, style_id)
        self._prev_state = final_state
        if resumable:
            # Seed checkpoints through the painted region for later scrolling.
            # This is a prefix-state scan, not a second style/paint operation.
            self._checkpoints.state_before(end, scanner)
```

**Why:** Replace repeated full-prefix work while preserving token painting and timing. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile python_editor/custompythonlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.10 — Import the Markdown line-state cache.

**File:** `markdown_editor/markdowncustomlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
import re
from PyQt5.QtGui import QColor, QFont
from python_editor.custompythonlexer import NeutronLexer
```

**Exact block to remove:**

```python
import re
from PyQt5.QtGui import QColor, QFont
```

**Code to REPLACE WITH — complete edit:**

```python
import re
from code_intelligence.lexer_cache import MarkdownLineCache
from PyQt5.QtGui import QColor, QFont
```

**AFTER — literal combined neighboring source:**

```python
import re
from code_intelligence.lexer_cache import MarkdownLineCache
from PyQt5.QtGui import QColor, QFont
from python_editor.custompythonlexer import NeutronLexer
```

**Why:** Import the Markdown line-state cache. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile markdown_editor/markdowncustomlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.11 — Own Markdown state separately from the Python backend.

**File:** `markdown_editor/markdowncustomlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
            self.setDefaultPaper(QColor("#1e1f22"))

        self.editor.setColor(self.defaultColor())
        self.editor.setPaper(self.defaultPaper())

    # ------------------------------------------------------------------ #
```

**Exact block to remove:**

```python
        self.editor.setColor(self.defaultColor())
        self.editor.setPaper(self.defaultPaper())
```

**Code to REPLACE WITH — complete edit:**

```python
        self.editor.setColor(self.defaultColor())
        self.editor.setPaper(self.defaultPaper())
        self._line_cache = MarkdownLineCache()
        self._source_dirty = True
        self.editor.textChanged.connect(self._invalidate_source)

    def _invalidate_source(self) -> None:
        """Defer snapshot copying until styling needs the revised Markdown."""
        self._source_dirty = True
```

**AFTER — literal combined neighboring source:**

```python
            self.setDefaultPaper(QColor("#1e1f22"))

        self.editor.setColor(self.defaultColor())
        self.editor.setPaper(self.defaultPaper())
        self._line_cache = MarkdownLineCache()
        self._source_dirty = True
        self.editor.textChanged.connect(self._invalidate_source)

    def _invalidate_source(self) -> None:
        """Defer snapshot copying until styling needs the revised Markdown."""
        self._source_dirty = True

    # ------------------------------------------------------------------ #
```

**Why:** Own Markdown state separately from the Python backend. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile markdown_editor/markdowncustomlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.12 — Resume Markdown at a cached line boundary and preserve complete inline context.

**File:** `markdown_editor/markdowncustomlexer.py`. **Operation:** REPLACE the exact old block inside the context below. Search for its function or import text; line numbers can shift after preceding steps. Keep neighboring lines.

**BEFORE — actual source with neighboring lines:**

```python
        return len(encoded[:byte_pos].decode("utf-8", errors="ignore"))

    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
        start_char = self._byte_pos_to_char_index(full_text, start)
        end_char = self._byte_pos_to_char_index(full_text, end)
        in_fence, fence_char, fence_len, in_comment = self._state_before(full_text, start_char)
        partial_first = start_char > 0 and full_text[start_char - 1] != "\n"

        self.startStyling(start)
        lines = full_text[start_char:end_char].split("\n")
        for index, line in enumerate(lines):
            in_fence, fence_char, fence_len, in_comment = self._style_line_with_comments(
                line,
                in_fence,
                fence_char,
                fence_len,
                in_comment,
                force_inline=partial_first and index == 0,
            )
            if index != len(lines) - 1:
                self.setStyling(1, self.DEFAULT)

    # ------------------------------------------------------------------ #
```

**Exact block to remove:**

```python
    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
        start_char = self._byte_pos_to_char_index(full_text, start)
        end_char = self._byte_pos_to_char_index(full_text, end)
        in_fence, fence_char, fence_len, in_comment = self._state_before(full_text, start_char)
        partial_first = start_char > 0 and full_text[start_char - 1] != "\n"

        self.startStyling(start)
        lines = full_text[start_char:end_char].split("\n")
        for index, line in enumerate(lines):
            in_fence, fence_char, fence_len, in_comment = self._style_line_with_comments(
                line,
                in_fence,
                fence_char,
                fence_len,
                in_comment,
                force_inline=partial_first and index == 0,
            )
            if index != len(lines) - 1:
                self.setStyling(1, self.DEFAULT)
```

**Code to REPLACE WITH — complete edit:**

```python
    def styleText(self, start: int, end: int) -> None:
        """Resume at a valid line state and style through the requested end.

        Complete line bodies retain inline parser context even for partial
        requests. Fence/comment state is cached BEFORE the following line.
        Changed suffixes are rescanned on demand; no stale suffix is trusted.
        This preserves existing style IDs and uses the current comment parser.
        """
        if self._source_dirty:
            self._line_cache.replace(self.editor.text().encode("utf-8"))
            self._source_dirty = False
        cache = self._line_cache
        start = min(max(0, start), len(cache.source))
        end = min(max(start, end), len(cache.source))
        if start == end:
            return
        line_start = cache.starts[cache.line_at(start)]
        position, state = cache.nearest(line_start)
        self.startStyling(position)
        for begin, next_begin, body, has_lf in cache.lines_to(position, end):
            state = self._style_line_with_comments(body, *state, force_inline=False)
            if has_lf:
                self.setStyling(1, self.DEFAULT)
                cache.states[next_begin] = state
        cache.trim()
```

**AFTER — literal combined neighboring source:**

```python
        return len(encoded[:byte_pos].decode("utf-8", errors="ignore"))

    def styleText(self, start: int, end: int) -> None:
        """Resume at a valid line state and style through the requested end.

        Complete line bodies retain inline parser context even for partial
        requests. Fence/comment state is cached BEFORE the following line.
        Changed suffixes are rescanned on demand; no stale suffix is trusted.
        This preserves existing style IDs and uses the current comment parser.
        """
        if self._source_dirty:
            self._line_cache.replace(self.editor.text().encode("utf-8"))
            self._source_dirty = False
        cache = self._line_cache
        start = min(max(0, start), len(cache.source))
        end = min(max(start, end), len(cache.source))
        if start == end:
            return
        line_start = cache.starts[cache.line_at(start)]
        position, state = cache.nearest(line_start)
        self.startStyling(position)
        for begin, next_begin, body, has_lf in cache.lines_to(position, end):
            state = self._style_line_with_comments(body, *state, force_inline=False)
            if has_lf:
                self.setStyling(1, self.DEFAULT)
                cache.states[next_begin] = state
        cache.trim()

    # ------------------------------------------------------------------ #
```

**Why:** Resume Markdown at a cached line boundary and preserve complete inline context. The scanner bodies outside this shown edit remain intact; this is not an instruction to recreate omitted methods. Every required changed line is included here.

**Verify:** Run `python -m py_compile markdown_editor/markdowncustomlexer.py` after completing the file edits. The final regression step checks behavior rather than syntax alone.

### IMPLEMENTATION STEP 37.13 — Add regression tests against fresh scanner results.

**File:** `tests/test_incremental_lexers.py`. **Operation:** CREATE. New file in `tests/`.

**BEFORE:** This file is absent from the pinned checkout and Topic 34. If a local file already has this name, reconcile it first.

**Code to ADD / AFTER — complete file:**

```python
"""Test real scanner logic without importing Qt or creating native widgets.

AST extraction loads the actual functions from this checkout, not a duplicate
implementation. The Markdown recorder checks byte styles, not native painting.
Run from the repository root with unittest discovery.
"""
import ast
import random
import re
import unittest
from pathlib import Path

from code_intelligence.lexer_cache import (
    PrefixCache, PythonCheckpointCache, MarkdownLineCache, common_prefix_length,
)

ROOT = Path(__file__).resolve().parents[1]
PYTHON_SOURCE = ROOT / "python_editor/custompythonlexer.py"
MARKDOWN_SOURCE = ROOT / "markdown_editor/markdowncustomlexer.py"


def load_python_scanner():
    """Compile only the pure helper functions, omitting GUI imports and classes."""
    tree = ast.parse(PYTHON_SOURCE.read_text(encoding="utf-8"))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name.startswith("_py_")]
    namespace = {}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(PYTHON_SOURCE), "exec"), namespace)
    return namespace["_py_compute_state"]


def load_markdown_class():
    """Load actual Markdown methods with a minimal byte-style recorder base."""
    tree = ast.parse(PYTHON_SOURCE.read_text(encoding="utf-8"))
    original = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NeutronLexer")
    helpers = [n for n in original.body if isinstance(n, ast.FunctionDef) and
               n.name in {"generate_token", "next_tok", "peek_tok", "skip_space_peek"}]
    namespace = {"re": re, "MarkdownLineCache": MarkdownLineCache}
    base = ast.ClassDef(name="NeutronLexer", bases=[], keywords=[], body=helpers, decorator_list=[])
    ast.fix_missing_locations(base)
    exec(compile(ast.Module(body=[base], type_ignores=[]), "base", "exec"), namespace)
    tree = ast.parse(MARKDOWN_SOURCE.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(MARKDOWN_SOURCE), "exec"), namespace)
    result = namespace[cls.name]
    initializer = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_init_theme_vars")
    for node in initializer.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, int)):
            setattr(result, node.targets[0].attr, node.value.value)
    return result


class EditorText:
    """Mutable source provider; counts copies made by the lexer under test."""
    def __init__(self, source):
        self.source, self.reads = source, 0

    def text(self):
        self.reads += 1
        return self.source


def markdown_recorder(source):
    """Construct the real Markdown lexer without calling its Qt constructor."""
    cls = load_markdown_class()
    lexer = cls.__new__(cls)
    lexer.editor = EditorText(source)
    lexer._line_cache = MarkdownLineCache()
    lexer._source_dirty = True
    lexer.styles = [-1] * len(source.encode("utf-8"))
    lexer.position = 0

    def start(position):
        lexer.position = position

    def paint(length, style):
        end = lexer.position + length
        if length < 0 or end > len(lexer.styles):
            raise AssertionError("style output exceeds source bytes")
        lexer.styles[lexer.position:end] = [style] * length
        lexer.position = end

    lexer.startStyling, lexer.setStyling = start, paint
    return lexer


class IncrementalLexerTests(unittest.TestCase):
    """Exercise invalidation, repeated requests, Unicode and backend fallback."""

    def test_common_prefix(self):
        for left, right, count in [(b"", b"x", 0), (b"abc", b"abd", 2),
                                   (b"abc", b"abc", 3), (b"abc", b"ab", 2)]:
            self.assertEqual(common_prefix_length(left, right), count)

    def test_cache_bounds_and_edit_rewind(self):
        cache = PrefixCache(limit=3)
        cache.replace(b"one\ntwo\nthree\nfour\nfive\n")
        cache.states.update({4: "a", 8: "b", 14: "c", 19: "d"})
        cache.trim()
        self.assertEqual(len(cache.states), 3)
        self.assertIn(0, cache.states)
        cache.replace(b"one\ntwo\nTHREE\nfour\nfive\n")
        self.assertEqual(cache.states, {0: None})

    def exercise_scanner(self, scanner):
        """Compare a warm cache to uncached scans through deterministic edits."""
        randomizer = random.Random(37)
        source = ("# Größe 😀\nclass Example:\n    def method(self,\n               value):\n"
                  '        """Documentation with a newline.\nMore text.\n        """\n'
                  '        return f"{value!r}"\n' * 90).encode("utf-8")
        cache = PythonCheckpointCache(limit=16)
        cache.replace(source)
        cache.state_before(len(source), scanner)
        self.assertGreater(len(cache.states), 1)
        for _ in range(24):
            position = randomizer.randrange(len(source) + 1)
            removed = randomizer.randrange(0, 5)
            addition = randomizer.choice([b"", b"\n", b"'", b'"""', b"\\", b"{", b"x"])
            source = source[:position] + addition + source[position + removed:]
            cache.replace(source)
            for target in [0, len(source), randomizer.randrange(len(source) + 1)]:
                self.assertEqual(cache.state_before(target, scanner), scanner(source, target))
            self.assertLessEqual(len(cache.states), 16)
        # Also test the real large file at distant offsets with a warm cache.
        source = (ROOT / "main.py").read_bytes()
        cache.replace(source)
        for target in [len(source), len(source)//10, len(source)*9//10, len(source)//2]:
            self.assertEqual(cache.state_before(target, scanner), scanner(source, target))

    def test_python_cached_equals_reference(self):
        self.exercise_scanner(load_python_scanner())

    def test_compiled_cached_equals_reference(self):
        try:
            import lexer_fast
        except ImportError:
            self.skipTest("compiled lexer not importable in this interpreter")
        if getattr(lexer_fast, "CHECKPOINT_API_VERSION", 0) != 1:
            self.skipTest("compiled lexer needs rebuilding for checkpoint API 1")
        self.exercise_scanner(lexer_fast.compute_state_before)

    def test_old_compiled_contract(self):
        cache = PythonCheckpointCache()
        cache.replace(b"value = 1\n")
        def legacy(source, target):
            return len(source) + target
        self.assertEqual(cache.state_before(4, legacy, resumable=False), 14)

    def test_markdown_byte_lines(self):
        cache = MarkdownLineCache()
        source = "Größe 😀\r\nnext\n".encode("utf-8")
        cache.replace(source)
        rows = list(cache.lines_to(0, len(source)))
        self.assertEqual([row[2] for row in rows], ["Größe 😀\r", "next"])
        self.assertEqual(sum(row[1]-row[0] for row in rows), len(source))

    def test_markdown_cached_styles_equal_fresh(self):
        source = ("# Grüße 😀\n\n<!-- long\ncomment --> **text**\n"
                  "```python\n# code\n```\n- [x] item\n" * 50)
        lexer = markdown_recorder(source)
        size = len(source.encode("utf-8"))
        lexer.styleText(0, size)
        self.assertNotIn(-1, lexer.styles)
        original = list(lexer.styles)
        lexer.styleText(size//2, size*3//4)
        self.assertEqual(lexer.styles, original)
        self.assertEqual(lexer.editor.reads, 1)
        for old, new in [("<!-- long", "ordinary"), ("```python", "~~~python"),
                         ("comment -->", "comment"), ("Grüße", "Hello")]:
            changed = len(source[:source.index(old)].encode("utf-8"))
            removed = len(old.encode("utf-8"))
            inserted = len(new.encode("utf-8"))
            lexer.styles[changed:changed + removed] = [-1] * inserted
            source = source.replace(old, new, 1)
            lexer.editor.source = source
            lexer._invalidate_source()
            # Keep the shifted style bytes on the unchanged prefix, as Scintilla
            # does; start styling at the edit and compare with a fresh full pass.
            lexer.styleText(changed, len(lexer.styles))
            lexer.styleText(len(lexer.styles)//2, len(lexer.styles))
            fresh = markdown_recorder(source)
            fresh.styleText(0, len(fresh.styles))
            self.assertEqual(lexer.styles, fresh.styles)


if __name__ == "__main__":
    unittest.main()
```

**Why and verify:** Read the method walkthrough below. `python -m py_compile tests/test_incremental_lexers.py` verifies Python syntax; the regression commands follow installation. No Qt widget is accessed by the cache module.

## LESSON 37.04: Rebuild and verify the actual backend

From the repository root, in the same environment used to launch the editor:

```shell
python python_editor/setup.py build_ext --inplace
python -c "import lexer_fast; print(lexer_fast.__file__); print(lexer_fast.CHECKPOINT_API_VERSION)"
python -m unittest discover -s tests -p test_incremental_lexers.py -v
```

The second command must print the extension that your application will import and version **1**. Fully restart the editor after rebuilding; an already loaded native module is not replaced by overwriting its file. Use your existing Cython/compiler build environment. If the build environment is missing, restore the project's normal build prerequisites before expecting the compiled test to run.

The old extension remains usable, but checkpoint reuse stays disabled on that path. A successful build command in another Python environment does not prove the app loaded it. Check both `_HAS_CYTHON` and `_CYTHON_CHECKPOINTS` in the running environment if the timings do not improve. The Topic 34 report only records `_HAS_CYTHON`; it does not yet report the new capability flag.

### What the tests do

`load_python_scanner` extracts actual `_py_` functions with AST and runs them without importing Qt. `load_markdown_class` extracts the current Markdown class and real token helpers. `EditorText` counts snapshot reads; `markdown_recorder` records style IDs per byte instead of calling native paint APIs. This isolates parser/cache logic but cannot test native QScintilla notifications, display or event ordering.

`exercise_scanner` warms caches, inserts/deletes quotes, braces, backslashes and newlines, then compares cached results with fresh full-prefix results. It also checks distant offsets in the actual main.py. The Markdown test preserves style bytes across edits and compares incremental repainting with a fresh full pass. The compatibility test proves a two-argument legacy scanner is never given the new arguments. The capacity test checks bounded retention and conservative invalidation.

### Verification actually performed for this guide

- Every exact replacement was applied once to a disposable reconstruction of the pinned source plus Topic 34; every resulting Python module passed AST parsing.
- Seven regression tests were collected: **six passed, one skipped**. The skipped case requires the rebuilt Cython extension. PyQt5 and Cython were unavailable here, so native GUI behavior and compiled syntax/runtime are not claimed as verified.
- Actual main.py: 179,508 bytes. At byte 161,557, a warm Python checkpoint was at 160,958. Fifteen repeated isolated measurements: uncached prefix-scan median **26.363 ms**, warm cached median **0.106 ms**. These exclude source snapshot creation, styling, painting, folding and other edit handlers. They are not a GUI speedup guarantee or measurements of your Cython build.

### GUI acceptance checklist

1. Capture a Topic 34 baseline before applying this chapter, then repeat with the same main.py position after applying it and restarting. Compare capture-on with capture-on; also feel typing with capture disabled.
2. Type near the beginning, middle and end. Test undo/redo, paste, select-all replacement and reopening the file. No characters should disappear or change order.
3. Scroll rapidly between distant sections. Add/remove opening and closing triple quotes, then scroll below the edit. Compare with closing/reopening the same saved file.
4. Test German umlauts and emoji before Python strings and in Markdown headings/comments. Underlying style lengths must stay aligned; this chapter does not add spelling underlines.
5. In Markdown, open/close fences and HTML comments, including CRLF files and a final line without a newline. No stale comment/fence color should remain after the affected region is restyled.
6. Change the existing theme and zoom. The palette is unchanged; repainting should still work when text is unchanged.

If cache equivalence fails, do not continue tuning debounce intervals. Preserve the smallest failing source and the sequence of edits/requests. First compare the same backend uncached, then inspect invalidation and checkpoint state. If only the compiled path fails, inspect the printed extension path and rebuild it before comparing scanner behavior.

## Practice exercises

### Beginner — predict byte lengths

Objective: explain why an emoji shifts a byte position by four, while len on a Python string counts one. Constraint: do not change editor code. Predict the byte length of `"äx"`, then check with encode. Success: prediction and explanation both agree with the result.

<details><summary>Hint</summary>
Count UTF-8 bytes for each character separately.
</details>
<details><summary>Solution</summary>
`len("äx")` is 2; `len("äx".encode("utf-8"))` is 3. The ä contributes two bytes and x contributes one.
</details>

### Intermediate — prove eviction is safe

Objective: rerun the scanner test with capacity 3. Constraint: change only the test cache capacity and matching bound assertion. Success: results still match the fresh scanner even though more calls must resume from zero.

<details><summary>Hint</summary>
Correctness must not depend on retaining a particular performance entry.
</details>
<details><summary>Solution</summary>
Use `PythonCheckpointCache(limit=3)` inside the test and assert at most 3 retained states. The zero entry remains; missing later checkpoints cause a longer scan, not an invented state. Restore the normal test capacity afterward.
</details>

### Challenge — construct a stale-state regression

Objective: extend the Markdown test with an edit late in the document while preserving shifted byte styles. Constraint: compare the incremental output to a new recorder's full pass. Success: the outputs are identical, including bytes after a fence/comment delimiter changes.

<details><summary>Hint</summary>
Use rfind rather than find to choose the final fence, and compute the edit position from the UTF-8 encoding of the prefix.
</details>
<details><summary>Solution approach</summary>
Find the final delimiter's character index, convert only that test fixture prefix to a byte count, replace the delimiter, splice the recorded style array by removed/inserted byte lengths, invalidate the source, request styling from the edit to EOF, and compare with a fresh full pass. Do not clear the entire style array: that would hide whether the incremental path preserved unaffected output correctly.
</details>

## Knowledge check

1. Why is `_prev_state` insufficient to resume the prefix scanner?
2. Why do we invalidate before the changed byte rather than keeping a checkpoint exactly there?
3. Why can changing a quote near the top still cause a long scan?
4. Why is the isolated warm Python timing not a prediction of GUI typing latency?
5. Why must the compiled extension's API marker be checked after rebuilding?

## Lesson checkpoint

**Taught:** byte coordinates, safe resumable state, conservative invalidation, bounded ownership and backend compatibility.

**Implemented in this guide:** complete cache module, scanner edits for both backends, Python/Markdown wiring, source-anchored installation and regression suite. Changes were applied only to a disposable validation copy.

**Verified here:** exact anchors, Python parsing, six pure tests, isolated warm Python measurement. **Pending locally:** compiled build/test and the native GUI acceptance checklist. Exercises have not been completed by the learner.

**Next:** Topic 45's quote-delimiter correction, then diagnostic transport/provider and underline behavior. Keep those concerns separate from palette changes and dictionary spelling.

## References

- [Scintilla documentation](https://www.scintilla.org/ScintillaDoc.html): byte-oriented positions, styling and notifications. The deployed QScintilla may embed an older Scintilla; this chapter uses existing styleText/startStyling/setStyling APIs already present in your project.
- [Pinned project source](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813): the actual scanner, Markdown parser and build script inspected for these edits.
