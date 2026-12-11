# CHAPTER 48: Stable underlines while analysis is pending


## Goal, prerequisites and source alignment

This is a replacement for the previously abbreviated guide, using the lesson-based depth of your attached Topic 37. Source was inspected at MyCodeEditor commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`; its relevant files match parent `9e709f8f274d6d53a143c83161f7802740f99813`.

The integration baseline includes the rewritten Topic 52 transport and Topic 03 Problems manager, plus the new guides in order **04 → 47 → 43 → 44 → 48**. Topic 49 is independent. Topic 34 need not be implemented for these changes. Existing Topic 37 lexer work stays separate from analysis. These are proposed edits, not a claim that your repository has been changed. If you applied an older abbreviated guide, reconcile it with the exact BEFORE sections; do not install a second provider.

**Prerequisites:** new Topic 04 action-identity checks, Topic 03 provider-specific Problems clearing, Topic 52 coordinate conversion/transport, and new Topics 43/44 for independent type/spelling providers.

**Milestone:** after a diagnostic is drawn, ordinary typing retains its visual squiggle during the debounce/analysis interval. The old range cannot drive a hover, action or Problems navigation. Only a valid current publication replaces the paint; a current empty result clears it, while an old empty result does nothing.

The repository already leaves Ruff paint in place during ordinary text changes. The missing distinction is between retained decoration and valid interactive diagnostic data. This chapter makes that state transition explicit, avoids repeated invalidation per keypress and fixes byte/character handling when clearing ranges.

| File | Operation |
| --- | --- |
| ruff_implementation/ruff_lsp_controller.py | Add pending state and globally unique Ruff versions; retire identity changes; validate current snapshots and ranges. |
| ruff_implementation/ruff_diagnostics_view.py | Clear raw byte ranges and correct the character-length fallback. |
| tests/test_pending_diagnostics.py | Create six regression tests against selected real method bodies. |
| main.py | Keep Topic 03/43/44 navigation and provider-specific store wiring. |
| ruff_implementation/provider_bridge.py | Keep Topic 43's current wire-version gate and pending paint behavior. |
| ruff_implementation/spelling.py | Keep Topic 44's revision/generation gate and complete-snapshot policy. |

The new test file belongs in the existing tests directory. Every existing-file edit below is anchored to the cumulative source after the new Topic 04; it preserves its action-generation guard.


## LESSON 48.01: Painted does not mean current

Scintilla stores indicator ranges in the document and adjusts them as text is edited. Python diagnostic objects store fixed line/column pairs from a particular source revision. Those are different kinds of state.

Retaining the indicator decoration reduces flicker while new analysis is pending. Retaining the old Python coordinates as actionable truth would be incorrect. The first edit therefore clears by_line, hides the tooltip and removes only Ruff's Problems collection. It does not call view.clear.

### Small model

```python
painted_ranges = ['previous underline']
interactive_ranges = {'revision': 10}
current_revision = 11
interactive_ranges.clear()
assert painted_ranges
assert not interactive_ranges
```

This is a state illustration, not an implementation of Scintilla's editing behavior. It shows why deleting interaction metadata need not erase the display.

A retained squiggle is provisional. It can move or disappear if the underlying text is deleted. This guide does not freeze its old screen coordinates or claim the pending code still has exactly the old error.

## LESSON 48.02: Three outcomes that must remain distinct

| Event | Paint | Interactions and Problems |
| --- | --- | --- |
| Ordinary edit | Retain provisional ranges | Invalidate old metadata once per pending burst. |
| Current successful diagnostics | Replace this provider's paint | Install this revision's new rows and ranges. |
| Current successful [] | Clear this provider's paint | Publish a successful empty collection. |
| Old/unversioned/malformed result | Leave paint unchanged | Do not publish it as success. |
| URI/source/server identity change | Retire old paint | Retire rows, ranges and action-menu generation. |

Errors and cancellation are not empty successful results. This matters beyond the underline: downstream clean-result behavior, including the existing cat/XP flow, must not run just because a process stopped or a payload was malformed.

_pending_diagnostics tracks whether this burst's interactions were already invalidated. After a valid publication, it becomes False. The first edit sets it True and performs metadata retirement. Later edits keep advancing the document version and debounce timer without repeatedly rebuilding the same Problems state.

### Why version checks must precede render

```python
current_version = 12
incoming_version = 11
incoming_rows = []
assert incoming_version != current_version
```

The empty list is not permission to clear the current decoration. Its version proves it describes older source. _on_diagnostics_published checks URI, live/open/ready state and an exact integer version before validating rows or touching the view.

## LESSON 48.03: Do not reuse a version when reopening a URI

Topic 43 uses a distinct wire ledger for Basedpyright. Ruff already uses document_version throughout synchronization, diagnostics and WorkspaceEdit validation, so this chapter keeps that one number and changes how it is allocated.

A class-level itertools.count provides increasing numbers across all Ruff controllers. A newly opened controller, ordinary edit, relocation and explicit source load allocate with next. Numbers may skip for a particular document as other tabs change. LSP requires increasing versions for that document, not a sequence without gaps.

This avoids a delayed publication for a closed file at version 1 matching a newly reopened file that also starts at 1. The source revision sent to Ruff is still the exact revision used by Topic 04's edit applier and existing Problems navigation; there is no new translation layer to forget.

### Small example

```python
from itertools import count
versions = count(1)
a_open = next(versions)
b_open = next(versions)
a_edit = next(versions)
assert a_open < a_edit
assert len({a_open, b_open, a_edit}) == 3
```

The sequence is application-lifetime, not a disk version or a Git revision. Restarting the application also terminates its server sessions, so no previous-process callback can arrive in that new runtime.

## LESSON 48.04: Validate source coordinates before painting

A malformed range should not be clamped onto a neighboring identifier. The existing shared lsp_to_character helper intentionally clamps or rounds some inputs for its older callers. The diagnostic boundary now verifies a round trip: convert the incoming column to a character index, encode that source prefix back into negotiated units and require equality.

For text `ä😀 error`, the prefix before error is character column 3, UTF-16 column 4 and UTF-8 column 7. An incoming UTF-16 column 2 splits the emoji. The shared helper would round that down; the round-trip check detects the mismatch and rejects the snapshot.

_to_diagnostic validates required nested objects, message type, endpoint order and severity. _on_diagnostics_published converts all rows into a temporary list before render. A valid first row followed by a malformed second row cannot produce a partially refreshed view.

### Clear in one coordinate system

The old view.clear used lineLength as the ending column for clearIndicatorRange. lineLength counts bytes, while that API takes a character index. The new code uses SCI_INDICATORCLEARRANGE with editor.length, making both offset and length raw byte values.

For the existing one-character fallback used by zero-width Ruff ranges, fillIndicatorRange still uses line/character coordinates. Its limit must therefore use len(actual_line_text), not lineLength. At end-of-line no character may be available; the existing marker and Problems row still show the diagnostic.

### Method-by-method lifecycle

| Method/field | Responsibility |
| --- | --- |
| _document_versions | Unique increasing Ruff source revisions across controller lifetimes. |
| _pending_diagnostics | Marks an already-invalidated typing burst, independent of retained paint. |
| _on_text_changed | Invalidates interactions once, allocates a revision and restarts debounce. |
| _retire_display | Clears paint for identity changes, stops pending sends and invalidates action menus. |
| _on_server_stopped | Marks the document unopened, then retires old session state. |
| relocate / set_client / sync_from_editor | Invoke retirement before URI, server or source replacement. |
| _lsp_column_to_character / _to_diagnostic | Validate ranges before converting them into display records. |
| _on_diagnostics_published | Distinguishes current success from stale, missing-version or malformed input. |
| hover | Refuses pending or closed/unopened data even if a squiggle remains visible. |
| RuffDiagnosticView.clear | Clears only Ruff's byte ranges and marker IDs. |

## Step-by-step implementation


### IMPLEMENTATION STEP 48.01 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Import an application-lifetime version allocator.

**BEFORE — original neighboring source:**

```python

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4
```

**Exact OLD block:**

```python
from pathlib import Path
```

**Code to REPLACE WITH:**

```python
from pathlib import Path
from itertools import count
```

**AFTER — literal resulting section:**

```python

