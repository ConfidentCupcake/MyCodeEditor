# CHAPTER 43: Type diagnostics for unsaved shared documents


## Goal, prerequisites and source alignment

This is a replacement for the previously abbreviated guide, using the lesson-based depth of your attached Topic 37. Source was inspected at MyCodeEditor commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`; its relevant files match parent `9e709f8f274d6d53a143c83161f7802740f99813`.

The integration baseline includes the rewritten Topic 52 transport and Topic 03 Problems manager, plus the new guides in order **04 → 47 → 43 → 44 → 48**. Topic 49 is independent. Topic 34 need not be implemented for these changes. Existing Topic 37 lexer work stays separate from analysis. These are proposed edits, not a claim that your repository has been changed. If you applied an older abbreviated guide, reconcile it with the exact BEFORE sections; do not install a second provider.

**Prerequisites:** rewritten Topic 03 supplies DiagnosticsManager.clear_collection and the Problems navigation guard; Topic 47 supplies TypeClient; rewritten Topic 52 supplies asynchronous transport. Keep existing shared-document ownership in code_intelligence/document_state.py.

**Milestone:** in an unsaved Python tab, a typed receiver's invalid member and an undefined name appear in Problems and underlined in every split view. Editing remains responsive, old replies cannot paint a new revision, and closing/reopening the same URI cannot accept its earlier reply.

This chapter adds behavior, not a syntax palette. Existing Ruff colours are reused for provider-specific squiggles. Existing Jedi completion and Ruff quick fixes remain their own features. Type diagnostics are not silently advertised as Ruff-fixable actions.

| File | Operation and responsibility |
| --- | --- |
| ruff_implementation/type_diagnostics.py | CREATE a version ledger and strict UTF-16 conversion. |
| ruff_implementation/diagnostic_layer.py | CREATE shared-document painting with disjoint indicator IDs. |
| ruff_implementation/provider_bridge.py | CREATE one window-owned type coordinator. |
| tests/test_type_diagnostics.py | CREATE six pure tests. |
| main.py | MODIFY import, construction, restart, shutdown wait and shutdown call. |
| code_intelligence/document_state.py | KEEP existing shared identity and analysis_owner. |
| ruff_implementation/diagnostics_manager.py | KEEP rewritten Topic 03's provider-keyed store. |
| ruff_implementation/ruff_lsp_controller.py | KEEP its ownership/version source; do not create one type client per view. |

New files belong in the existing ruff_implementation and tests directories. Complete definitions before wiring MainWindow.


## LESSON 43.01: Spelling and Python semantics are different questions

Consider this disposable file:

```python
class Panel:
    def setVisible(self, visible: bool) -> None:
        self.visible = visible

