# CHAPTER 03: Provider-neutral diagnostics and Problems panel

**Baseline:** commit `9e709f8f274d6d53a143c83161f7802740f99813` plus rewritten Topics 34, 37, 45 and 52. The newer GitHub commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09` only adds partial performance files; the diagnostic model, manager and panel were inspected there as well. Finish the earlier guides before applying this cumulative series. These are proposed edits, not changes pushed to your repository.

**Milestone:** Ruff, Basedpyright and spelling can own independent Problems collections. A Ruff update cannot delete another provider's rows. Multiple updates in one GUI turn produce one panel notification. This chapter installs the shared foundation; it does not yet start the additional providers or paint their underlines.

## LESSON 03.01: A provider owns a collection, not the entire document

The repository already has Diagnostic, SourceRange, Position, DiagnosticsManager and ProblemsPanel. Do not create duplicates from the old 63-topic guide. The important defect is in RuffLspController._clear_problem_rows: it calls clear_document, which deletes every provider for that URI. That becomes destructive as soon as Basedpyright and spelling are connected.

A collection key has two components:

```python
collections = {
    ('ruff', 'file:///example.py'): ['unused import'],
    ('basedpyright', 'file:///example.py'): ['unknown member'],
}
collections.pop(('ruff', 'file:///example.py'))
assert ('basedpyright', 'file:///example.py') in collections
```

Replacing an empty Ruff snapshot means Ruff found no issues. It says nothing about another provider. A document-wide owner may clear all providers when closing a document; an individual controller may clear only its own collection.

### Data model walkthrough

DiagnosticSeverity defines application ordering independently of LSP numbers. Position uses zero-based lines and Python-character columns. SourceRange is half-open: the end is excluded. Diagnostic carries provider, URI, optional disk path, range, severity, code, message, revision and opaque provider_data. The panel reads neutral fields; quick-fix code uses the original provider payload. No dictionary word checker can decide whether setVisibly is a valid member: that belongs to semantic analysis in the Basedpyright chapters.

The existing dataclasses are retained. Their contents should be treated as snapshots and replaced rather than mutated after publication. provider_data is deliberately excluded from equality/repr; it is not a neutral UI field.

## LESSON 03.02: Update data immediately; redraw once

Each manager belongs to the GUI thread. replace updates its dictionary immediately, so all() always observes current data. A zero-interval single-shot QTimer publishes the combined snapshot when the event loop resumes. _schedule_publish starts it only if no publication is already pending. This coalesces a burst of provider results without adding a fixed typing delay.

The existing panel rebuilds its rows on each notification. Coalescing reduces that work but does not make a huge Problems list free to render. Model/view virtualization and hidden-panel pausing remain separate improvements.

### Method-by-method responsibilities

| Method | Purpose and reason |
| --- | --- |
| DiagnosticsManager.__init__ | Own the dictionary and publication timer; QObject parenting handles timer lifetime. |
| replace | Validate provider/URI identity, replace one complete collection and schedule display publication. |
| clear_collection | Clear exactly one provider/URI pair; leave other providers intact. |
| clear_document | Clear all providers for a document; reserve for document-wide lifecycle handling. |
| clear_provider | Remove a provider across documents when its environment/server changes. |
| all | Flatten and sort a fresh list by severity, path and position. |
| _schedule_publish | Schedule at most one pending panel update. |
| _publish | Emit the newest combined snapshot after synchronous mutations finish. |
| ProblemsPanel.set_diagnostics | Render neutral records and retain each record in Qt.UserRole. |
| ProblemsPanel._activate | Emit the stored record, avoiding parsing visible labels. |
| MainWindow._publish_problems | Existing adapter maps Ruff severity/ranges and preserves raw data. |
| MainWindow._open_problem | Navigate to the live URI owner; this chapter adds a revision guard. |

Provider publication from worker threads must use queued Qt signal delivery to the GUI owner. Calling the manager directly from a worker is not supported by this design. Freshness checks for future providers will be installed with their controller integrations; do not assume Ruff's document version is automatically shared by every provider.

## Practice exercises

### Beginner

Predict what remains after clearing the Ruff collection in the example. Constraint: do not clear the entire dictionary. Success: the Basedpyright entry survives.

<details><summary>Hint</summary>The key contains both provider and URI.</details>
<details><summary>Solution</summary>Only the Ruff key is removed. The Basedpyright result remains even though it belongs to the same document.</details>

### Intermediate

Predict the panel result after two replacements before the zero-interval timer fires. Success: one publication contains the newest values from both collections.

<details><summary>Hint</summary>The timer delays notification, not dictionary updates.</details>
<details><summary>Solution</summary>Both replacements are immediately visible through all(). The first schedules a timer; the second sees it active. _publish later reads the combined current state.</details>

### Challenge

Add a test that clears one provider across two documents while retaining another provider on both. Constraint: assert identities, not only counts.

<details><summary>Hint</summary>Use clear_provider and inspect (provider, uri) pairs.</details>
<details><summary>Solution approach</summary>Insert Ruff and spelling results for two URIs, clear_provider('ruff'), then assert the remaining pairs are exactly the two spelling collections.</details>

## Step-by-step implementation

MODIFY ruff_implementation/diagnostics_manager.py, ruff_implementation/ruff_lsp_controller.py, side_bar_widgets/problems_panel.py and main.py. CREATE tests/test_diagnostic_collections.py. KEEP ruff_implementation/diagnostics_model.py, current Ruff visual IDs, and the existing _install_problems/_publish_problems wiring. No new menu or dock is needed.

Apply the exact edits below in order. The added methods are defined before their call sites. If your source differs from the shown context, reconcile the baseline first. Do not paste entire constructors from an older guide.


### IMPLEMENTATION STEP 03.01 — Import the owned timer used to combine panel refreshes.

**Operation:** REPLACE. **File:** `ruff_implementation/diagnostics_manager.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
from typing import Any

