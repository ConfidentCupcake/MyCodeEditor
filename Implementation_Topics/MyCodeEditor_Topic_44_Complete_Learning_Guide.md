# CHAPTER 44: English and German spelling in Python and Markdown


## Goal, prerequisites and source alignment

This is a replacement for the previously abbreviated guide, using the lesson-based depth of your attached Topic 37. Source was inspected at MyCodeEditor commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`; its relevant files match parent `9e709f8f274d6d53a143c83161f7802740f99813`.

The integration baseline includes the rewritten Topic 52 transport and Topic 03 Problems manager, plus the new guides in order **04 → 47 → 43 → 44 → 48**. Topic 49 is independent. Topic 34 need not be implemented for these changes. Existing Topic 37 lexer work stays separate from analysis. These are proposed edits, not a claim that your repository has been changed. If you applied an older abbreviated guide, reconcile it with the exact BEFORE sections; do not install a second provider.

**Prerequisites:** Topic 03's provider-keyed Problems manager and the new Topic 43 diagnostic_layer.py. The spelling worker is independent of Basedpyright; it reuses only the provider-neutral model and renderer.

**Milestone:** English and German words are accepted from either dictionary. A typo is underlined at its original source span in comments, docstrings, strings, snake_case/camelCase names and Markdown. Correcting text removes current spelling findings after a quiet scan. Results from an older buffer, workspace or vocabulary generation cannot replace current ones.

Spelling is advisory. Valid dictionary words do not prove that Python names or methods exist. Topic 43 handles undefined names and invalid members, including setVisibly on a typed object exposing setVisible.

| File | Operation and responsibility |
| --- | --- |
| pyproject.toml | Add pyspellchecker to runtime dependencies. |
| .markdowneditor-spelling.txt | Create a project vocabulary file at the workspace root. |
| ruff_implementation/spelling_core.py | Create pure region extraction, word splitting and snapshot checking. |
| ruff_implementation/spelling.py | Create GUI scheduling, publication and cancellation. |
| tests/test_spelling_core.py | Create seven deterministic range/behavior tests. |
| main.py | Wire construction, reload action, navigation and asynchronous shutdown. |
| ruff_implementation/diagnostic_layer.py | Keep Topic 43; spelling owns its existing indicator 28. |

Create new Python files in the existing ruff_implementation/tests directories. The vocabulary file is new at the repository/workspace root. No dictionary executable or cloud spelling service is needed.


## LESSON 44.01: Separate source spelling from semantic diagnostics

A spelling engine asks whether a word occurs in its vocabulary. A type checker asks whether an expression is valid given its inferred types. Both are useful, and combining their output does not mean combining their responsibilities.

```python
setVisible = 'The document'
setVisibly = 'Das Dokument'
save_documnt = 'The documnt'
```

The first two identifier names consist of valid words. A dictionary alone should not label visibly as an invalid English word. documnt is a spelling candidate in both the identifier and string. Whether setVisibly is a valid member depends on the receiver's type, which Topic 43 checks.

The dictionary uses the union of English and German words. This meets bilingual text without switching a global language mode. The tradeoff is that a token valid in either language is accepted even inside a sentence in the other language. This is word-level spelling, not grammar, context-sensitive language detection or full German compound analysis. Project terms can be accepted explicitly.

### Why check membership only

pyspellchecker can generate correction candidates, but that work is unnecessary for an underline. The worker only asks known([word]) and caches the Boolean decision for repeated words in the snapshot. No identifier is changed automatically.

## LESSON 44.02: Preserve the source positions while splitting names

The source string is never normalized before recording positions. Word decisions use casefold for comparison, but ranges remain offsets into the original text. This distinction matters for Unicode: case folding can change the length of a word such as one containing ß.

```python
assert len('Straße') == 6
assert len('Straße'.casefold()) == 7
```

WORD matches letter runs and naturally separates underscores and digits. pieces then detects camel boundaries. A lowercase letter followed by an uppercase letter starts a new piece. Within an acronym, the last uppercase letter before lowercase text begins the next word: HTTPServer becomes HTTP and Server.

```python
from ruff_implementation.spelling_core import pieces
assert list(pieces('saveDocumnt')) == [(0, 4, 'save'), (4, 11, 'Documnt')]
assert list(pieces('save_documnt')) == [(0, 4, 'save'), (5, 12, 'documnt')]
```

The start/end values are half-open Python-character ranges. A finding for documnt highlights that part of the identifier, not the entire name. Single-letter pieces are ignored because short variable names are common; pieces with two or more letters are checked.

### Python regions and docstrings

regions uses tokenize.generate_tokens on a snapshot string. NAME includes identifiers, COMMENT includes comments, and STRING includes ordinary strings and docstrings. It strips a string token's prefix and delimiters while adding their length to the first line's base column. Subsequent lines begin at column zero within the physical source line.

String escape sequences remain literal source. The checker does not evaluate the string, execute Python or convert \n into a real source newline. That preserves underline locations. It also means paths and encoded technical strings can need project vocabulary entries.

On runtimes exposing FSTRING_MIDDLE, that token supplies literal f-string text. Earlier Python tokenization can expose a whole f-string as STRING. This is best-effort source spelling, not an AST-based semantic interpretation of f-strings.

### Incomplete Python is not a clean result

While typing an unfinished triple-quoted string or invalid indentation, tokenization can fail. check_words returns complete=False. The provider does not replace existing paint with a misleading successful empty result. It waits for a later revision. The standard tokenizer is designed for valid Python, so this guide does not promise perfect checking of every incomplete fragment.

### Markdown policy

Markdown is scanned as literal source lines. This covers headings, paragraphs, code fences and link text, and can also flag words inside URLs or technical code. No Markdown renderer is run. This explicit broad-source policy matches the requested coverage; accepted technical vocabulary belongs in the project allow-list.

## LESSON 44.03: Keep work bounded and keep widgets on the GUI thread

SpellingProvider owns one ThreadPoolExecutor worker and at most one Future. It does not submit a new task on every keypress. A 100 ms timer checks lightweight identities and revisions. After 650 ms of quiet, the oldest due document is copied once and scanned if the worker is free.

The worker receives only source text, language, workspace path and a threading.Event. It cannot read an editor or update a widget. The GUI checks future.done before calling future.result, so result retrieval never waits. When identity changes, the cancellation event tells the old scan to stop at its next token/word check.

There is no unbounded task queue: pending documents retain only metadata. Vocabulary dictionaries load lazily in the worker and are reused. Findings are capped at 500. Large-file mode and source over 2 MiB are excluded before copying. These bounds limit repeated work; a Python thread still shares the GIL, so actual latency needs profiling rather than a promise of zero contention.

### Identity across a scan

The key contains shared document, owner view, local revision, language, workspace root and vocabulary generation. Python uses the Ruff controller's monotonically increasing local version. Markdown uses DocumentState.revision, which the inspected editor updates for edits, saves and external reloads. URI changes and owner transfer retire old identity separately.

Reload Spelling increments the vocabulary generation, cancels current work and clears completion metadata. Even an otherwise unchanged document is rescanned using the current allow-list. This makes vocabulary updates explicit without reading files from the GUI timer.

### Small example: reject an old vocabulary result

```python
before = ('document-A', 'owner-A', 7, False, '/project', 0)
after_reload = ('document-A', 'owner-A', 7, False, '/project', 1)
assert before != after_reload
```

Production keys contain real document/view objects. Equality of the remaining fields cannot rescue a result from a retired vocabulary generation.

### Class and method walkthrough

| Component | Responsibility and connection |
| --- | --- |
| SpellingResult | Frozen tuple of findings plus complete/limited status; never holds Qt objects. |
| dictionary | Lazily imports and caches the combined dictionaries in the worker. |
| pieces | Produces source-relative identifier parts without changing their spelling. |
| regions | Converts Python token positions or Markdown lines into positioned text. |
| check_words | Checks accepted terms, caches membership and returns bounded ranges. |
| scan | Reads the workspace allow-list in the worker, then calls check_words. |
| SpellingProvider.__init__ | Owns executor, timer, live identities, completion map and generation. |
| buffers | Identifies eligible shared documents, including untitled Markdown URIs. |
| reload | Explicitly invalidates vocabulary-dependent work. |
| sync | Retires identities, observes revisions, consumes finished work and chooses one due scan. |
| publish | Rechecks live identity, distinguishes incomplete/limited results, updates store and indicator 28. |
| is_running / shutdown | Let MainWindow wait asynchronously for cooperative cancellation without GUI joins. |

## Step-by-step implementation


### IMPLEMENTATION STEP 44.01 — REPLACE in `pyproject.toml`

Extend the dependency array after Topic 47.

**BEFORE — original neighboring source:**

```toml
    "PyQtWebEngine>=5.15,<6",
    "QScintilla>=2.14,<3",
    "ruff>=0.12,<1",
    "basedpyright>=1.31,<2",
    "ptyprocess>=0.7,<1; sys_platform != 'win32'",
    "pyte>=0.8.2,<1",