panel: Panel = Panel()
panel.setVisible(True)
panel.setVisibly(True)
print(missing_name)
```

Visible and visibly are both English words. A dictionary cannot determine which member Panel provides. Basedpyright can compare the inferred receiver type with its class definition. The final line also refers to a name that was never defined. These are semantic diagnostics even though the source can be tokenized and coloured successfully.

The test class avoids external stub dependencies, making it the first acceptance fixture. After it works, repeat with an annotated QWidget and the appropriate installed type information. A receiver typed as Any can suppress useful member validation. Dynamic Python cannot always be checked as precisely as a statically described class.

### Code walkthrough: the shared document

DocumentStateStore.all returns each DocumentState once, even when multiple views share its QsciDocument. analysis_owner identifies the view whose controller owns document synchronization. ProviderBridge.buffers reads that owner, rejects deleted/closed/large-file editors and returns a URI map.

Copying a buffer for each view would duplicate the same work. Launching a child per view would multiply server overhead. The bridge owns one TypeClient for the window's workspace and sends each shared document once.

## LESSON 43.02: Debounce text, inspect metadata cheaply

The GUI timer runs every 100 ms, but it does not read every document's text. It compares controller identity and local revision. On a change it records a deadline 350 ms in the future and removes obsolete Basedpyright Problems rows. Existing squiggle paint remains while analysis is pending.

On later turns, an unchanged document that reaches its deadline and has no submitted snapshot is copied once with editor.text and sent. Continuous typing keeps moving the deadline. The bridge never runs a CLI checker, waits for a child or reads a widget from a worker thread.

### Small example: quiet time

```python
deadline = 1.000 + 0.350
assert 1.200 < deadline
assert 1.400 >= deadline
```

monotonic measures elapsed time unaffected by wall-clock adjustments. The 100 ms polling interval adds scheduling granularity: a 350 ms deadline generally sends on the next timer turn, not at an exact millisecond. These values are tuning choices, not measured latency guarantees.

Full-text synchronization still costs O(document size) per submitted snapshot. The debounce reduces frequency. Large-file mode excludes those buffers from this provider. Topic 37's incremental lexer remains separate; LSP synchronization is not syntax styling.

## LESSON 43.03: Why local revision alone is insufficient

Suppose file:///example.py closes at local revision 1, then reopens at local revision 1. A delayed server publication for the first owner would have the same URI and number as the second. Owner checks help locally, but the wire response has no Python object identity.

TypeVersions therefore issues its own monotonically increasing wire number. The ledger records URI → (owner controller, local revision, wire revision). Each outgoing snapshot uses a fresh wire number. Accepted application diagnostics retain the local revision because existing Problems navigation checks that counter.

### Small executable example

```python
from ruff_implementation.type_diagnostics import TypeVersions
ledger = TypeVersions()
old_owner, new_owner = object(), object()
old = ledger.issue('file:///example.py', old_owner, 1)
ledger.forget('file:///example.py')
new = ledger.issue('file:///example.py', new_owner, 1)
assert new > old
assert not ledger.accepts('file:///example.py', new_owner, 1, old)
assert ledger.accepts('file:///example.py', new_owner, 1, new)
```

forget removes identity but does not rewind the counter. reset after server restart follows the same rule. A publication must carry an actual integer version; None and bool are rejected. If a server does not publish versions, this strict policy needs a separately correlated pull-diagnostics design. Do not remove the check merely to make missing underlines appear.

### Callback-time validation

receive_types asks buffers again when a response arrives. A 100 ms timer's last snapshot is not sufficient: the user could have closed or changed a document since that tick. The bridge then compares owner, local revision and wire revision before touching source coordinates or paint.

## LESSON 43.04: Convert coordinates without moving the underline

Basedpyright's client negotiates UTF-16. QScintilla's raw indicator operations require absolute UTF-8 byte positions. The application Diagnostic model stores zero-based Python-character columns. Conversion therefore has two deliberate stages: UTF-16 → character column when accepting diagnostics; character column → absolute byte position when painting.

```python
prefix = 'ä😀 '
assert len(prefix) == 3
assert len(prefix.encode('utf-16-le')) // 2 == 4
assert len(prefix.encode('utf-8')) == 7
```

utf16_position reads the referenced line, removes only its line ending, checks the requested offset against its UTF-16 bytes, then decodes that prefix strictly. A prefix ending inside an emoji surrogate pair raises ValueError. It must not be silently rounded to a nearby character.

convert_types validates every diagnostic before returning a list. If a later row is malformed, the caller receives no partial snapshot. A real empty list remains a successful clean result. LSP error severity 1 becomes application severity ERROR=3; blindly constructing the application enum from the incoming integer would reverse meaning.

### Paint ownership and split views

DiagnosticLayer uses indicators 24–26 for Basedpyright, 28 for spelling and leaves Ruff's 20–23 untouched. Indicator IDs and folding-marker IDs are separate spaces. This implementation adds squiggles and Problems rows; it does not add a new gutter marker, hover handler or type quick-fix menu.

Styles belong to each view, while decorated ranges belong to the shared document. configure_document defines styles in each newly encountered split view once. paint_document changes the ranges through analysis_owner once. clear uses SCI_INDICATORCLEARRANGE with editor.length, both in bytes, so a final line containing umlauts or emoji clears correctly.

Zero-width type diagnostics remain in Problems. render does not invent a one-byte underline, because one byte may be only part of a Unicode character.

### Method-by-method ownership map

| Method | What it does and why |
| --- | --- |
| TypeVersions.issue / is_sent | Assign a wire identity and suppress redundant copies of the same source revision. |
| TypeVersions.accepts / forget / reset | Validate replies and retire identities without reusing their numbers. |
| utf16_position / convert_types | Validate ranges and severities before GUI mutation; cache each referenced line per snapshot. |
| DiagnosticLayer.__init__ / clear / render | Configure one view, clear only owned IDs and replace one successful provider snapshot. |
| configure_document / paint_document | Separate per-view style setup from shared-document range mutation. |
| ProviderBridge.__init__ / _new_client | Own one process, timer, ledger and connection set. |
| buffers / sync | Observe live shared owners, retire disappeared identities and send quiet snapshots. |
| resync / _stopped | Reset server-session state and reopen current buffers after readiness. |
| receive_types | Revalidate live identity, convert the entire response and update store plus paint. |
| restart | Disconnect old signals before retiring the process; preserve QObject ownership while it stops. |
| is_running / shutdown | Participate in MainWindow's existing asynchronous close loop. |
| _error | Display an infrastructure message without publishing an empty diagnostic result. |

## Step-by-step implementation


### IMPLEMENTATION STEP 43.01 — CREATE `ruff_implementation/type_diagnostics.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create pure correlation and conversion before the coordinator.