from PyQt5.QtCore import QObject, pyqtSignal
```

**Exact old block:**

```python
from PyQt5.QtCore import QObject, pyqtSignal
```

**Code to REPLACE WITH:**

```python
from PyQt5.QtCore import QObject, QTimer, pyqtSignal
```

**AFTER:**

```python
from typing import Any

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
```

**Why and verify:** Import the owned timer used to combine panel refreshes. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/diagnostics_manager.py` after completing its edits.

### IMPLEMENTATION STEP 03.02 — Define coalesced publication and provider-scoped clearing before connecting providers.

**Operation:** REPLACE. **File:** `ruff_implementation/diagnostics_manager.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        """Create an empty provider/document snapshot map owned by the GUI thread."""
        super().__init__(parent)
        self._collections: dict[tuple[str, str], tuple[Diagnostic, ...]] = {}
```

**Exact old block:**

```python
        self._collections: dict[tuple[str, str], tuple[Diagnostic, ...]] = {}
```

**Code to REPLACE WITH:**

```python
        self._collections: dict[tuple[str, str], tuple[Diagnostic, ...]] = {}
        self._publish_timer = QTimer(self)
        self._publish_timer.setSingleShot(True)
        self._publish_timer.setInterval(0)
        self._publish_timer.timeout.connect(self._publish)

    def _publish(self) -> None:
        """Emit the newest combined snapshot once the GUI event loop resumes.

        Several provider updates in one turn share a single panel refresh. The
        store itself is updated synchronously, so all() always returns current
        data. This timer is GUI-owned; providers must publish through Qt signals
        when their work happens on another thread.
        """
        self.changed.emit(self.all())

    def _schedule_publish(self) -> None:
        """Queue one refresh without restarting an already pending timer."""
        if not self._publish_timer.isActive():
            self._publish_timer.start()

    def clear_collection(self, provider: str, uri: str) -> None:
        """Remove only this provider's results for one document.

        Provider controllers use this on closure, relocation or invalidation.
        clear_document is reserved for a document-wide lifecycle owner; a Ruff
        refresh must never erase Basedpyright or spelling results.
        """
        if self._collections.pop((provider, uri), None) is not None:
            self._schedule_publish()
```

**AFTER:**