from __future__ import annotations

from pathlib import Path
from itertools import count
from typing import Any
from uuid import uuid4
```

#### Code walkthrough

count produces increasing integers lazily. No source text is stored by this iterator. All allocations happen on the GUI thread.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.02 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Give Ruff controllers a shared version sequence.

**BEFORE — original neighboring source:**

```python

class RuffLspController(QObject):
    """Keep one QScintilla Python document synchronized with Ruff LSP."""
    diagnostics_changed = pyqtSignal(object, list)
    
    def __init__(self, editor, client, parent=None):
```

**Exact OLD block:**

```python
    diagnostics_changed = pyqtSignal(object, list)
```

**Code to REPLACE WITH:**

```python
    diagnostics_changed = pyqtSignal(object, list)
    _document_versions = count(1)
```

**AFTER — literal resulting section:**

```python

class RuffLspController(QObject):
    """Keep one QScintilla Python document synchronized with Ruff LSP."""
    diagnostics_changed = pyqtSignal(object, list)
    _document_versions = count(1)
    
    def __init__(self, editor, client, parent=None):
```

#### Code walkthrough

A new controller for a reopened URI must not reuse version 1 while an older publication may still be in flight. Each document remains monotonically increasing; LSP does not require consecutive numbers for a particular URI.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.03 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Allocate the initial version from the shared sequence.

**BEFORE — original neighboring source:**

```python
        self.view = RuffDiagnosticView(editor)
        
        # LSP versions begin at an integer and must increase for every didChange.
        self.document_version = 1
        
        # didOpen must be sent exactly once per URI/server lifecycle.
```

**Exact OLD block:**

```python
        self.document_version = 1
```

**Code to REPLACE WITH:**

```python
        self.document_version = next(self._document_versions)
```

**AFTER — literal resulting section:**

```python
        self.view = RuffDiagnosticView(editor)
        
        # LSP versions begin at an integer and must increase for every didChange.
        self.document_version = next(self._document_versions)
        
        # didOpen must be sent exactly once per URI/server lifecycle.
```

#### Code walkthrough

The same document_version remains the value sent to Ruff and retained by its diagnostics/actions. No local-to-wire conversion is introduced for Ruff.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.04 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Record whether interactive data has already been invalidated.

**BEFORE — original neighboring source:**

```python
        # didOpen must be sent exactly once per URI/server lifecycle.
        self._opened = False
        self._closed = False
        self._action_generation = 0
        
        # Full-buffer updates are delayed slightly while a user is typing.
```

**Exact OLD block:**

```python
        self._action_generation = 0
```

**Code to REPLACE WITH:**

```python
        self._action_generation = 0
        self._pending_diagnostics = False
```

**AFTER — literal resulting section:**

```python
        # didOpen must be sent exactly once per URI/server lifecycle.
        self._opened = False
        self._closed = False
        self._action_generation = 0
        self._pending_diagnostics = False
        
        # Full-buffer updates are delayed slightly while a user is typing.
```

#### Code walkthrough

The first edit after an accepted snapshot retires hover/Problems metadata. Subsequent edits during the same pending burst need only advance the version and restart debounce.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.05 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Define retirement before the lifecycle call sites.

**BEFORE — original neighboring source:**

```python
            path = Path.cwd() / f"untitled-{uuid4().hex}.py"
        return Path(path).resolve().as_uri()

    def _on_server_stopped(self):
        self._action_generation += 1
        self._opened = False

    def relocate(self, path):
```

**Exact OLD block:**

```python
    def _on_server_stopped(self):
        self._action_generation += 1
        self._opened = False
```

**Code to REPLACE WITH:**

```python
    def _retire_display(self):
        """Withdraw Ruff state after an identity or server-lifecycle change.

        Unlike an ordinary edit, relocation, source replacement or server
        replacement must not retain old paint. Stop a queued send, invalidate
        action menus, remove hover/Problems data and clear Ruff-owned visuals.
        This does not emit diagnostics_changed: retirement is not a clean result.
        """
        self.change_timer.stop()
        self._action_generation += 1
        self._pending_diagnostics = True
        QToolTip.hideText()
        self.view.clear()
        self._clear_problem_rows()

    def _on_server_stopped(self):
        """Retire a stopped session before server_ready can reopen this buffer."""
        self._opened = False
        self._retire_display()
```

**AFTER — literal resulting section:**

```python
            path = Path.cwd() / f"untitled-{uuid4().hex}.py"
        return Path(path).resolve().as_uri()

    def _retire_display(self):
        """Withdraw Ruff state after an identity or server-lifecycle change.

        Unlike an ordinary edit, relocation, source replacement or server
        replacement must not retain old paint. Stop a queued send, invalidate
        action menus, remove hover/Problems data and clear Ruff-owned visuals.
        This does not emit diagnostics_changed: retirement is not a clean result.
        """
        self.change_timer.stop()
        self._action_generation += 1
        self._pending_diagnostics = True
        QToolTip.hideText()
        self.view.clear()
        self._clear_problem_rows()

    def _on_server_stopped(self):
        """Retire a stopped session before server_ready can reopen this buffer."""
        self._opened = False
        self._retire_display()

    def relocate(self, path):
```

#### Code walkthrough

_retire_display handles a different event from pending typing. It increments Topic 04’s action generation so a menu already open during a restart becomes unusable. It removes only the Ruff collection. _on_server_stopped clears the opened flag before calling it.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.06 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Retire old URI paint during Save As.

**BEFORE — original neighboring source:**

```python
        self._opened = False
        self._retire_display()

    def relocate(self, path):
        """Migrate this open buffer to a new URI after Save As or rename."""
        self._clear_problem_rows()
        old_uri = self._uri
        if self._opened and self.client.is_ready:
            self.client.close_document(old_uri)
        self._uri = self._uri_for_path(path)
        self._opened = False
        self.document_version += 1
        self.open_document()

    def set_client(self, client):