**Code to ADD / AFTER — complete new file:**

```python
"""Pure version correlation and strict UTF-16 diagnostic conversion."""
from __future__ import annotations
from collections.abc import Callable
from typing import Any
from ruff_implementation.diagnostics_model import Diagnostic, DiagnosticSeverity, Position, SourceRange


class TypeVersions:
    """Assign unique wire revisions independently of a buffer's local counter.

    A closed and reopened file can reuse its URI and local revision. A fresh
    wire number prevents the earlier file's delayed reply matching that state.
    This object belongs to the GUI thread; reset never rewinds its counter.
    """

    def __init__(self) -> None:
        """Start an empty ledger; the first issued wire version will be one."""
        self.next_version = 0
        self.sent: dict[str, tuple[Any, int, int]] = {}

    def issue(self, uri: str, owner: Any, local_revision: int) -> int:
        """Record an outgoing snapshot and return its increasing LSP version."""
        self.next_version += 1
        self.sent[uri] = (owner, local_revision, self.next_version)
        return self.next_version

    def is_sent(self, uri: str, owner: Any, local_revision: int) -> bool:
        """Whether this exact owner/revision already has a submitted snapshot."""
        value = self.sent.get(uri)
        return value is not None and value[0] is owner and value[1] == local_revision

    def accepts(self, uri: str, owner: Any, local_revision: int, wire_revision: Any) -> bool:
        """Require explicit integer version equality and the current owner."""
        return (type(wire_revision) is int and self.is_sent(uri, owner, local_revision)
                and self.sent[uri][2] == wire_revision)

    def forget(self, uri: str) -> None:
        """Retire one document without reusing its previous wire version."""
        self.sent.pop(uri, None)

    def reset(self) -> None:
        """Retire all sent identities after a process restart, keeping monotonicity."""
        self.sent.clear()


def utf16_position(raw: Any, line_count: int, line_text: Callable[[int], str]) -> Position:
    """Convert a validated LSP point into a Python-character column.

    line_text is called only for the affected line. Reject negative/out-of-file
    coordinates and offsets inside surrogate pairs. Never clamp a malformed
    position onto unrelated source text. ValueError means reject the snapshot.
    """
    if not isinstance(raw, dict):
        raise ValueError("Position must be an object")
    line, units = raw.get("line"), raw.get("character")
    if type(line) is not int or type(units) is not int or not 0 <= line < line_count or units < 0:
        raise ValueError("Invalid line or UTF-16 column")
    text = line_text(line).rstrip("\r\n")
    encoded = text.encode("utf-16-le")
    if units * 2 > len(encoded):
        raise ValueError("Column exceeds line")
    try:
        prefix = encoded[:units * 2].decode("utf-16-le")
    except UnicodeDecodeError as error:
        raise ValueError("Column splits a surrogate pair") from error
    return Position(line, len(prefix))


def convert_types(rows: Any, uri: str, path: Any, revision: int,
                  line_count: int, line_text: Callable[[int], str]) -> list[Diagnostic]:
    """Convert a complete snapshot or reject it before any GUI publication.

    Input ranges use UTF-16; application ranges use Python characters. Severity
    numbers are explicitly mapped because LSP's ordering differs from ours.
    The raw payload is retained for later inspection, not automatic code actions.
    """
    if not isinstance(rows, list):
        raise ValueError("Diagnostics must be a list")
    result = []
    cache: dict[int, str] = {}

    def cached_line(line: int) -> str:
        """Read each referenced widget line at most once for this snapshot."""
        if line not in cache:
            cache[line] = line_text(line)
        return cache[line]

    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("message"), str):
            raise ValueError("Invalid diagnostic message")
        span = row.get("range")
        if not isinstance(span, dict):
            raise ValueError("Invalid diagnostic range")
        start = utf16_position(span.get("start"), line_count, cached_line)
        end = utf16_position(span.get("end"), line_count, cached_line)
        if (end.line, end.column) < (start.line, start.column):
            raise ValueError("Reversed diagnostic range")
        severity = row.get("severity", 3)
        if type(severity) is not int or severity not in (1, 2, 3, 4):
            raise ValueError("Invalid diagnostic severity")
        result.append(Diagnostic("basedpyright", uri, path, SourceRange(start, end),
            {1: DiagnosticSeverity.ERROR, 2: DiagnosticSeverity.WARNING,
             3: DiagnosticSeverity.INFORMATION, 4: DiagnosticSeverity.INFORMATION}[severity],
            str(row.get("code", "type")), row["message"], revision, row))
    return result
```