```python
        """Create an empty provider/document snapshot map owned by the GUI thread."""
        super().__init__(parent)
        self._collections: dict[tuple[str, str], tuple[Diagnostic, ...]] = {}
        self._publish_timer = QTimer(self)
        self._publish_timer.setSingleShot(True)
        self._publish_timer.setInterval(0)
        self._publish_timer.timeout.connect(self._publish)

    def _publish(self) -> None:
        """Emit the newest combined snapshot once the GUI event loop resumes.

        Several provider updates in one turn share a single panel refresh. The
        store itself is updated synchronously, so all() always returns current
        data. This timer is GUI-owned; providers must publish through Qt signals
        when their work happens on another thread.
        """
        self.changed.emit(self.all())

    def _schedule_publish(self) -> None:
        """Queue one refresh without restarting an already pending timer."""
        if not self._publish_timer.isActive():
            self._publish_timer.start()

    def clear_collection(self, provider: str, uri: str) -> None:
        """Remove only this provider's results for one document.

        Provider controllers use this on closure, relocation or invalidation.
        clear_document is reserved for a document-wide lifecycle owner; a Ruff
        refresh must never erase Basedpyright or spelling results.
        """
        if self._collections.pop((provider, uri), None) is not None:
            self._schedule_publish()
```

**Why and verify:** Define coalesced publication and provider-scoped clearing before connecting providers. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/diagnostics_manager.py` after completing its edits.

### IMPLEMENTATION STEP 03.03 — Update the store immediately and defer only the panel notification.

**Operation:** REPLACE. **File:** `ruff_implementation/diagnostics_manager.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
            self._schedule_publish()
        
    def replace(self, provider: str, uri: str, diagnostics: list[Diagnostic]) -> None:
        """Validate snapshot identity and replace or remove exactly one provider/document collection."""
        if any(item.provider != provider or item.uri != uri for item in diagnostics):
            raise ValueError("Diagnostic collection identity does not match its contents.")
        key = (provider, uri)
        if diagnostics:
            self._collections[key] = tuple(diagnostics)
        else:
            self._collections.pop(key, None)
        self.changed.emit(self.all())
        
    def clear_document(self, uri: str) -> None:
```

**Exact old block:**

```python
    def replace(self, provider: str, uri: str, diagnostics: list[Diagnostic]) -> None:
        """Validate snapshot identity and replace or remove exactly one provider/document collection."""
        if any(item.provider != provider or item.uri != uri for item in diagnostics):
            raise ValueError("Diagnostic collection identity does not match its contents.")
        key = (provider, uri)
        if diagnostics:
            self._collections[key] = tuple(diagnostics)
        else:
            self._collections.pop(key, None)
        self.changed.emit(self.all())
```

**Code to REPLACE WITH:**

```python
    def replace(self, provider: str, uri: str, diagnostics: list[Diagnostic]) -> None:
        """Validate snapshot identity and replace or remove exactly one provider/document collection."""
        if any(item.provider != provider or item.uri != uri for item in diagnostics):
            raise ValueError("Diagnostic collection identity does not match its contents.")
        key = (provider, uri)
        if diagnostics:
            self._collections[key] = tuple(diagnostics)
        else:
            self._collections.pop(key, None)
        self._schedule_publish()
```

**AFTER:**

```python
            self._schedule_publish()
        
    def replace(self, provider: str, uri: str, diagnostics: list[Diagnostic]) -> None:
        """Validate snapshot identity and replace or remove exactly one provider/document collection."""
        if any(item.provider != provider or item.uri != uri for item in diagnostics):
            raise ValueError("Diagnostic collection identity does not match its contents.")
        key = (provider, uri)
        if diagnostics:
            self._collections[key] = tuple(diagnostics)
        else:
            self._collections.pop(key, None)
        self._schedule_publish()
        
    def clear_document(self, uri: str) -> None:
```

**Why and verify:** Update the store immediately and defer only the panel notification. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/diagnostics_manager.py` after completing its edits.

### IMPLEMENTATION STEP 03.04 — Update the store immediately and defer only the panel notification.

**Operation:** REPLACE. **File:** `ruff_implementation/diagnostics_manager.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        self._schedule_publish()
        
    def clear_document(self, uri: str) -> None:
        """Remove every provider collections belonging to one document URI."""
        self._collections = {key: value for key, value in self._collections.items() if key[1] != uri}
        self.changed.emit(self.all())
        
    def clear_provider(self, provider: str) -> None:
```

