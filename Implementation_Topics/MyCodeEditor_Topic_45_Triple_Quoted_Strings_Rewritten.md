# CHAPTER 45: Correct triple-quoted-string handling

**Prerequisites:** rewritten Topics 34 and 37, in that order. Source: [commit 9e709f8f274d](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813) plus those exact guide edits. This chapter replaces the original guide's Topic 45 with smaller, source-anchored changes and detailed explanations. No remote source changes have been made.

**Milestone:** three opposite quotes remain string content; matching quotes close the string; a style request beginning inside a delimiter cannot make the next line appear to be a string. Existing colors stay unchanged.

## LESSON 45.01: Recognize the delimiter that opened the string

In the inspected Python and Cython implementations, both the prefix-state scanner and the token styler accept either quote kind as a possible closing triple delimiter. The opening delimiter is already stored, but those branches do not use it.

This valid source illustrates the failure:

```python
message = """The example contains three apostrophes: '''
This line still belongs to message.
"""
after = 1
```

The string opens with double quotes. Three apostrophes inside it must remain text. Testing `c == string_delim` enforces that relationship. It does not recolor strings; it keeps their existing style active for the correct bytes.

### Why this requires more than changing one condition

The styling loop groups ordinary string characters into spans. That inner loop currently stops at either quote kind. If the outer branch stops handling opposite quotes but the inner loop still stops there, neither path advances the position. The editor can stall in an infinite loop.

We therefore change both decisions together: the closing-delimiter branch recognizes only the matching quote; the span loop stops only at that matching quote or a backslash. Opposite quotes are consumed as ordinary content. F-string brace handling remains in its existing separate branch.

The prefix scanner reconstructs context for a requested region. The styler emits `(byte_length, style_id)` runs for painting. Fixing only one would make a newly styled file disagree with a later scroll or incremental resume. Both Python and Cython must receive the matching edits.

## LESSON 45.02: Keep a complete delimiter inside a styling range

The existing style_chunk code refuses to emit three closing-quote bytes unless all three fit inside end. That protects the style buffer, but a later request that starts inside the same delimiter can still reconstruct a misleading state.

At the editor-facing styleText boundary, normalize requests to complete physical lines. A triple-quote delimiter has no newline within its three bytes, so this ensures it is entirely within the expanded range. This also avoids splitting ordinary identifiers. The scanner still uses UTF-8 byte offsets; no character conversion is needed.

`rfind` locates the previous LF before start. If end is already immediately after LF, it is kept. Otherwise `find` locates the next LF and includes it; if none exists, use EOF. Empty requests return before indexing end-1. CRLF retains both bytes.

This intentionally repaints some bytes outside the original request, while staying within the document and within the expanded range. A very long single physical line remains expensive; this chapter does not solve large-file limits or replace the lexer with a complete Python parser.

### Function responsibilities and connections

| Function/method | Role after this change |
| --- | --- |
| _py_compute_state / compute_state_before | Reconstruct state using Topic 37 checkpoints; close a triple string only with its opening quote kind. |
| _py_style_chunk / style_chunk | Emit existing style IDs; consume opposite quotes as normal content and preserve forward progress. |
| PyCustomLexer.styleText | Expand a request to line boundaries, obtain state, style and paint that expanded range, then retain checkpoints. |
| _py_skip_string / _skip_string | KEEP: their existing triple-string branches already compare against delim. |
| PythonCheckpointCache | KEEP: conservative edit invalidation also covers changed delimiters. |

## Step-by-step implementation

Modify `python_editor/custompythonlexer.py` and `python_editor/lexer_fast.pyx`; create `tests/test_triple_quotes.py` in the existing tests directory. Keep theme files, Markdown, Ruff and diagnostic providers unchanged. Apply all paired loop edits before running the application, so the intermediate source cannot stop advancing at an opposite quote.

### IMPLEMENTATION STEP 45.01 — Match the Python prefix scanner closing quote to its opening quote.

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```python
                i += 1
                continue
            if triple_string:
                if c in "\"'":
                    if i + 2 < length and text[i + 1:i + 2].decode("latin-1") == c and text[i + 2:i + 3].decode("latin-1") == c:
                        in_string = triple_string = string_delim = 0
```

**Exact old block:**

```python
            if triple_string:
                if c in "\"'":
                    if i + 2 < length
```

**Code to REPLACE WITH:**

```python
            if triple_string:
                # Only the opening quote kind can terminate this string.
                if c == string_delim:
                    if i + 2 < length
```

**AFTER — literal combined context:**