#### Code walkthrough

The ledger stores the controller object itself and compares it with is, so ownership is not inferred from a filename. issue runs before queueing didOpen/didChange; a stopped session clears it. convert_types creates application records only after checking nested shapes, nonnegative integers, ordered endpoints and severity. cached_line avoids repeated widget line reads for several diagnostics on one line.

**Verify:** `python -m py_compile ruff_implementation/type_diagnostics.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 43.02 — CREATE `ruff_implementation/diagnostic_layer.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create explicit provider-owned rendering rather than bypassing another class constructor.

**Code to ADD / AFTER — complete new file:**

```python
"""Provider-owned squiggles using the editor's existing diagnostic colours."""
from PyQt5 import sip
from PyQt5.QtGui import QColor
from ruff_implementation.diagnostics_model import DiagnosticSeverity


class DiagnosticLayer:
    """Define per-view styles and paint shared-document ranges for one provider.

    Basedpyright owns indicators 24/25/26. Spelling owns indicator 28. Ruff keeps
    20-23. These are indicator IDs, not folding-marker IDs. This class changes
    no lexer style or syntax colour and installs no second hover/action handler.
    """

    def __init__(self, editor, provider: str) -> None:
        """Configure only this provider's styles on one live QScintilla view."""
        self.editor = editor
        self.indicators = ({DiagnosticSeverity.ERROR: 24, DiagnosticSeverity.WARNING: 25,
                            DiagnosticSeverity.INFORMATION: 26} if provider == "basedpyright"
                           else {severity: 28 for severity in DiagnosticSeverity})
        colors = {DiagnosticSeverity.ERROR: "#ff5c57", DiagnosticSeverity.WARNING: "#ffbd2e",
                  DiagnosticSeverity.INFORMATION: "#55aaff"}
        for severity, indicator in self.indicators.items():
            editor.indicatorDefine(editor.SquiggleIndicator, indicator)
            editor.setIndicatorForegroundColor(QColor(colors[severity] if provider == "basedpyright" else "#55aaff"), indicator)

    def clear(self) -> None:
        """Clear this provider's shared byte ranges without touching other IDs."""
        editor = self.editor
        for indicator in set(self.indicators.values()):
            editor.SendScintilla(editor.SCI_SETINDICATORCURRENT, indicator)
            editor.SendScintilla(editor.SCI_INDICATORCLEARRANGE, 0, editor.length())

    def render(self, rows) -> None:
        """Replace one successful snapshot; an empty list removes old squiggles."""
        self.clear()
        editor = self.editor
        for row in rows:
            a, b = row.source_range.start, row.source_range.end
            start = editor.positionFromLineIndex(a.line, a.column)
            end = editor.positionFromLineIndex(b.line, b.column)
            if end <= start:
                continue  # Keep point diagnostics in Problems; do not invent a byte range.
            editor.SendScintilla(editor.SCI_SETINDICATORCURRENT, self.indicators[row.severity])
            editor.SendScintilla(editor.SCI_INDICATORFILLRANGE, start, end - start)


def configure_document(document, provider: str) -> None:
    """Give newly created split views the provider's styles without repainting text."""
    for view in list(document.views):
        if sip.isdeleted(view):
            continue
        layers = getattr(view, "_diagnostic_layers", None)
        if layers is None:
            layers = view._diagnostic_layers = {}
        if provider not in layers:
            layers[provider] = DiagnosticLayer(view, provider)


def paint_document(document, provider: str, rows) -> None:
    """Configure every live view, then mutate shared ranges through one owner."""
    configure_document(document, provider)
    owner = document.analysis_owner
    if owner is not None and not sip.isdeleted(owner):
        owner._diagnostic_layers[provider].render(rows)
```


#### Code walkthrough

Each DiagnosticLayer constructor initializes every field it needs. configure_document attaches a small dictionary to the view and creates missing layers only. For spelling all severities map to 28 and use the existing information colour. render clears only its own IDs, maps each validated character range to byte offsets and fills a positive byte count. Other providers cannot be erased by this clear operation.

**Verify:** `python -m py_compile ruff_implementation/diagnostic_layer.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 43.03 — CREATE `ruff_implementation/provider_bridge.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create the complete window-owned coordinator.

**Code to ADD / AFTER — complete new file:**