```

**Exact OLD block:**

```python
    def relocate(self, path):
        """Migrate this open buffer to a new URI after Save As or rename."""
        self._clear_problem_rows()
        old_uri = self._uri
        if self._opened and self.client.is_ready:
            self.client.close_document(old_uri)
        self._uri = self._uri_for_path(path)
        self._opened = False
        self.document_version += 1
        self.open_document()
```

**Code to REPLACE WITH:**

```python
    def relocate(self, path):
        """Migrate this open buffer to a new URI after Save As or rename."""
        self._retire_display()
        old_uri = self._uri
        if self._opened and self.client.is_ready:
            self.client.close_document(old_uri)
        self._uri = self._uri_for_path(path)
        self._opened = False
        self.document_version = next(self._document_versions)
        self.open_document()
```

**AFTER — literal resulting section:**

```python
        self._opened = False
        self._retire_display()

    def relocate(self, path):
        """Migrate this open buffer to a new URI after Save As or rename."""
        self._retire_display()
        old_uri = self._uri
        if self._opened and self.client.is_ready:
            self.client.close_document(old_uri)
        self._uri = self._uri_for_path(path)
        self._opened = False
        self.document_version = next(self._document_versions)
        self.open_document()

    def set_client(self, client):
```

#### Code walkthrough

Clear the old collection while self.uri still refers to it, close the old LSP document, allocate a unique new revision and reopen under the new URI.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.07 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Retire interpreter-specific state before replacing the client.

**BEFORE — original neighboring source:**

```python
        self.document_version = next(self._document_versions)
        self.open_document()

    def set_client(self, client):
        """Reconnect this document when the selected Ruff interpreter changes."""
        try:
            self.client.server_ready.disconnect(self.open_document)
            self.client.server_stopped.disconnect(self._on_server_stopped)
            self.client.diagnostics_published.disconnect(self._on_diagnostics_published)
        except TypeError:
            pass
        self.client = client
        self._opened = False
        client.server_ready.connect(self.open_document)
        client.server_stopped.connect(self._on_server_stopped)
        client.diagnostics_published.connect(self._on_diagnostics_published)
        if client.is_ready:
            self.open_document()
        
    def open_document(self):
```

**Exact OLD block:**

```python
    def set_client(self, client):
        """Reconnect this document when the selected Ruff interpreter changes."""
        try:
            self.client.server_ready.disconnect(self.open_document)
            self.client.server_stopped.disconnect(self._on_server_stopped)
            self.client.diagnostics_published.disconnect(self._on_diagnostics_published)
        except TypeError:
            pass
        self.client = client
        self._opened = False
        client.server_ready.connect(self.open_document)
        client.server_stopped.connect(self._on_server_stopped)
        client.diagnostics_published.connect(self._on_diagnostics_published)
        if client.is_ready:
            self.open_document()
```

**Code to REPLACE WITH:**

```python
    def set_client(self, client):
        """Reconnect this document when the selected Ruff interpreter changes."""
        try:
            self.client.server_ready.disconnect(self.open_document)
            self.client.server_stopped.disconnect(self._on_server_stopped)
            self.client.diagnostics_published.disconnect(self._on_diagnostics_published)
        except TypeError:
            pass
        self._retire_display()
        self.client = client
        self._opened = False
        client.server_ready.connect(self.open_document)
        client.server_stopped.connect(self._on_server_stopped)
        client.diagnostics_published.connect(self._on_diagnostics_published)
        if client.is_ready:
            self.open_document()
```

**AFTER — literal resulting section:**

```python
        self.document_version = next(self._document_versions)
        self.open_document()

    def set_client(self, client):
        """Reconnect this document when the selected Ruff interpreter changes."""
        try:
            self.client.server_ready.disconnect(self.open_document)
            self.client.server_stopped.disconnect(self._on_server_stopped)
            self.client.diagnostics_published.disconnect(self._on_diagnostics_published)
        except TypeError:
            pass
        self._retire_display()
        self.client = client
        self._opened = False
        client.server_ready.connect(self.open_document)
        client.server_stopped.connect(self._on_server_stopped)
        client.diagnostics_published.connect(self._on_diagnostics_published)
        if client.is_ready:
            self.open_document()
        
    def open_document(self):
```

#### Code walkthrough

Old signal connections are disconnected first. Retirement stops the queued debounce send and invalidates open action menus before the new client is assigned. New server readiness reopens the current source.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.08 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Handle programmatic loads even when textChanged was blocked.

**BEFORE — original neighboring source:**

```python
        )
        self._opened = True
        
    def sync_from_editor(self):
        """Syncronize editor text after programmatic loading with blocked signals."""
        if self._closed:
            return
            
        # setTextSafely() blocks editor.textChanged while loading a disk file.
        # Therefore this method manually creates a new LSP document version for the newly loaded source text.
        self.document_version += 1
        
        if not self._opened:
            # Ruff may still be starting. If it is ready, this sends didOpen with the current loaded text.
            # If it is not ready yet, the existing server_ready -> open_document signal connection will do so later.
            self.open_document()
            return
        
        if not self.client.is_ready:
            return
            
        # The Ruff server already knows this document, but perbiously recieved the empty editor text during 
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    def _on_text_changed(self):
```

**Exact OLD block:**

```python
    def sync_from_editor(self):
        """Syncronize editor text after programmatic loading with blocked signals."""
        if self._closed:
            return
            
        # setTextSafely() blocks editor.textChanged while loading a disk file.
        # Therefore this method manually creates a new LSP document version for the newly loaded source text.
        self.document_version += 1
        
        if not self._opened:
            # Ruff may still be starting. If it is ready, this sends didOpen with the current loaded text.
            # If it is not ready yet, the existing server_ready -> open_document signal connection will do so later.
            self.open_document()
            return
        
        if not self.client.is_ready:
            return
            
        # The Ruff server already knows this document, but perbiously recieved the empty editor text during 
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
```

**Code to REPLACE WITH:**

```python
    def sync_from_editor(self):
        """Syncronize editor text after programmatic loading with blocked signals."""
        if self._closed:
            return
            
        self._retire_display()
        # setTextSafely() blocks editor.textChanged while loading a disk file.
        # Therefore this method manually creates a new LSP document version for the newly loaded source text.
        self.document_version = next(self._document_versions)
        
        if not self._opened:
            # Ruff may still be starting. If it is ready, this sends didOpen with the current loaded text.
            # If it is not ready yet, the existing server_ready -> open_document signal connection will do so later.
            self.open_document()
            return
        
        if not self.client.is_ready:
            return
            
        # The Ruff server already knows this document, but perbiously recieved the empty editor text during 
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
```

**AFTER — literal resulting section:**

```python
        )
        self._opened = True
        
    def sync_from_editor(self):
        """Syncronize editor text after programmatic loading with blocked signals."""
        if self._closed:
            return
            
        self._retire_display()
        # setTextSafely() blocks editor.textChanged while loading a disk file.
        # Therefore this method manually creates a new LSP document version for the newly loaded source text.
        self.document_version = next(self._document_versions)
        
        if not self._opened:
            # Ruff may still be starting. If it is ready, this sends didOpen with the current loaded text.
            # If it is not ready yet, the existing server_ready -> open_document signal connection will do so later.
            self.open_document()
            return
        
        if not self.client.is_ready:
            return
            
        # The Ruff server already knows this document, but perbiously recieved the empty editor text during 
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    def _on_text_changed(self):
```

#### Code walkthrough

Source replacement is not an ordinary pending edit. Clear previous-file paint, allocate a new version and synchronize the replacement source through the existing open/change logic.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.09 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Invalidate interactions once per pending typing burst.

**BEFORE — original neighboring source:**

```python
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    def _on_text_changed(self):
        """Advance document version and schedule one debounced didChange."""
        self._clear_problem_rows()
        if self._closed:
            return
        
        # Each text state must have a stricly newer version that the last.
        self.document_version += 1
        
        # Normally MainWindow starts Ruff before editors are made. This fallback
        # makes the controller safe if a tab is created during server startup.
        if not self._opened:
            self.open_document()
        
        if self._opened:
            # Calling start() again on s single-shot timer resets its countdown.
            # One change is sent only after typing has been idle for 180 ms.
            self.change_timer.start()

    def _send_change(self):
