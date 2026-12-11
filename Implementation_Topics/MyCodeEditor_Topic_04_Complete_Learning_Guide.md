# CHAPTER 04: Ruff quick fixes through LSP code actions

## Goal, source baseline and acceptance milestone

Implement a quick-fix interaction that chooses the diagnostic under the pointer, requests its fixes from Ruff, rejects obsolete replies, validates every replacement and applies the selected action in one Undo group.

This guide follows the lesson structure of your attached Topic 37. It replaces the abbreviated Topic 04 previously supplied. The repository was inspected at commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`. The relevant quick-fix files have the same source as its parent `9e709f8f274d6d53a143c83161f7802740f99813`. Topic 52 changes other transport/controller sections and is compatible with the edits below. Topic 03 supplies the Problems foundation. Apply this replacement Topic 04 to the repository version before applying the previously abbreviated Topic 04. If you already applied that abbreviated version, reconcile the exact BEFORE sections before replacing methods.

**Acceptance milestone:** right-click either of two adjacent diagnostic ranges, choose a returned direct edit, and Undo the complete action once. Editing, Save As, tab closure, interpreter replacement or server restart while the request/menu is pending must prevent that action from changing obsolete source.

The supported action contract follows Topic 04 in your attached 63-topic file. A complete WorkspaceEdit for one current document can be applied. Command-only, unresolved, annotated and file-operation actions produce an explicit unsupported-action message. Workspace-wide fixes require a separate implementation contract.

## Repository alignment and implementation inventory

The repository already contains the feature's initial installation. PythonEditor.contextMenuEvent resolves the analysis owner for a split view, then delegates to RuffLspController.context_menu. That controller sends textDocument/codeAction through the existing client. WorkspaceEditApplier validates and executes selected direct edits. Reinstalling another controller or another event handler would duplicate behavior.

The new work improves this existing path. The current menu selects the highest-severity diagnostic anywhere on a line. The new menu checks the actual range. The current reply guard captures client identity, but an already open menu can outlive a process restart. The new action identity also tracks the server session. WorkspaceEditApplier checks the misspelled field changedAnnotations. This guide corrects it to changeAnnotations and validates nested dictionary shapes before accessing them.

| File | Operation and responsibility |
| --- | --- |
| ruff_implementation/workspace_edit.py | MODIFY three validation sections. Reuse existing coordinate conversion, ordering and Undo grouping. |
| ruff_implementation/ruff_lsp_controller.py | MODIFY action lifecycle state and replace the three action methods. Add identity helpers. |
| tests/test_quick_fix_edits.py | CREATE regression tests for the real edit applier. |
| python_editor/pythoneditor.py | KEEP the existing contextMenuEvent routing shown later. |
| ruff_implementation/ruff_lsp_client.py | KEEP existing request framing and callback delivery. Topic 52 supplies deadlines and asynchronous startup. |
| ruff_implementation/ruff_diagnostics_model.py | KEEP RuffDiagnostic and its raw payload. |

The new test file belongs in the existing tests directory at the repository root. Every required edit is included below. The classes already exist in their named modules.

## LESSON 04.01: Follow the complete event path

A right-click starts in the visible PythonEditor view. The mouse position belongs to that widget. The view may share its document with another editor whose Ruff controller owns synchronization. PythonEditor resolves that owner and passes both the event and clicked view to context_menu.

The controller asks the clicked view for a Scintilla byte position. The shared editor converts that position to a zero-based line/character-column pair. It selects a current diagnostic whose half-open range contains the pair. The diagnostic's original raw LSP range then goes into the code-action request.

The response callback builds a temporary menu at a copied global QPoint. After the user chooses an action, another identity check runs because menu.exec_ processes GUI events while the menu is open. Only then does apply_code_action pass the edit to WorkspaceEditApplier. The applier validates all edits before mutating the document.

### Small example: half-open ranges

```python
first = ((0, 2), (0, 6))
second = ((0, 6), (0, 9))
point = (0, 6)
assert not (first[0] <= point < first[1])
assert second[0] <= point < second[1]
```

Python compares tuples from left to right. Line numbers are compared first. Columns break ties when the lines are equal. The end is excluded, so adjacent ranges do not both own their shared boundary. A zero-width diagnostic is treated as a point at its start.

### Code walkthrough: precise hit testing

context_menu first rejects positions outside text. It inspects every group in by_line because a multiline diagnostic can start above the clicked line. Each candidate must match document_version. max chooses the most severe overlapping diagnostic using the existing RuffSeverity ordering. If no candidate matches, returning False lets PythonEditor continue its existing documentation/editor menu behavior.

This work happens on a deliberate right-click. It does not add scanning to ordinary typing. by_line stores diagnostic objects that already exist in the visual layer.

## LESSON 04.02: Capture identity across asynchronous work

A callback runs after its initiating method has returned. During that interval, the user can edit, rename, close or switch environments. The same document text may even remain unchanged while a language-server process restarts.

_action_identity returns four values. URI identifies the document, document_version identifies the source revision, the client object identifies the selected server client, and _action_generation identifies a process lifetime inside that client. _on_server_stopped increments the generation before any reopen.

_action_is_current requires the controller to remain open, the server to be ready and all four values to match. request_quick_fixes captures this identity before synchronization. Its callback checks it before exposing the reply. context_menu captures the same kind of identity and checks again after menu.exec_. The two checks protect different time intervals.

### Small example: a restart with unchanged text

```python
before = ('file:///example.py', 12, 'client-A', 3)
after_restart = ('file:///example.py', 12, 'client-A', 4)
assert before != after_restart
```

The URI, revision and client name in this teaching example all match. The generation makes the restart observable. Production code retains the client object itself.

### Method-by-method ownership

| Method | Inputs, return and lifecycle |
| --- | --- |
| _action_identity | Reads controller-owned fields and returns a tuple. It performs no I/O. |
| _action_is_current | Receives a captured tuple and returns a Boolean. It checks both identity and readiness. |
| request_quick_fixes | Receives a RuffDiagnostic and callback. It flushes current source, issues the request and forwards a current reply. |
| receive inside request_quick_fixes | Receives result/error from the JSON-RPC client. It accepts an action list or null and reports malformed response shapes. |
| context_menu | Receives a temporary Qt event and optional clicked view. It returns whether it handled the request. |
| receive inside context_menu | Builds and executes the temporary menu, validates the chosen action's identity and deletes the menu afterward. |
| apply_code_action | Validates the selected action shape, then delegates all edit validation and mutation. |

QPoint(event.globalPos()) copies the coordinates while the Qt event is alive. Retaining event itself in the asynchronous closure would retain a wrapper around a temporary object. menu.deleteLater runs in finally so dismissal, a stale identity or an early return all release the menu.

## LESSON 04.03: Keep protocol positions and editor positions consistent

The raw diagnostic range already uses the encoding negotiated by the client. Sending that range back to Ruff avoids converting display coordinates into the wrong units. Displayed character columns are used for local hit testing only.

When applying a returned TextEdit, WorkspaceEditApplier._position converts from the client's encoding into a character index on the requested line. It supports UTF-8, UTF-16 and UTF-32. It rejects negative positions, columns beyond the line and offsets that split an encoded character. positionFromLineIndex then obtains an absolute Scintilla byte position.

### Small example: an emoji changes the units

```python
prefix = 'ä😀 '
assert len(prefix) == 3
assert len(prefix.encode('utf-8')) == 7
assert len(prefix.encode('utf-16-le')) // 2 == 4
```

A replacement after this prefix begins at Python character column 3, UTF-8 byte column 7 or UTF-16 unit column 4. Treating the number 4 as a byte offset would land inside the emoji.

### Code walkthrough: validating the entire edit

WorkspaceEditApplier.apply first checks URI, revision, closed state and read-only state. It chooses the changes or documentChanges representation and rejects an ambiguous combination. The accepted collection must refer to the requested document. Resource operations and annotated edits are rejected by the existing direct-edit contract.

Every raw edit must contain a string newText and a dictionary range. Both endpoints pass through _position. Reversed endpoints fail. Validated edits become EditorTextEdit instances whose start and end are absolute UTF-8 byte positions. Sorting exposes overlaps and duplicate start positions. Only after every edit passes does beginUndoAction run.

Applying edits in reverse order preserves the earlier byte positions. For example, replacing a word at byte 100 can change the document length, but bytes before 100 retain their offsets. Applying a replacement at byte 10 first could invalidate the saved byte-100 position.

The finally block calls endUndoAction even if native editing raises unexpectedly. Undo grouping supplies one user-visible Undo operation. The validation guarantees that malformed input is rejected before mutation. It does not provide an automatic rollback for an unexpected native-widget failure during execution.

## Practice exercises

### Beginner — choose the correct diagnostic

Use the half-open range example above. Predict which diagnostic owns (0, 5), (0, 6) and (0, 9). Do not change production code. Success means explaining both the boundary and the out-of-range case.

<details><summary>Hint</summary>The start is included and the end is excluded.</details>
<details><summary>Solution</summary>(0, 5) belongs to the first range. (0, 6) belongs to the second. (0, 9) belongs to neither.</details>

### Intermediate — reject an entire malformed action

Create two edits for one buffer. Make the first valid and the second have range=None. Predict whether beginUndoAction is called. Success means verifying that the original source and Undo-group log remain unchanged.

<details><summary>Hint</summary>Follow the two phases in WorkspaceEditApplier.apply.</details>
<details><summary>Solution</summary>The second edit raises WorkspaceEditError while building the validated list. No selection or replacement has run and no Undo group has begun. The provided regression test covers this case.</details>

### Challenge — reason about the nested event loop

A fix menu is open. Ruff stops and restarts without a text change. Trace each identity component and explain why choosing the old menu item must do nothing. Success means identifying the check after menu.exec_.

<details><summary>Hint</summary>The client object can survive a child-process restart.</details>
<details><summary>Solution</summary>The controller's server-stopped handler increments _action_generation. URI and revision may match, but the captured tuple differs. The check immediately after menu.exec_ returns rejects the selection. The finally block still schedules the menu for deletion.</details>

## Step-by-step implementation

Complete the steps in order before launching the application. The pure validation changes come first, followed by controller state, action helpers, request handling, menu integration and tests. Replace each exact OLD block within the shown neighboring source.


### IMPLEMENTATION STEP 04.01 — Correct the annotation field name

**Operation:** REPLACE. **File:** `ruff_implementation/workspace_edit.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
        if editor.isReadOnly() or not isinstance(payload, dict):
            raise WorkspaceEditError("Document is read-only or edit is malformed")
        if payload.get("changedAnnotations"):
            raise WorkspaceEditError("Annotated edits require a separate approval UI")