```

**Exact OLD block:**

```toml
    "basedpyright>=1.31,<2",
```

**Code to REPLACE WITH:**

```toml
    "basedpyright>=1.31,<2",
    "pyspellchecker>=0.8,<1",
```

**AFTER — literal resulting section:**

```toml
    "PyQtWebEngine>=5.15,<6",
    "QScintilla>=2.14,<3",
    "ruff>=0.12,<1",
    "basedpyright>=1.31,<2",
    "pyspellchecker>=0.8,<1",
    "ptyprocess>=0.7,<1; sys_platform != 'win32'",
    "pyte>=0.8.2,<1",
```

#### Code walkthrough

The distribution name is pyspellchecker; the Python import is spellchecker. Install this package in the editor environment, because its thread runs inside the editor process. Unlike Basedpyright, selecting another analysis interpreter does not move this local spelling worker.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.02 — CREATE `.markdowneditor-spelling.txt`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create accepted project vocabulary beside the workspace configuration.

**Code to ADD / AFTER — complete new file:**

```text
# Accepted project terms, one whole word or identifier per line.
# Use Diagnostics > Reload Spelling after editing this file.
QScintilla
PyQt
basedpyright
ruff
UTF
LSP
URI
JSON
```


#### Code walkthrough

Blank lines and lines beginning with # are ignored. Words are case-folded. An accepted whole camel/snake identifier is skipped before splitting when it is a Python NAME region; individual accepted components also work inside prose. The scanner reads this file in its worker on each submitted snapshot. Use the reload action below to rescan unchanged documents.

**Verify:** Inspect one accepted term per line, then use Diagnostics → Reload Spelling after completing the wiring. This is a text file, not Python.

### IMPLEMENTATION STEP 44.03 — CREATE `ruff_implementation/spelling_core.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create snapshot-only spelling before GUI scheduling.