```

**Exact OLD block:**

```python
    def _on_text_changed(self):
        """Advance document version and schedule one debounced didChange."""
        self._clear_problem_rows()
        if self._closed:
            return
        
        # Each text state must have a stricly newer version that the last.
        self.document_version += 1
        
        # Normally MainWindow starts Ruff before editors are made. This fallback
        # makes the controller safe if a tab is created during server startup.
        if not self._opened:
            self.open_document()
        
        if self._opened:
            # Calling start() again on s single-shot timer resets its countdown.
            # One change is sent only after typing has been idle for 180 ms.
            self.change_timer.start()
```

**Code to REPLACE WITH:**

```python
    def _on_text_changed(self):
        """Advance the source revision while retaining only visual pending ranges.

        On the first edit of a pending burst, remove stale hover/action metadata
        and Problems rows. Scintilla retains and adjusts existing indicator
        ranges as text changes. No full-buffer copy occurs on the normal open
        path; the existing single-shot timer sends after typing becomes quiet.
        """
        if self._closed:
            return
        if not self._pending_diagnostics:
            self._pending_diagnostics = True
            self.view.by_line.clear()
            QToolTip.hideText()
            self._clear_problem_rows()
        self.document_version = next(self._document_versions)
        if not self._opened:
            self.open_document()
        if self._opened:
            self.change_timer.start()
```

**AFTER — literal resulting section:**

```python
        # PythonEditor construction. Replace it immediately with the actual source read from disk.
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    def _on_text_changed(self):
        """Advance the source revision while retaining only visual pending ranges.

        On the first edit of a pending burst, remove stale hover/action metadata
        and Problems rows. Scintilla retains and adjusts existing indicator
        ranges as text changes. No full-buffer copy occurs on the normal open
        path; the existing single-shot timer sends after typing becomes quiet.
        """
        if self._closed:
            return
        if not self._pending_diagnostics:
            self._pending_diagnostics = True
            self.view.by_line.clear()
            QToolTip.hideText()
            self._clear_problem_rows()
        self.document_version = next(self._document_versions)
        if not self._opened:
            self.open_document()
        if self._opened:
            self.change_timer.start()

    def _send_change(self):
```

#### Code walkthrough

If you later add Topic 34 timing decorators, keep them above the method; none are required here. by_line is Python metadata, not Scintilla paint. clear() would erase paint and reintroduce flicker; clearing only by_line disables old hover/menu ranges. Each edit still obtains a new version, including Undo/Redo. The rare unopened fallback may copy text for didOpen; normal open typing does not.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.10 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Validate negotiated-coordinate round trips.

**BEFORE — original neighboring source:**

```python
            self.document_version,
        )

    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Convert a negotiated LSP column on one current editor line.

        Do not use lineLength here: it counts bytes, while indicator range
        APIs accept character indices. Full-document copying is unnecessary.
        """
        if line < 0 or line >= self.editor.lines():
            return 0
        text = self.editor.text(line).rstrip("\r\n")
        return lsp_to_character(text, column, self.client.position_encoding)

    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
```

**Exact OLD block:**

```python
    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Convert a negotiated LSP column on one current editor line.

        Do not use lineLength here: it counts bytes, while indicator range
        APIs accept character indices. Full-document copying is unnecessary.
        """
        if line < 0 or line >= self.editor.lines():
            return 0
        text = self.editor.text(line).rstrip("\r\n")
        return lsp_to_character(text, column, self.client.position_encoding)
```

**Code to REPLACE WITH:**

```python
    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Convert one current line and reject clamped or split-character offsets.

        The shared converter remains available to other features. This stricter
        diagnostic boundary verifies a round trip so malformed provider data
        cannot be silently painted over a neighboring character.
        """
        if type(line) is not int or not 0 <= line < self.editor.lines():
            raise ValueError("Diagnostic line is outside the document")
        text = self.editor.text(line).rstrip("\r\n")
        encoding = self.client.position_encoding
        character = lsp_to_character(text, column, encoding)
        prefix = text[:character]
        units = {"utf-8": lambda: len(prefix.encode("utf-8")),
                 "utf-16": lambda: len(prefix.encode("utf-16-le")) // 2,
                 "utf-32": lambda: len(prefix)}[encoding]()
        if units != column:
            raise ValueError("Diagnostic column exceeds a line or splits a character")
        return character
```

**AFTER — literal resulting section:**

```python
            self.document_version,
        )

    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Convert one current line and reject clamped or split-character offsets.

        The shared converter remains available to other features. This stricter
        diagnostic boundary verifies a round trip so malformed provider data
        cannot be silently painted over a neighboring character.
        """
        if type(line) is not int or not 0 <= line < self.editor.lines():
            raise ValueError("Diagnostic line is outside the document")
        text = self.editor.text(line).rstrip("\r\n")
        encoding = self.client.position_encoding
        character = lsp_to_character(text, column, encoding)
        prefix = text[:character]
        units = {"utf-8": lambda: len(prefix.encode("utf-8")),
                 "utf-16": lambda: len(prefix.encode("utf-16-le")) // 2,
                 "utf-32": lambda: len(prefix)}[encoding]()
        if units != column:
            raise ValueError("Diagnostic column exceeds a line or splits a character")
        return character

    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