```

**Exact OLD block:**

```python
        if payload.get("changedAnnotations"):
```

**Code to REPLACE WITH:**

```python
        if payload.get("changeAnnotations"):
```

**AFTER — literal resulting context:**

```python
        if editor.isReadOnly() or not isinstance(payload, dict):
            raise WorkspaceEditError("Document is read-only or edit is malformed")
        if payload.get("changeAnnotations"):
            raise WorkspaceEditError("Annotated edits require a separate approval UI")
```

**Code walkthrough:** The LSP spelling is changeAnnotations. The existing per-edit annotationId guard remains a second check. Both run before beginUndoAction, so an unsupported annotated action leaves the buffer unchanged.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/workspace_edit.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.02 — Validate document identity before reading fields

**Operation:** REPLACE. **File:** `ruff_implementation/workspace_edit.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
            if not isinstance(entry, dict) or "kind" in entry:
                raise WorkspaceEditError("File creation, rename and deletion are not supported")
            document = entry.get("textDocument", {})
            if document.get("uri") != uri or document.get("version") not in (None, version):
                raise WorkspaceEditError("Action refers to another document or revision")
```

**Exact OLD block:**

```python
            document = entry.get("textDocument", {})
            if document.get("uri") != uri or document.get("version") not in (None, version):
```

**Code to REPLACE WITH:**

```python
            document = entry.get("textDocument")
            if not isinstance(document, dict):
                raise WorkspaceEditError("Malformed textDocument identity")
            edit_version = document.get("version")
            if edit_version is not None and type(edit_version) is not int:
                raise WorkspaceEditError("Malformed textDocument version")
            if document.get("uri") != uri or edit_version not in (None, version):