```python
                i += 1
                continue
            if triple_string:
                # Only the opening quote kind can terminate this string.
                if c == string_delim:
                    if i + 2 < length and text[i + 1:i + 2].decode("latin-1") == c and text[i + 2:i + 3].decode("latin-1") == c:
                        in_string = triple_string = string_delim = 0
```

**Why and verify:** Match the Python prefix scanner closing quote to its opening quote. Complete the paired prefix/styler/span changes before the tests. After all edits, run python -m py_compile python_editor/custompythonlexer.py.

### IMPLEMENTATION STEP 45.02 — Apply the same delimiter rule to Python token styling.

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```python
                results.append((1, string_style))
                continue
            if triple_string:
                if c in "\"'":
                    # CHUNK-SAFETY: the closing '"""' may straddle the chunk
                    # end. Only consume 3 quote bytes when ALL of them are
```

**Exact old block:**

```python
            if triple_string:
                if c in "\"'":
                    # CHUNK-SAFETY
```

**Code to REPLACE WITH:**

```python
            if triple_string:
                # Opposite quotes are ordinary string content, even in runs of three.
                if c == string_delim:
                    # CHUNK-SAFETY
```

**AFTER — literal combined context:**

```python
                results.append((1, string_style))
                continue
            if triple_string:
                # Opposite quotes are ordinary string content, even in runs of three.
                if c == string_delim:
                    # CHUNK-SAFETY: the closing '"""' may straddle the chunk
                    # end. Only consume 3 quote bytes when ALL of them are
```

**Why and verify:** Apply the same delimiter rule to Python token styling. Complete the paired prefix/styler/span changes before the tests. After all edits, run python -m py_compile python_editor/custompythonlexer.py.

### IMPLEMENTATION STEP 45.03 — Keep the ordinary-string span scanner moving past opposite quotes.

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```python
                token_start = i
                while i < end:
                    c2 = text[i:i + 1].decode("latin-1")
                    if c2 in "\"'\\":
                        break
                    if in_fstring and c2 == "{":
```

**Exact old block:**

```python
                    c2 = text[i:i + 1].decode("latin-1")
                    if c2 in "\"'\\":
                        break
```

**Code to REPLACE WITH:**

```python
                    c2 = text[i:i + 1].decode("latin-1")
                    if c2 == string_delim or c2 == "\\":
                        break
```

**AFTER — literal combined context:**

```python
                token_start = i
                while i < end:
                    c2 = text[i:i + 1].decode("latin-1")
                    if c2 == string_delim or c2 == "\\":
                        break
                    if in_fstring and c2 == "{":
```

**Why and verify:** Keep the ordinary-string span scanner moving past opposite quotes. Complete the paired prefix/styler/span changes before the tests. After all edits, run python -m py_compile python_editor/custompythonlexer.py.

### IMPLEMENTATION STEP 45.04 — Mirror the prefix-state delimiter rule in Cython.

**Operation:** REPLACE. **File:** `python_editor/lexer_fast.pyx`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```cython
                i += 1
                continue
            if triple_string:
                if c == 34 or c == 39:
                    if i + 2 < length and text[i+1] == c and text[i+2] == c:
                        in_string = 0
```

**Exact old block:**

```cython
            if triple_string:
                if c == 34 or c == 39:
                    if i + 2 < length
```

**Code to REPLACE WITH:**

```cython
            if triple_string:
                # Only the opening quote kind can terminate this string.
                if c == string_delim:
                    if i + 2 < length
```

**AFTER — literal combined context:**

```cython
                i += 1
                continue
            if triple_string:
                # Only the opening quote kind can terminate this string.
                if c == string_delim:
                    if i + 2 < length and text[i+1] == c and text[i+2] == c:
                        in_string = 0
```

**Why and verify:** Mirror the prefix-state delimiter rule in Cython. Complete the paired prefix/styler/span changes before the tests. Rebuild this .pyx file; Python AST parsing does not compile Cython.

### IMPLEMENTATION STEP 45.05 — Mirror the token-styling delimiter rule in Cython.

**Operation:** REPLACE. **File:** `python_editor/lexer_fast.pyx`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```cython
                continue

            if triple_string:
                if c == 34 or c == 39:
                    # CHUNK-SAFETY: the closing '"""' may straddle the chunk
                    # end. Only consume 3 quote bytes when ALL of them are
```

**Exact old block:**

```cython
            if triple_string:
                if c == 34 or c == 39:
                    # CHUNK-SAFETY
```

**Code to REPLACE WITH:**