```

#### Code walkthrough

Topic 52’s shared converter intentionally clamps some positions. This diagnostic boundary verifies that converting the resulting character prefix back to negotiated units reproduces the original number. A mismatch rejects the whole publication. Only the referenced line is copied, not the document.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.11 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Validate every row before replacing a successful snapshot.

**BEFORE — original neighboring source:**

```python
        # MainWindow owns the cat/XP state; the controller only reports data.
        self.diagnostics_changed.emit(self.editor, diagnostics)

    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
        """Convert one LSP diagnostic, including negotiated column units."""
        raw_range = raw.get("range") or {}
        start = raw_range.get("start") or {}
        end = raw_range.get("end") or start
        start_line = max(0, int(start.get("line", 0)))
        last_line = max(0, self.editor.lines() - 1)
        start_line = min(start_line, last_line)
        end_line = min(last_line, max(start_line, int(end.get("line", start_line))))

        severity_by_number = {
            1: RuffSeverity.ERROR,
            2: RuffSeverity.WARNING,
            3: RuffSeverity.INFO,
            4: RuffSeverity.INFO,
        }
        code = raw.get("code", "Ruff")
        if not isinstance(code, str):
            code = str(code)

        return RuffDiagnostic(
            code=code,
            message=str(raw.get("message", "Ruff diagnostic")),
            severity=severity_by_number.get(raw.get("severity"), RuffSeverity.WARNING),
            start=RuffPosition(
                start_line,
                self._lsp_column_to_character(start_line, start.get("character", 0)),
            ),
            end=RuffPosition(
                end_line,
                self._lsp_column_to_character(end_line, end.get("character", 0)),
            ),
            revision=self.document_version,
            raw=raw,
        )

    def hover(self, position) -> bool:
```

**Exact OLD block:**

```python
    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
        """Convert one LSP diagnostic, including negotiated column units."""
        raw_range = raw.get("range") or {}
        start = raw_range.get("start") or {}
        end = raw_range.get("end") or start
        start_line = max(0, int(start.get("line", 0)))
        last_line = max(0, self.editor.lines() - 1)
        start_line = min(start_line, last_line)
        end_line = min(last_line, max(start_line, int(end.get("line", start_line))))

        severity_by_number = {
            1: RuffSeverity.ERROR,
            2: RuffSeverity.WARNING,
            3: RuffSeverity.INFO,
            4: RuffSeverity.INFO,
        }
        code = raw.get("code", "Ruff")
        if not isinstance(code, str):
            code = str(code)

        return RuffDiagnostic(
            code=code,
            message=str(raw.get("message", "Ruff diagnostic")),
            severity=severity_by_number.get(raw.get("severity"), RuffSeverity.WARNING),
            start=RuffPosition(
                start_line,
                self._lsp_column_to_character(start_line, start.get("character", 0)),
            ),
            end=RuffPosition(
                end_line,
                self._lsp_column_to_character(end_line, end.get("character", 0)),
            ),
            revision=self.document_version,
            raw=raw,
        )
```

**Code to REPLACE WITH:**

```python
    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
        """Validate one complete diagnostic against current source coordinates.

        Required nested ranges and message text are checked before constructing
        the display object. Endpoints use the negotiated encoding. Raw protocol
        data is preserved so Topic 04 can request the matching Ruff code action.
        """
        if not isinstance(raw, dict) or not isinstance(raw.get("message"), str):
            raise ValueError("Invalid diagnostic object/message")
        span = raw.get("range")
        if not isinstance(span, dict):
            raise ValueError("Invalid diagnostic range")
        points = []
        for name in ("start", "end"):
            point = span.get(name)
            if not isinstance(point, dict):
                raise ValueError("Invalid diagnostic endpoint")
            line, column = point.get("line"), point.get("character")
            points.append(RuffPosition(line, self._lsp_column_to_character(line, column)))
        start, end = points
        if (end.line, end.column) < (start.line, start.column):
            raise ValueError("Reversed diagnostic range")
        severity = raw.get("severity", 2)
        if type(severity) is not int or severity not in (1, 2, 3, 4):
            raise ValueError("Invalid diagnostic severity")
        return RuffDiagnostic(
            code=str(raw.get("code", "Ruff")), message=raw["message"],
            severity={1: RuffSeverity.ERROR, 2: RuffSeverity.WARNING,
                      3: RuffSeverity.INFO, 4: RuffSeverity.INFO}[severity],
            start=start, end=end, revision=self.document_version, raw=raw,
        )
```

**AFTER — literal resulting section:**

```python
        # MainWindow owns the cat/XP state; the controller only reports data.
        self.diagnostics_changed.emit(self.editor, diagnostics)

    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
        """Validate one complete diagnostic against current source coordinates.

        Required nested ranges and message text are checked before constructing
        the display object. Endpoints use the negotiated encoding. Raw protocol
        data is preserved so Topic 04 can request the matching Ruff code action.
        """
        if not isinstance(raw, dict) or not isinstance(raw.get("message"), str):
            raise ValueError("Invalid diagnostic object/message")
        span = raw.get("range")
        if not isinstance(span, dict):
            raise ValueError("Invalid diagnostic range")
        points = []
        for name in ("start", "end"):
            point = span.get(name)
            if not isinstance(point, dict):
                raise ValueError("Invalid diagnostic endpoint")
            line, column = point.get("line"), point.get("character")
            points.append(RuffPosition(line, self._lsp_column_to_character(line, column)))
        start, end = points
        if (end.line, end.column) < (start.line, start.column):
            raise ValueError("Reversed diagnostic range")
        severity = raw.get("severity", 2)
        if type(severity) is not int or severity not in (1, 2, 3, 4):
            raise ValueError("Invalid diagnostic severity")
        return RuffDiagnostic(
            code=str(raw.get("code", "Ruff")), message=raw["message"],
            severity={1: RuffSeverity.ERROR, 2: RuffSeverity.WARNING,
                      3: RuffSeverity.INFO, 4: RuffSeverity.INFO}[severity],
            start=start, end=end, revision=self.document_version, raw=raw,
        )

    def hover(self, position) -> bool:
```

#### Code walkthrough

Do not supply a fabricated empty range when fields are absent. The method raises on malformed shapes, reversed ranges or invalid severities. It preserves raw so exact protocol coordinates remain available to code actions.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.12 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Accept exact versions before either clearing or painting.

**BEFORE — original neighboring source:**

```python
            raise ValueError("Diagnostic column exceeds a line or splits a character")
        return character

    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Render only current diagnostics belonging to this document."""
        if self._closed or uri != self.uri:
            return
        if version is not None and version != self.document_version:
            return

        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self.view.render(diagnostics)
        # MainWindow owns the cat/XP state; the controller only reports data.
        self.diagnostics_changed.emit(self.editor, diagnostics)

    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
```

**Exact OLD block:**

```python
    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Render only current diagnostics belonging to this document."""
        if self._closed or uri != self.uri:
            return
        if version is not None and version != self.document_version:
            return

        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self.view.render(diagnostics)
        # MainWindow owns the cat/XP state; the controller only reports data.
        self.diagnostics_changed.emit(self.editor, diagnostics)