```

**AFTER — literal resulting context:**

```python
            if not isinstance(entry, dict) or "kind" in entry:
                raise WorkspaceEditError("File creation, rename and deletion are not supported")
            document = entry.get("textDocument")
            if not isinstance(document, dict):
                raise WorkspaceEditError("Malformed textDocument identity")
            edit_version = document.get("version")
            if edit_version is not None and type(edit_version) is not int:
                raise WorkspaceEditError("Malformed textDocument version")
            if document.get("uri") != uri or edit_version not in (None, version):
                raise WorkspaceEditError("Action refers to another document or revision")
```

**Code walkthrough:** A server payload can contain null, an array or an invalid version. Explicit shape checks turn these into WorkspaceEditError, which the menu already knows how to display. type(value) is int rejects True even though bool is an int subclass.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/workspace_edit.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.03 — Validate range shape before coordinate conversion

**Operation:** REPLACE. **File:** `ruff_implementation/workspace_edit.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
            if not isinstance(raw, dict) or not isinstance(raw.get("newText"), str) or "annotationId" in raw:
                raise WorkspaceEditError("Malformed or annotated text edit")
            value = raw.get("range", {})
            start, end = self._position(value.get("start")), self._position(value.get("end"))
            if end < start:
```

**Exact OLD block:**

```python
            value = raw.get("range", {})
            start, end = self._position(value.get("start")), self._position(value.get("end"))
```

**Code to REPLACE WITH:**

```python
            value = raw.get("range")
            if not isinstance(value, dict):
                raise WorkspaceEditError("Malformed edit range")
            start = self._position(value.get("start"))
            end = self._position(value.get("end"))
```

**AFTER — literal resulting context:**

```python
            if not isinstance(raw, dict) or not isinstance(raw.get("newText"), str) or "annotationId" in raw:
                raise WorkspaceEditError("Malformed or annotated text edit")
            value = raw.get("range")
            if not isinstance(value, dict):
                raise WorkspaceEditError("Malformed edit range")
            start = self._position(value.get("start"))
            end = self._position(value.get("end"))
            if end < start:
```

**Code walkthrough:** The complete list is validated before any selection changes. A malformed second edit therefore cannot leave a successfully applied first edit behind.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/workspace_edit.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.04 — Track transport lifetimes for quick fixes

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
        # didOpen must be sent exactly once per URI/server lifecycle.
        self._opened = False
        self._closed = False
```

**Exact OLD block:**

```python
        self._closed = False
```

**Code to REPLACE WITH:**

```python
        self._closed = False
        self._action_generation = 0
```

**AFTER — literal resulting context:**

```python
        # didOpen must be sent exactly once per URI/server lifecycle.
        self._opened = False
        self._closed = False
        self._action_generation = 0
```

**Code walkthrough:** The same client object can restart its child process. A monotonically increasing generation distinguishes results or open menus created before a server stop.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.05 — Invalidate action identities when the server stops

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
        return Path(path).resolve().as_uri()

    def _on_server_stopped(self):
        self._opened = False
```

**Exact OLD block:**

```python
    def _on_server_stopped(self):
        self._opened = False
```

**Code to REPLACE WITH:**

```python
    def _on_server_stopped(self):
        self._action_generation += 1
        self._opened = False
```

**AFTER — literal resulting context:**

```python
        return Path(path).resolve().as_uri()

    def _on_server_stopped(self):
        self._action_generation += 1
        self._opened = False