```cython
            if triple_string:
                # Opposite quotes are ordinary string content, even in runs of three.
                if c == string_delim:
                    # CHUNK-SAFETY
```

**AFTER — literal combined context:**

```cython
                continue

            if triple_string:
                # Opposite quotes are ordinary string content, even in runs of three.
                if c == string_delim:
                    # CHUNK-SAFETY: the closing '"""' may straddle the chunk
                    # end. Only consume 3 quote bytes when ALL of them are
```

**Why and verify:** Mirror the token-styling delimiter rule in Cython. Complete the paired prefix/styler/span changes before the tests. Rebuild this .pyx file; Python AST parsing does not compile Cython.

### IMPLEMENTATION STEP 45.06 — Keep the compiled span scanner moving past opposite quotes.

**Operation:** REPLACE. **File:** `python_editor/lexer_fast.pyx`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```cython
                token_start = i
                while i < end:
                    c = text[i]
                    if c == 34 or c == 39 or c == 92:
                        break
                    if in_fstring and c == 123:
```

**Exact old block:**

```cython
                    c = text[i]
                    if c == 34 or c == 39 or c == 92:
                        break
```

**Code to REPLACE WITH:**

```cython
                    c = text[i]
                    if c == string_delim or c == 92:
                        break
```

**AFTER — literal combined context:**

```cython
                token_start = i
                while i < end:
                    c = text[i]
                    if c == string_delim or c == 92:
                        break
                    if in_fstring and c == 123:
```

**Why and verify:** Keep the compiled span scanner moving past opposite quotes. Complete the paired prefix/styler/span changes before the tests. Rebuild this .pyx file; Python AST parsing does not compile Cython.

### IMPLEMENTATION STEP 45.07 — Normalize Python style requests to complete physical lines.

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```python
        start = min(max(0, start), len(source))
        end = min(max(start, end), len(source))
        if start == end:
            return
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
        styler = _cython_style if _HAS_CYTHON else _py_style_chunk
```

**Exact old block:**

```python
        if start == end:
            return
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
```

**Code to REPLACE WITH:**

```python
        if start == end:
            return
        # Restart/finish at physical line boundaries so quote delimiters and
        # identifier tokens are not split across arbitrary requested chunks.
        start = source.rfind(b"\n", 0, start) + 1
        if source[end - 1:end] != b"\n":
            newline = source.find(b"\n", end)
            end = len(source) if newline < 0 else newline + 1
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
```

**AFTER — literal combined context:**

```python
        start = min(max(0, start), len(source))
        end = min(max(start, end), len(source))
        if start == end:
            return
        # Restart/finish at physical line boundaries so quote delimiters and
        # identifier tokens are not split across arbitrary requested chunks.
        start = source.rfind(b"\n", 0, start) + 1
        if source[end - 1:end] != b"\n":
            newline = source.find(b"\n", end)
            end = len(source) if newline < 0 else newline + 1
        scanner = _cython_state if _HAS_CYTHON else _py_compute_state
        styler = _cython_style if _HAS_CYTHON else _py_style_chunk
```

**Why and verify:** Normalize Python style requests to complete physical lines. Complete the paired prefix/styler/span changes before the tests. After all edits, run python -m py_compile python_editor/custompythonlexer.py.

### IMPLEMENTATION STEP 45.08 — Document the expanded range contract in styleText.

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Location:** the exact branch or method section shown below. Replace only the old block, preserving its neighbors. Do not globally replace every quote check: the scanner must still recognize both kinds when opening a new string.

**BEFORE — copied source with context:**

```python
        """Style the requested UTF-8 byte range using cached prefix state.

        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. A document snapshot is copied once
        per text revision, not once per scrolling/style callback. Cold scans
```

**Exact old block:**

```python
        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. A document snapshot is copied once
```

**Code to REPLACE WITH:**

```python
        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. The range expands to whole physical
        lines so delimiters cannot straddle its boundaries. Repainting a small
        prefix/suffix is intentional; no style run exceeds the expanded range.
        A document snapshot is copied once
```

**AFTER — literal combined context:**

```python
        """Style the requested UTF-8 byte range using cached prefix state.

        QScintilla already supplies byte positions; converting them through
        character indices is unnecessary. The range expands to whole physical
        lines so delimiters cannot straddle its boundaries. Repainting a small
        prefix/suffix is intentional; no style run exceeds the expanded range.
        A document snapshot is copied once
        per text revision, not once per scrolling/style callback. Cold scans
```

**Why and verify:** Document the expanded range contract in styleText. Complete the paired prefix/styler/span changes before the tests. After all edits, run python -m py_compile python_editor/custompythonlexer.py.