```

**Code to REPLACE WITH:**

```python
    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Replace Ruff paint only for a complete current successful snapshot.

        Empty lists are meaningful successes and clear old ranges. Unversioned,
        stale, malformed or stopped-session data cannot clear pending paint.
        Validation finishes before the first visual or Problems mutation.
        """
        if (self._closed or not self._opened or not self.client.is_ready or uri != self.uri
                or type(version) is not int or version != self.document_version):
            return
        if not isinstance(raw_diagnostics, list):
            self.client.server_error.emit("Ruff diagnostics must be a list.")
            return
        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError, UnicodeError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self._pending_diagnostics = False
        self.view.render(diagnostics)
        self.diagnostics_changed.emit(self.editor, diagnostics)
```

**AFTER — literal resulting section:**

```python
            raise ValueError("Diagnostic column exceeds a line or splits a character")
        return character

    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Replace Ruff paint only for a complete current successful snapshot.

        Empty lists are meaningful successes and clear old ranges. Unversioned,
        stale, malformed or stopped-session data cannot clear pending paint.
        Validation finishes before the first visual or Problems mutation.
        """
        if (self._closed or not self._opened or not self.client.is_ready or uri != self.uri
                or type(version) is not int or version != self.document_version):
            return
        if not isinstance(raw_diagnostics, list):
            self.client.server_error.emit("Ruff diagnostics must be a list.")
            return
        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError, UnicodeError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self._pending_diagnostics = False
        self.view.render(diagnostics)
        self.diagnostics_changed.emit(self.editor, diagnostics)

    def _to_diagnostic(self, raw: dict) -> RuffDiagnostic:
```

#### Code walkthrough

The version comparison precedes list conversion and render, so an old empty publication cannot erase a current squiggle. An actual current [] still calls render([]) and emits a successful empty snapshot. Only that successful publication can drive downstream clean-result behavior.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.13 — REPLACE in `ruff_implementation/ruff_lsp_controller.py`

Guard hover independently of retained paint.

**BEFORE — original neighboring source:**

```python
        )

    def hover(self, position) -> bool:
        """Show a short diagnostic tooltip for the current line, if any."""
        # SCI_POSITIONFROMPOINT (2022) returns a Scintilla byte position at the
        # mouse coordinate. -1 means the pointer is outside text content.
```

**Exact OLD block:**

```python
        """Show a short diagnostic tooltip for the current line, if any."""
```

**Code to REPLACE WITH:**

```python
        """Show current Ruff hover text; retained pending paint is noninteractive."""
        if self._closed or self._pending_diagnostics or not self._opened:
            QToolTip.hideText()
            return False
```

**AFTER — literal resulting section:**

```python
        )

    def hover(self, position) -> bool:
        """Show current Ruff hover text; retained pending paint is noninteractive."""
        if self._closed or self._pending_diagnostics or not self._opened:
            QToolTip.hideText()
            return False
        # SCI_POSITIONFROMPOINT (2022) returns a Scintilla byte position at the
        # mouse coordinate. -1 means the pointer is outside text content.
```

#### Code walkthrough

The guard also hides an already-visible tooltip. Topic 04 filters code-action ranges by current revision and reads by_line, which is empty during pending analysis.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.14 — REPLACE in `ruff_implementation/ruff_diagnostics_view.py`

Clear owned indicator byte ranges correctly.

**BEFORE — original neighboring source:**

```python
            self.editor.setMarkerForegroundColor(QColor(color), marker)
            self.editor.setMarkerBackgroundColor(QColor(color), marker)
    
    def clear(self):
        """Remoce only Ruff visual state across the current document."""
        lines = self.editor.lines()
        if lines:
            end = self.editor.lineLength(lines - 1)
            for indicator in (self.ERROR_INDICATOR, self.WARNING_INDICATOR, self.INFO_INDICATOR, self.FIX_INDICATOR):
                self.editor.clearIndicatorRange(0, 0, lines - 1, end, indicator)
                
        for marker in (self.ERROR_MARKER, self.WARNING_MARKER, self.INFO_MARKER, self.FIX_MARKER):
            self.editor.markerDeleteAll(marker)
        self.by_line = {}
    
    def render(self, diagnostics: list[RuffDiagnostic]):
```

**Exact OLD block:**

```python
    def clear(self):
        """Remoce only Ruff visual state across the current document."""
        lines = self.editor.lines()
        if lines:
            end = self.editor.lineLength(lines - 1)
            for indicator in (self.ERROR_INDICATOR, self.WARNING_INDICATOR, self.INFO_INDICATOR, self.FIX_INDICATOR):
                self.editor.clearIndicatorRange(0, 0, lines - 1, end, indicator)
                
        for marker in (self.ERROR_MARKER, self.WARNING_MARKER, self.INFO_MARKER, self.FIX_MARKER):
            self.editor.markerDeleteAll(marker)
        self.by_line = {}
```

**Code to REPLACE WITH:**

```python
    def clear(self):
        """Remove only Ruff-owned indicators, markers and interaction metadata.

        Raw Scintilla indicator operations use byte offsets and byte lengths.
        editor.length() therefore matches SCI_INDICATORCLEARRANGE even when the
        last line contains multibyte characters. Other providers keep their IDs.
        """
        for indicator in (self.ERROR_INDICATOR, self.WARNING_INDICATOR,
                          self.INFO_INDICATOR, self.FIX_INDICATOR):
            self.editor.SendScintilla(self.editor.SCI_SETINDICATORCURRENT, indicator)
            self.editor.SendScintilla(self.editor.SCI_INDICATORCLEARRANGE, 0, self.editor.length())
        for marker in (self.ERROR_MARKER, self.WARNING_MARKER, self.INFO_MARKER, self.FIX_MARKER):
            self.editor.markerDeleteAll(marker)
        self.by_line.clear()
```

**AFTER — literal resulting section:**

```python
            self.editor.setMarkerForegroundColor(QColor(color), marker)
            self.editor.setMarkerBackgroundColor(QColor(color), marker)
    
    def clear(self):
        """Remove only Ruff-owned indicators, markers and interaction metadata.

        Raw Scintilla indicator operations use byte offsets and byte lengths.
        editor.length() therefore matches SCI_INDICATORCLEARRANGE even when the
        last line contains multibyte characters. Other providers keep their IDs.
        """
        for indicator in (self.ERROR_INDICATOR, self.WARNING_INDICATOR,
                          self.INFO_INDICATOR, self.FIX_INDICATOR):
            self.editor.SendScintilla(self.editor.SCI_SETINDICATORCURRENT, indicator)
            self.editor.SendScintilla(self.editor.SCI_INDICATORCLEARRANGE, 0, self.editor.length())
        for marker in (self.ERROR_MARKER, self.WARNING_MARKER, self.INFO_MARKER, self.FIX_MARKER):
            self.editor.markerDeleteAll(marker)
        self.by_line.clear()
    
    def render(self, diagnostics: list[RuffDiagnostic]):
