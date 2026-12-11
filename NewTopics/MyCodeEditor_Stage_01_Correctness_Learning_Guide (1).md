# Stage 1 — Correctness: reload text without reusing an old lexer snapshot

A learning-first implementation guide for MyCodeEditor. Read and attempt Sections 1–6 before opening the complete reference implementation in Section 7.

**Verified source:** public `main`, commit [`0ebbd65cfbff77e9521f21b5ac744e13995acb36`](https://github.com/ConfidentCupcake/MyCodeEditor/tree/0ebbd65cfbff77e9521f21b5ac744e13995acb36), checked on 26 November 2026. These instructions are proposed changes, tested in an isolated checkout. Your repository has not been changed or pushed.

**Completion criterion:** after loading different text into an already styled editor, its next style request uses that new text. Python and Markdown must both satisfy this. A successful load remains clean, ordinary edit signals remain suppressed during the load, and the caller's previous signal-blocking/loading states are restored.

**Scope:** two existing methods and one new regression-test file. No new package, Cython rebuild, syntax palette, Basedpyright integration, worker or menu action is required.

**Version check:** the exact reference edits target the commit above. If you already applied the rich-completion guide or a newer reload repair, compare `setTextSafely()` first. Preserve feature-specific cancellation calls such as `self.completion.dismiss()`; do not replace a newer whole method blindly. The lesson's invariant still applies, but changed source anchors need reconciliation before installation.

## 1. Understanding the problem

### 1.1 Follow one piece of data through the application

Your editor has more than one representation of a document:

| Representation | Owner | Purpose |
| --- | --- | --- |
| Editable characters and their style bytes | QScintilla editor widget | Display, selection, text editing and undo. |
| UTF-8 source snapshot | Python or Markdown lexer cache | Read source while deciding which styles to apply. |
| Cached parsing state | Checkpoint/line cache | Resume scanning from a known earlier position. |
| Dirty flag | Custom lexer | Record that the cached source must be refreshed before styling. |

The editor buffer is authoritative. The lexer's snapshot is derived data. A cache may save work, but it must never become an independent version of the file.

Ordinary typing emits `textChanged`. Each custom lexer connects that signal to `_invalidate_source()`, which sets `_source_dirty = True`. Later, `styleText()` sees that flag, reads the current editor text and updates its cache.

File loading deliberately follows a different path. Both editor classes use `setTextSafely()`, which blocks signals around `setText()`. This avoids treating a file load as a series of ordinary user edits. However, it also suppresses the notification that the lexer relies on.

### 1.2 Why first opening a file can appear correct

A newly constructed lexer starts dirty. Its first style request therefore reads the editor's current text, even if the loading signal was blocked.

After styling, the flag becomes false. Loading another document into that same editor can replace the buffer without setting the flag back to true. The next style request may then scan the old snapshot.

This is why a useful regression test must **prime the old cache before reloading**. A test that constructs an editor and loads only one file can pass while the bug remains.

### 1.3 The smallest observed failure

In the inspected implementation, this sequence leaves the cache stale:

1. Load `count = 123\n`.
2. Request styling, making the cache clean.
3. Load `count = 999\n` through `setTextSafely()`.
4. Request styling again.
5. The editor contains `999`, but the cached source still contains `123`.

The strings deliberately have the same byte length. That removes a distracting variable and demonstrates that checking length cannot establish cache freshness.

A short new file combined with a longer stale snapshot can also make invalid styling ranges possible. Do not start by stress-testing the broken code with arbitrary shrinking documents. Use the equal-length case to reproduce the problem, then test length changes after the repair.

### 1.4 Write the invariant in your own words

An **invariant** is a condition that must remain true at a meaningful boundary. For this feature:

> Before a custom lexer applies styles, its source snapshot must represent the current editor text.

This does not mean every keystroke must copy the entire buffer immediately. It means the cache must be invalidated whenever its input changes, and refreshed before use.

**Pause and predict:** if you call `update()` on the widget without setting the dirty flag, will the invariant necessarily become true? Explain why before continuing.

## 2. Learn the concepts

### Lesson 2.1 — A signal is a notification, not the data itself

**Small isolated example; not project implementation:**

```python
from PyQt5.QtCore import QObject, pyqtSignal

class Counter(QObject):
    changed = pyqtSignal(int)

counter = Counter()
received = []
counter.changed.connect(received.append)
previous = counter.blockSignals(True)
counter.changed.emit(5)
counter.blockSignals(previous)
print(received)
```

Expected output: `[]`.

`pyqtSignal(int)` declares a notification that carries an integer. `connect()` subscribes a callable. `blockSignals(True)` suppresses normal signal delivery and returns the previous blocking state. Unblocking does not replay the suppressed notification.

The event `changed(5)` was lost to the subscriber; it was not stored for later. Similarly, your lexer does not later receive the file-load `textChanged` that it missed.

**Apply the idea:** list the subscribers that file loading intentionally suppresses. Then identify which of their responsibilities still require an explicit post-load update. Existing code already handles Ruff, folding and the minimap. The lexer needs the corresponding explicit step.

### Lesson 2.2 — Invalidation and recomputation are different operations

**Small isolated example:**

```python
source = "old"
cached_source = source
dirty = False

source = "new"
dirty = True

if dirty:
    cached_source = source
    dirty = False

assert cached_source == source
```

Setting `dirty` does not itself copy or parse anything. It records that the cached answer must not be trusted. The conditional performs the refresh at the point of use.

Your `_invalidate_source()` already implements the inexpensive half of this pattern. Your `styleText()` already implements refresh-on-demand. The repair should connect the special load path to those existing responsibilities, not create another cache or a second scanner.

**Alternative to consider:** always call `editor.text()` from every `styleText()` invocation. That avoids this specific dirty-flag dependency, but it also abandons the cache's intended savings during repeated style requests. Fixing the missed invalidation preserves the architecture.

### Lesson 2.3 — Restyling is not repainting

A repaint asks a widget to draw its existing state. A style request asks the lexer to assign style IDs to text ranges. Invalidating a cache says that its input is stale. These are three separate actions.

For a complete file replacement, a full restyle is appropriate. For ordinary typing, forcing a full restyle on every keystroke would work against your incremental highlighting design.

Look up `SCI_COLOURISE` in the documentation before choosing arguments. Determine:

- What the starting position represents.
- What `-1` means for the ending position.
- Why the operation belongs after a successful whole-document load.
- Why it cannot repair stale source unless invalidation also happens.

**Tiny API example, for an existing Scintilla editor:**

```python
editor.SendScintilla(editor.SCI_COLOURISE, 0, -1)
```

The first argument selects the Scintilla message. The next two arguments describe its requested document range. Named constants make the call easier to audit than an unexplained numeric message ID.

### Lesson 2.4 — Restore what the caller owned

The original method always calls `blockSignals(False)` when it finishes. That assumes signals were not already blocked by its caller.

Consider an outer operation that intentionally blocks signals while doing several related tasks. If an inner helper unconditionally unblocks them, subsequent outer operations may emit notifications unexpectedly.

**Small isolated pattern:**

```python
previous = obj.blockSignals(True)
try:
    do_work()
finally:
    obj.blockSignals(previous)
```

This fragment illustrates a pattern; `obj` and `do_work` stand for the object and operation in your own small experiment. It is not a complete project implementation.

The important detail is `previous`, not the spelling of a helper name. Restoring the previous value respects the caller's ownership. Apply the same reasoning to `_loading_text` rather than assuming its previous value was false.

`finally` runs when the protected body returns normally or raises an exception. It is for restoring state, not hiding errors. A failing load should still report its error.

### Lesson 2.5 — Cleanup does not imply rollback

Imagine `setText()` raises an exception. You can restore the previous signal state and loading flag, but that does not prove the underlying editor buffer was unchanged. Those are different guarantees.

Our intended method promises state restoration and conservative cache invalidation. It does **not** promise transactional rollback of a partially failed text replacement. The exception must propagate; do not turn it into a silent successful load.

For this repair, invalidating in the cleanup path is conservative: whether the buffer changed completely, partly, or not at all, the next permitted style request will read its actual contents.

### Lesson 2.6 — Use the attached lexer, not a remembered instance

MainWindow can replace a lexer during a theme change. `editor.lexer()` returns the currently attached lexer. This is a better place to discover the invalidation operation than a separate stale reference.

Your two custom lexers already provide `_invalidate_source()`. The leading underscore marks an internal API, not a prohibition on calling it from closely related editor code. We use that existing repository contract for this focused repair.

**Small inspection example, with an existing editor:**

```python
lexer = editor.lexer()
print(type(lexer).__name__)
print(callable(getattr(lexer, "_invalidate_source", None)))
```

`getattr(..., None)` returns None if the operation is unavailable. `callable()` checks whether it can be called. This allows an editor with no custom lexer to retain ordinary load behavior. It does not invent an invalidation method for arbitrary third-party lexers.

A future broader refactor might introduce a public `invalidate_source()` interface. Renaming both lexers and all callers is unnecessary for this specific fix.

### Lesson 2.7 — Test the failure state, not just the successful path

A meaningful regression test has three parts:

1. **Arrange:** create an already-used editor and populate its old cache.
2. **Act:** load replacement text using the real method.
3. **Assert:** ask the lexer to style, then check the source and styles correspond to the replacement.

The test needs a QApplication because QScintilla is a QWidget. It does not need MainWindow, a real disk file or a live Ruff server. That keeps unrelated services out of the experiment while retaining the real editor and lexer code.

Do not assert particular RGB colours: those are theme-dependent. Compare style IDs of a reloaded editor with an equivalent fresh editor. Also compare the cached UTF-8 bytes directly so a coincidentally similar colour pattern cannot hide stale source.

## 3. Explore documentation

Read with a concrete question. You are not expected to read an entire framework manual before writing this repair.

| Resource | What to locate | Question to answer in your notes |
| --- | --- | --- |
| [QObject::blockSignals — Qt 5](https://doc.qt.io/qt-5/qobject.html#blockSignals) | Return value and treatment of blocked signals. | Are notifications replayed later? Which value must the helper restore? |
| [QSignalBlocker — Qt 5](https://doc.qt.io/qt-5/qsignalblocker.html) | State restoration and exception safety. | How does this RAII wrapper express the same idea as try/finally? |
| [SCI_COLOURISE — Scintilla](https://www.scintilla.org/ScintillaDoc.html#SCI_COLOURISE) | Range arguments and full-document end value. | Which call requests full restyling after a load? |
| [Python finally clauses](https://docs.python.org/3/tutorial/errors.html#defining-clean-up-actions) | Cleanup after normal execution and exceptions. | Which actions belong in cleanup, and which should happen only after success? |
| [unittest assertions](https://docs.python.org/3/library/unittest.html#assert-methods) | assertEqual, assertFalse, assertRaisesRegex, subTest. | How do you test source equality, preserved state and propagated errors? |
| [unittest.mock.patch.object](https://docs.python.org/3/library/unittest.mock.html#patch-object) | Temporary replacement and side_effect. | How can you simulate setText failing without changing production code? |

The Qt references describe C++ APIs. Translate `true`/`false` to Python's `True`/`False`, use `self.method(...)` or `object.method(...)`, and verify availability in your actual PyQt5 binding. This guide uses explicit try/finally rather than relying on an unverified context-manager convention for QSignalBlocker.

### Existing repository reference code

Read these before editing:

- [PythonEditor.setTextSafely and its surrounding methods](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/python_editor/pythoneditor.py#L557).
- [MarkdownEditor.setTextSafely](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/markdown_editor/markdowneditor.py#L119).
- [Python lexer: dirty flag, invalidation, styleText](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/python_editor/custompythonlexer.py#L1158).
- [Markdown lexer](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/markdown_editor/markdowncustomlexer.py).
- [Checkpoint and line caches](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0ebbd65cfbff77e9521f21b5ac744e13995acb36/code_intelligence/lexer_cache.py).

**Reading task:** find where `_source_dirty` becomes true, where it becomes false, and every path that can replace the editor contents without the normal notification. Write those locations down. Do not infer behavior from a function name such as “Safely”. Read its actual operations.

## 4. Plan your implementation

### 4.1 Decide what each existing component continues to own

| Component | Responsibility after the repair |
| --- | --- |
| Editor load method | Replace text, preserve caller state, mark a successful load clean, explicitly notify derived views. |
| Custom lexer | Invalidate cheaply and refresh its source before styling. |
| Cache | Retain or discard checkpoints according to the new source. |
| Folding/minimap | Continue their existing post-load refresh scheduling. |
| Ruff controller | Continue its existing explicit synchronization after a successful Python load. |

Do not manually assign `_checkpoints.source` from the editor. That bypasses the cache's checkpoint invalidation rules. Call the existing lexer operation and let `styleText()` and the cache handle their own state.

### 4.2 File operations

| Operation | Exact file | Planned change |
| --- | --- | --- |
| REPLACE METHOD | `python_editor/pythoneditor.py` | Update PythonEditor.setTextSafely. Preserve Ruff/folding/minimap updates. |
| REPLACE METHOD | `markdown_editor/markdowneditor.py` | Apply the same load invariant to MarkdownEditor.setTextSafely. |
| CREATE | `tests/test_blocked_load_lexer.py` | Real-widget regressions for both languages. |
| KEEP | Both custom lexer modules and `code_intelligence/lexer_cache.py` | Their existing invalidation/refresh operations already provide the needed behavior. |
| KEEP | `main.py`, dependency manifest, Cython scanner | Existing load callers already invoke setTextSafely; no new connection or dependency is needed. |

### 4.3 Write a method contract before implementation

Inputs: a complete decoded Python string, including its line endings.

Successful postconditions:

- Editor contents equal that string and modified state is false.
- Previous signal blocking and previous loading state are restored.
- The attached custom lexer cannot legitimately consume the old snapshot on its next style request.
- Existing view updates still occur; Python still synchronizes Ruff explicitly.

Failure postconditions:

- Previous signal blocking and loading state are restored.
- Cache is conservatively invalidated.
- The exception is propagated.
- Successful-load refresh work is not falsely reported as completed.

## 5. Write it yourself

Keep the final reference section closed while attempting these tasks.

### Task 5.1 — Capture two previous states

In each load method, store the current `_loading_text` and the state returned when you block signals. Give the two variables different, descriptive names. Set `_loading_text` for the duration of the replacement.

**Check:** explain why `previous_signals_blocked` must not be hard-coded false. Predict behavior when the caller already blocked signals.

### Task 5.2 — Preserve the replacement body

Keep the actual buffer replacement and clean-state assignment in the protected body. Do not move `setModified(False)` into unconditional cleanup: a failed replacement should not be marked successfully loaded.

**Check:** sketch the control flow when replacement raises before the clean-state call.

### Task 5.3 — Restore state and invalidate the active lexer

Use finally to restore both previous states. Obtain the attached lexer and call its existing invalidation operation when available. Make invalidation independent of whether a textChanged subscriber ran.

**Check:** do not manually emit textChanged to compensate. That would wake subscribers deliberately suppressed during loading, including unrelated edit-related behavior.

### Task 5.4 — Request restyling only after successful replacement

Look up the message and range in Scintilla's documentation, then add the full restyle request after the protected operation. Leave folding/minimap scheduling below it. Preserve Python's Ruff synchronization.

**Check:** explain why this full restyle belongs to file loading rather than `_invalidate_source()` itself.

### Task 5.5 — Write the red test first

In the new test module, construct a real PythonEditor, prime its cache, reload a same-length different string, style it and compare the snapshot. Repeat for MarkdownEditor. Use hidden widgets so focus-driven background completion does not start unnecessarily.

If you want to observe the failure before editing production code, run **only this equal-length regression**. After the fix, expand the suite to shrinking/empty/Unicode documents and style comparisons.

### Task 5.6 — Expand the regression suite

Add tests for:

- Shorter, longer, empty, Unicode and CRLF replacement text.
- Styling after replacing a triple-quoted Python string or fenced Markdown block.
- No ordinary textChanged notification during loading.
- Normal editing still emitting notifications afterward.
- A caller that already blocked signals and set the loading flag.
- A simulated replacement exception.

Use subTest to report which editor/fixture fails. Register cleanup immediately after construction. Keep the QApplication alive for the whole test module.

## 6. Exercises and verification

### Beginner — Explain the stale cache

**Objective:** identify the missed dependency in a three-state model: editor text, cached text and dirty flag. **Constraint:** no Qt required. **Expected result:** demonstrate that changing the source without setting dirty leaves the old cached value. **Success criterion:** explain why identical text lengths cannot prove equality.

<details><summary>Hint</summary>

Use two equal-length strings with different contents. Run the cache-refresh conditional while dirty remains false.

</details>

<details><summary>Solution</summary>

```python
source = "123"
cached = source
dirty = False
source = "999"
if dirty:
    cached = source
assert len(cached) == len(source)
assert cached != source
```

The lengths match while the data differs. Invalidation must follow changes in source identity/content, not a length-only heuristic.

</details>

### Intermediate — Preserve an outer operation's state

**Objective:** write a small helper that temporarily blocks a QObject's signals and restores the earlier state. **Constraint:** it must work whether the starting state is true or false. **Expected result:** both starting states survive. **Success criterion:** deliberately raise an exception in the protected body and confirm restoration still occurs.

<details><summary>Hint</summary>

Store the return value of blockSignals and restore it in finally. Let the caller catch the deliberate exception.

</details>

<details><summary>Solution</summary>

```python
from PyQt5.QtCore import QObject

obj = QObject()
for initial in (False, True):
    obj.blockSignals(initial)
    previous = obj.blockSignals(True)
    try:
        raise RuntimeError("practice failure")
    except RuntimeError:
        pass  # Only this demonstration intentionally catches its own failure.
    finally:
        obj.blockSignals(previous)
    assert obj.signalsBlocked() == initial
```

The production load method does not swallow its replacement error. The exercise catches a deliberately created error only to continue checking both cases.

</details>

### Challenge — Distinguish a visual test from a correctness test

**Objective:** compare a reused editor after reload with a fresh editor containing the same text. **Constraint:** compare source snapshots and per-byte style IDs, not a particular theme colour. **Expected result:** both comparisons match. **Success criterion:** explain why either comparison alone could miss a bug.

<details><summary>Hint</summary>

Prime a multiline string/fence state in the reused editor. Load a normal comment/heading afterward. Request styling in both editors. SCI_GETSTYLEAT reads a style ID at a byte position.

</details>

<details><summary>Solution approach</summary>

First assert that both snapshots equal the new UTF-8 text. Then build one style-ID list per editor using positions from zero up to editor.length(), excluding the end. Compare the lists. The complete runnable version is in the final test file, so you can compare it with your implementation after attempting the exercise.

Matching snapshots alone does not prove styles were applied correctly. Matching style patterns alone can occur accidentally for different text with the same token categories.

</details>

### Verification commands

Run from the repository root in your normal virtual environment:

```powershell
python -m unittest discover -s tests -p test_blocked_load_lexer.py -v
python -m py_compile python_editor/pythoneditor.py markdown_editor/markdowneditor.py tests/test_blocked_load_lexer.py
python main.py
```

For a headless CI environment only, set `QT_QPA_PLATFORM=offscreen` before the test command. Do not use offscreen mode for your ordinary desktop launch.

Manual acceptance: open a Python file, let it style, reload different contents through the application's file reload workflow, and compare with a freshly opened copy. Repeat with Markdown, including code fences and Unicode. Try changing the theme before reload so you exercise the currently attached lexer.

### Observed verification, not promises

The equal-length regression was run against the unmodified baseline: **one test method failed in both its Python and Markdown subtests**, each showing the old `123` snapshot instead of `999`.

After the repair, **all six test methods passed**, including the real-widget style comparison, varied replacement contents, caller-state restoration and exception behavior. Testing used Linux, Python 3.12, PyQt5 5.15.11 and QScintilla 2.14.1. The available Python scanner fallback was exercised; a newly built Windows Cython extension and a full Windows MainWindow session were not tested. The repair changes Python load coordination, not scanner implementation.

The regression is about cache correctness. Its short test duration is not a typing-performance benchmark.

### Check your understanding

1. Which responsibility is lost when textChanged is blocked?
2. Why does a first-open-only test miss the bug?
3. Why should full restyling not be added to every ordinary edit notification?
4. Why restore previous values rather than assigning false?
5. Why use the attached lexer after a theme change?
6. What does state restoration guarantee if setText partly fails—and what does it not guarantee?

**Checkpoint:** the concept and exercises are taught; the reference changes below were implemented and tested in an isolated checkout; your own implementation and exercises remain unconfirmed. Stage 2 will build on this corrected load behavior.

## 7. Complete reference implementation

Use this section after attempting the tasks. It contains all production edits and the entire test file. No earlier toy snippet is an installation dependency.

### PythonEditor.setTextSafely — `python_editor/pythoneditor.py`

Replace only the following existing method. Keep surrounding methods unchanged.

**Before — exact existing method:**

```python
    def setTextSafely(self, text: str):
        self._loading_text = True
        try:
            self.blockSignals(True)
            self.setText(text)
            self.setModified(False)
        finally:
            self.blockSignals(False)
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
        # Without this, Ruff keeps the empty didOpen buffer.
        if self.is_python_file and self.ruff_lsp is not None:
            self.ruff_lsp.sync_from_editor()
```

**After — complete replacement:**

```python
    def setTextSafely(self, text: str) -> None:
        """Replace loaded text without emitting ordinary edit notifications.

        Args:
            text: Complete decoded file contents, including their line endings.

        Behavior:
            Mark a successful load clean. Restore the caller's signal-blocking
            and loading states even if replacement fails. Explicitly invalidate
            the attached custom lexer's snapshot because blocked textChanged
            signals are discarded, not replayed when signals are unblocked.

        Side effects:
            Request full restyling after a successful load, then refresh folding
            and the minimap. This is a whole-document LOAD operation, not the
            per-keystroke path. A caller that already blocked signals retains
            that state; the next permitted style request consumes the dirty cache.

        Raises:
            Propagates replacement errors after restoring state. This method
            does not promise rollback if the underlying replacement partly fails.
        """
        previous_loading = self._loading_text
        previous_signals_blocked = self.blockSignals(True)
        self._loading_text = True
        try:
            self.setText(text)
            self.setModified(False)
        finally:
            self.blockSignals(previous_signals_blocked)
            self._loading_text = previous_loading
            # Use the attached lexer: theme switches can replace its instance.
            invalidate = getattr(self.lexer(), "_invalidate_source", None)
            if callable(invalidate):
                invalidate()

        self.SendScintilla(self.SCI_COLOURISE, 0, -1)
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()

        # File loading suppressed the normal document-change notification.
        if self.is_python_file and self.ruff_lsp is not None:
            self.ruff_lsp.sync_from_editor()
```

Read the replacement in three phases:

1. **Capture ownership.** `previous_loading` and the value returned by `blockSignals(True)` remember state that this method does not own. Saving before replacing text is essential: saving afterward only records this method's own temporary state.
2. **Replace and repair.** `setText` performs the document replacement; `setModified(False)` marks a successful file load clean. `finally` runs after success or failure, restores the caller's states, and dirties the attached lexer's cached source. Invalidation deliberately does not perform expensive lexing here.
3. **Publish derived views after success.** `SCI_COLOURISE` requests restyling against the new source. Folding and minimap refreshes retain their existing scheduling behavior. Python also preserves its existing explicit Ruff synchronization because its normal text-change signal was suppressed.

Why invalidate inside `finally`? A replacement can fail after beginning to change the document. The code cannot promise rollback, but it can ensure the next style request will not trust a pre-operation snapshot. If replacement raises, the statements after `finally` do not run: the original exception propagates after state restoration.

Why is the hook optional? Both current custom lexers implement `_invalidate_source`; a future standard lexer may not. The guarded lookup supports that case. This is an internal project hook, so keep its contract in mind if you later rename or replace the custom lexers.

### MarkdownEditor.setTextSafely — `markdown_editor/markdowneditor.py`

Replace only the following existing method. Keep surrounding methods unchanged.

**Before — exact existing method:**

```python
    def setTextSafely(self, text:str):
        self._loading_text = True
        try:
            self.blockSignals(True)
            self.setText(text)
            self.setModified(False)
        finally:
            self.blockSignals(False)
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
```

**After — complete replacement:**

```python
    def setTextSafely(self, text: str) -> None:
        """Replace loaded text without emitting ordinary edit notifications.

        Args:
            text: Complete decoded file contents, including their line endings.

        Behavior:
            Mark a successful load clean. Restore the caller's signal-blocking
            and loading states even if replacement fails. Explicitly invalidate
            the attached custom lexer's snapshot because blocked textChanged
            signals are discarded, not replayed when signals are unblocked.

        Side effects:
            Request full restyling after a successful load, then refresh folding
            and the minimap. This is a whole-document LOAD operation, not the
            per-keystroke path. A caller that already blocked signals retains
            that state; the next permitted style request consumes the dirty cache.

        Raises:
            Propagates replacement errors after restoring state. This method
            does not promise rollback if the underlying replacement partly fails.
        """
        previous_loading = self._loading_text
        previous_signals_blocked = self.blockSignals(True)
        self._loading_text = True
        try:
            self.setText(text)
            self.setModified(False)
        finally:
            self.blockSignals(previous_signals_blocked)
            self._loading_text = previous_loading
            # Use the attached lexer: theme switches can replace its instance.
            invalidate = getattr(self.lexer(), "_invalidate_source", None)
            if callable(invalidate):
                invalidate()

        self.SendScintilla(self.SCI_COLOURISE, 0, -1)
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
```

Read the replacement in three phases:

1. **Capture ownership.** `previous_loading` and the value returned by `blockSignals(True)` remember state that this method does not own. Saving before replacing text is essential: saving afterward only records this method's own temporary state.
2. **Replace and repair.** `setText` performs the document replacement; `setModified(False)` marks a successful file load clean. `finally` runs after success or failure, restores the caller's states, and dirties the attached lexer's cached source. Invalidation deliberately does not perform expensive lexing here.
3. **Publish derived views after success.** `SCI_COLOURISE` requests restyling against the new source. Folding and minimap refreshes retain their existing scheduling behavior. Python also preserves its existing explicit Ruff synchronization because its normal text-change signal was suppressed.

Why invalidate inside `finally`? A replacement can fail after beginning to change the document. The code cannot promise rollback, but it can ensure the next style request will not trust a pre-operation snapshot. If replacement raises, the statements after `finally` do not run: the original exception propagates after state restoration.

Why is the hook optional? Both current custom lexers implement `_invalidate_source`; a future standard lexer may not. The guarded lookup supports that case. This is an internal project hook, so keep its contract in mind if you later rename or replace the custom lexers.

### Regression tests — new `tests/test_blocked_load_lexer.py`

Create this file with the following complete contents. It imports the real editor classes; it does not substitute a fake lexer for the behavior under test.

```python
"""Regression tests for cache invalidation during signal-blocked file loading.

Run with: python -m unittest discover -s tests -p test_blocked_load_lexer.py -v
The tests use actual Qt/QScintilla widgets, but never start MainWindow or Ruff.
"""
import unittest
from unittest.mock import patch
from PyQt5.QtWidgets import QApplication
from python_editor.pythoneditor import PythonEditor
from markdown_editor.markdowneditor import MarkdownEditor

APP = QApplication.instance() or QApplication([])


class BlockedLoadTests(unittest.TestCase):
    """Check observable source/style consistency and preserved caller state."""

    def create_editor(self, editor_class):
        """Create a hidden real editor; avoid starting focus-driven Jedi requests."""
        editor = editor_class()
        self.addCleanup(editor.shutdown)
        self.addCleanup(editor.close)
        return editor

    @staticmethod
    def style_and_snapshot(editor):
        """Request styling in bytes and inspect the actual lexer's source snapshot.

        Directly requesting styleText also covers an empty document and an
        intentionally still-blocked caller, where no Qt signal need be emitted.
        """
        lexer = editor.lexer()
        lexer.styleText(0, editor.length())
        cache = getattr(lexer, '_checkpoints', None)
        if cache is None:
            cache = lexer._line_cache
        return cache.source

    def test_equal_length_reload_rejects_old_snapshot(self):
        """Safe red-test fixture: equal byte lengths expose stale contents directly."""
        for editor_class in (PythonEditor, MarkdownEditor):
            with self.subTest(editor=editor_class.__name__):
                editor = self.create_editor(editor_class)
                editor.setTextSafely('count = 123\n')
                self.style_and_snapshot(editor)
                editor.setTextSafely('count = 999\n')
                self.assertEqual(self.style_and_snapshot(editor), b'count = 999\n')

    def test_different_loads_use_current_snapshot(self):
        """Prime a clean old cache before reload; first-open tests miss this bug."""
        for editor_class in (PythonEditor, MarkdownEditor):
            for new_text in ('count = 999\n', '# ä 😀\r\nx = "longer"\r\n', 'x', ''):
                with self.subTest(editor=editor_class.__name__, text=repr(new_text)):
                    editor = self.create_editor(editor_class)
                    old_text = 'count = 123\n'
                    editor.setTextSafely(old_text)
                    self.assertEqual(self.style_and_snapshot(editor), old_text.encode())
                    self.assertFalse(editor.lexer()._source_dirty)
                    editor.setTextSafely(new_text)
                    self.assertEqual(editor.text(), new_text)
                    self.assertEqual(self.style_and_snapshot(editor), new_text.encode())
                    self.assertFalse(editor.isModified())

    def test_reloaded_styles_match_fresh_editor(self):
        """Compare style IDs for each byte, not palette-dependent screenshot colors."""
        fixtures = (
            (PythonEditor, 'x = """old\ntext\n"""\n', '# new\nvalue = 42\n'),
            (MarkdownEditor, '```python\nold\n```\n', '# Heading\n**new**\n'),
        )
        for editor_class, before, after in fixtures:
            with self.subTest(editor=editor_class.__name__):
                reused, fresh = self.create_editor(editor_class), self.create_editor(editor_class)
                reused.setTextSafely(before)
                self.style_and_snapshot(reused)
                reused.setTextSafely(after)
                fresh.setTextSafely(after)
                self.style_and_snapshot(reused)
                self.style_and_snapshot(fresh)
                styles = lambda e: [e.SendScintilla(e.SCI_GETSTYLEAT, i) for i in range(e.length())]
                self.assertEqual(styles(reused), styles(fresh))

    def test_unblocked_caller_remains_unblocked_and_load_is_silent(self):
        """Normal editing still emits textChanged after a silent clean load."""
        for editor_class in (PythonEditor, MarkdownEditor):
            with self.subTest(editor=editor_class.__name__):
                editor = self.create_editor(editor_class)
                emitted = []
                editor.textChanged.connect(lambda: emitted.append(True))
                editor.setTextSafely('hello\n')
                self.assertEqual(emitted, [])
                self.assertFalse(editor.signalsBlocked())
                self.assertFalse(editor._loading_text)
                editor.insertAt('x', 0, 0)
                self.assertTrue(emitted)

    def test_already_blocked_caller_stays_blocked(self):
        """Nested signal suppression belongs to the caller, not this helper."""
        for editor_class in (PythonEditor, MarkdownEditor):
            with self.subTest(editor=editor_class.__name__):
                editor = self.create_editor(editor_class)
                editor.blockSignals(True)
                editor._loading_text = True
                editor.setTextSafely('replacement\n')
                self.assertTrue(editor.signalsBlocked())
                self.assertTrue(editor._loading_text)
                editor.blockSignals(False)
                editor._loading_text = False
                self.assertEqual(self.style_and_snapshot(editor), b'replacement\n')

    def test_exception_restores_state_and_propagates(self):
        """Do not swallow a replacement failure or leak a changed blocking state."""
        for editor_class in (PythonEditor, MarkdownEditor):
            for blocked in (False, True):
                with self.subTest(editor=editor_class.__name__, blocked=blocked):
                    editor = self.create_editor(editor_class)
                    editor.blockSignals(blocked)
                    editor._loading_text = blocked
                    with patch.object(editor, 'setText', side_effect=RuntimeError('load failed')):
                        with self.assertRaisesRegex(RuntimeError, 'load failed'):
                            editor.setTextSafely('new')
                    self.assertEqual(editor.signalsBlocked(), blocked)
                    self.assertEqual(editor._loading_text, blocked)
                    self.assertTrue(editor.lexer()._source_dirty)
                    editor.blockSignals(False)
                    editor._loading_text = False


if __name__ == '__main__':
    unittest.main()
```

The fixture owns each editor and closes it during cleanup. `style_and_snapshot` deliberately populates the real cache before checking it; without that first style request, a reload test could pass while missing the original bug. The style-equivalence test compares a reloaded editor with a newly created editor containing the same text. That checks behavior independently of internal dirty flags.

The exception test is narrower: its mock forces the replacement to raise so it can check cleanup deterministically. It does not claim to simulate every partial failure inside Scintilla.

**Run after applying both replacements:**

```bash
python -m unittest discover -s tests -p test_blocked_load_lexer.py -v
```

On a headless Linux machine, set `QT_QPA_PLATFORM=offscreen` before launching the command. For an ordinary desktop run, use the same Python environment in which your editor runs.

**Integration is complete when:** both `setTextSafely` methods are replaced, all six test methods pass, reopening/reloading visibly changes syntax styling correctly, the file remains clean after loading, and typing afterward still updates folding, the minimap and Python diagnostics. No lexer rebuild is required for these Python-level changes.

**Next guide:** measure the work triggered by typing and reloads; remove duplicate GUI work and stop inactive particle timers. Keep this regression test in place while optimizing.