### IMPLEMENTATION STEP 45.09 — Add regressions for the actual scanners

**Operation:** CREATE. **File:** `tests/test_triple_quotes.py`. **BEFORE:** absent from the pinned checkout and preceding rewritten topics.

**Code to ADD / AFTER — complete new file:**

```python
"""Regression tests for delimiter matching and actual styleText range handling."""
import ast
import builtins
import keyword
import unittest
from pathlib import Path
from types import SimpleNamespace

from code_intelligence.lexer_cache import PythonCheckpointCache

ROOT = Path(__file__).resolve().parents[1]


def load_functions():
    """Load the actual fallback scanner and styleText without Qt imports."""
    path = ROOT / "python_editor/custompythonlexer.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef)
             and n.name.startswith("_py_")]
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PyCustomLexer")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "styleText")
    method.decorator_list = []
    namespace = {"_HAS_CYTHON": False, "_CYTHON_CHECKPOINTS": False}
    exec(compile(ast.Module(body=nodes+[method], type_ignores=[]), str(path), "exec"), namespace)
    return namespace


class TripleQuoteTests(unittest.TestCase):
    """Verify both quote kinds, incomplete input and request-boundary safety."""

    def check_backend(self, scanner, styler):
        """Verify semantic expectations, not just agreement with another scanner."""
        for delimiter, opposite in [(b'"', b"'"), (b"'", b'"')]:
            for prefix in [b"", b"r", b"b", b"f"]:
                source = b"value = " + prefix + delimiter*3 + b"\nGrusse " + opposite*3 + b" still string\n" + delimiter*3 + b"\nafter = 1\n"
                inside = source.index(b" still")
                self.assertTrue(scanner(source, inside) & 1, (delimiter, prefix))
                self.assertFalse(scanner(source, len(source)) & 1)
                _, runs = styler(source, 0, len(source), 0, set(keyword.kwlist), set(dir(builtins)), set())
                styles = [style for size, style in runs for _ in range(size)]
                self.assertEqual(len(styles), len(source))
                self.assertEqual(styles[inside], 3)
                self.assertNotEqual(styles[source.index(b"after")], 3)
                incomplete = source[:source.rindex(delimiter*3)]
                self.assertTrue(scanner(incomplete, len(incomplete)) & 1)

    def test_python_quote_matching(self):
        ns = load_functions()
        self.check_backend(ns["_py_compute_state"], ns["_py_style_chunk"])

    def test_cython_quote_matching(self):
        try:
            import lexer_fast
        except ImportError:
            self.skipTest("rebuilt Cython extension is not importable")
        self.check_backend(lexer_fast.compute_state_before, lexer_fast.style_chunk)

    def test_actual_style_method_expands_partial_delimiter(self):
        ns = load_functions()
        source = b'value = """hello\n' + b"''' still string\n" + b'"""\nafter = 1\n'
        cache = PythonCheckpointCache()
        cache.replace(source)
        editor = SimpleNamespace(_source_dirty=False, _checkpoints=cache,
                                 _keyword_set=set(keyword.kwlist),
                                 _builtin_set=set(dir(builtins)), _magic_set=set())
        output = [-1] * len(source)
        position = [0]
        def start(value):
            position[0] = value
        def paint(size, style):
            stop = position[0] + size
            self.assertLessEqual(stop, len(source))
            self.assertGreaterEqual(size, 0)
            output[position[0]:stop] = [style] * size
            position[0] = stop
        editor.startStyling, editor.setStyling = start, paint
        # Request each byte separately, including inside all quote runs.
        for offset in range(len(source)):
            ns["styleText"](editor, offset, offset+1)
        self.assertNotIn(-1, output)
        self.assertEqual(output[source.index(b"still")], 3)
        self.assertNotEqual(output[source.index(b"after")], 3)

    def test_cached_state_after_delimiter_edit(self):
        ns = load_functions()
        scanner = ns["_py_compute_state"]
        source = b'body = """\n' + (b"opposite ''' content\n" * 400) + b'"""\n'
        cache = PythonCheckpointCache()
        cache.replace(source)
        cache.state_before(len(source), scanner)
        source = source.replace(b"opposite '''", b'opposite """', 1)
        cache.replace(source)
        self.assertEqual(cache.state_before(len(source), scanner), scanner(source, len(source)))


if __name__ == "__main__":
    unittest.main()
```