**Code to ADD / AFTER — complete new file:**

```python
"""Snapshot-only English/German spelling; this module never accesses Qt widgets."""
from __future__ import annotations
import builtins
import io
import keyword
import re
import tokenize
from concurrent.futures import CancelledError
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
IGNORED = frozenset(word.casefold() for word in [*keyword.kwlist, *dir(builtins)])


@dataclass(frozen=True)
class SpellingResult:
    """Immutable findings plus whether tokenization completed and the cap was hit."""
    findings: tuple[tuple[int, int, int, str], ...]
    complete: bool = True
    limited: bool = False


@lru_cache(maxsize=1)
def dictionary():
    """Load both bundled dictionaries once, on the serialized worker thread.

    Import lazily so pure range tests can inject a vocabulary without requiring
    the package. Membership checks never generate expensive correction candidates.
    """
    from spellchecker import SpellChecker
    return SpellChecker(language=["en", "de"], distance=1)


def pieces(text: str):
    """Yield (start, end, word) for snake/camel/acronym parts in original text.

    Underscores and digits separate WORD matches. A lower→upper transition or
    the last capital before lowercase starts a camel part: HTTPServer becomes
    HTTP + Server. Offsets are Python characters, never encoded byte counts.
    """
    for match in WORD.finditer(text):
        word = match.group()
        cuts = [0]
        for index in range(1, len(word)):
            current, previous = word[index], word[index - 1]
            next_lower = index + 1 < len(word) and word[index + 1].islower()
            if current.isupper() and (previous.islower() or (previous.isupper() and next_lower)):
                cuts.append(index)
        cuts.append(len(word))
        for start, end in zip(cuts, cuts[1:]):
            yield match.start() + start, match.start() + end, word[start:end]


def regions(source: str, markdown: bool):
    """Yield source-positioned text regions without evaluating strings.

    Markdown is checked as literal source lines, including fenced code and link
    text. Python includes NAME, COMMENT, STRING and available f-string middle
    tokens. String prefixes/quotes are excluded while preserving their offsets.
    tokenize may fail on unfinished input; check_words handles that explicitly.
    """
    if markdown:
        for line, text in enumerate(source.splitlines()):
            yield line, 0, text
        return
    wanted = {tokenize.NAME, tokenize.COMMENT, tokenize.STRING,
              getattr(tokenize, "FSTRING_MIDDLE", -1)}
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type not in wanted:
            continue
        text = token.string
        offset = 0
        if token.type == tokenize.STRING:
            opening = re.match(r"(?i:[rubf]*)(\"\"\"|'''|\"|')", text)
            if opening:
                offset = opening.end()
                text = text[offset:-len(opening.group(1))]
        for extra, row in enumerate(text.splitlines()):
            base = token.start[1] + offset if extra == 0 else 0
            yield token.start[0] - 1 + extra, base, row


def check_words(source: str, markdown: bool, allow=frozenset(), known=None,
                cancelled=None, limit: int = 500) -> SpellingResult:
    """Check an immutable snapshot and return exact character ranges.

    known(word) is injectable for deterministic tests. Production uses the union
    of English/German dictionaries. Accepted whole words and identifier parts
    are case-folded. Single-letter names are ignored. Cancellation raises
    CancelledError; incomplete Python tokenization is not reported as clean code.
    """
    if known is None:
        spell = dictionary()
        known = lambda word: bool(spell.known([word]))
    accepted = IGNORED | frozenset(word.casefold() for word in allow)
    decisions = {}
    results = []
    try:
        for line, base, text in regions(source, markdown):
            if cancelled is not None and cancelled.is_set():
                raise CancelledError()
            if text.casefold() in accepted:
                continue
            for match in WORD.finditer(text):
                whole = match.group()
                if whole.casefold() in accepted:
                    continue
                for start, end, word in pieces(whole):
                    if cancelled is not None and cancelled.is_set():
                        raise CancelledError()
                    folded = word.casefold()
                    if len(word) < 2 or folded in accepted:
                        continue
                    if folded not in decisions:
                        decisions[folded] = bool(known(folded))
                    if not decisions[folded]:
                        column = base + match.start()
                        results.append((line, column + start, column + end, word))
                        if len(results) >= limit:
                            return SpellingResult(tuple(results), limited=True)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return SpellingResult(tuple(results), complete=False)
    return SpellingResult(tuple(results))


def scan(source: str, markdown: bool, root: Path, cancelled) -> SpellingResult:
    """Read the project allow-list in the worker, then inspect the supplied text.

    File errors propagate to the GUI as infrastructure messages. No editor,
    document or QObject is passed here. Reloading vocabulary does not require
    reconstructing the large bundled dictionaries.
    """
    if cancelled.is_set():
        raise CancelledError()
    path = Path(root) / ".markdowneditor-spelling.txt"
    allow = frozenset()
    if path.exists():
        allow = frozenset(line.strip().casefold() for line in path.read_text(encoding="utf-8").splitlines()
                          if line.strip() and not line.lstrip().startswith("#"))
    return check_words(source, markdown, allow=allow, cancelled=cancelled)
```