```

#### Code walkthrough

The prior implementation passed lineLength, a byte count, into a line/character API. Raw byte clearing avoids that unit mismatch and handles the empty buffer as a zero-length clear. Marker IDs remain independent of indicators.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.15 — REPLACE in `ruff_implementation/ruff_diagnostics_view.py`

Use character length for the one-character zero-range fallback.

**BEFORE — original neighboring source:**

```python
            end_line = max(diagnostic.end.line, diagnostic.start.line)
            end_column = diagnostic.end.column
            if end_line == diagnostic.start.line and end_column <= diagnostic.start.column:
                end_column = min(diagnostic.start.column + 1, self.editor.lineLength(diagnostic.start.line))
            indicator = {RuffSeverity.ERROR: self.ERROR_INDICATOR, RuffSeverity.WARNING: self.WARNING_INDICATOR, RuffSeverity.INFO: self.INFO_INDICATOR}[diagnostic.severity]
            marker = {RuffSeverity.ERROR: self.ERROR_MARKER, RuffSeverity.WARNING: self.WARNING_MARKER, RuffSeverity.INFO: self.INFO_MARKER}[diagnostic.severity]
```

**Exact OLD block:**

```python
                end_column = min(diagnostic.start.column + 1, self.editor.lineLength(diagnostic.start.line))
```

**Code to REPLACE WITH:**

```python
                line_text = self.editor.text(diagnostic.start.line).rstrip("\r\n")
                end_column = min(diagnostic.start.column + 1, len(line_text))
```

**AFTER — literal resulting section:**

```python
            end_line = max(diagnostic.end.line, diagnostic.start.line)
            end_column = diagnostic.end.column
            if end_line == diagnostic.start.line and end_column <= diagnostic.start.column:
                line_text = self.editor.text(diagnostic.start.line).rstrip("\r\n")
                end_column = min(diagnostic.start.column + 1, len(line_text))
            indicator = {RuffSeverity.ERROR: self.ERROR_INDICATOR, RuffSeverity.WARNING: self.WARNING_INDICATOR, RuffSeverity.INFO: self.INFO_INDICATOR}[diagnostic.severity]
            marker = {RuffSeverity.ERROR: self.ERROR_MARKER, RuffSeverity.WARNING: self.WARNING_MARKER, RuffSeverity.INFO: self.INFO_MARKER}[diagnostic.severity]
```

#### Code walkthrough

fillIndicatorRange receives character columns. len of the actual line gives the appropriate limit. At end-of-line there may be no visible character to underline; the gutter marker and Problems row still communicate the diagnostic.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 48.16 — CREATE `tests/test_pending_diagnostics.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create tests against actual production method bodies without native Qt dependencies.

**Code to ADD / AFTER — complete new file:**

```python
"""Exercise actual controller/view method bodies without importing native Qt.

The AST loader retains the production methods and removes timing decorators.
These tests cover state transitions, not Qt signal delivery or native rendering.
"""
import ast
import unittest
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from code_intelligence.lsp_coordinates import lsp_to_character
from ruff_implementation.ruff_diagnostics_model import RuffDiagnostic, RuffPosition, RuffSeverity

ROOT = Path(__file__).resolve().parents[1]


def load_methods(path, class_name, methods):
    """Compile selected real methods into a dependency-light test class."""
    tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
    original = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    body = [node for node in original.body if isinstance(node, ast.FunctionDef) and node.name in methods]
    for node in body:
        node.decorator_list = []
    container = ast.ClassDef(name='Subject', bases=[], keywords=[], body=body, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[container], type_ignores=[]))
    namespace = {'QToolTip': SimpleNamespace(hideText=lambda: None),
                 'lsp_to_character': lsp_to_character, 'RuffDiagnostic': RuffDiagnostic,
                 'RuffPosition': RuffPosition, 'RuffSeverity': RuffSeverity}
    exec(compile(module, str(ROOT / path), 'exec'), namespace)
    return namespace['Subject']


Controller = load_methods('ruff_implementation/ruff_lsp_controller.py', 'RuffLspController',
    {'_on_text_changed', '_on_diagnostics_published', '_retire_display',
     '_on_server_stopped', '_lsp_column_to_character', '_to_diagnostic'})
View = load_methods('ruff_implementation/ruff_diagnostics_view.py', 'RuffDiagnosticView', {'clear'})


class PendingTests(unittest.TestCase):
    """Prove invalidation and successful-empty publication are different events."""

    def setUp(self):
        """Build observable collaborators around the real methods under test."""
        self.log = []
        c = self.c = Controller()
        c._closed, c._opened, c._pending_diagnostics = False, True, False
        c._action_generation, c.document_version, c.uri = 0, 10, 'file:///x.py'
        c._document_versions = count(11)
        c.editor = SimpleNamespace(lines=lambda: 1, text=lambda line: 'ä😀 error')
        c.client = SimpleNamespace(is_ready=True, position_encoding='utf-16',
                                  server_error=SimpleNamespace(emit=lambda message: self.log.append('error')))
        c.view = SimpleNamespace(by_line={0: ['old']}, render=lambda rows: self.log.append(('render', rows)))
        c.view.clear = lambda: (c.view.by_line.clear(), self.log.append('clear'))
        c._clear_problem_rows = lambda: self.log.append('rows')
        c.change_timer = SimpleNamespace(start=lambda: self.log.append('start'), stop=lambda: self.log.append('stop'))
        c.diagnostics_changed = SimpleNamespace(emit=lambda editor, rows: self.log.append(('publish', rows)))

    def test_pending_burst_retains_paint_and_invalidates_rows_once(self):
        self.c._on_text_changed()
        self.c._on_text_changed()
        self.assertEqual(self.c.view.by_line, {})
        self.assertEqual(self.log.count('rows'), 1)
        self.assertEqual(self.log.count('start'), 2)
        self.assertNotIn('clear', self.log)
        self.assertFalse(any(isinstance(item, tuple) for item in self.log))
        self.assertEqual(self.c.document_version, 12)

    def test_only_current_successful_empty_clears(self):
        self.c._pending_diagnostics = True
        for version in (9, None, True):
            self.c._on_diagnostics_published(self.c.uri, [], version)
        self.assertEqual(self.log, [])
        self.c._on_diagnostics_published(self.c.uri, [], 10)
        self.assertEqual(self.log, [('render', []), ('publish', [])])
        self.assertFalse(self.c._pending_diagnostics)

    def test_malformed_later_row_does_not_replace_snapshot(self):
        valid = {'message': 'unknown', 'range': {'start': {'line': 0, 'character': 4},
                                                'end': {'line': 0, 'character': 9}}}
        self.c._pending_diagnostics = True
        self.c._on_diagnostics_published(self.c.uri, [valid, {'message': 'bad', 'range': None}], 10)
        self.assertEqual(self.log, ['error'])
        self.assertTrue(self.c._pending_diagnostics)

    def test_server_stop_retires_without_success_publication(self):
        self.c._on_server_stopped()
        self.assertFalse(self.c._opened)
        self.assertEqual(self.c._action_generation, 1)
        self.assertEqual(self.log, ['stop', 'clear', 'rows'])

    def test_utf16_and_utf8_boundaries(self):
        self.assertEqual(self.c._lsp_column_to_character(0, 4), 3)
        with self.assertRaises(ValueError):
            self.c._lsp_column_to_character(0, 2)
        self.c.client.position_encoding = 'utf-8'
        self.assertEqual(self.c._lsp_column_to_character(0, 7), 3)
        with self.assertRaises(ValueError):
            self.c._lsp_column_to_character(0, 4)

    def test_clear_uses_byte_length_and_only_owned_ids(self):
        calls, markers = [], []
        view = View()
        view.by_line = {0: ['old']}
        for name, value in [('ERROR', 20), ('WARNING', 21), ('INFO', 22), ('FIX', 23)]:
            setattr(view, name + '_INDICATOR', value)
            setattr(view, name + '_MARKER', value)
        view.editor = SimpleNamespace(SCI_SETINDICATORCURRENT=2500, SCI_INDICATORCLEARRANGE=2505,
            length=lambda: 17, SendScintilla=lambda *args: calls.append(args), markerDeleteAll=markers.append)
        view.clear()
        self.assertEqual([call[1] for call in calls if call[0] == 2500], [20, 21, 22, 23])
        self.assertEqual([call for call in calls if call[0] == 2505], [(2505, 0, 17)] * 4)
        self.assertEqual(view.by_line, {})
        self.assertEqual(markers, [20, 21, 22, 23])


if __name__ == '__main__':
    unittest.main()
```