**Exact old block:**

```python
    def clear_document(self, uri: str) -> None:
        """Remove every provider collections belonging to one document URI."""
        self._collections = {key: value for key, value in self._collections.items() if key[1] != uri}
        self.changed.emit(self.all())
```

**Code to REPLACE WITH:**

```python
    def clear_document(self, uri: str) -> None:
        """Remove every provider collections belonging to one document URI."""
        self._collections = {key: value for key, value in self._collections.items() if key[1] != uri}
        self._schedule_publish()
```

**AFTER:**

```python
        self._schedule_publish()
        
    def clear_document(self, uri: str) -> None:
        """Remove every provider collections belonging to one document URI."""
        self._collections = {key: value for key, value in self._collections.items() if key[1] != uri}
        self._schedule_publish()
        
    def clear_provider(self, provider: str) -> None:
```

**Why and verify:** Update the store immediately and defer only the panel notification. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/diagnostics_manager.py` after completing its edits.

### IMPLEMENTATION STEP 03.05 — Update the store immediately and defer only the panel notification.

**Operation:** REPLACE. **File:** `ruff_implementation/diagnostics_manager.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        self._schedule_publish()
        
    def clear_provider(self, provider: str) -> None:
        """Remoce a provider after its environment or server instance changes."""
        self._collections = {key: value for key, value in self._collections.items() if key[0] != provider}
        self.changed.emit(self.all())
        
    def all(self) -> list[Diagnostic]:
```

**Exact old block:**

```python
    def clear_provider(self, provider: str) -> None:
        """Remoce a provider after its environment or server instance changes."""
        self._collections = {key: value for key, value in self._collections.items() if key[0] != provider}
        self.changed.emit(self.all())
```

**Code to REPLACE WITH:**

```python
    def clear_provider(self, provider: str) -> None:
        """Remoce a provider after its environment or server instance changes."""
        self._collections = {key: value for key, value in self._collections.items() if key[0] != provider}
        self._schedule_publish()
```

**AFTER:**

```python
        self._schedule_publish()
        
    def clear_provider(self, provider: str) -> None:
        """Remoce a provider after its environment or server instance changes."""
        self._collections = {key: value for key, value in self._collections.items() if key[0] != provider}
        self._schedule_publish()
        
    def all(self) -> list[Diagnostic]:
```

**Why and verify:** Update the store immediately and defer only the panel notification. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/diagnostics_manager.py` after completing its edits.

### IMPLEMENTATION STEP 03.06 — Prevent Ruff lifecycle changes from deleting other providers’ Problems rows.

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        manager = getattr(self.editor.window(), "diagnostics_manager", None)
        if manager is not None:
            manager.clear_document(self.uri)
```

**Exact old block:**

```python
            manager.clear_document(self.uri)
```

**Code to REPLACE WITH:**

```python
            manager.clear_collection("ruff", self.uri)
```

**AFTER:**

```python
        manager = getattr(self.editor.window(), "diagnostics_manager", None)
        if manager is not None:
            manager.clear_collection("ruff", self.uri)
```

**Why and verify:** Prevent Ruff lifecycle changes from deleting other providers’ Problems rows. The method walkthrough explains ownership and data flow. Run `python -m py_compile ruff_implementation/ruff_lsp_controller.py` after completing its edits.

### IMPLEMENTATION STEP 03.07 — Show which provider owns each diagnostic without changing editor colors.

**Operation:** REPLACE. **File:** `side_bar_widgets/problems_panel.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        """Configure six columns and connect row activation to diagnostic navigation."""
        super().__init__(parent)
        self.setColumnCount(6)
        self.setHeaderLabels(("Severity", "File", "Line", "Column", "Code", "Message"))
        self.itemActivated.connect(self._activate)
```

**Exact old block:**

```python
        self.setColumnCount(6)
        self.setHeaderLabels(("Severity", "File", "Line", "Column", "Code", "Message"))
```

**Code to REPLACE WITH:**

```python
        self.setColumnCount(7)
        self.setHeaderLabels(("Severity", "Provider", "File", "Line", "Column", "Code", "Message"))