#### Code walkthrough

regions yields zero-based line, base column and source text. check_words adds the match and camel-part offsets to that base; it never derives offsets from case-folded text. Dictionary membership is injectable, allowing stable range tests independent of dictionary releases. Cancellation raises CancelledError rather than pretending the file was clean. Tokenization failure is returned explicitly; hitting the finding cap is a different state.

**Verify:** `python -m py_compile ruff_implementation/spelling_core.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 44.04 — CREATE `ruff_implementation/spelling.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create the complete single-worker coordinator.

**Code to ADD / AFTER — complete new file:**

```python
"""GUI ownership, quiet-time scheduling and publication for local spelling."""
from __future__ import annotations
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic
from uuid import uuid4
from PyQt5 import sip
from PyQt5.QtCore import QObject, QTimer
from markdown_editor.markdowneditor import MarkdownEditor
from ruff_implementation.diagnostic_layer import configure_document, paint_document
from ruff_implementation.diagnostics_model import Diagnostic, DiagnosticSeverity, Position, SourceRange
from ruff_implementation.spelling_core import scan


class SpellingProvider(QObject):
    """Own at most one immutable scan and never queue every intermediate edit.

    GUI metadata polling runs every 100 ms. Text is copied only after 650 ms of
    quiet and only when the single worker is free. Large-file mode and buffers
    over 2 MiB of UTF-8 source are excluded. Worker results are revision-gated.
    """

    def __init__(self, window):
        """Create a lazy single-worker executor and a GUI-owned scheduling timer."""
        super().__init__(window)
        self.window = window
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="editor-spelling")
        self.job = None
        self.live = {}
        self.observed = {}
        self.done = {}
        self.generation = 0
        self.closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.sync)
        self.timer.start()

    def buffers(self):
        """Return URI → identity tuple for eligible live Python/Markdown documents.

        The tuple carries document, owner, local revision, language, root and
        vocabulary generation. Untitled Markdown gets a stable per-document URI.
        Python uses the existing controller revision; Markdown uses DocumentState.
        """
        result = {}
        for doc in self.window.documents.all():
            editor = doc.analysis_owner
            if (editor is None or sip.isdeleted(editor) or getattr(editor, "large_file_mode", False)
                    or editor.length() > 2 * 1024 * 1024):
                continue
            controller = getattr(editor, "ruff_lsp", None)
            markdown = isinstance(editor, MarkdownEditor)
            if not markdown and (controller is None or controller._closed):
                continue
            if not hasattr(doc, "spelling_id"):
                doc.spelling_id = "untitled:" + uuid4().hex
            uri = controller.uri if controller is not None else (
                Path(doc.path).resolve().as_uri() if doc.path else doc.spelling_id)
            revision = doc.revision if markdown else controller.document_version
            result[uri] = (doc, editor, revision, markdown, self.window._workspace_root, self.generation)
        return result

    def reload(self):
        """Invalidate vocabulary results and rescan quiet buffers on explicit action."""
        if self.closed:
            return
        self.generation += 1
        if self.job is not None:
            self.job[3].set()
        self.done.clear()
        self.observed.clear()
        self.sync()

    def sync(self):
        """Retire old identities, consume completed work and submit the oldest due scan.

        futures never touch the GUI. We poll done() before result(), so reading
        a result cannot wait. A changed key cancels the running job cooperatively.
        Pending keys are metadata, not copied source or an unbounded task queue.
        """
        if self.closed:
            return
        current = self.buffers()
        now = monotonic()
        for uri, key in self.live.items():
            replacement = current.get(uri)
            if replacement is None or replacement[:2] != key[:2] or replacement[4:] != key[4:]:
                self.window.diagnostics_manager.clear_collection("spelling", uri)
                paint_document(key[0], "spelling", [])
                self.observed.pop(uri, None)
                self.done.pop(uri, None)
        self.live = current
        for uri, key in current.items():
            configure_document(key[0], "spelling")
            if uri not in self.observed or self.observed[uri][0] != key:
                self.observed[uri] = (key, now + 0.650)
                self.window.diagnostics_manager.clear_collection("spelling", uri)
        if self.job is not None:
            future, uri, key, cancelled = self.job
            if current.get(uri) != key:
                cancelled.set()
            if not future.done():
                return
            self.job = None
            if current.get(uri) == key:
                self.done[uri] = key
                try:
                    result = future.result()
                except CancelledError:
                    self.done.pop(uri, None)
                except Exception as error:
                    self.window.statusBar().showMessage(f"Spelling scan failed: {error}. Use Reload Spelling to retry.", 8000)
                else:
                    self.publish(uri, key, result)
        due = [(deadline, uri, key) for uri, (key, deadline) in self.observed.items()
               if uri in current and current[uri] == key and self.done.get(uri) != key and now >= deadline]
        if due:
            _, uri, key = min(due, key=lambda item: item[0])
            cancelled = Event()
            future = self.pool.submit(scan, key[1].text(), key[3], key[4], cancelled)
            self.job = future, uri, key, cancelled

    def publish(self, uri, key, result):
        """Replace current spelling rows and only indicator 28 after a complete scan."""
        if self.closed or self.buffers().get(uri) != key:
            return
        if not result.complete:
            self.window.statusBar().showMessage("Spelling is waiting for complete Python tokens.", 3000)
            return
        doc, owner, revision, markdown, root, generation = key
        rows = [Diagnostic("spelling", uri, doc.path,
                    SourceRange(Position(line, start), Position(line, end)),
                    DiagnosticSeverity.INFORMATION, "spelling", f"Unknown word: {word}", revision)
                for line, start, end, word in result.findings]
        self.window.diagnostics_manager.replace("spelling", uri, rows)
        paint_document(doc, "spelling", rows)
        if result.limited:
            self.window.statusBar().showMessage("Spelling displays the first 500 findings in this document.", 6000)

    def is_running(self):
        """Report unfinished immutable work for the window's asynchronous close wait."""
        return self.job is not None and not self.job[0].done()

    def shutdown(self):
        """Stop publication, cancel cooperatively and never join a worker in the GUI."""
        if self.closed:
            return
        self.closed = True
        self.timer.stop()
        if self.job is not None:
            self.job[3].set()
        self.pool.shutdown(wait=False, cancel_futures=True)
```