**Code walkthrough:** load_functions compiles the actual fallback helpers and actual styleText method from this checkout with Qt imports excluded. check_backend checks expected string/non-string styles and state for both quote kinds and ordinary/raw/bytes/f-prefixed strings. The styleText test requests every individual byte, including bytes inside quote delimiters, and records output lengths. The edit test verifies that changing an early delimiter invalidates cached downstream state. The compiled test exercises the real imported extension if available.

SimpleNamespace provides only the attributes the method needs. The recorder's start function moves its output cursor; paint writes style IDs and asserts that output does not exceed the source. This is a byte-buffer test, not a claim that native Qt painting has been exercised. Tests deliberately use expectations about language behavior in addition to cache-vs-reference comparison.

## Expected behavior and verification

From the repository root, using the application's Python environment:

```shell
python python_editor/setup.py build_ext --inplace
python -m unittest discover -s tests -p test_triple_quotes.py -v
python -m unittest discover -s tests -p test_incremental_lexers.py -v
```

Fully restart the editor after rebuilding. The checkpoint API version remains 1 because its calling convention did not change. That marker alone does not prove the native module includes this quote fix; the quote regression test must pass against the actual imported extension.

**Executed here:** eight unique source edits applied to the Topic 37 validation copy; resulting Python modules parsed successfully. Four quote tests collected: three passed and the Cython test skipped because no compiled extension was available. The earlier cache/timing tests are rerun with the final source. Native GUI behavior and Cython compilation remain local verification tasks.

Open the example above, then the opposite case using triple apostrophes around triple double quotes. Scroll away and back, edit/delete a delimiter, undo/redo, and test a final line without LF. The following assignment must return to normal code styling after the real closer. Existing syntax colors should be identical.

### Troubleshooting

- **The editor freezes at an opposite quote:** check the span-loop edit as well as the closing condition. A loop must either advance i or change state so the next iteration can advance.
- **Python fallback works but the compiled backend does not:** verify the imported extension path, rebuild from the current .pyx and restart the process.
- **A different f-string construct fails:** reduce it to a separate fixture. These changes do not establish complete support for all Python f-string grammar, newer template strings, raw-string escape semantics or arbitrary nested expressions. Do not silently replace the user's palette or conflate lexer grammar with spelling.
- **Typing still lags:** compare Topic 34 captures; this fixes a specific lexical bug, not all GUI-thread work.

## Practice exercises

### Beginner

Objective: predict whether three double quotes inside a triple-apostrophe string close it. Constraint: use a disposable file. Success: the string remains open until its own matching delimiter.

<details><summary>Hint</summary>Compare each candidate closer to the opening delimiter.</details>
<details><summary>Solution</summary>They do not close it. The opening apostrophe delimiter must be matched by three apostrophes.</details>

### Intermediate

Objective: add a fixture with two opposite quotes, a single opposite quote and German text. Constraint: assert byte-run totals and that text after the true closer is not STRING. Success: the test passes for the Python backend and, after rebuilding, Cython.

<details><summary>Hint</summary>Encode the source to UTF-8 before computing offsets.</details>
<details><summary>Solution approach</summary>Construct the fixture as a Unicode string, encode once, obtain offsets with bytes.index, flatten the emitted runs, and compare the style at the embedded text and following assignment. len(source) must equal the total run lengths.</details>

### Challenge

Objective: reproduce a delimiter edit across undo/redo in the GUI. Constraint: preserve the exact starting text and edit sequence. Success: colors after each step match closing and reopening the corresponding saved text, with no freeze or overrun.

<details><summary>Hint</summary>Test opening-quote edits separately from closing-quote edits.</details>
<details><summary>Solution approach</summary>Record the original fixture, delete one opening quote, undo, replace the closing quote kind, undo and redo. At each step compare the visible region with a fresh editor containing the same bytes. Report a minimal mismatch instead of changing debounce settings.</details>

## Knowledge check

Why must the span loop change with the closing condition? Why are prefix reconstruction and token styling separate correctness responsibilities? Why does an unchanged Cython API marker not prove the native code was rebuilt? Why does a whole-line range help delimiter boundaries without making this a full Python parser?

## Lesson checkpoint

**Taught:** delimiter identity, loop progress and physical-line boundaries. **Implemented in the guide:** complete source-anchored edits for both backends, expanded styleText docstring and regression file. **Verified here:** Python parsing and pure regression tests; compiled/GUI checks remain pending. **Learner practice:** not yet confirmed.

Reference: [Python lexical analysis](https://docs.python.org/3/reference/lexical_analysis.html#string-and-bytes-literals) defines matching triple-quote delimiters. The guidance here targets this repository's existing Python lexer and does not claim that its remaining grammar matches every feature in the latest Python release.