```python
"""Coordinate one Basedpyright process and each shared Python document once."""
from __future__ import annotations
from time import monotonic
from PyQt5 import sip
from PyQt5.QtCore import QObject, QProcess, QTimer
from ruff_implementation.type_client import TypeClient
from ruff_implementation.type_diagnostics import TypeVersions, convert_types
from ruff_implementation.diagnostic_layer import configure_document, paint_document


class ProviderBridge(QObject):
    """Own type synchronization, fresh publication and retiring child processes.

    A 100 ms GUI timer inspects metadata only. A changed buffer must stay quiet
    for 350 ms before its full text is copied and sent. Split views share one
    analysis owner. No worker thread reads widgets and no keypress starts a child.
    """

    def __init__(self, window) -> None:
        """Install the coordinator after window.documents and Problems exist."""
        super().__init__(window)
        self.window = window
        self.closed = False
        self.live = {}
        self.observed = {}
        self.versions = TypeVersions()
        self.retired = []
        self.client = self._new_client(window.python_runner.interpreter)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.sync)
        self.timer.start()
        self.client.start()

    def _new_client(self, interpreter):
        """Construct and connect one stopped child; caller decides when to start."""
        client = TypeClient(interpreter, self.window._workspace_root, self)
        client.server_ready.connect(self.resync)
        client.server_stopped.connect(self._stopped)
        client.diagnostics_published.connect(self.receive_types)
        client.server_error.connect(self._error)
        return client

    def _error(self, message):
        """Label inherited infrastructure errors without treating them as clean code."""
        self.window.statusBar().showMessage("Basedpyright: " + message.replace("Ruff", "LSP"), 8000)

    def buffers(self):
        """Return live URI → (shared document, owner controller) on the GUI thread."""
        result = {}
        for document in self.window.documents.all():
            editor = document.analysis_owner
            if editor is None or sip.isdeleted(editor) or getattr(editor, "large_file_mode", False):
                continue
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and not controller._closed:
                result[controller.uri] = (document, controller)
        return result

    def resync(self):
        """Reopen live buffers after readiness; no earlier wire revision is retained."""
        self.versions.reset()
        self.observed.clear()
        self.sync()

    def _stopped(self):
        """Withdraw this server session's results and prepare current buffers to reopen."""
        self.versions.reset()
        self.observed.clear()
        self.window.diagnostics_manager.clear_provider("basedpyright")
        for document, controller in self.live.values():
            paint_document(document, "basedpyright", [])

    def sync(self):
        """Retire missing buffers, detect edits and send only quiet unsent snapshots."""
        if self.closed:
            return
        for client in self.retired[:]:
            if client.process.state() == QProcess.NotRunning:
                self.retired.remove(client)
                client.deleteLater()
        current = self.buffers()
        now = monotonic()
        for uri, (document, controller) in self.live.items():
            if current.get(uri) != (document, controller):
                self.client.close_document(uri)
                self.versions.forget(uri)
                self.observed.pop(uri, None)
                self.window.diagnostics_manager.clear_collection("basedpyright", uri)
                paint_document(document, "basedpyright", [])
        self.live = current
        for uri, (document, controller) in current.items():
            configure_document(document, "basedpyright")
            revision = controller.document_version
            previous = self.observed.get(uri)
            if previous is None or previous[:2] != (controller, revision):
                self.observed[uri] = (controller, revision, now + 0.350)
                self.window.diagnostics_manager.clear_collection("basedpyright", uri)
                continue
            if (not self.client.is_ready or now < previous[2]
                    or self.versions.is_sent(uri, controller, revision)):
                continue
            was_open = uri in self.versions.sent
            wire = self.versions.issue(uri, controller, revision)
            source = controller.editor.text()
            if was_open:
                self.client.change_document(uri, source, wire)
            else:
                self.client.open_document(uri, source, wire)

    def receive_types(self, uri, rows, wire_revision):
        """Publish only an exact current snapshot; malformed data keeps previous paint.

        Recheck the live store at callback time rather than trusting the last
        polling turn. Convert UTF-16 only after version and owner checks pass.
        The application Diagnostic keeps the local revision for navigation.
        """
        pair = self.buffers().get(uri) if not self.closed else None
        if pair is None:
            return
        document, controller = pair
        revision = controller.document_version
        if not self.versions.accepts(uri, controller, revision, wire_revision):
            return
        editor = controller.editor
        try:
            result = convert_types(rows, uri, document.path, revision, editor.lines(), editor.text)
        except (ValueError, TypeError, UnicodeError) as error:
            self._error(f"Rejected diagnostic snapshot: {error}")
            return
        self.window.diagnostics_manager.replace("basedpyright", uri, result)
        paint_document(document, "basedpyright", result)

    def restart(self, interpreter=None):
        """Replace the process after workspace/interpreter changes, retaining ownership.

        Old signals are disconnected before shutdown. Retiring QProcesses remain
        parented until stopped, and the window includes them in its close wait.
        """
        if self.closed:
            return
        old = self.client
        old.server_ready.disconnect(self.resync)
        old.server_stopped.disconnect(self._stopped)
        old.diagnostics_published.disconnect(self.receive_types)
        old.server_error.disconnect(self._error)
        self._stopped()
        old.shutdown()
        self.retired.append(old)
        self.client = self._new_client(interpreter or self.window.python_runner.interpreter)
        self.client.start()

    def is_running(self):
        """Inspect current/retired process state without waiting on the GUI thread."""
        return any(client.process.state() != QProcess.NotRunning
                   for client in [self.client, *self.retired])

    def shutdown(self):
        """Stop submissions and begin asynchronous shutdown for every owned child."""
        if self.closed:
            return
        self.closed = True
        self.timer.stop()
        for client in [self.client, *self.retired]:
            client.shutdown()
```