```

**Code walkthrough:** Increment before reopening the document. URI and document text may stay identical through a restart, while the previous server session has ended.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.06 — Define action guards before wiring requests

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
            "context": {"diagnostics": [diagnostic.raw], "only": ["quickfix"], "triggerKind": 1}}, receive)
    
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
        """Apply direct edit completely or report an unsupported action form."""
        if action.get("disabled") or action.get("command") or not isinstance(action.get("edit"), dict):
            raise WorkspaceEditError("This action needs and unsupported command or resolve step")
        WorkspaceEditApplier(self).apply(action["edit"], uri, revision)
```

**Exact OLD block:**

```python
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
        """Apply direct edit completely or report an unsupported action form."""
        if action.get("disabled") or action.get("command") or not isinstance(action.get("edit"), dict):
            raise WorkspaceEditError("This action needs and unsupported command or resolve step")
        WorkspaceEditApplier(self).apply(action["edit"], uri, revision)
```

**Code to REPLACE WITH:**

```python
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
        """Validate a complete direct WorkspaceEdit and apply it as one Undo group.

        Args:
            action: Selected LSP CodeAction dictionary, including its edit.
            uri: Document URI captured when requesting this action.
            revision: Local buffer revision captured with that URI.

        Raises:
            WorkspaceEditError: The action is disabled, malformed, requires a
                command/resolve step, or its edit fails identity/range validation.

        The caller checks server identity immediately before invoking this method.
        WorkspaceEditApplier checks document identity and read-only state again.
        No prefix of a rejected edit is applied.
        """
        if (not isinstance(action, dict) or action.get("disabled")
                or action.get("command") or not isinstance(action.get("edit"), dict)):
            raise WorkspaceEditError("This action requires an unsupported command or resolve step")
        WorkspaceEditApplier(self).apply(action["edit"], uri, revision)

    def _action_identity(self):
        """Return the current document and server-session identity.

        The client object detects interpreter replacement. The generation detects
        a process restart within that object. URI/revision detect relocation and
        edits, including Undo/Redo through the existing revision counter.
        """
        return self.uri, self.document_version, self.client, self._action_generation

    def _action_is_current(self, identity) -> bool:
        """Require a live open document, ready server and unchanged identity."""
        return (not self._closed and self._opened and self.client.is_ready
                and self._action_identity() == identity)
```

**AFTER — literal resulting context:**

```python
            "context": {"diagnostics": [diagnostic.raw], "only": ["quickfix"], "triggerKind": 1}}, receive)
    
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
        """Validate a complete direct WorkspaceEdit and apply it as one Undo group.

        Args:
            action: Selected LSP CodeAction dictionary, including its edit.
            uri: Document URI captured when requesting this action.
            revision: Local buffer revision captured with that URI.

        Raises:
            WorkspaceEditError: The action is disabled, malformed, requires a
                command/resolve step, or its edit fails identity/range validation.

        The caller checks server identity immediately before invoking this method.
        WorkspaceEditApplier checks document identity and read-only state again.
        No prefix of a rejected edit is applied.
        """
        if (not isinstance(action, dict) or action.get("disabled")
                or action.get("command") or not isinstance(action.get("edit"), dict)):
            raise WorkspaceEditError("This action requires an unsupported command or resolve step")
        WorkspaceEditApplier(self).apply(action["edit"], uri, revision)

    def _action_identity(self):
        """Return the current document and server-session identity.

        The client object detects interpreter replacement. The generation detects
        a process restart within that object. URI/revision detect relocation and
        edits, including Undo/Redo through the existing revision counter.
        """
        return self.uri, self.document_version, self.client, self._action_generation

    def _action_is_current(self, identity) -> bool:
        """Require a live open document, ready server and unchanged identity."""
        return (not self._closed and self._opened and self.client.is_ready
                and self._action_identity() == identity)
```

**Code walkthrough:** The helper returns a tuple whose equality checks all captured components. It belongs to the controller because that object owns URI, revision and server connections. A menu callback only holds this immutable identity and ordinary copied data.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.07 — Synchronize the buffer and guard the response

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
            manager.clear_document(self.uri)
            
    def request_quick_fixes(self, diagnostic: Any, callback: Any) -> None:
        """Request actions with raw provider data and capture the exact document identity."""
        uri, revision, client = self.uri, self.document_version, self.client
        if self._closed or diagnostic.revision != revision or not client.is_ready:
            callback([], {"message": "Diagnostic is stale"}, uri, revision)
            return
        
        self.change_timer.stop()
        self._send_change()
        def receive(result: Any, error: Any) -> None:
            """Discard replies after closure, relocation, editing or server replacement."""
            if self._closed or client is not self.client or self.uri != uri or self.document_version != revision:
                return
            callback(result if isinstance(result, list) else [], error, uri, revision)
        client.request("textDocument/codeAction", {
            "textDocument": {"uri": uri}, "range": diagnostic.raw["range"],
            "context": {"diagnostics": [diagnostic.raw], "only": ["quickfix"], "triggerKind": 1}}, receive)
    
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
```

**Exact OLD block:**

```python
    def request_quick_fixes(self, diagnostic: Any, callback: Any) -> None:
        """Request actions with raw provider data and capture the exact document identity."""
        uri, revision, client = self.uri, self.document_version, self.client
        if self._closed or diagnostic.revision != revision or not client.is_ready:
            callback([], {"message": "Diagnostic is stale"}, uri, revision)
            return
        
        self.change_timer.stop()
        self._send_change()
        def receive(result: Any, error: Any) -> None:
            """Discard replies after closure, relocation, editing or server replacement."""
            if self._closed or client is not self.client or self.uri != uri or self.document_version != revision:
                return
            callback(result if isinstance(result, list) else [], error, uri, revision)
        client.request("textDocument/codeAction", {
            "textDocument": {"uri": uri}, "range": diagnostic.raw["range"],
            "context": {"diagnostics": [diagnostic.raw], "only": ["quickfix"], "triggerKind": 1}}, receive)