#### Code walkthrough

buffers calls editor.length for the byte-size limit before copying text. sync clears only spelling rows when a local revision changes, leaving pending paint. It clears paint on document/environment/vocabulary identity changes. done records the last attempted key so a failing dependency is not retried ten times a second; edit or Reload Spelling triggers another attempt. min(due, key=deadline) selects the longest-waiting eligible snapshot. publish calls the shared Topic 43 renderer only after another identity check. shutdown signals cancellation and uses wait=False; MainWindow polls is_running to keep application ownership until the worker finishes.

**Verify:** `python -m py_compile ruff_implementation/spelling.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 44.05 — CREATE `tests/test_spelling_core.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create deterministic tests for the real scanner with injected membership.

**Code to ADD / AFTER — complete new file:**

```python
"""Deterministic range tests with an injected bilingual vocabulary."""
import unittest
from threading import Event
from concurrent.futures import CancelledError
from ruff_implementation.spelling_core import check_words, pieces

VOCABULARY = {'save', 'set', 'visible', 'visibly', 'das', 'dokument', 'the', 'document',
              'contains', 'an', 'error', 'name', 'value', 'server', 'http'}


class SpellingTests(unittest.TestCase):
    """Verify source positions, token coverage and cancellation without dictionary I/O."""

    def scan(self, source, markdown=False, allow=frozenset(), **kwargs):
        """Use a fixed vocabulary so dictionary releases cannot change test results."""
        return check_words(source, markdown, allow, VOCABULARY.__contains__, **kwargs)

    def test_identifier_parts_and_ranges(self):
        result = self.scan('save_documnt = saveDocumnt\n')
        self.assertEqual(result.findings, ((0, 5, 12, 'documnt'), (0, 19, 26, 'Documnt')))
        self.assertEqual(list(pieces('HTTPServer')), [(0, 4, 'HTTP'), (4, 10, 'Server')])

    def test_comments_strings_and_multiline_docstrings(self):
        source = '# documnt\nname = "documnt"\n"""document\ndocumnt\n"""\n'
        self.assertEqual(self.scan(source).findings,
                         ((0, 2, 9, 'documnt'), (1, 8, 15, 'documnt'), (3, 0, 7, 'documnt')))

    def test_markdown_unicode_and_bilingual_acceptance(self):
        self.assertEqual(self.scan('Das Dokument\nThe document', True).findings, ())
        self.assertEqual(self.scan('😀 documnt', True).findings, ((0, 2, 9, 'documnt'),))

    def test_whole_project_word_is_accepted(self):
        self.assertEqual(self.scan('QScintilla\n', allow={'qscintilla'}).findings, ())

    def test_valid_words_cannot_validate_members(self):
        self.assertEqual(self.scan('setVisibly(True)\n').findings, ())

    def test_incomplete_python_is_not_clean_snapshot(self):
        self.assertFalse(self.scan('"""documnt').complete)

    def test_limit_and_cancellation(self):
        result = self.scan('documnt documnt documnt', True, limit=2)
        self.assertTrue(result.limited)
        self.assertEqual(len(result.findings), 2)
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(CancelledError):
            self.scan('documnt', True, cancelled=cancelled)


if __name__ == '__main__':
    unittest.main()
```