#### Code walkthrough

sync compares current ownership before sending. Changed owners receive didClose and forget before a fresh didOpen. ordinary edits only invalidate Problems rows and move the deadline. receive_types publishes to the same provider/URI key used for retirement. restart passes a selected interpreter explicitly, disconnects the old four signal connections and keeps the old process in retired. The timer disposes stopped retired clients during normal use; is_running keeps them alive during application close. No process wait is inserted in a keypress path.

**Verify:** `python -m py_compile ruff_implementation/provider_bridge.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 43.04 — CREATE `tests/test_type_diagnostics.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create the pure semantic regression suite.

**Code to ADD / AFTER — complete new file:**

```python
"""Pure regression tests for URI reuse, UTF-16 and complete-snapshot validation."""
import unittest
from ruff_implementation.type_diagnostics import TypeVersions, convert_types, utf16_position


class TypeDiagnosticsTests(unittest.TestCase):
    """Test semantic boundaries without constructing native Qt widgets."""

    def test_reopened_uri_cannot_accept_previous_owner(self):
        ledger = TypeVersions()
        first, second = object(), object()
        old = ledger.issue('file:///x.py', first, 1)
        ledger.forget('file:///x.py')
        new = ledger.issue('file:///x.py', second, 1)
        self.assertGreater(new, old)
        self.assertFalse(ledger.accepts('file:///x.py', second, 1, old))
        self.assertTrue(ledger.accepts('file:///x.py', second, 1, new))

    def test_edit_and_restart_reject_old_versions(self):
        ledger, owner = TypeVersions(), object()
        wire = ledger.issue('u', owner, 4)
        self.assertFalse(ledger.accepts('u', owner, 5, wire))
        self.assertFalse(ledger.accepts('u', owner, 4, None))
        ledger.reset()
        self.assertFalse(ledger.accepts('u', owner, 4, wire))
        self.assertGreater(ledger.issue('u', owner, 4), wire)

    def test_unicode_position(self):
        point = utf16_position({'line': 0, 'character': 4}, 1, lambda line: 'ä😀 value')
        self.assertEqual((point.line, point.column), (0, 3))

    def test_invalid_utf16_positions_raise(self):
        for raw in ({'line': 0, 'character': 2}, {'line': 0, 'character': 99},
                    {'line': True, 'character': 0}, None):
            with self.assertRaises(ValueError):
                utf16_position(raw, 1, lambda line: 'ä😀 value')

    def test_conversion_preserves_local_revision_and_severity(self):
        row = {'message': 'Unknown member', 'severity': 1,
               'range': {'start': {'line': 0, 'character': 4},
                         'end': {'line': 0, 'character': 9}}}
        result = convert_types([row], 'u', None, 7, 1, lambda line: 'ä😀 value')
        self.assertEqual(result[0].revision, 7)
        self.assertEqual(int(result[0].severity), 3)
        self.assertEqual(result[0].source_range.start.column, 3)
        self.assertEqual(result[0].source_range.end.column, 8)
        with self.assertRaises(ValueError):
            convert_types([row, {'message': 'broken', 'range': None}], 'u', None, 7, 1,
                          lambda line: 'ä😀 value')

    def test_empty_snapshot_is_valid(self):
        self.assertEqual(convert_types([], 'u', None, 1, 1, lambda line: ''), [])


if __name__ == '__main__':
    unittest.main()
```


#### Code walkthrough

The URI-reopen test deliberately reuses local revision 1 with a different owner. The restart test verifies reset does not reuse wire numbers. Unicode tests include an emoji before a range, an invalid surrogate boundary and bool masquerading as int. Conversion tests verify application severity and local revision. A malformed second diagnostic raises before any caller can replace an existing snapshot.