```

**Code to REPLACE WITH:**

```python
    def request_quick_fixes(self, diagnostic: Any, callback: Any) -> None:
        """Request fixes for a current diagnostic and discard obsolete replies.

        callback receives (actions, error, uri, revision) on the GUI thread.
        The raw LSP diagnostic supplies its original negotiated range and data.
        A stale request is reported immediately. A reply whose document or server
        identity changed is dropped because the menu no longer describes that
        document. The existing transport owns request IDs and response delivery.
        """
        identity = self._action_identity()
        uri, revision, client, generation = identity
        raw = diagnostic.raw
        if (not self._action_is_current(identity) or diagnostic.revision != revision
                or not isinstance(raw, dict) or not isinstance(raw.get("range"), dict)):
            callback([], {"message": "Diagnostic is stale or has no LSP range"}, uri, revision)
            return
        self.change_timer.stop()
        self._send_change()

        def receive(result: Any, error: Any) -> None:
            """Release a reply only while its captured action identity is valid."""
            if not self._action_is_current(identity):
                return
            if error is None and not isinstance(result, (list, type(None))):
                error = {"message": "Malformed code-action response"}
            callback(result if isinstance(result, list) else [], error, uri, revision)

        client.request("textDocument/codeAction", {
            "textDocument": {"uri": uri},
            "range": raw["range"],
            "context": {"diagnostics": [raw], "only": ["quickfix"], "triggerKind": 1},
        }, receive)
```

**AFTER — literal resulting context:**

```python
            manager.clear_document(self.uri)
            
    def request_quick_fixes(self, diagnostic: Any, callback: Any) -> None:
        """Request fixes for a current diagnostic and discard obsolete replies.

        callback receives (actions, error, uri, revision) on the GUI thread.
        The raw LSP diagnostic supplies its original negotiated range and data.
        A stale request is reported immediately. A reply whose document or server
        identity changed is dropped because the menu no longer describes that
        document. The existing transport owns request IDs and response delivery.
        """
        identity = self._action_identity()
        uri, revision, client, generation = identity
        raw = diagnostic.raw
        if (not self._action_is_current(identity) or diagnostic.revision != revision
                or not isinstance(raw, dict) or not isinstance(raw.get("range"), dict)):
            callback([], {"message": "Diagnostic is stale or has no LSP range"}, uri, revision)
            return
        self.change_timer.stop()
        self._send_change()

        def receive(result: Any, error: Any) -> None:
            """Release a reply only while its captured action identity is valid."""
            if not self._action_is_current(identity):
                return
            if error is None and not isinstance(result, (list, type(None))):
                error = {"message": "Malformed code-action response"}
            callback(result if isinstance(result, list) else [], error, uri, revision)

        client.request("textDocument/codeAction", {
            "textDocument": {"uri": uri},
            "range": raw["range"],
            "context": {"diagnostics": [raw], "only": ["quickfix"], "triggerKind": 1},
        }, receive)
    
    def apply_code_action(self, action: Any, uri: Any, revision: Any) -> None:
```

**Code walkthrough:** The raw range is already expressed in the server’s negotiated units. Rebuilding it from displayed character columns would risk an encoding mismatch. _send_change queues the current source before the request on the same ordered transport.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Behavioral checks follow the final integration step.


### IMPLEMENTATION STEP 04.08 — Connect precise hit-testing to a guarded, temporary action menu

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** the named method or constructor section in the exact context below.

**BEFORE — neighboring source:**

```python
        return False

    def context_menu(self, event: Any, view: Any=None) -> bool | None:
        """Display current Ruff quick fixes without retaining the temporary Qt event."""
        view = view or self.editor
        position = view.SendScintilla(view.SCI_POSITIONFROMPOINT, event.pos().x(), event.pos().y())
        if position < 0:
            return False
        line, _column = self.editor.lineIndexFromPosition(position)
        diagnostic = self.view.at_line(line)
        if diagnostic is None:
            return False
        point = QPoint(event.globalPos())
        
        def receive(actions: Any, error: Any, uri: Any, revision: Any) -> None:
            """Show returned action titles and apply only the explicitly selected item."""
            if error:
                QMessageBox.warning(self.editor, "Quick fixes", str(error))
                return
            menu = QMenu(self.editor)
            pairs = []
            for action in actions:
                if not isinstance(action, dict):
                    continue
                item = menu.addAction(str(action.get("title", "Quick fix")))
                item.setEnabled(not bool(action.get("disabled")))
                pairs.append((item, action))
                
            if not pairs:
                menu.addAction("No quick fix available").setEnabled(False)
            chosen = menu.exec_(point)
            for item, action in pairs:
                if chosen is item:
                    try:
                        self.apply_code_action(action, uri, revision)
                    except WorkspaceEditError as error:
                        QMessageBox.warning(self.editor, "Quick fixes", str(error))
                    break
        self.request_quick_fixes(diagnostic, receive)
        return True