#### Code walkthrough

The fixed vocabulary contains both German and English words and deliberately excludes documnt. Tests assert exact positions for comments, strings, multiline docstrings, Markdown emoji prefixes and identifier parts. setVisibly is accepted by this spelling fixture to prove that member checking belongs to Topic 43. The incomplete-token and cancellation tests verify those states cannot be confused with clean code.

**Verify:** `python -m py_compile tests/test_spelling_core.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 44.06 — REPLACE in `main.py`

Import the completed spelling coordinator.

**BEFORE — original neighboring source:**

```python
)
from ruff_implementation.ruff_diagnostics_model import RuffSeverity
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.provider_bridge import ProviderBridge
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Exact OLD block:**

```python
from ruff_implementation.provider_bridge import ProviderBridge
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.provider_bridge import ProviderBridge
from ruff_implementation.spelling import SpellingProvider
```

**AFTER — literal resulting section:**

```python
)
from ruff_implementation.ruff_diagnostics_model import RuffSeverity
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.provider_bridge import ProviderBridge
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

#### Code walkthrough

The core dictionary import remains lazy. Importing this module does not load dictionaries or start a scan.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.07 — REPLACE in `main.py`

Construct spelling immediately after type providers in MainWindow.__init__.

**BEFORE — original neighboring source:**

```python
        self._install_document_tabs()
        self._install_references()
        self._install_problems()
        self.providers = ProviderBridge(self)
        self._install_command_palette()
```

**Exact OLD block:**

```python
        self.providers = ProviderBridge(self)
```

**Code to REPLACE WITH:**

```python
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
```

**AFTER — literal resulting section:**

```python
        self._install_document_tabs()
        self._install_references()
        self._install_problems()
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self._install_command_palette()
```

#### Code walkthrough

The shared document store and Problems manager already exist. The timer runs only after construction returns to the event loop. Each window owns one coordinator, not one per editor view.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.08 — REPLACE in `main.py`

Add the reload action to MainWindow._install_problems in the existing Diagnostics menu.

**BEFORE — original neighboring source:**

```python
        self.diagnostics_manager.changed.connect(self.problems_panel.set_diagnostics)
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        menu = self.menuBar().addMenu("Diagnostics")
        menu.addAction(self.problems_dock.toggleViewAction())
        
    def _publish_problems(self, editor: Any, rows: Any) -> None:
```

**Exact OLD block:**

```python
        menu.addAction(self.problems_dock.toggleViewAction())
```

**Code to REPLACE WITH:**

```python
        menu.addAction(self.problems_dock.toggleViewAction())
        menu.addAction("Reload Spelling").triggered.connect(lambda: self.spelling.reload())
```

**AFTER — literal resulting section:**

```python
        self.diagnostics_manager.changed.connect(self.problems_panel.set_diagnostics)
        self.problems_panel.diagnosticActivated.connect(self._open_problem)
        menu = self.menuBar().addMenu("Diagnostics")
        menu.addAction(self.problems_dock.toggleViewAction())
        menu.addAction("Reload Spelling").triggered.connect(lambda: self.spelling.reload())
        
    def _publish_problems(self, editor: Any, rows: Any) -> None:
```

#### Code walkthrough

The lambda resolves self.spelling when the user triggers the action, after construction has created it. It does not call reload while the menu is being built. Reload applies changed allow-list contents without requiring the user to alter the document.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.09 — REPLACE in `main.py`

Handle spelling navigation at the start of MainWindow._open_problem.

**BEFORE — original neighboring source:**

```python
        
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        for editor in self.tab_view.all_editors():
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and controller.uri == diagnostic.uri:
```

**Exact OLD block:**

```python
        point = diagnostic.source_range.start
```

**Code to REPLACE WITH:**

```python
        point = diagnostic.source_range.start
        if diagnostic.provider == "spelling":
            key = self.spelling.buffers().get(diagnostic.uri)
            if key is None or key[2] != diagnostic.revision:
                self.statusBar().showMessage("This spelling result is no longer current.", 4000)
                return
            self.tab_view.focus_editor(key[1])
            key[1].setCursorPosition(point.line, point.column)
            return
```

**AFTER — literal resulting section:**

```python
        
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider == "spelling":
            key = self.spelling.buffers().get(diagnostic.uri)
            if key is None or key[2] != diagnostic.revision:
                self.statusBar().showMessage("This spelling result is no longer current.", 4000)
                return
            self.tab_view.focus_editor(key[1])
            key[1].setCursorPosition(point.line, point.column)
            return
        for editor in self.tab_view.all_editors():
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and controller.uri == diagnostic.uri:
```

#### Code walkthrough

Spelling can target unsaved Markdown with no Ruff controller. Resolve its live URI through SpellingProvider.buffers, verify the diagnostic local revision, focus the current owner and navigate using character columns. Stale or closed rows do not fall through to opening an unrelated disk file.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.10 — REPLACE in `main.py`

Include the active spelling Future in MainWindow._background_work_running.

**BEFORE — original neighboring source:**

```python
        The method is polled by `_finish_pending_close()` through QTimer. It
        must only inspect state and must never block the GUI thread.
        """
        if self.providers.is_running():
            return True
        if self.file_watcher.is_running():
```

**Exact OLD block:**

```python
        if self.providers.is_running():
```

**Code to REPLACE WITH:**

```python
        if self.spelling.is_running():
            return True
        if self.providers.is_running():
```

**AFTER — literal resulting section:**

```python
        The method is polled by `_finish_pending_close()` through QTimer. It
        must only inspect state and must never block the GUI thread.
        """
        if self.spelling.is_running():
            return True
        if self.providers.is_running():
            return True
        if self.file_watcher.is_running():
```

#### Code walkthrough

The future operates on immutable text and cancellation events only. Checking done is nonblocking. This lets the existing close timer retain the window until cooperative cancellation completes.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 44.11 — REPLACE in `main.py`

Stop spelling in MainWindow.closeEvent beside provider shutdown.

**BEFORE — original neighboring source:**

```python
        else:
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
        if hasattr(self.search_worker, "shutdown"):
```

**Exact OLD block:**

```python
        self.providers.shutdown()
```

**Code to REPLACE WITH:**

```python
        self.spelling.shutdown()
        self.providers.shutdown()
```

**AFTER — literal resulting section:**

```python
        else:
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.spelling.shutdown()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
        if hasattr(self.search_worker, "shutdown"):