```

**AFTER:**

```python
        """Configure six columns and connect row activation to diagnostic navigation."""
        super().__init__(parent)
        self.setColumnCount(7)
        self.setHeaderLabels(("Severity", "Provider", "File", "Line", "Column", "Code", "Message"))
        self.itemActivated.connect(self._activate)
```

**Why and verify:** Show which provider owns each diagnostic without changing editor colors. The method walkthrough explains ownership and data flow. Run `python -m py_compile side_bar_widgets/problems_panel.py` after completing its edits.

### IMPLEMENTATION STEP 03.08 — Populate the new Provider column from the diagnostic record.

**Operation:** REPLACE. **File:** `side_bar_widgets/problems_panel.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
            start = diagnostic.source_range.start
            row = QTreeWidgetItem((
                labels[diagnostic.severity],
                diagnostic.path.name if diagnostic.path else diagnostic.uri,
                str(start.line + 1), str(start.column + 1),
```

**Exact old block:**

```python
                labels[diagnostic.severity],
                diagnostic.path.name
```

**Code to REPLACE WITH:**

```python
                labels[diagnostic.severity], diagnostic.provider,
                diagnostic.path.name
```

**AFTER:**

```python
            start = diagnostic.source_range.start
            row = QTreeWidgetItem((
                labels[diagnostic.severity], diagnostic.provider,
                diagnostic.path.name if diagnostic.path else diagnostic.uri,
                str(start.line + 1), str(start.column + 1),
```

**Why and verify:** Populate the new Provider column from the diagnostic record. The method walkthrough explains ownership and data flow. Run `python -m py_compile side_bar_widgets/problems_panel.py` after completing its edits.

### IMPLEMENTATION STEP 03.09 — Reject navigation to obsolete Ruff rows during the deferred panel update.

**Operation:** REPLACE. **File:** `main.py`. Replace only the exact old block within the shown context.

**BEFORE:**

```python
        for editor in self.tab_view.all_editors():
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and controller.uri == diagnostic.uri:
                self.tab_view.focus_editor(editor)
                editor.setCursorPosition(point.line, point.column)
```

**Exact old block:**

```python
            if controller is not None and controller.uri == diagnostic.uri:
                self.tab_view.focus_editor(editor)
```

**Code to REPLACE WITH:**

```python
            if controller is not None and controller.uri == diagnostic.uri:
                if (diagnostic.revision is not None
                        and diagnostic.revision != controller.document_version):
                    self.statusBar().showMessage("This problem belongs to an older document revision.", 4000)
                    return
                self.tab_view.focus_editor(editor)
```

**AFTER:**

```python
        for editor in self.tab_view.all_editors():
            controller = getattr(editor, "ruff_lsp", None)
            if controller is not None and controller.uri == diagnostic.uri:
                if (diagnostic.revision is not None
                        and diagnostic.revision != controller.document_version):
                    self.statusBar().showMessage("This problem belongs to an older document revision.", 4000)
                    return
                self.tab_view.focus_editor(editor)
                editor.setCursorPosition(point.line, point.column)
```

**Why and verify:** Reject navigation to obsolete Ruff rows during the deferred panel update. The method walkthrough explains ownership and data flow. Run `python -m py_compile main.py` after completing its edits.

## IMPLEMENTATION STEP 03.10 — Regression tests

**CREATE:** `tests/test_diagnostic_collections.py`. **BEFORE:** absent. **Code to ADD / AFTER — complete file:**

```python
"""Test actual manager methods without requiring a Qt installation."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace


class Signal:
    def __init__(self): self.events = []
    def connect(self, callback): self.callback = callback
    def emit(self, value): self.events.append(value)


class Timer:
    def __init__(self, parent): self.timeout, self.active = Signal(), False
    def setSingleShot(self, value): pass
    def setInterval(self, value): pass
    def isActive(self): return self.active
    def start(self): self.active = True


class Owner:
    def __init__(self, parent): pass


def manager():
    """Compile the real class; replace only Qt infrastructure with test doubles."""
    path = Path(__file__).resolve().parents[1] / 'ruff_implementation/diagnostics_manager.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    nodes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    future = ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0)
    module = ast.Module(body=[future]+nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    scope = {'QObject': Owner, 'QTimer': Timer, 'pyqtSignal': lambda *args: Signal()}
    exec(compile(module, str(path), 'exec'), scope)
    return scope['DiagnosticsManager']()


def diagnostic(provider, uri='file:///a.py'):
    """Supply the neutral fields the manager reads; no provider-specific API."""
    return SimpleNamespace(provider=provider, uri=uri, severity=3, path=None,
                           source_range=SimpleNamespace(start=SimpleNamespace(line=0, column=0)))


class CollectionTests(unittest.TestCase):
    def test_provider_clear_preserves_other_provider(self):
        store = manager()
        store.replace('ruff', 'file:///a.py', [diagnostic('ruff')])
        store.replace('basedpyright', 'file:///a.py', [diagnostic('basedpyright')])
        store.clear_collection('ruff', 'file:///a.py')
        self.assertEqual([d.provider for d in store.all()], ['basedpyright'])

    def test_publication_is_deferred_and_current(self):
        store = manager()
        store.replace('ruff', 'file:///a.py', [diagnostic('ruff')])
        store.replace('spelling', 'file:///a.py', [diagnostic('spelling')])
        self.assertEqual(store.changed.events, [])
        self.assertTrue(store._publish_timer.active)
        store._publish()
        self.assertEqual(len(store.changed.events), 1)
        self.assertEqual(len(store.changed.events[0]), 2)

    def test_identity_error_preserves_store(self):
        store = manager()
        with self.assertRaises(ValueError):
            store.replace('ruff', 'file:///a.py', [diagnostic('spelling')])
        self.assertEqual(store.all(), [])

    def test_document_clear_preserves_other_document(self):
        store = manager()
        store.replace('ruff', 'file:///a.py', [diagnostic('ruff')])
        store.replace('ruff', 'file:///b.py', [diagnostic('ruff', 'file:///b.py')])
        store.clear_document('file:///a.py')
        self.assertEqual([d.uri for d in store.all()], ['file:///b.py'])


if __name__ == '__main__': unittest.main()
```

The loader compiles the actual manager class while replacing only Qt infrastructure with deterministic doubles. It does not duplicate the manager algorithms. Tests cover provider isolation, deferred/current publication, identity rejection and document-scoped removal. They cannot verify real event-loop scheduling or native panel behavior.

## Verification and debugging

```shell
python -m unittest discover -s tests -p test_diagnostic_collections.py -v
```

**Executed:** nine exact source edits applied once to a disposable cumulative source copy, all modified Python parsed, and four regression tests passed. No native Qt session was run here. The remote repository remains unchanged.

In the application, open Diagnostics → Problems and verify the new Provider column. Trigger multiple Ruff errors, fix one, and verify the panel shows the latest collection. Activate a current row to navigate. An outdated Ruff row must show a short status message rather than jump to stale coordinates. Test two open documents so clearing one cannot erase the other.

The existing connection remains: Ruff diagnostics_changed → MainWindow's adapter → DiagnosticsManager.replace → deferred changed → ProblemsPanel.set_diagnostics. Row activation follows ProblemsPanel.diagnosticActivated → MainWindow._open_problem. The revision guard is necessary because the old row can briefly remain visible until the deferred notification runs.

If no updates appear, inspect the running GUI event loop and existing changed connection. If updates are delayed until manual interaction, do not replace the timer with blocking sleeps. If another provider disappears, inspect clear_document callers: individual provider controllers must use clear_collection. This chapter still clears Ruff Problems rows on edits as the current controller does; Topic 48 changes pending/stale display policy. Retaining rows or squiggles does not make their old positions safe for quick fixes.

## Knowledge check

Why are provider and URI both required? Why is empty Ruff output different from a clean document? Why does all() already show new data before changed fires? Why must a stale row not navigate by its old coordinates? Why is provider_data kept separate from neutral UI fields?

## Lesson checkpoint

**Taught:** provider ownership, snapshot replacement, coalesced UI updates and revision-aware navigation. **Implemented in this guide:** all source edits, provider column and test file. **Verified:** Python syntax and four deterministic manager tests. **Pending locally:** native event-loop and navigation checks. **Learner exercises:** not yet confirmed.

Next chapters wire additional providers into this foundation and establish explicit freshness/action rules. No Basedpyright or spelling service is claimed to be active after this chapter alone.