```

**Exact OLD block:**

```python
    def context_menu(self, event: Any, view: Any=None) -> bool | None:
        """Display current Ruff quick fixes without retaining the temporary Qt event."""
        view = view or self.editor
        position = view.SendScintilla(view.SCI_POSITIONFROMPOINT, event.pos().x(), event.pos().y())
        if position < 0:
            return False
        line, _column = self.editor.lineIndexFromPosition(position)
        diagnostic = self.view.at_line(line)
        if diagnostic is None:
            return False
        point = QPoint(event.globalPos())
        
        def receive(actions: Any, error: Any, uri: Any, revision: Any) -> None:
            """Show returned action titles and apply only the explicitly selected item."""
            if error:
                QMessageBox.warning(self.editor, "Quick fixes", str(error))
                return
            menu = QMenu(self.editor)
            pairs = []
            for action in actions:
                if not isinstance(action, dict):
                    continue
                item = menu.addAction(str(action.get("title", "Quick fix")))
                item.setEnabled(not bool(action.get("disabled")))
                pairs.append((item, action))
                
            if not pairs:
                menu.addAction("No quick fix available").setEnabled(False)
            chosen = menu.exec_(point)
            for item, action in pairs:
                if chosen is item:
                    try:
                        self.apply_code_action(action, uri, revision)
                    except WorkspaceEditError as error:
                        QMessageBox.warning(self.editor, "Quick fixes", str(error))
                    break
        self.request_quick_fixes(diagnostic, receive)
        return True
```

**Code to REPLACE WITH:**

```python
    def context_menu(self, event: Any, view: Any = None) -> bool:
        """Request fixes for the exact current diagnostic under the pointer.

        view may be a split view sharing the controller's document. Its mouse
        coordinates identify a Scintilla byte position in that shared buffer.
        Only QPoint is retained after this method returns, since Qt owns the
        temporary event object. Return False to preserve the editor's fallback
        context menu when no current diagnostic covers the clicked position.
        """
        view = view or self.editor
        position = view.SendScintilla(view.SCI_POSITIONFROMPOINT, event.pos().x(), event.pos().y())
        if position < 0:
            return False
        location = self.editor.lineIndexFromPosition(position)
        candidates = []
        for group in self.view.by_line.values():
            for diagnostic in group:
                start = diagnostic.start.line, diagnostic.start.column
                end = diagnostic.end.line, diagnostic.end.column
                if diagnostic.revision == self.document_version and (
                        start <= location < end or start == end == location):
                    candidates.append(diagnostic)
        diagnostic = max(candidates, key=lambda item: item.severity, default=None)
        if diagnostic is None:
            return False
        point = QPoint(event.globalPos())
        identity = self._action_identity()

        def receive(actions: Any, error: Any, uri: Any, revision: Any) -> None:
            """Build a temporary menu, then recheck identity after its event loop."""
            if not self._action_is_current(identity):
                return
            if error:
                QMessageBox.warning(self.editor, "Quick fixes", str(error))
                return
            menu = QMenu(self.editor)
            try:
                pairs = []
                for action in actions:
                    if not isinstance(action, dict):
                        continue
                    item = menu.addAction(str(action.get("title", "Quick fix")))
                    item.setEnabled(not bool(action.get("disabled")))
                    pairs.append((item, action))
                if not pairs:
                    menu.addAction("No quick fix available").setEnabled(False)
                chosen = menu.exec_(point)
                if not self._action_is_current(identity):
                    return
                for item, action in pairs:
                    if chosen is item:
                        try:
                            self.apply_code_action(action, uri, revision)
                        except WorkspaceEditError as failure:
                            QMessageBox.warning(self.editor, "Quick fixes", str(failure))
                        break
            finally:
                menu.deleteLater()

        self.request_quick_fixes(diagnostic, receive)
        return True
```

**AFTER — literal resulting context:**

```python
        return False

    def context_menu(self, event: Any, view: Any = None) -> bool:
        """Request fixes for the exact current diagnostic under the pointer.

        view may be a split view sharing the controller's document. Its mouse
        coordinates identify a Scintilla byte position in that shared buffer.
        Only QPoint is retained after this method returns, since Qt owns the
        temporary event object. Return False to preserve the editor's fallback
        context menu when no current diagnostic covers the clicked position.
        """
        view = view or self.editor
        position = view.SendScintilla(view.SCI_POSITIONFROMPOINT, event.pos().x(), event.pos().y())
        if position < 0:
            return False
        location = self.editor.lineIndexFromPosition(position)
        candidates = []
        for group in self.view.by_line.values():
            for diagnostic in group:
                start = diagnostic.start.line, diagnostic.start.column
                end = diagnostic.end.line, diagnostic.end.column
                if diagnostic.revision == self.document_version and (
                        start <= location < end or start == end == location):
                    candidates.append(diagnostic)
        diagnostic = max(candidates, key=lambda item: item.severity, default=None)
        if diagnostic is None:
            return False
        point = QPoint(event.globalPos())
        identity = self._action_identity()

        def receive(actions: Any, error: Any, uri: Any, revision: Any) -> None:
            """Build a temporary menu, then recheck identity after its event loop."""
            if not self._action_is_current(identity):
                return
            if error:
                QMessageBox.warning(self.editor, "Quick fixes", str(error))
                return
            menu = QMenu(self.editor)
            try:
                pairs = []
                for action in actions:
                    if not isinstance(action, dict):
                        continue
                    item = menu.addAction(str(action.get("title", "Quick fix")))
                    item.setEnabled(not bool(action.get("disabled")))
                    pairs.append((item, action))
                if not pairs:
                    menu.addAction("No quick fix available").setEnabled(False)
                chosen = menu.exec_(point)
                if not self._action_is_current(identity):
                    return
                for item, action in pairs:
                    if chosen is item:
                        try:
                            self.apply_code_action(action, uri, revision)
                        except WorkspaceEditError as failure:
                            QMessageBox.warning(self.editor, "Quick fixes", str(failure))
                        break
            finally:
                menu.deleteLater()

        self.request_quick_fixes(diagnostic, receive)
        return True