**Verify:** `python -m py_compile tests/test_type_diagnostics.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 43.05 — REPLACE in `main.py`

Import the completed coordinator alongside the existing LSP client.

**BEFORE — original neighboring source:**

```python
    SourceRange,
)
from ruff_implementation.ruff_diagnostics_model import RuffSeverity
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Exact OLD block:**

```python
from ruff_implementation.ruff_lsp_client import RuffLspClient
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.provider_bridge import ProviderBridge
```

**AFTER — literal resulting section:**

```python
    SourceRange,
)
from ruff_implementation.ruff_diagnostics_model import RuffSeverity
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.provider_bridge import ProviderBridge
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

#### Code walkthrough

Importing defines the class but starts no child. MainWindow construction below creates its instance after the dependencies exist.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 43.06 — REPLACE in `main.py`

In MainWindow.__init__, construct providers immediately after _install_problems.

**BEFORE — original neighboring source:**

```python
        self._install_file_watching()
        self._install_document_tabs()
        self._install_references()
        self._install_problems()
        self._install_command_palette()
```

**Exact OLD block:**

```python
        self._install_problems()
```

**Code to REPLACE WITH:**

```python
        self._install_problems()
        self.providers = ProviderBridge(self)
```

**AFTER — literal resulting section:**

```python
        self._install_file_watching()
        self._install_document_tabs()
        self._install_references()
        self._install_problems()
        self.providers = ProviderBridge(self)
        self._install_command_palette()
```

#### Code walkthrough

The coordinator needs diagnostics_manager, documents, python_runner and _workspace_root. The inspected constructor creates those before this anchor. self keeps a Python reference and QObject parenting ties its lifetime to the window.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 43.07 — REPLACE in `main.py`

In MainWindow._restart_ruff, restart type analysis after the new root is assigned.

**BEFORE — original neighboring source:**

```python
        """
        executable = python_executable or self.python_runner.interpreter
        root = Path(workspace_root or self._workspace_root).resolve()
        self._workspace_root = root
        
        self.diagnostics_manager.clear_provider("ruff")
        self.references_panel.set_locations([])
```

**Exact OLD block:**

```python
        self._workspace_root = root
```

**Code to REPLACE WITH:**

```python
        self._workspace_root = root
        if hasattr(self, "providers"):
            self.providers.restart(executable)
```

**AFTER — literal resulting section:**

```python
        """
        executable = python_executable or self.python_runner.interpreter
        root = Path(workspace_root or self._workspace_root).resolve()
        self._workspace_root = root
        if hasattr(self, "providers"):
            self.providers.restart(executable)
        
        self.diagnostics_manager.clear_provider("ruff")
        self.references_panel.set_locations([])
```

#### Code walkthrough

executable is already resolved at the top of this existing method. Pass it explicitly because python_runner.interpreter may be updated in a different call sequence. The hasattr guard covers initialization paths before provider construction. Each provider still owns its own server.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 43.08 — REPLACE in `main.py`

In MainWindow._background_work_running, include type children in the asynchronous close check.

**BEFORE — original neighboring source:**

```python
        The method is polled by `_finish_pending_close()` through QTimer. It
        must only inspect state and must never block the GUI thread.
        """
        if self.file_watcher.is_running():
            return True
```

**Exact OLD block:**

```python
        if self.file_watcher.is_running():
```

**Code to REPLACE WITH:**

```python
        if self.providers.is_running():
            return True
        if self.file_watcher.is_running():
```

**AFTER — literal resulting section:**

```python
        The method is polled by `_finish_pending_close()` through QTimer. It
        must only inspect state and must never block the GUI thread.
        """
        if self.providers.is_running():
            return True
        if self.file_watcher.is_running():
            return True
```

#### Code walkthrough

is_running reads current and retiring QProcess states; it does not wait. The existing _finish_pending_close timer will check again. This prevents destroying a still-running type process when closing the editor.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 43.09 — REPLACE in `main.py`

In MainWindow.closeEvent, stop type submissions and begin child shutdown beside Ruff shutdown.

**BEFORE — original neighboring source:**

```python
        else:
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.ruff_lsp_client.shutdown()
        if hasattr(self.search_worker, "shutdown"):
            self.search_worker.shutdown()
```

**Exact OLD block:**

```python
        self.ruff_lsp_client.shutdown()
```

**Code to REPLACE WITH:**

```python
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
```

**AFTER — literal resulting section:**

```python
        else:
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
        if hasattr(self.search_worker, "shutdown"):
            self.search_worker.shutdown()