```

#### Code walkthrough

shutdown is idempotent and stops publication immediately. It does not call future.result or wait for executor threads in the GUI event handler.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

## Expected behavior, verification and debugging

```shell
python -m pip install -e .
python -m unittest discover -s tests -p test_spelling_core.py -v
python -m py_compile ruff_implementation/spelling.py ruff_implementation/spelling_core.py main.py
```

For an installed-dictionary smoke check in the editor environment:

```shell
python -c "from spellchecker import SpellChecker; s=SpellChecker(language=['en','de']); print(s.unknown(['document','Dokument','documnt']))"
```

Inspect actual dictionary membership instead of treating a dictionary release as an infallible language reference. If a valid technical word is flagged, put it in .markdowneditor-spelling.txt and use Diagnostics → Reload Spelling.

**Performed:** all exact edits matched once, Python parsed, dependency TOML loaded and all seven injected-vocabulary tests passed. The installed-dictionary smoke check, GUI threading/painting and typing-latency checks remain to run in your editor environment. Tests validate the algorithm and positions; they do not claim a particular dictionary contains every German compound.

### Acceptance sequence

1. In Markdown, enter `Das Dokument` and `The document`, then introduce documnt. Confirm a spelling row and a squiggle over the word.
2. Repeat documnt in a Python comment, ordinary string, multiline docstring, save_documnt and saveDocumnt. Confirm only the incorrect component is underlined.
3. Put an emoji before the typo. The stored character range and the renderer's byte conversion must agree.
4. Correct the typo while a scan is running. The old result must be discarded; a later current empty result clears spelling alone.
5. Add a project word to the allow-list and trigger Reload Spelling without editing the checked document. Its underline should disappear after rescanning.
6. Split a Python and a Markdown document. Each shared document should have one job; both views should show its indicator styles. Close the analysis owner and verify the survivor continues.
7. Close the application during a scan. No worker should access a destroyed widget, and the GUI close handler must not call a blocking join.

| Symptom | Check |
| --- | --- |
| No checks in an unfinished docstring | Tokenization is incomplete; complete the delimiter and wait for the next quiet revision. |
| All words reported unexpectedly | Check dictionary installation and language loading, then the injected known predicate only in tests. |
| Known project word remains | Confirm workspace root, spelling filename and Reload Spelling generation. |
| A long file has no spelling | Check large-file mode and the documented 2 MiB limit. |
| A method typo is not a spelling error | Check receiver type with Topic 43; valid language words can still form an invalid API member. |
| Typing still stutters | Profile dictionary loading, widget copying and GIL contention separately. No timing improvement was measured by this guide's pure tests. |

## Practice exercises

### Beginner — predict identifier spans

Predict the ranges from pieces('HTTPServer') and pieces('save_documnt'). Success means preserving the underscore gap and acronym boundary.

<details><summary>Hint</summary>The ranges refer to the original source, not a concatenated or lowercase copy.</details>
<details><summary>Solution</summary>HTTP occupies [0,4), Server [4,10); save occupies [0,4), documnt [5,12).</details>

### Intermediate — add an accepted project term

Use check_words with an injected vocabulary that rejects every word, but an allow-list containing QScintilla. Test that it is accepted and an adjacent documnt remains flagged. Do not alter global dictionaries.

<details><summary>Hint</summary>Allow-list checks precede camel splitting and membership.</details>
<details><summary>Solution</summary>For Markdown source 'QScintilla documnt', use allow={'qscintilla'} and known=lambda word: False. Expect only documnt at columns 11–18.</details>

### Challenge — reason about cancellation and reload

A scan at revision 8, generation 2 is running. Reload Spelling changes generation to 3 without a text edit. Explain the fate of its result and when replacement work starts.

<details><summary>Hint</summary>The event requests cancellation; the identity check remains necessary even if cancellation arrives too late.</details>
<details><summary>Solution</summary>The job event is set and its key becomes obsolete. Whether it raises CancelledError or finishes normally, its old generation cannot publish. The current key waits for quiet time and worker availability before one new scan is submitted.</details>

## Knowledge check

Why must positions use the original text rather than casefolded words? Why does the GUI call done before result? Why are incomplete and empty successful results different? What can a spelling dictionary never tell you about setVisibly?

## Lesson checkpoint

**Taught:** bilingual vocabulary, token/source spans, identifier splitting, bounded background work and lifecycle. **Implemented:** full proposed files, dependency and GUI wiring in an isolated copy. **Verified:** seven deterministic tests, anchors and syntax. **Learner practiced:** unconfirmed. **Still pending:** installed dictionaries, native widgets and measured latency. Next: Topic 48 makes pending Ruff underline behavior explicit and verifies provider isolation.

## Sources

- [MyCodeEditor baseline](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09).
- [pyspellchecker](https://pyspellchecker.readthedocs.io/en/latest/) — bilingual dictionary support and membership API.
- [Python tokenize](https://docs.python.org/3/library/tokenize.html) — token positions and limitations on incomplete code.
- [concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html) — Future completion and executor shutdown.