```

**Code walkthrough:** Tuple ordering compares line first and column second. Half-open endpoints make adjacent diagnostics unambiguous. Iterating every stored group also catches multiline ranges whose start is on an earlier line. menu.exec_ runs a nested event loop, so the second identity check is essential. finally schedules deletion even if a callback exits early.

**Verify:** after completing the file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Behavioral checks follow the final integration step.


## IMPLEMENTATION STEP 04.09 — Create the edit regression suite

**Operation:** CREATE. **File:** `tests/test_quick_fix_edits.py`. This file is absent from the inspected repository. Create it inside the existing root-level tests directory.

**Code to ADD / AFTER — entire file:**

```python
"""Exercise the real WorkspaceEditApplier with a small UTF-8 editor double."""
import unittest
from types import SimpleNamespace
from ruff_implementation.workspace_edit import WorkspaceEditApplier, WorkspaceEditError


class Buffer:
    """Model only the text/selection/Undo APIs used by the applier."""
    def __init__(self, text):
        self.value = text
        self.groups = []
        self.selection = None

    def lines(self):
        return len(self.value.split('\n'))

    def text(self, line):
        return self.value.split('\n')[line]

    def isReadOnly(self):
        return False

    def positionFromLineIndex(self, line, column):
        prefix = '\n'.join(self.value.split('\n')[:line])
        if line:
            prefix += '\n'
        return len((prefix + self.text(line)[:column]).encode('utf-8'))

    def lineIndexFromPosition(self, position):
        prefix = self.value.encode('utf-8')[:position].decode('utf-8')
        return prefix.count('\n'), len(prefix.rsplit('\n', 1)[-1])

    def beginUndoAction(self):
        self.groups.append('begin')

    def endUndoAction(self):
        self.groups.append('end')

    def setSelection(self, line, column, end_line, end_column):
        self.selection = (self.positionFromLineIndex(line, column),
                          self.positionFromLineIndex(end_line, end_column))

    def replaceSelectedText(self, text):
        start, end = self.selection
        raw = self.value.encode('utf-8')
        self.value = (raw[:start] + text.encode('utf-8') + raw[end:]).decode('utf-8')


def replacement(start, end, text):
    return {'range': {'start': {'line': 0, 'character': start},
                      'end': {'line': 0, 'character': end}}, 'newText': text}


class QuickFixTests(unittest.TestCase):
    def setUp(self):
        self.buffer = Buffer('ä😀 abc def')
        self.owner = SimpleNamespace(editor=self.buffer, _closed=False,
                                     uri='file:///example.py', document_version=5,
                                     client=SimpleNamespace(position_encoding='utf-16'))
        self.applier = WorkspaceEditApplier(self.owner)

    def apply(self, edits):
        self.applier.apply({'changes': {self.owner.uri: edits}}, self.owner.uri, 5)

    def test_two_replacements_keep_offsets_and_one_undo_group(self):
        self.apply([replacement(4, 7, 'X'), replacement(8, 11, 'Y')])
        self.assertEqual(self.buffer.value, 'ä😀 X Y')
        self.assertEqual(self.buffer.groups, ['begin', 'end'])

    def test_utf16_surrogate_split_rejects_before_mutation(self):
        with self.assertRaises(WorkspaceEditError):
            self.apply([replacement(2, 3, 'X')])
        self.assertEqual(self.buffer.value, 'ä😀 abc def')
        self.assertEqual(self.buffer.groups, [])

    def test_bad_second_range_does_not_apply_first(self):
        with self.assertRaises(WorkspaceEditError):
            self.apply([replacement(4, 7, 'X'), {'range': None, 'newText': 'Y'}])
        self.assertEqual(self.buffer.value, 'ä😀 abc def')
        self.assertEqual(self.buffer.groups, [])

    def test_overlaps_reject_before_mutation(self):
        with self.assertRaises(WorkspaceEditError):
            self.apply([replacement(4, 7, 'X'), replacement(6, 8, 'Y')])
        self.assertEqual(self.buffer.groups, [])

    def test_stale_revision_rejects(self):
        self.owner.document_version = 6
        with self.assertRaises(WorkspaceEditError):
            self.apply([replacement(4, 7, 'X')])
        self.assertEqual(self.buffer.groups, [])

    def test_annotations_reject(self):
        with self.assertRaises(WorkspaceEditError):
            self.applier.apply({'changeAnnotations': {'a': {'label': 'change'}},
                                'changes': {self.owner.uri: []}}, self.owner.uri, 5)

    def test_invalid_document_identity_rejects(self):
        for identity in (None, [], {'uri': self.owner.uri, 'version': True}):
            with self.subTest(identity=identity), self.assertRaises(WorkspaceEditError):
                self.applier.apply({'documentChanges': [{'textDocument': identity, 'edits': []}]},
                                   self.owner.uri, 5)


