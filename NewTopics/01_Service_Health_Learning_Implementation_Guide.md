# CHAPTER 01: Make analysis-service health visible

This is the first of four cumulative guides for MyCodeEditor. It builds a compact status-bar button and a reusable details panel for Ruff, Basedpyright and spelling. You will learn how to expose asynchronous service state without running analysis twice or blocking typing.

**Source baseline:** `main`, commit `0972546b247e2a24babfa9b603050977fc11e210`, inspected 30 November 2026. [Pinned repository](https://github.com/ConfidentCupcake/MyCodeEditor/tree/0972546b247e2a24babfa9b603050977fc11e210). Target: Python source, not a packaged executable. The repository contains the rich-completion fixes. No repository AGENTS.md was found.

**Status:** applied and tested in an isolated copy, not pushed or installed in your checkout. Later guides start from the result of this guide. Compare every BEFORE block before replacing code; do not overwrite newer local work to force a match.

**Acceptance milestone:** an invalid selected interpreter produces a persistent failure indication; correcting the interpreter and restarting restores a ready state, while the previous error remains available for explanation. Closing the details panel does not stop analysis; closing the application stops observation before service teardown.

## 1. Understanding the problem

Your `MainWindow` starts Ruff before it finishes building the UI. Later it constructs `ProviderBridge` for Basedpyright and `SpellingProvider` for spelling. Infrastructure errors currently go mainly to terminal output or temporary status-bar messages. Once a message disappears, no persistent panel explains why a file has no underlines.

Three different things are easily confused: a Python package being installed, a process having started, and a language server having completed its protocol handshake. None proves that the current file has no errors. A fourth fact—whether a particular document revision has been analysed—belongs to the diagnostic pipeline, not simply to process health.

The two external language servers run in `window.python_runner.interpreter`. Spelling runs in a worker inside the editor's own Python process, so its environment is `sys.executable`. These paths can differ. Displaying one interpreter for all three services would hide an important failure cause.

The existing `_restart_ruff()` method also restarts Basedpyright and reconnects documents. This chapter deliberately labels its button **Restart Ruff + Basedpyright**. A button called only “Restart Ruff” would misdescribe the repository's actual behavior.

## 2. Learn the concepts

### LESSON 01 — State is evidence, not optimism

Start with a pure function before writing any widget:

```python
# Illustrative example; the complete implementation appears in Section 7.
def describe(ready, starting):
    if ready:
        return "Ready"
    return "Starting" if starting else "Stopped"

assert describe(False, True) == "Starting"
```

`ready` and `starting` answer different questions. The first `if` wins only after the handshake. The conditional expression returns one of two strings; it does not change the service. This function is easy to test because it has no timer, widget or process.

The reference `connection_state()` adds retry scheduling and failed startup. Its order matters: a scheduled retry is an action currently in progress, even if an earlier failure exists. A retained error must not permanently label a successfully restarted server as failed.

An alternative is a large central enum-driven state machine. That becomes useful when your application owns many different service transitions. Here the existing transport already owns retries and readiness. Reusing its facts avoids a second state machine drifting out of sync.

### LESSON 02 — Current state and historical error are separate

Consider this sequence: startup fails, the interpreter is corrected, restart succeeds. The state should read Ready. The error column should still explain the previous failure. Otherwise the evidence vanishes just when you are trying to troubleshoot it.

The new `_remember_error()` method records the last error emitted by `server_error`. Connecting the signal inside the transport constructor catches errors that occur before the health UI exists. Storing a bounded final 4,000 characters avoids unbounded retained messages. This is an infrastructure history, not a list of errors found in your source code.

The inherited connection is also active for `TypeClient`. You do not create another signal or duplicate the same storage in the subclass. The constructor executes when the client object is created; the slot executes later when its signal is emitted.

Spelling has no language-server handshake. Its health can be Idle / not validated, Analysing, Ready after a complete scan, or Failed after a worker exception. An incomplete Python token stream is not a crashed service. The UI makes no claim that every file was scanned merely because one scan completed.

### LESSON 03 — Observe cheaply; do not perform analysis from the panel

Qt has one GUI event loop. A blocking process wait or expensive parse inside a button refresh can prevent it from handling keyboard and paint events. This feature therefore reads only existing metadata every 500 ms. It never copies document text and never launches another Ruff/Basedpyright process to ask whether the existing one works.

```python
# Illustrative QObject ownership pattern.
timer = QTimer(owner)
timer.setInterval(500)
timer.timeout.connect(refresh_metadata)
timer.start()
```

`owner` controls lifetime through Qt parenting. `connect()` registers a callable without invoking it; do not write `refresh_metadata()` there. `start()` arms repeated delivery. The timeout is a sampling interval, not a precise deadline. During application shutdown, explicitly stop it before the owners it observes begin shutting down.

An event-only design could eliminate polling, but every provider would need a complete health-event contract, including replacement and pending work. A bounded, metadata-only sample is a modest integration for the current source. The per-keystroke analysis scheduling remains unchanged.

### LESSON 04 — Restarts replace objects

`ProviderBridge.restart()` replaces `providers.client`. Ruff restart also creates a new client object. If the panel stores the original client once, it will display a retired process forever. `refresh()` therefore obtains the current clients from the window every time.

This is an example of ownership versus observation. The window and bridge own server lifecycle. The panel observes them and asks the existing owners to restart them. It never steals their processes, disconnects their diagnostics signals, or starts a client already shutting down.

The details dialog is created once. Reopening it reuses the rows, timer and signal connections. Rebuilding it on every click risks duplicate callbacks and makes selection/column sizes jump. Updating item text in place keeps the interface stable.

### LESSON 05 — Version metadata has a source

A successful LSP initialize response may contain `serverInfo.version`. The code records that field only after validating initialization. If a server omits it, the panel says “Not reported”; it does not fabricate a version or mistake the editor's package metadata for the selected interpreter's installation.

For spelling, `importlib.metadata.version('pyspellchecker')` queries the editor runtime, which actually runs the spelling worker. The distribution name is `pyspellchecker`; the import name used by your scanner is `spellchecker`. These names need not match. Missing package metadata is handled explicitly. The lookup is performed once, never every 500 ms; actual dictionary loading remains lazy in the spelling worker.

## 3. Explore documentation

| Documentation | What to inspect | How it applies |
|---|---|---|
| [Qt QProcess](https://doc.qt.io/archives/qt-5.15/qprocess.html) | `started`, `errorOccurred`, `finished`, `state` | A started process is transport evidence, not completed LSP initialization. The existing client already handles these signals. |
| [Qt QTimer](https://doc.qt.io/qt-5/qtimer.html) | `timeout`, `start`, `stop`, event-loop ownership | Use sampling without sleeping or blocking the GUI. |
| [Python package metadata](https://docs.python.org/3/library/importlib.metadata.html) | `version` and `PackageNotFoundError` | Query the spelling distribution in its actual runtime. |
| [LSP initialize result](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/#initializeResult) | Optional `serverInfo` | Do not assume every language server reports its version. |
| [Repository transport](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/ruff_implementation/ruff_lsp_client.py) | `is_ready`, `start`, `_on_finished`, `shutdown` | Read the existing lifecycle before adding UI around it. |

Documentation-reading task: locate where `is_ready` checks both `_initialized` and the QProcess state. Explain why using `_started` alone is insufficient. Then find `_restart_timer` and identify which component owns retry policy.

## 4. Plan your implementation

Create `ruff_implementation/service_health.py` and `tests/test_service_health.py`. Modify `ruff_lsp_client.py`, `type_client.py` and `spelling.py` to expose truthful metadata; then connect the feature in `main.py`.

Keep `ProviderBridge`, the diagnostic painters, lexer, completion worker and existing document synchronization unchanged. No new runtime package is required. The test suite already declares pytest and pytest-qt in `.[test]`.

| Component | Responsibility | Runs when |
|---|---|---|
| `_remember_error()` | Retain the latest transport error | `server_error` emits |
| Initialize-response edits | Record actual server version | Successful handshake |
| Spelling health fields | Distinguish pending, failed and completed work | Existing worker-result consumption |
| `connection_state()` | Convert known transport facts into a label | Each refresh |
| `ServiceHealth.__init__()` | Create owned UI and connect actions once | After providers exist |
| `_server_row()` | Gather one current client's metadata | Each refresh |
| `refresh()` | Update rows without reading source | Timer / explicit refresh |
| `show()` | Open the existing nonmodal dialog | Status button click |
| `restart_servers()` | Delegate to existing reconnection logic | Explicit restart click |
| `retry_spelling()` | Delegate to existing invalidation/rescan logic | Explicit retry click |
| `shutdown()` | Stop UI observation before teardown | Accepted application close |

## 5. Write it yourself

1. Implement the pure state selector. Use tests to establish precedence: Ready, retry scheduled, starting, then failed/stopped.
2. Add historical error storage to the shared transport constructor. Define the slot before wiring the UI. Predict what happens when the error signal emits before `MainWindow.init_ui()` finishes.
3. Read `serverInfo` in both initialize callbacks. Protect the optional dictionary access. The absence of a version must not fail an otherwise valid handshake.
4. Add spelling fields. Update them where `future.result()` is already consumed on the GUI thread. Do not read a future prematurely or move widget access into the spelling thread.
5. Create a dialog with five columns. Use one row per service. Keep the dialog nonmodal so it can remain open while you type.
6. Implement `refresh()` using live owner lookups. Never call `editor.text()` or start a process here. Display the actual spelling runtime separately.
7. Connect actions to the existing restart/retry methods. Make the combined-server restart label accurate.
8. Construct the controller after `self.spelling` exists. Stop it before calling provider shutdown. Reject further actions once closed.

Small design exercise: why does a button click call `self.refresh()` before showing the dialog even though a timer already exists? It removes up to one sampling interval of stale display when the user explicitly asks for details.

## 6. Exercises and verification

### Beginner — Predict state after recovery

**Task:** supply inputs for failed startup, scheduled retry, successful startup with an old retained error, and deliberate stop. **Success:** the ready case remains Ready while history stays visible.

<details><summary>Hint</summary>
Current state is computed from live facts. Historical error is a separate column.
</details>
<details><summary>Solution</summary>
`connection_state(False, False, False, 'failure')` returns Failed; `(False, False, True, 'failure')` returns Retry scheduled; `(True, True, False, 'failure')` returns Ready; `(False, False, False, '')` returns Stopped.
</details>

### Intermediate — Simulate client replacement

**Task:** construct the panel with a ready fake client, replace `window.providers.client` with a failed one, then refresh. **Constraint:** do not reconstruct the panel. **Success:** the Basedpyright row changes to Failed and shows the replacement's error.

<details><summary>Hint</summary>
Cache the widget rows, not the service object whose owner can replace it.
</details>
<details><summary>Solution</summary>
The reference test `test_panel_uses_current_clients_and_real_runtime` does exactly this. `_server_row(w.providers.client)` obtains the replacement at refresh time.
</details>

### Challenge — Preserve shutdown correctness

**Task:** close the dialog, reopen it, and then begin application shutdown. Ensure no second timer was created and restart/retry actions cannot start new work after shutdown. **Success:** the sampling timer is inactive and action callbacks have no effect.

<details><summary>Hint</summary>
Closing a nonmodal dialog hides its interface; application shutdown is a different lifecycle transition.
</details>
<details><summary>Solution</summary>
Create the timer once in the controller constructor. In `shutdown()`, set `closed`, stop the timer, hide the dialog and disable buttons. Each action also checks `closed` so direct calls are safe after teardown starts.
</details>

**Knowledge check:** Why can Ready coexist with a nonempty Last error? Which interpreter runs spelling? Why is “Not reported” a valid server-version value? Which existing method restarts both servers?

**Automated verification from the repository root:**

```powershell
python -m pip install -e ".[test]"
python -m pytest tests/test_service_health.py -q
python -m pytest tests -q
```

**Executed:** the complete suite passed **102 tests in 6.98 seconds** in Linux/offscreen mode, Python 3.12.14 with PyQt5 5.15.11. This includes the four new health regressions and the existing rich-completion/diagnostic tests. Tests exercise pure state, retained transport errors, real panel widgets, client replacement, delegated actions and shutdown. They do not certify Windows window placement or every actual server-installation failure. The client error test emits the real transport signal; it does not pretend to test a missing executable by launching one.

**Manual acceptance:** launch with `python main.py`, open the status panel, inspect interpreter paths and available versions, type in Python and Markdown buffers, then try an invalid interpreter and recover through Choose interpreter + Restart. Ensure early startup errors remain readable. Close/reopen the dialog several times; normal analysis must continue. Cancel an unsaved-changes close prompt: the services and panel must remain usable. Accept application close: no health refresh should run against retiring providers.

**Troubleshooting:** “Idle / not validated” for spelling is expected before a complete scan; create a valid eligible document. “Not reported” means the server omitted optional metadata. A Ready transport with absent diagnostics requires checking document eligibility, configuration and provider results—it is not proof of a working entire pipeline. Ruff's “Waiting for results” reflects pending edited-buffer work, while Basedpyright exposes readiness here; this chapter does not invent an accurate per-file progress percentage.

**Checkpoint:** taught lifecycle evidence, ownership, metadata and UI observation; implemented in the validation copy; verified 102 tests; learner exercises and native Windows acceptance remain pending. Next: unused-code detection including `_names`.

## 7. Complete reference implementation

The installation steps below are cumulative and dependency-ordered. Every existing BEFORE block is reconstructed from the pinned source plus preceding edits, and every new file is shown in full. The code is the tested solution for comparison after you attempt Section 5.

### IMPLEMENTATION STEP 01.01: CREATE `ruff_implementation/service_health.py`

**File / where:** `ruff_implementation/service_health.py`, new file in the existing `ruff_implementation` directory. **BEFORE:** this file does not exist in the chapter baseline. **Why:** provide the complete feature implementation before wiring its imports.

**Code to ADD; complete AFTER state:**

```python
"""Observe existing analysis services without starting a second analysis pipeline."""
from importlib.metadata import PackageNotFoundError, version
import sys

from PyQt5.QtCore import QObject, QTimer
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout,
)


def connection_state(ready, started, retrying, error):
    """Describe transport readiness; a PID alone never proves LSP readiness.

    Args are cheap booleans plus retained error text. Retry takes precedence
    over the old error because the transport has scheduled another attempt.
    This function does not inspect diagnostics or declare source code correct.
    """
    if ready:
        return 'Ready'
    if retrying:
        return 'Retry scheduled'
    if started:
        return 'Starting'
    return 'Failed' if error else 'Stopped'


class ServiceHealth(QObject):
    """Own a persistent status button and a reusable, nonmodal details dialog.

    The MainWindow owns this QObject and the widgets. Every 500 ms we sample
    existing metadata only: no source text, subprocess probe, parser or wait.
    Fetch current clients on every refresh because restart replaces objects.
    """
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.closed = False
        try:
            self.spelling_version = version('pyspellchecker')
        except PackageNotFoundError:
            self.spelling_version = 'Not installed in editor runtime'
        self.button = QPushButton('Analysis services', window)
        self.button.setToolTip('Show analysis services, environments and errors')
        window.statusBar().addPermanentWidget(self.button)
        self.dialog = QDialog(window)
        self.dialog.setWindowTitle('Analysis services')
        self.dialog.resize(1000, 350)
        layout = QVBoxLayout(self.dialog)
        layout.addWidget(QLabel(
            'Ready means the server handshake completed, not that your code is error-free.\n'
            'Last error is retained history. Spelling uses the editor runtime.', self.dialog))
        self.tree = QTreeWidget(self.dialog)
        self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(('Service', 'State', 'Version', 'Interpreter', 'Last error'))
        layout.addWidget(self.tree)
        self.rows = {name: QTreeWidgetItem(self.tree, [name])
                     for name in ('Ruff', 'Basedpyright', 'Spelling')}
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.actions = []
        for label, callback in (
            ('Restart Ruff + Basedpyright', self.restart_servers),
            ('Retry spelling', self.retry_spelling),
            ('Choose interpreter', window.choose_interpreter),
            ('Refresh', self.refresh),
        ):
            action = QPushButton(label, self.dialog)
            action.clicked.connect(callback)
            controls.addWidget(action)
            self.actions.append(action)
        self.button.clicked.connect(self.show)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def _server_row(self, client):
        """Read current transport metadata; version comes from initialize reply."""
        state = connection_state(client.is_ready, client._started,
                                 client._restart_timer.isActive(), client.last_error)
        return [state, client.server_version, str(client.python_executable), client.last_error]

    def refresh(self):
        """Update existing rows in place, preserving selection and column widths.

        'Waiting for results' means Ruff has outstanding edited-buffer work,
        not proof of CPU usage. The other server exposes transport readiness.
        Spelling is Ready only after a complete worker scan; before that it is
        Idle / not validated. Invalid syntax is not a service crash.
        """
        if self.closed:
            return
        w = self.window
        ruff = self._server_row(w.ruff_lsp_client)
        if ruff[0] == 'Ready' and any(
            getattr(getattr(d.analysis_owner, 'ruff_lsp', None), '_pending_diagnostics', False)
            for d in w.documents.all()
        ):
            ruff[0] = 'Waiting for results'
        types = self._server_row(w.providers.client)
        spell = w.spelling
        if spell.health_error:
            state = 'Failed'
        elif spell.is_running():
            state = 'Analysing'
        elif spell.last_scan_complete:
            state = 'Ready'
        else:
            state = 'Idle / not validated'
        rows = {'Ruff': ruff, 'Basedpyright': types,
                'Spelling': [state, self.spelling_version, sys.executable, spell.last_error]}
        for name, values in rows.items():
            item = self.rows[name]
            for column, value in enumerate(values, 1):
                if item.text(column) != value:
                    item.setText(column, value)
                    item.setToolTip(column, value)
        summary = ' | '.join(f'{name}: {values[0]}' for name, values in rows.items())
        self.button.setText('Analysis: attention' if any(
            values[0] in ('Failed', 'Stopped') for values in rows.values()) else 'Analysis services')
        self.button.setToolTip(summary)

    def show(self):
        """Reuse the dialog instead of creating a new signal/timer set per click."""
        if not self.closed:
            self.refresh()
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()

    def restart_servers(self):
        """Use MainWindow's existing restart path, including document reconnection.

        Ruff restart also restarts Basedpyright in this repository. The UI says
        so explicitly. Never call start() on a client already shutting down.
        """
        if not self.closed:
            self.window._restart_ruff()
            self.refresh()

    def retry_spelling(self):
        """Invalidate vocabulary/results; existing scheduling starts eligible work."""
        if not self.closed:
            self.window.spelling.reload()
            self.refresh()

    def shutdown(self):
        """Stop observing before provider teardown; no additional process to await."""
        self.closed = True
        self.timer.stop()
        self.dialog.hide()
        self.button.setEnabled(False)
        for action in self.actions:
            action.setEnabled(False)
```

**Verify:** run the focused tests in Section 6 after the integration steps. Each class and method is explained in the lessons and its docstring.

### IMPLEMENTATION STEP 01.02: REPLACE in `ruff_implementation/ruff_lsp_client.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/ruff_lsp_client.py`. **Why and connection:** Capture startup errors before MainWindow creates the health panel; keep actual server version separately.

**Existing neighboring code (BEFORE):**

```python
        super().__init__(parent)
        
        self.python_executable = python_executable
        self.workspace_root = Path(workspace_root).resolve()
```

**Exact OLD block:**

```python
        self.python_executable = python_executable
        self.workspace_root = Path(workspace_root).resolve()
```

**Code to REPLACE WITH:**

```python
        self.python_executable = python_executable
        self.last_error = ""
        self.server_version = "Not reported"
        self.server_error.connect(self._remember_error)
        self.workspace_root = Path(workspace_root).resolve()
```

**Result with neighboring code (AFTER):**

```python
        super().__init__(parent)
        
        self.python_executable = python_executable
        self.last_error = ""
        self.server_version = "Not reported"
        self.server_error.connect(self._remember_error)
        self.workspace_root = Path(workspace_root).resolve()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.03: REPLACE in `ruff_implementation/ruff_lsp_client.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/ruff_lsp_client.py`. **Why and connection:** Define the error slot on the shared transport so TypeClient inherits it.

**Existing neighboring code (BEFORE):**

```python
        self._stable_timer.timeout.connect(self._reset_retries_if_stable)

    @property
    def is_ready(self) -> bool:
        """Return True only after Ruff completed LSP initialization."""
```

**Exact OLD block:**

```python
    @property
    def is_ready(self) -> bool:
```

**Code to REPLACE WITH:**

```python
    def _remember_error(self, message: str) -> None:
        """Retain the latest infrastructure error, including failed startup.

        This is historical information, not the current connection state.
        A later successful restart may be Ready while this text remains useful.
        Bound retained text so a verbose server cannot grow the panel indefinitely.
        """
        self.last_error = str(message)[-4000:]

    @property
    def is_ready(self) -> bool:
```

**Result with neighboring code (AFTER):**

```python
        self._stable_timer.timeout.connect(self._reset_retries_if_stable)

    def _remember_error(self, message: str) -> None:
        """Retain the latest infrastructure error, including failed startup.

        This is historical information, not the current connection state.
        A later successful restart may be Ready while this text remains useful.
        Bound retained text so a verbose server cannot grow the panel indefinitely.
        """
        self.last_error = str(message)[-4000:]

    @property
    def is_ready(self) -> bool:
        """Return True only after Ruff completed LSP initialization."""
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.04: REPLACE in `ruff_implementation/ruff_lsp_client.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/ruff_lsp_client.py`. **Why and connection:** Record the version reported by the running server. Missing optional metadata is shown honestly.

**Existing neighboring code (BEFORE):**

```python
            return
        self.position_encoding = encoding
        self.notify("initialized", {})
        self._initialized = True
        self._stable_timer.start()
```

**Exact OLD block:**

```python
        self.notify("initialized", {})
        self._initialized = True
```

**Code to REPLACE WITH:**

```python
        info = result.get("serverInfo", {})
        self.server_version = str(info.get("version") or "Not reported") if isinstance(info, dict) else "Not reported"
        self.notify("initialized", {})
        self._initialized = True
```

**Result with neighboring code (AFTER):**

```python
            return
        self.position_encoding = encoding
        info = result.get("serverInfo", {})
        self.server_version = str(info.get("version") or "Not reported") if isinstance(info, dict) else "Not reported"
        self.notify("initialized", {})
        self._initialized = True
        self._stable_timer.start()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.05: REPLACE in `ruff_implementation/type_client.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/type_client.py`. **Why and connection:** Record the version reported by the running server. Missing optional metadata is shown honestly.

**Existing neighboring code (BEFORE):**

```python
        
        self.position_encoding = "utf-16"
        self.notify("initialized", {})
        self._initialized = True
        self.notify("workspace/didChangeConfiguration", {"settings": self.configuration()})
```

**Exact OLD block:**

```python
        self.notify("initialized", {})
        self._initialized = True
```

**Code to REPLACE WITH:**

```python
        info = result.get("serverInfo", {})
        self.server_version = str(info.get("version") or "Not reported") if isinstance(info, dict) else "Not reported"
        self.notify("initialized", {})
        self._initialized = True
```

**Result with neighboring code (AFTER):**

```python
        
        self.position_encoding = "utf-16"
        info = result.get("serverInfo", {})
        self.server_version = str(info.get("version") or "Not reported") if isinstance(info, dict) else "Not reported"
        self.notify("initialized", {})
        self._initialized = True
        self.notify("workspace/didChangeConfiguration", {"settings": self.configuration()})
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.06: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Expose spelling health without reading source or waiting for a worker from the panel.

**Existing neighboring code (BEFORE):**

```python
        """Create a lazy single-worker executer and a GUI owned scheduling timer."""
        super().__init__(window)
        self.window = window
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="editor-spelling")
        self.job = None
```

**Exact OLD block:**

```python
        self.window = window
        self.pool = ThreadPoolExecutor
```

**Code to REPLACE WITH:**

```python
        self.window = window
        self.last_error = ""
        self.health_error = ""
        self.last_scan_complete = False
        self.pool = ThreadPoolExecutor
```

**Result with neighboring code (AFTER):**

```python
        """Create a lazy single-worker executer and a GUI owned scheduling timer."""
        super().__init__(window)
        self.window = window
        self.last_error = ""
        self.health_error = ""
        self.last_scan_complete = False
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="editor-spelling")
        self.job = None
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.07: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Retry clears current failure state but retains the last-error history.

**Existing neighboring code (BEFORE):**

```python
        if self.closed:
            return
        self.generation += 1
        if self.job is not None:
            self.job[3].set()
```

**Exact OLD block:**

```python
        self.generation += 1
        if self.job is not None:
```

**Code to REPLACE WITH:**

```python
        self.generation += 1
        self.health_error = ""
        self.last_scan_complete = False
        if self.job is not None:
```

**Result with neighboring code (AFTER):**

```python
        if self.closed:
            return
        self.generation += 1
        self.health_error = ""
        self.last_scan_complete = False
        if self.job is not None:
            self.job[3].set()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.08: REPLACE in `ruff_implementation/spelling.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling.py`. **Why and connection:** Record worker failure or successful tokenization on the GUI thread where the future is consumed.

**Existing neighboring code (BEFORE):**

```python
                except CancelledError:
                    self.done.pop(uri, None)
                except Exception as error:
                    self.window.statusBar().showMessage(f"Spelling scan failed: {error}. Use Reload Spelling to retry.", 8000)
                else:
                    self.publish(uri, key, result)
        due = [(deadline, uri, key) for uri, (key, deadline) in self.observed.items() if uri in current and current[uri] == key and self.done.get(uri) != key and now >= deadline]
```

**Exact OLD block:**

```python
                except Exception as error:
                    self.window.statusBar().showMessage(f"Spelling scan failed: {error}. Use Reload Spelling to retry.", 8000)
                else:
                    self.publish(uri, key, result)
```

**Code to REPLACE WITH:**

```python
                except Exception as error:
                    self.last_error = self.health_error = str(error)[-4000:]
                    self.window.statusBar().showMessage(f"Spelling scan failed: {error}. Use Reload Spelling to retry.", 8000)
                else:
                    self.health_error = ""
                    self.last_scan_complete = result.complete
                    self.publish(uri, key, result)
```

**Result with neighboring code (AFTER):**

```python
                except CancelledError:
                    self.done.pop(uri, None)
                except Exception as error:
                    self.last_error = self.health_error = str(error)[-4000:]
                    self.window.statusBar().showMessage(f"Spelling scan failed: {error}. Use Reload Spelling to retry.", 8000)
                else:
                    self.health_error = ""
                    self.last_scan_complete = result.complete
                    self.publish(uri, key, result)
        due = [(deadline, uri, key) for uri, (key, deadline) in self.observed.items() if uri in current and current[uri] == key and self.done.get(uri) != key and now >= deadline]
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.09: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Import the controller after its complete new-file implementation.

**Existing neighboring code (BEFORE):**

```python
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.ruff_lsp_controller import RuffLspController
from ruff_implementation.spelling import SpellingProvider
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Exact OLD block:**

```python
from ruff_implementation.spelling import SpellingProvider
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
```

**Result with neighboring code (AFTER):**

```python
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.ruff_lsp_controller import RuffLspController
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.10: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Construct after both services and Problems exist, so the health adapter can inspect real owners.

**Existing neighboring code (BEFORE):**

```python
        self._install_problems()
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self._install_command_palette()
```

**Exact OLD block:**

```python
        self.spelling = SpellingProvider(self)
        self._install_command_palette()
```

**Code to REPLACE WITH:**

```python
        self.spelling = SpellingProvider(self)
        self.service_health = ServiceHealth(self)
        self._install_command_palette()
```

**Result with neighboring code (AFTER):**

```python
        self._install_problems()
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self.service_health = ServiceHealth(self)
        self._install_command_palette()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.11: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Stop UI sampling and disable actions before shutting down providers.

**Existing neighboring code (BEFORE):**

```python
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.spelling.shutdown()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
```

**Exact OLD block:**

```python
        self.spelling.shutdown()
        self.providers.shutdown()
```

**Code to REPLACE WITH:**

```python
        self.service_health.shutdown()
        self.spelling.shutdown()
        self.providers.shutdown()
```

**Result with neighboring code (AFTER):**

```python
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.service_health.shutdown()
        self.spelling.shutdown()
        self.providers.shutdown()
        self.ruff_lsp_client.shutdown()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 01.12: CREATE `tests/test_service_health.py`

**Where:** new test module under `tests/`. **BEFORE:** file does not exist. **Why:** protect the behavior introduced in this chapter. **Code to ADD / complete AFTER:**

```python
"""Health state regressions using real Qt widgets and lightweight service owners."""
import sys
from pathlib import Path
from types import SimpleNamespace

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QMainWindow

from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.service_health import ServiceHealth, connection_state


def test_readiness_is_not_just_started():
    assert connection_state(False, True, False, '') == 'Starting'
    assert connection_state(True, True, False, 'old failure') == 'Ready'
    assert connection_state(False, False, True, 'old failure') == 'Retry scheduled'
    assert connection_state(False, False, False, 'failure') == 'Failed'


def test_transport_retains_startup_errors(qtbot, tmp_path):
    client = RuffLspClient(str(tmp_path / 'missing-python'), tmp_path)
    client.server_error.emit('startup failed')
    assert client.last_error == 'startup failed'
    assert client.server_version == 'Not reported'
    client.shutdown()


def build_window(qtbot):
    w = QMainWindow()
    qtbot.addWidget(w)
    client = SimpleNamespace(is_ready=True, _started=True, _restart_timer=QTimer(w),
        last_error='', server_version='test-version', python_executable=sys.executable)
    w.ruff_lsp_client = client
    w.providers = SimpleNamespace(client=client)
    w.documents = SimpleNamespace(all=lambda: [])
    w.spelling = SimpleNamespace(health_error='', last_error='', last_scan_complete=False,
        is_running=lambda: False, reload=lambda: None)
    w.choose_interpreter = lambda: None
    w._restart_ruff = lambda: None
    health = ServiceHealth(w)
    return w, health


def test_panel_uses_current_clients_and_real_runtime(qtbot):
    w, health = build_window(qtbot)
    try:
        assert health.rows['Ruff'].text(1) == 'Ready'
        assert health.rows['Spelling'].text(1) == 'Idle / not validated'
        assert health.rows['Spelling'].text(3) == sys.executable
        replacement = SimpleNamespace(**vars(w.providers.client))
        replacement.is_ready = replacement._started = False
        replacement.last_error = 'New environment failed'
        w.providers.client = replacement
        health.refresh()
        assert health.rows['Basedpyright'].text(1) == 'Failed'
        assert 'New environment failed' in health.rows['Basedpyright'].text(4)
        assert health.button.text() == 'Analysis: attention'
    finally:
        health.shutdown()


def test_retry_and_shutdown_use_existing_owners(qtbot):
    w, health = build_window(qtbot)
    calls = []
    w._restart_ruff = lambda: calls.append('servers')
    w.spelling.reload = lambda: calls.append('spelling')
    health.restart_servers()
    health.retry_spelling()
    assert calls == ['servers', 'spelling']
    health.shutdown()
    health.restart_servers()
    assert calls == ['servers', 'spelling']
    assert not health.timer.isActive()
    assert not health.button.isEnabled()
```

**Verify:** run the exact pytest commands from Section 6; keep all existing tests.