```

#### Code walkthrough

ProviderBridge.shutdown is idempotent. It stops its polling timer and asks both current and retired clients to shut down. Topic 52 supplies bounded asynchronous termination; the new _background_work_running check retains ownership until it finishes.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

## Expected behavior, verification and debugging

```shell
python -m unittest discover -s tests -p test_type_diagnostics.py -v
python -m py_compile ruff_implementation/type_diagnostics.py ruff_implementation/diagnostic_layer.py ruff_implementation/provider_bridge.py main.py
```

**Performed:** all five MainWindow anchors matched once; proposed Python parsed; all six pure tests passed. GUI painting, actual server publication and end-to-end typing latency were not measured here.

### Manual acceptance sequence

1. Launch after Topic 47 installation. Open the Panel fixture from Lesson 43.01 without saving. After a quiet interval plus server analysis, expect an invalid-member diagnostic and an undefined-name diagnostic. setVisible must remain valid.
2. Correct both errors without saving. A current successful empty result must remove only Basedpyright rows and squiggles. Add an independent Ruff issue and verify it remains.
3. Split the tab. Both views show the same underlines; edits from either view synchronize one shared buffer. Close the original owner and verify the surviving view continues analysis.
4. Add an umlaut and an emoji before an invalid name on a line. Verify the exact identifier is underlined. Use Problems to navigate to its character position.
5. Type while an older result is in flight. That result must not replace current state. Close and reopen the file at the same URI; the wire counter prevents local-version reuse.
6. Switch interpreter or workspace. The old type process stops, old collections are withdrawn, and current buffers reopen with the new environment. Close the app while this happens; no running-QProcess destruction warning should occur.

| Symptom | Diagnose this boundary |
| --- | --- |
| No member error for a dynamic receiver | Inspect inferred type/Any, imports and stubs. First retest with the local Panel fixture. |
| Every result rejected | Inspect the received version and sent wire version; do not compare the wire number directly with the local controller revision. |
| Underline shifted after an emoji | Check negotiated UTF-16 and strict conversion; then inspect character-to-byte painting. |
| Duplicated server processes per tab | Only MainWindow should construct ProviderBridge; editors never construct TypeClient. |
| Old Problems item activates after an edit | Confirm Topic 03's _open_problem revision guard is present; painting and navigation have separate validity rules. |
| Heavy initial analysis | Check project/import size and large-file mode. Debounce reduces repeated submissions, not the server's inherent initial work. |

## Practice exercises

### Beginner — assign ownership

For one Python document in three split views, predict the number of TypeClients, outgoing didOpen messages and style definitions. Assume one window and all views are created before the first send.

<details><summary>Hint</summary>Process, document and view are three different ownership levels.</details>
<details><summary>Solution</summary>One window TypeClient, one document didOpen, and one provider style definition per view. Indicator ranges are painted through one shared owner.</details>

### Intermediate — reject a malformed later row

Extend the conversion test with a valid first diagnostic and a second reversed range. Keep the existing displayed snapshot in your imagined caller. Success means no replacement list is returned.

<details><summary>Hint</summary>Conversion completes before manager.replace or render runs.</details>
<details><summary>Solution</summary>The second row raises ValueError. receive_types reports infrastructure failure and returns; both publication calls remain unexecuted.</details>

### Challenge — close and reopen during analysis

Use TypeVersions to submit local revision 3, forget the URI, then submit local revision 3 for a new object. Test the earlier wire revision against the new object. Success means rejection despite matching URI and local number.

<details><summary>Hint</summary>Neither forget nor reset resets next_version.</details>
<details><summary>Solution</summary>The new submission receives a higher wire number. accepts requires both the new owner and that new number, so the old publication cannot qualify.</details>

## Knowledge check

Why does receive_types refresh buffers at callback time? Why does severity 1 not become application INFORMATION? Why does clearing one provider need its own IDs? What work remains O(document size), and when is that work performed?

## Lesson checkpoint

**Taught:** semantic diagnostics, shared ownership, debounce, wire/local versions, strict Unicode conversion and lifecycle. **Implemented:** complete proposed modules and wiring in an isolated copy. **Verified:** six pure tests and exact anchors. **Learner practiced:** unconfirmed. **Still pending:** Qt/server acceptance and latency measurements on your machine. Next: Topic 44 supplies bilingual spelling through its own provider.

## Sources

- [MyCodeEditor baseline](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09).
- [LSP 3.17](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) — document versions and UTF-16 default.
- [Scintilla documentation](https://www.scintilla.org/ScintillaDoc.html) — indicator ranges and byte positions.
- [Basedpyright type concepts](https://docs.basedpyright.com/latest/usage/type-concepts/) — static type information and dynamic values.