if __name__ == '__main__':
    unittest.main()
```


### Test-code walkthrough

Buffer provides the exact text, selection and Undo methods used by the real applier. Its source is Unicode, while positionFromLineIndex and lineIndexFromPosition translate through UTF-8 to model Scintilla byte positions. It records begin/end calls so rejected actions can prove they never started a mutation group. This double checks the application algorithm without native QScintilla rendering.

replacement builds one LSP TextEdit. QuickFixTests.setUp supplies an emoji-containing buffer, a UTF-16 client, one URI and revision 5. The tests call the actual WorkspaceEditApplier imported from the modified repository. They check reverse-order execution, one Undo group, malformed later edits, overlapping ranges, stale versions, annotations, invalid document identity and split-surrogate rejection.

## LESSON 04.04: Verify the normal entry point

PythonEditor.contextMenuEvent already routes a split view through its shared document's analysis owner. Keep that existing method. Its initial routing section is shown here for orientation.


```python
    def contextMenuEvent(self, event: Any) -> None:
        """
        Request documentation for a right-clicked identifier.
        
        Blank space retains the existing diagnostic/editor context menu. 
        A keyboard menu request also keeps the normal context menu behavior.
        """
        from PyQt5.QtGui import QContextMenuEvent
        #A mirrored view routes fixes through the sole document synchronizer
        controller = self.ruff_lsp
        store = getattr(self.window(), "documents", None)
        
        if controller is None and store is not None and self in store.documents:
            controller = getattr(store.document(self).analysis_owner, "ruff_lsp", None)
        if (controller is not None and event.reason() == QContextMenuEvent.Mouse and controller.context_menu(event, self)):
            event.accept()
            return
```


The condition calls controller.context_menu(event, self). A True result accepts the event and returns. False allows the remaining documentation/editor behavior to run. The new helper methods live on the same existing controller, so the event route needs no new signal connection or MainWindow menu registration.

## Expected behavior, verification and debugging

From the project root in the editor's Python environment run:

```shell
python -m unittest discover -s tests -p test_quick_fix_edits.py -v
```

**Executed for this guide:** all eight exact edits matched once in the inspected source copy. All resulting Python parsed. Seven regression tests passed against the real WorkspaceEditApplier. The GUI menu, native Undo stack and a live Ruff process remain manual checks on the editor environment.

### GUI acceptance sequence

1. Open a disposable Python file with an unused import and wait for Ruff's current diagnostic. Right-click its underlined name, choose the returned direct fix and press Undo once. The complete original action should return.
2. Use two diagnostics on the same line. Click inside each actual range and check the offered fix. Click outside both ranges and check the existing editor/documentation behavior.
3. Open a split view and repeat the fix in the secondary view. Both views should display the same changed document, and a single Undo should restore it.
4. Request actions and edit before the reply arrives. The obsolete reply should not open a useful old menu. Repeat with Save As, tab closure and interpreter replacement.
5. Leave a menu open during server restart. Choosing its old item must not modify the buffer. The controller generation check covers a restart even if the client object is reused.
6. Use umlauts and an emoji before a diagnostic on the same line. The selected fix must replace the intended text without shifting or corrupting neighboring characters.

If an action has a command or requires resolve, the current direct-edit path reports that form as unsupported. If no fixes exist, the menu says so. If the selected interpreter cannot run Ruff, follow the transport error reported by Topic 52 before debugging range selection.

If a valid action targets the wrong characters, record the raw range, negotiated encoding and source line. Check the conversion before changing indicator colors. If an old action applies, record URI, revision, client identity and generation before the request and after menu selection. Those values identify which lifecycle transition failed to invalidate it.

## Knowledge check

Why is line-only diagnostic lookup ambiguous? Why must an action be checked again after menu.exec_? Why is the raw diagnostic range used in the request? Why are edits validated completely before beginUndoAction? What does reverse application order preserve? How does a server restart differ from replacing the client object?

## Lesson checkpoint

**Taught:** exact-range hit testing, asynchronous action identity, Qt event lifetime, negotiated coordinates and validated Undo grouping.

**Implemented in this guide:** eight complete source edits and one complete regression file. Edits were applied to a disposable validation copy. The remote repository has not been changed.

**Verified:** exact anchors, Python parsing and seven edit tests. **Pending locally:** live Ruff replies, Qt menu behavior, split views and native Undo. **Learner practice:** not confirmed.

Continue with the replacement Topic 47, then Topic 43. Keep the earlier abbreviated guides out of this new sequence because their source changes differ.

## References

- [Inspected repository commit](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09)
- [Official LSP WorkspaceEdit definition](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/types/workspaceEdit.md)
- Your attached Topic 37 supplies the teaching and exact-edit format. Your attached 63-topic guide supplies Topic 04's single-document direct-edit scope.