#### Code walkthrough

load_methods parses the edited source, selects named methods and removes only timing decorators before compiling a test class. The algorithms under test are the production bodies, not rewritten copies. Collaborators record render, publish, timer and retirement calls. Tests verify event ordering and coordinate units; they do not replace a native Qt integration test.

**Verify:** `python -m py_compile tests/test_pending_diagnostics.py` checks syntax. The behavioral suite below exercises the relevant contracts.

## Expected behavior, verification and debugging

```shell
python -m unittest discover -s tests -p test_pending_diagnostics.py -v
python -m py_compile ruff_implementation/ruff_lsp_controller.py ruff_implementation/ruff_diagnostics_view.py
```

**Performed:** all fifteen exact edits matched once and resulting Python parsed. Six method-level regression tests passed, covering pending bursts, stale/current empty results, malformed later rows, stopped sessions, UTF-8/UTF-16 boundaries and provider-specific byte clearing. The tests execute real selected method bodies with doubles. They do not exercise QObject construction, actual signals, native Scintilla movement or live server version support.

### Native acceptance sequence

1. Produce a Ruff diagnostic and wait for its underline. Type on another line. During debounce, the old decoration should remain while the old hover and context fix are unavailable.
2. Correct the error. The decoration disappears only after a current successful result. Deleting the decorated text can also naturally remove its range through Scintilla editing.
3. Keep a type/spelling issue in the same document. A clean Ruff publication must not clear indicators 24–26 or 28, nor the other provider's Problems rows.
4. Add an emoji or umlaut on the final line. Correct diagnostics and verify no partial squiggle remains after clearing.
5. Save As, externally reload and change interpreter. Old identity paint should be retired immediately, then the appropriate providers repopulate current results.
6. Leave a quick-fix menu open through server restart. Topic 04's generation comparison must reject the old menu selection.
7. Close and reopen the same file while a previous request is in flight. Confirm its Ruff version is newly allocated, not reset to 1.

### Strict version policy

This chapter rejects unversioned pushed diagnostics. The client advertises versionSupport, but an actual server's behavior still needs checking. If its results omit version, do not silently assign the current editor version to them; that would fabricate freshness. Inspect the transport payload and use a version-correlated pull design if the installed server cannot satisfy this contract.

| Symptom | Boundary to inspect |
| --- | --- |
| Squiggles still blink on every edit | Search for an extra view.clear call in the edit path; only metadata should be invalidated there. |
| Old hover remains | Confirm QToolTip.hideText runs on first pending edit and hover checks _pending_diagnostics. |
| Nothing clears after correction | Compare received version to the current allocated document_version and confirm [] reaches render. |
| Malformed response removes rows | Conversion must finish before render/emit; infrastructure errors must not be converted to []. |
| Other providers disappear | Check indicator IDs and clear_collection('ruff', uri), not clear_document(uri). |
| Quick fix fails after this change | Its request, diagnostic and WorkspaceEdit must use the same Ruff document_version; do not invent a local/wire translation. |

## Practice exercises

### Beginner — distinguish events

Classify ordinary typing, a server crash and a current empty diagnostic snapshot. For each, decide whether paint is retained, retired or replaced with empty.

<details><summary>Hint</summary>Only a successful snapshot claims analysis completed.</details>
<details><summary>Solution</summary>Typing retains provisional paint and invalidates interactions. A crash retires session paint without a clean-result signal. A current [] clears paint and publishes success.</details>

### Intermediate — trace a two-edit burst

Start with a valid snapshot, then invoke _on_text_changed twice before the next publication. Predict row-clearing count, timer-start count and whether render runs.

<details><summary>Hint</summary>The pending flag changes on the first call.</details>
<details><summary>Solution</summary>Rows clear once, the timer starts twice, two revisions are allocated, and render does not run. The supplied regression test checks this sequence.</details>

### Challenge — validate a surrogate boundary

For `ä😀 error`, compare UTF-16 column 2 with column 4. Explain why only one maps exactly to a source boundary before error and why rounding would be unsafe.

<details><summary>Hint</summary>The emoji occupies two UTF-16 code units but one Python character.</details>
<details><summary>Solution</summary>Column 2 ends inside the emoji surrogate pair and fails the round trip. Column 4 equals the complete prefix `ä😀 ` and maps to character column 3. Rounding an invalid offset could underline unrelated text.</details>

## Knowledge check

Why is paint allowed to outlive an actionable diagnostic? Why does an empty list still need a version check? Why is the counter shared across controllers? Why does retirement avoid diagnostics_changed.emit(..., [])?

## Lesson checkpoint

**Taught:** provisional paint, interactive validity, unique versions, whole-snapshot validation and coordinate units. **Implemented:** complete proposed controller/view edits in an isolated copy. **Verified:** six method-level tests, syntax and exact anchors. **Learner practiced:** unconfirmed. **Still pending:** live Qt/server acceptance. Next: Topic 49 addresses Windows background Git console creation independently of lexer performance.

## Sources

- [MyCodeEditor baseline](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09).
- [Scintilla indicators and positions](https://www.scintilla.org/ScintillaDoc.html).
- [LSP diagnostic publication and document versions](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/).
