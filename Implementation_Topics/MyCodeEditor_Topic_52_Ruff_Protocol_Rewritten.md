# CHAPTER 52: Ruff protocol, coordinates, restart and diagnostic events

**Baseline:** [MyCodeEditor commit 9e709f8f274d](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813), with rewritten Topics 34, 37 (including its blocked-signal loading correction), and 45 applied. This chapter was prepared against that pinned source, not an unverified newer HEAD. Proposed guide changes were applied only to a disposable validation copy.

**Milestone:** Ruff starts without a GUI-thread process wait; requests finish or time out; malformed messages cannot masquerade as a successful clean-file result; Unicode coordinates and hover avoid unnecessary full-document copying. The syntax palette remains unchanged.

## What the repository already does, and what needs changing

The existing client correctly uses a persistent Ruff server, byte-counted Content-Length framing, partial-message buffering, full-text document synchronization and negotiated position encoding. The controller already sends text from unsaved buffers and checks explicit diagnostic versions. These mechanisms are retained.

The current `start` nevertheless calls `waitForStarted(5_000)` on the GUI thread. Startup/restart can therefore pause the editor. This is a separate problem from per-keystroke lexer cost. Pending requests currently have no timeout, termination silently discards callbacks, and delayed stability callbacks can outlive the process run that scheduled them. Diagnostic hover also copies and encodes the whole document just to determine a line number.

The original Topic 52 refers to a cumulative scheduler and earlier chapters that are absent from the live checkout. This rewrite installs directly into the current client/controller and requires no invented scheduler package.

**Boundary:** This chapter does not add Basedpyright or German/English spelling. It also does not solve the trust problem of versionless pushed diagnostics: the current controller still accepts those. Topic 48 must distinguish pending/stale/current results before enabling actions on retained ranges. Error transport, diagnostic freshness and semantic analysis are separate responsibilities.

## LESSON 52.01: Starting a process is not waiting for a process

`QProcess.start` initiates launch. The `started` signal calls `_initialize`; only a valid initialize response allows `initialized` and `server_ready`. Controllers then reopen their documents through the existing signal connection.

```python
# Conceptual Qt sequence; the complete wiring is in the edits below.
process.started.connect(send_initialize)
process.start(python_executable, ["-m", "ruff", "server"])
# Return to the GUI event loop immediately.
```

A timer measures the allowed launch/handshake lifetime without blocking input. Timeout kills the child process; process termination performs cleanup and the existing bounded retry policy. FailedToStart needs explicit routing because Qt does not emit the normal finished signal for that failure. A duplicate cleanup guard prevents counting the same failure twice.

### Method walkthrough: lifecycle ownership

| Method/field | Purpose and connection |
| --- | --- |
| __init__ additions | Own three single-shot timers and per-request timers as QObject children; connect process.started exactly once. |
| start | Reject duplicate starts, stop an old retry timer, begin the startup deadline and launch asynchronously. |
| _initialization_expired | Report infrastructure failure and terminate a hung launch/handshake. |
| _on_initialized | Validate capabilities/encoding, stop the startup timer, send initialized, mark ready and start the stability interval. |
| _reset_retries_if_stable | Existing method resets retry count only after a stable running period. Its timer now belongs to this run and is stopped at termination. |
| _on_process_error | Report an error; route FailedToStart into normal cleanup. |
| _on_finished | Stop lifecycle timers, notify controllers, complete pending callbacks with errors, then schedule bounded retries. |
| shutdown | Cancel pending restart/stability/startup timers, retain the existing shutdown → exit handshake and forced-stop deadline. |

The startup timeout is 10 seconds. Retry attempts remain capped at three, with exponential delays. This prevents an unavailable interpreter from spawning an endless restart loop. A long-running stable server resets that budget. No server failure is emitted as an empty diagnostics list.

## LESSON 52.02: A request needs exactly one completion

Each outgoing request receives an integer ID and a callback. A matching response removes the callback and its timer before calling application code. A timeout performs the same removal, sends best-effort cancellation when possible, and reports an error. A late response finds no callback and is ignored.

`request` retains compatibility with existing three-argument callers; it adds an optional timeout and returns the request ID. `params=None` still omits params, which matters for the existing shutdown call. The 128-pending-request limit bounds callback/timer storage. `_finish_request` centralizes completion so normal replies, timeout and termination use the same lifecycle. Callbacks must handle errors and should not raise exceptions; they execute on the GUI thread.

`_handle_message` validates the envelope before reading fields. Responses must contain exactly one of result/error and a valid ID. Unsupported server requests receive a MethodNotFound error. This client does not advertise configuration requests or dynamic registration support; future Basedpyright integration must supply the handlers it advertises instead of assuming these methods exist.

Successful empty diagnostics means the provider checked a document and returned no issues. A malformed list, process crash or request timeout means the check did not produce a trustworthy result. Confusing those cases makes underlines disappear while analysis is broken.

## LESSON 52.03: Coordinate conversion belongs at the boundary

Scintilla's low-level positions count UTF-8 bytes. LSP columns count units of the negotiated encoding; the editor's line/index indicator helpers use character indices. For `ä😀x`, the position before x is byte 6 in UTF-8, unit 3 in UTF-16 and character index 2.

`lsp_to_character` converts one line, clamps oversized offsets, and rounds incomplete encoded characters down. Unknown encodings and invalid columns raise ValueError. The controller catches invalid publications before painting, preserving the previous diagnostic display. The client advertises UTF-8 and UTF-16 and accepts only those negotiated values; the helper's UTF-32 path is available for future explicitly negotiated use.

Hover already receives a Scintilla byte position. `SCI_LINEFROMPOSITION` finds its line directly, eliminating a full text copy/encode/decode on every hover. The existing view and its style IDs are retained.

## Practice exercises

### Beginner — calculate an offset

Predict the UTF-16 column before x in `ä😀x`; explain the emoji's contribution. Constraint: do not change the GUI. Success: the conversion helper returns character index 2.

<details><summary>Hint</summary>The emoji occupies two UTF-16 code units.</details>
<details><summary>Solution</summary>The LSP column is 3: one unit for ä and two for the emoji. `lsp_to_character("ä😀x", 3, "utf-16")` returns 2.</details>

### Intermediate — late responses

Predict how many callback invocations occur after timeout followed by a successful response with the same ID. Constraint: keep the timeout error visible. Success: exactly one completion.

<details><summary>Hint</summary>Inspect when the pending dictionary entry is removed.</details>
<details><summary>Solution</summary>Timeout removes the entry before invoking the callback. The late response has nothing to complete. The included test asserts a single error completion.</details>

### Challenge — termination during startup

Trace FailedToStart, cleanup, retry, and shutdown before the retry fires. Constraint: no blocking waits and no new child process after shutdown. Success: the restart timer is stopped and start also rejects shutdown state.

<details><summary>Hint</summary>Cancellation and the guard in start provide separate protections.</details>
<details><summary>Solution approach</summary>FailedToStart calls cleanup once, which increments the retry counter and starts the owned restart timer. Shutdown stops that timer and sets _shutting_down. Even a previously queued callback reaching start returns without launching.</details>

## Step-by-step implementation

| File | Operation |
| --- | --- |
| ruff_implementation/ruff_lsp_client.py | MODIFY lifecycle, requests, message validation and logging. |
| code_intelligence/lsp_coordinates.py | CREATE pure coordinate helper. |
| ruff_implementation/ruff_lsp_controller.py | MODIFY conversion, invalid-field handling and hover lookup. |
| tests/test_ruff_protocol.py | CREATE deterministic regression tests. |
| main.py, diagnostic palette, Ruff project rules | KEEP existing integration and settings. |

Apply edits in order. Each replacement shows its exact old block and neighboring source. Do not replace the entire constructor. If the context differs, reconcile your checkout with the pinned baseline before continuing.

### IMPLEMENTATION STEP 52.01 — Own startup, restart, stability and request timers on the client.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        self.position_encoding = "utf-16"
        self._restart_attempts = 0
        self._max_restart_attempts = 3

    @property
```

**Exact old block:**

```python
        self._max_restart_attempts = 3
```

**Code to REPLACE WITH:**

```python
        self._max_restart_attempts = 3
        self._request_timers = {}
        self.launch_arguments = ["-m", "ruff", "server"]
        self.process.started.connect(self._initialize)
        self._initialize_timer = QTimer(self)
        self._initialize_timer.setSingleShot(True)
        self._initialize_timer.setInterval(10_000)
        self._initialize_timer.timeout.connect(self._initialization_expired)
        self._restart_timer = QTimer(self)
        self._restart_timer.setSingleShot(True)
        self._restart_timer.timeout.connect(self.start)
        self._stable_timer = QTimer(self)
        self._stable_timer.setSingleShot(True)
        self._stable_timer.setInterval(60_000)
        self._stable_timer.timeout.connect(self._reset_retries_if_stable)
```

**AFTER — combined source:**

```python
        self.position_encoding = "utf-16"
        self._restart_attempts = 0
        self._max_restart_attempts = 3
        self._request_timers = {}
        self.launch_arguments = ["-m", "ruff", "server"]
        self.process.started.connect(self._initialize)
        self._initialize_timer = QTimer(self)
        self._initialize_timer.setSingleShot(True)
        self._initialize_timer.setInterval(10_000)
        self._initialize_timer.timeout.connect(self._initialization_expired)
        self._restart_timer = QTimer(self)
        self._restart_timer.setSingleShot(True)
        self._restart_timer.timeout.connect(self.start)
        self._stable_timer = QTimer(self)
        self._stable_timer.setSingleShot(True)
        self._stable_timer.setInterval(60_000)
        self._stable_timer.timeout.connect(self._reset_retries_if_stable)

    @property
```

**Why and verify:** Own startup, restart, stability and request timers on the client. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.02 — Remove the five-second blocking startup wait and define timeout recovery.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        return self._initialized and self.process.state() == QProcess.Running

    def start(self):
        """
        Start exactly one native Ruff server process.

        A shared workspace server is important. Do not start one server for every tab:
        a server-per-tab design wastes processes and defeats LSP workspace configuration/state handling.
        """
        if self._started or self._shutting_down:
            # MainWindow can sefely call start more then once without spamming.
            # dublicate Ruff server process
            return

        self._started = True

        # The working directory helps Ruff discover project configuration and
        # makes workspace-relative behavior consistent with 'python main.py'.
        self.process.setWorkingDirectory(str(self.workspace_root))

        # This launches:
        #   C:\...\.venv\Scripts\python.exe -m ruff server
        self.process.start(self.python_executable, ["-m", "ruff", "server"])

        # waitForStarted only waits for process creation. It does not wait for
        # linting, diagnostics, or any normal ongoing server work.
        if not self.process.waitForStarted(5_000):
            self.server_error.emit(
                "Could not start Ruff Language Server: " + self.process.errorString()
            )
            self._started = False
            return

        # An LSP client must initialize before sending didOpen/didChange.
        self._initialize()

    def _initialize(self):
```

**Exact old block:**

```python
    def start(self):
        """
        Start exactly one native Ruff server process.

        A shared workspace server is important. Do not start one server for every tab:
        a server-per-tab design wastes processes and defeats LSP workspace configuration/state handling.
        """
        if self._started or self._shutting_down:
            # MainWindow can sefely call start more then once without spamming.
            # dublicate Ruff server process
            return

        self._started = True

        # The working directory helps Ruff discover project configuration and
        # makes workspace-relative behavior consistent with 'python main.py'.
        self.process.setWorkingDirectory(str(self.workspace_root))

        # This launches:
        #   C:\...\.venv\Scripts\python.exe -m ruff server
        self.process.start(self.python_executable, ["-m", "ruff", "server"])

        # waitForStarted only waits for process creation. It does not wait for
        # linting, diagnostics, or any normal ongoing server work.
        if not self.process.waitForStarted(5_000):
            self.server_error.emit(
                "Could not start Ruff Language Server: " + self.process.errorString()
            )
            self._started = False
            return

        # An LSP client must initialize before sending didOpen/didChange.
        self._initialize()
```

**Code to REPLACE WITH:**

```python
    def start(self):
        """Start Ruff asynchronously; process.started begins the LSP handshake.

        Never wait for process creation on the GUI thread. A ten-second timer
        covers both launch and initialize; retries remain bounded separately.
        Repeated calls while starting/running or shutting down are harmless.
        """
        if self._started or self._shutting_down:
            return
        self._restart_timer.stop()
        self._started = True
        self.process.setWorkingDirectory(str(self.workspace_root))
        self._initialize_timer.start()
        self.process.start(self.python_executable, self.launch_arguments)

    def _initialization_expired(self):
        """Abort a hung launch/handshake without blocking or claiming success."""
        if self._shutting_down or self.is_ready:
            return
        self.server_error.emit("Ruff launch/initialize timed out after 10 seconds.")
        if self.process.state() == QProcess.NotRunning:
            self._on_finished(-1, QProcess.CrashExit)
        else:
            self.process.kill()
```

**AFTER — combined source:**

```python
        return self._initialized and self.process.state() == QProcess.Running

    def start(self):
        """Start Ruff asynchronously; process.started begins the LSP handshake.

        Never wait for process creation on the GUI thread. A ten-second timer
        covers both launch and initialize; retries remain bounded separately.
        Repeated calls while starting/running or shutting down are harmless.
        """
        if self._started or self._shutting_down:
            return
        self._restart_timer.stop()
        self._started = True
        self.process.setWorkingDirectory(str(self.workspace_root))
        self._initialize_timer.start()
        self.process.start(self.python_executable, self.launch_arguments)

    def _initialization_expired(self):
        """Abort a hung launch/handshake without blocking or claiming success."""
        if self._shutting_down or self.is_ready:
            return
        self.server_error.emit("Ruff launch/initialize timed out after 10 seconds.")
        if self.process.state() == QProcess.NotRunning:
            self._on_finished(-1, QProcess.CrashExit)
        else:
            self.process.kill()

    def _initialize(self):
```

**Why and verify:** Remove the five-second blocking startup wait and define timeout recovery. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.03 — Reduce routine Ruff logging during editing.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
                    # Use debug only while integrating.
                    # Change to "warn" after success to reduce stderr logging noise.
                    "logLevel": "debug",
                }
```

**Exact old block:**

```python
                    "logLevel": "debug",
```

**Code to REPLACE WITH:**

```python
                    "logLevel": "warn",
```

**AFTER — combined source:**

```python
                    # Use debug only while integrating.
                    # Change to "warn" after success to reduce stderr logging noise.
                    "logLevel": "warn",
                }
```

**Why and verify:** Reduce routine Ruff logging during editing. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.04 — Validate negotiated coordinates and tie stability timing to this process run.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        self.request("initialize", params, self._on_initialized)

    def _on_initialized(self, result, error):
        """Complete initialization and retain negotiated position encoding."""
        if error is not None:
            self.server_error.emit(f"Ruff initialize failed: {error}")
            self._suppress_restart_once = True
            self.process.kill()
            return
        
        capabilities = (result or {}).get("capabilities", {})
        self.position_encoding = capabilities.get("positionEncoding", "utf-16")
        # Do not reset retries immediately: a server that initializes and then
        # crashes would otherwise retry forever. Reset only after a stable run.
        QTimer.singleShot(60_000, self._reset_retries_if_stable)
        self.notify("initialized", {})
        self._initialized = True
        self.server_ready.emit()
        
    def _reset_retries_if_stable(self):
```

**Exact old block:**

```python
    def _on_initialized(self, result, error):
        """Complete initialization and retain negotiated position encoding."""
        if error is not None:
            self.server_error.emit(f"Ruff initialize failed: {error}")
            self._suppress_restart_once = True
            self.process.kill()
            return
        
        capabilities = (result or {}).get("capabilities", {})
        self.position_encoding = capabilities.get("positionEncoding", "utf-16")
        # Do not reset retries immediately: a server that initializes and then
        # crashes would otherwise retry forever. Reset only after a stable run.
        QTimer.singleShot(60_000, self._reset_retries_if_stable)
        self.notify("initialized", {})
        self._initialized = True
        self.server_ready.emit()
```

**Code to REPLACE WITH:**

```python
    def _on_initialized(self, result, error):
        """Publish readiness only after a valid capability response and encoding.

        Failure is infrastructure failure, never a successful empty diagnostic
        snapshot. Invalid capabilities stop retries until the client is replaced.
        Owned timers are stopped on termination so an older run cannot reset a
        later run's retry counter.
        """
        self._initialize_timer.stop()
        if self._shutting_down or not self._started:
            return
        capabilities = result.get("capabilities") if isinstance(result, dict) else None
        encoding = capabilities.get("positionEncoding", "utf-16") if isinstance(capabilities, dict) else None
        if error is not None or encoding not in {"utf-8", "utf-16"}:
            self.server_error.emit(f"Ruff initialization failed: {error or 'invalid capabilities/encoding'}")
            self._suppress_restart_once = True
            self.process.kill()
            return
        self.position_encoding = encoding
        self.notify("initialized", {})
        self._initialized = True
        self._stable_timer.start()
        self.server_ready.emit()
```

**AFTER — combined source:**

```python
        self.request("initialize", params, self._on_initialized)

    def _on_initialized(self, result, error):
        """Publish readiness only after a valid capability response and encoding.

        Failure is infrastructure failure, never a successful empty diagnostic
        snapshot. Invalid capabilities stop retries until the client is replaced.
        Owned timers are stopped on termination so an older run cannot reset a
        later run's retry counter.
        """
        self._initialize_timer.stop()
        if self._shutting_down or not self._started:
            return
        capabilities = result.get("capabilities") if isinstance(result, dict) else None
        encoding = capabilities.get("positionEncoding", "utf-16") if isinstance(capabilities, dict) else None
        if error is not None or encoding not in {"utf-8", "utf-16"}:
            self.server_error.emit(f"Ruff initialization failed: {error or 'invalid capabilities/encoding'}")
            self._suppress_restart_once = True
            self.process.kill()
            return
        self.position_encoding = encoding
        self.notify("initialized", {})
        self._initialized = True
        self._stable_timer.start()
        self.server_ready.emit()
        
    def _reset_retries_if_stable(self):
```

**Why and verify:** Validate negotiated coordinates and tie stability timing to this process run. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.05 — Bound pending callbacks and remove timers when responses arrive.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            )

    def request(self, method: str, params, callback):
        """Send one request; omit params when the method requires no value."""
        request_id = self._next_request_id
        self._next_request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        self._pending_requests[request_id] = callback
        if not self._send(payload):
            self._pending_requests.pop(request_id, None)
            callback(None, {"message": "Ruff server is not running"})

    def notify(self, method: str, params: dict):
```

**Exact old block:**

```python
    def request(self, method: str, params, callback):
        """Send one request; omit params when the method requires no value."""
        request_id = self._next_request_id
        self._next_request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        self._pending_requests[request_id] = callback
        if not self._send(payload):
            self._pending_requests.pop(request_id, None)
            callback(None, {"message": "Ruff server is not running"})
```

**Code to REPLACE WITH:**

```python
    def request(self, method: str, params, callback, timeout_ms: int = 10_000):
        """Send one request with a bounded lifetime and invoke callback once.

        callback(result, error) runs on the GUI thread. A timeout or transport
        failure is an error, not a successful empty result. At most 128 requests
        remain pending. The returned integer identifies a sent request; None
        means it was rejected before sending. params=None omits the field.
        """
        if len(self._pending_requests) >= 128:
            callback(None, {"code": -32000, "message": "Too many pending LSP requests"})
            return None
        request_id = self._next_request_id
        self._next_request_id += 1
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        self._pending_requests[request_id] = callback
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._request_expired(request_id))
        self._request_timers[request_id] = timer
        timer.start(max(1, timeout_ms))
        if not self._send(payload):
            self._finish_request(request_id, None, {"code": -32000, "message": "Ruff server is not running"})
        return request_id

    def _finish_request(self, request_id, result, error):
        """Detach pending state before invoking application code; ignore late replies."""
        callback = self._pending_requests.pop(request_id, None)
        timer = self._request_timers.pop(request_id, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()
        if callback is not None:
            callback(result, error)

    def _request_expired(self, request_id):
        """Cancel outstanding work best-effort and complete locally with an error."""
        if request_id not in self._pending_requests:
            return
        if self.is_ready:
            self.notify("$/cancelRequest", {"id": request_id})
        self._finish_request(request_id, None, {"code": -32800, "message": "LSP request timed out"})
```

**AFTER — combined source:**

```python
            )

    def request(self, method: str, params, callback, timeout_ms: int = 10_000):
        """Send one request with a bounded lifetime and invoke callback once.

        callback(result, error) runs on the GUI thread. A timeout or transport
        failure is an error, not a successful empty result. At most 128 requests
        remain pending. The returned integer identifies a sent request; None
        means it was rejected before sending. params=None omits the field.
        """
        if len(self._pending_requests) >= 128:
            callback(None, {"code": -32000, "message": "Too many pending LSP requests"})
            return None
        request_id = self._next_request_id
        self._next_request_id += 1
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        self._pending_requests[request_id] = callback
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._request_expired(request_id))
        self._request_timers[request_id] = timer
        timer.start(max(1, timeout_ms))
        if not self._send(payload):
            self._finish_request(request_id, None, {"code": -32000, "message": "Ruff server is not running"})
        return request_id

    def _finish_request(self, request_id, result, error):
        """Detach pending state before invoking application code; ignore late replies."""
        callback = self._pending_requests.pop(request_id, None)
        timer = self._request_timers.pop(request_id, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()
        if callback is not None:
            callback(result, error)

    def _request_expired(self, request_id):
        """Cancel outstanding work best-effort and complete locally with an error."""
        if request_id not in self._pending_requests:
            return
        if self.is_ready:
            self.notify("$/cancelRequest", {"id": request_id})
        self._finish_request(request_id, None, {"code": -32800, "message": "LSP request timed out"})

    def notify(self, method: str, params: dict):
```

**Why and verify:** Bound pending callbacks and remove timers when responses arrive. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.06 — Reject malformed payloads without turning them into clean-file results.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            self._handle_message(message)

    def _handle_message(self, message: dict):
        """Route JSON-RPC responses and Ruff server notifications."""
        is_response = "id" in message and ("result" in message or "error" in message)
        if is_response:
            callback = self._pending_requests.pop(message["id"], None)
            if callback is not None:
                callback(message.get("result"), message.get("error"))
            return

        # Diagnostics are server-pushed notifications, not responses to a
        # specific request. Route them through a Qt signal by a document URI.
        if message.get("method") == "textDocument/publishDiagnostics":
            params = message.get("params") or {}
            self.diagnostics_published.emit(
                params.get("uri", ""),
                params.get("diagnostics", []),
                params.get("version"),
            )

    def _read_stderr(self):
```

**Exact old block:**

```python
    def _handle_message(self, message: dict):
        """Route JSON-RPC responses and Ruff server notifications."""
        is_response = "id" in message and ("result" in message or "error" in message)
        if is_response:
            callback = self._pending_requests.pop(message["id"], None)
            if callback is not None:
                callback(message.get("result"), message.get("error"))
            return

        # Diagnostics are server-pushed notifications, not responses to a
        # specific request. Route them through a Qt signal by a document URI.
        if message.get("method") == "textDocument/publishDiagnostics":
            params = message.get("params") or {}
            self.diagnostics_published.emit(
                params.get("uri", ""),
                params.get("diagnostics", []),
                params.get("version"),
            )
```

**Code to REPLACE WITH:**

```python
    def _handle_message(self, message):
        """Validate JSON-RPC envelopes before routing replies or diagnostics.

        JSON arrays/scalars are not valid individual LSP messages. Unknown
        server requests receive MethodNotFound so the peer is not left waiting.
        A valid empty diagnostics list is forwarded; malformed data is not
        substituted with an empty list because that would erase real problems.
        """
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            self.server_error.emit("Invalid JSON-RPC message envelope from Ruff.")
            return
        if "id" in message:
            request_id = message["id"]
            if type(request_id) not in (int, str):
                self.server_error.emit("Invalid JSON-RPC request identifier.")
                return
            if "method" in message:
                self._send({"jsonrpc": "2.0", "id": request_id,
                            "error": {"code": -32601, "message": "Unsupported server request"}})
                return
            if ("result" in message) == ("error" in message):
                self.server_error.emit("Invalid JSON-RPC response shape.")
                return
            self._finish_request(request_id, message.get("result"), message.get("error"))
            return
        if message.get("method") == "textDocument/publishDiagnostics":
            params = message.get("params")
            if not isinstance(params, dict):
                self.server_error.emit("Invalid Ruff diagnostic parameters.")
                return
            uri, diagnostics, version = params.get("uri"), params.get("diagnostics"), params.get("version")
            if (not isinstance(uri, str) or not isinstance(diagnostics, list)
                    or any(not isinstance(item, dict) for item in diagnostics)
                    or (version is not None and type(version) is not int)):
                self.server_error.emit("Invalid Ruff diagnostic publication.")
                return
            self.diagnostics_published.emit(uri, diagnostics, version)
```

**AFTER — combined source:**

```python
            self._handle_message(message)

    def _handle_message(self, message):
        """Validate JSON-RPC envelopes before routing replies or diagnostics.

        JSON arrays/scalars are not valid individual LSP messages. Unknown
        server requests receive MethodNotFound so the peer is not left waiting.
        A valid empty diagnostics list is forwarded; malformed data is not
        substituted with an empty list because that would erase real problems.
        """
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            self.server_error.emit("Invalid JSON-RPC message envelope from Ruff.")
            return
        if "id" in message:
            request_id = message["id"]
            if type(request_id) not in (int, str):
                self.server_error.emit("Invalid JSON-RPC request identifier.")
                return
            if "method" in message:
                self._send({"jsonrpc": "2.0", "id": request_id,
                            "error": {"code": -32601, "message": "Unsupported server request"}})
                return
            if ("result" in message) == ("error" in message):
                self.server_error.emit("Invalid JSON-RPC response shape.")
                return
            self._finish_request(request_id, message.get("result"), message.get("error"))
            return
        if message.get("method") == "textDocument/publishDiagnostics":
            params = message.get("params")
            if not isinstance(params, dict):
                self.server_error.emit("Invalid Ruff diagnostic parameters.")
                return
            uri, diagnostics, version = params.get("uri"), params.get("diagnostics"), params.get("version")
            if (not isinstance(uri, str) or not isinstance(diagnostics, list)
                    or any(not isinstance(item, dict) for item in diagnostics)
                    or (version is not None and type(version) is not int)):
                self.server_error.emit("Invalid Ruff diagnostic publication.")
                return
            self.diagnostics_published.emit(uri, diagnostics, version)

    def _read_stderr(self):
```

**Why and verify:** Reject malformed payloads without turning them into clean-file results. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.07 — Route launch failures through the same bounded cleanup/retry path.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            print(f"[Ruff LSP] {text.rstrip()}")

    def _on_process_error(self, _error):
        """Convert QProcess startup/runtime failure into a visible Qt signal."""
        if not self._shutting_down:
            self.server_error.emit("Ruff server process error: " + self.process.errorString())

    def _on_finished(self, exit_code, _exit_status):
```

**Exact old block:**

```python
    def _on_process_error(self, _error):
        """Convert QProcess startup/runtime failure into a visible Qt signal."""
        if not self._shutting_down:
            self.server_error.emit("Ruff server process error: " + self.process.errorString())
```

**Code to REPLACE WITH:**

```python
    def _on_process_error(self, error):
        """Surface process errors; FailedToStart does not emit finished on Qt."""
        if not self._shutting_down:
            self.server_error.emit("Ruff server process error: " + self.process.errorString())
        if error == QProcess.FailedToStart:
            self._on_finished(-1, QProcess.CrashExit)
```

**AFTER — combined source:**

```python
            print(f"[Ruff LSP] {text.rstrip()}")

    def _on_process_error(self, error):
        """Surface process errors; FailedToStart does not emit finished on Qt."""
        if not self._shutting_down:
            self.server_error.emit("Ruff server process error: " + self.process.errorString())
        if error == QProcess.FailedToStart:
            self._on_finished(-1, QProcess.CrashExit)

    def _on_finished(self, exit_code, _exit_status):
```

**Why and verify:** Route launch failures through the same bounded cleanup/retry path. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.08 — Finish pending callbacks on termination and prevent duplicate cleanup.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
    def _on_finished(self, exit_code, _exit_status):
        """Clear state and retry failed startup only a bounded number of times."""
        self._initialized = False
        self._started = False
        self._pending_requests.clear()
        self._read_buffer.clear()
        self.server_stopped.emit()
```

**Exact old block:**

```python
        self._initialized = False
        self._started = False
        self._pending_requests.clear()
        self._read_buffer.clear()
        self.server_stopped.emit()
```

**Code to REPLACE WITH:**

```python
        if not self._started:
            return
        self._initialized = False
        self._started = False
        self._initialize_timer.stop()
        self._stable_timer.stop()
        self._read_buffer.clear()
        self.server_stopped.emit()
        for request_id in list(self._pending_requests):
            self._finish_request(request_id, None, {"code": -32000, "message": "Ruff server stopped"})
```

**AFTER — combined source:**

```python
    def _on_finished(self, exit_code, _exit_status):
        """Clear state and retry failed startup only a bounded number of times."""
        if not self._started:
            return
        self._initialized = False
        self._started = False
        self._initialize_timer.stop()
        self._stable_timer.stop()
        self._read_buffer.clear()
        self.server_stopped.emit()
        for request_id in list(self._pending_requests):
            self._finish_request(request_id, None, {"code": -32000, "message": "Ruff server stopped"})
```

**Why and verify:** Finish pending callbacks on termination and prevent duplicate cleanup. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.09 — Make restart scheduling cancellable by shutdown.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            f"retry {self._restart_attempts}/{self._max_restart_attempts}."
        )
        QTimer.singleShot(delay_ms, self.start)
```

**Exact old block:**

```python
        QTimer.singleShot(delay_ms, self.start)
```

**Code to REPLACE WITH:**

```python
        self._restart_timer.start(delay_ms)
```

**AFTER — combined source:**

```python
            f"retry {self._restart_attempts}/{self._max_restart_attempts}."
        )
        self._restart_timer.start(delay_ms)
```

**Why and verify:** Make restart scheduling cancellable by shutdown. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.10 — Cancel lifecycle timers when shutting down.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
    def shutdown(self):
        """Perform the LSP shutdown → exit sequence, then enforce a timeout."""
        self._shutting_down = True
        if self.process.state() == QProcess.NotRunning:
            return
```

**Exact old block:**

```python
        self._shutting_down = True
        if self.process.state() == QProcess.NotRunning:
```

**Code to REPLACE WITH:**

```python
        self._shutting_down = True
        self._restart_timer.stop()
        self._initialize_timer.stop()
        self._stable_timer.stop()
        if self.process.state() == QProcess.NotRunning:
```

**AFTER — combined source:**

```python
    def shutdown(self):
        """Perform the LSP shutdown → exit sequence, then enforce a timeout."""
        self._shutting_down = True
        self._restart_timer.stop()
        self._initialize_timer.stop()
        self._stable_timer.stop()
        if self.process.state() == QProcess.NotRunning:
            return
```

**Why and verify:** Cancel lifecycle timers when shutting down. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.11 — Restart after losing framing rather than interpreting a trailing body as a header.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        if len(self._read_buffer) > 16 * 1024 * 1024:
            self._read_buffer.clear()
            self.server_error.emit("Ruff LSP input exceeded the 16 MiB safety limit.")
            return
```

**Exact old block:**

```python
            self.server_error.emit("Ruff LSP input exceeded the 16 MiB safety limit.")
            return
```

**Code to REPLACE WITH:**

```python
            self.server_error.emit("Ruff LSP input exceeded the 16 MiB safety limit.")
            self.process.kill()
            return
```

**AFTER — combined source:**

```python
        if len(self._read_buffer) > 16 * 1024 * 1024:
            self._read_buffer.clear()
            self.server_error.emit("Ruff LSP input exceeded the 16 MiB safety limit.")
            self.process.kill()
            return
```

**Why and verify:** Restart after losing framing rather than interpreting a trailing body as a header. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.12 — Stop a stream with an invalid length header.

**File:** `ruff_implementation/ruff_lsp_client.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
                    "Ruff server sent an invalid or missing Content-Length header."
                )
                self._read_buffer.clear()
                return

            message_start = header_end + 4
            message_end = message_start + content_length
```

**Exact old block:**

```python
                self._read_buffer.clear()
                return

            message_start
```

**Code to REPLACE WITH:**

```python
                self._read_buffer.clear()
                self.process.kill()
                return

            message_start
```

**AFTER — combined source:**

```python
                    "Ruff server sent an invalid or missing Content-Length header."
                )
                self._read_buffer.clear()
                self.process.kill()
                return

            message_start = header_end + 4
            message_end = message_start + content_length
```

**Why and verify:** Stop a stream with an invalid length header. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_client.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.13 — Add pure, tested coordinate conversion.

**File:** `code_intelligence/lsp_coordinates.py`. **Operation:** CREATE. This file does not exist in the baseline.

**Code to ADD / AFTER — complete file:**

```python
"""Convert negotiated LSP offsets without accessing editor widgets."""


def lsp_to_character(text: str, column: int, encoding: str) -> int:
    """Map a nonnegative LSP column to a Python/QScintilla character index.

    text is one line without CR/LF. Columns inside a multibyte character or
    surrogate pair round down to the preceding complete character. Oversized
    columns clamp to the line length. Invalid types/encodings raise ValueError
    rather than accidentally treating UTF-16 units as UTF-8 bytes.
    """
    if type(column) is not int or column < 0:
        raise ValueError("LSP column must be a nonnegative integer")
    if encoding == "utf-8":
        return len(text.encode("utf-8")[:column].decode("utf-8", errors="ignore"))
    if encoding == "utf-16":
        return len(text.encode("utf-16-le")[:column * 2].decode("utf-16-le", errors="ignore"))
    if encoding == "utf-32":
        return min(column, len(text))
    raise ValueError(f"Unsupported LSP position encoding: {encoding}")
```

**Why and verify:** Add pure, tested coordinate conversion. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile code_intelligence/lsp_coordinates.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.14 — Import coordinate conversion beside the existing timing decorator.

**File:** `ruff_implementation/ruff_lsp_controller.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
from uuid import uuid4

from code_intelligence.performance import timed

from PyQt5.QtCore import QObject, QPoint, QTimer, pyqtSignal
```

**Exact old block:**

```python
from code_intelligence.performance import timed
```

**Code to REPLACE WITH:**

```python
from code_intelligence.performance import timed
from code_intelligence.lsp_coordinates import lsp_to_character
```

**AFTER — combined source:**

```python
from uuid import uuid4

from code_intelligence.performance import timed
from code_intelligence.lsp_coordinates import lsp_to_character

from PyQt5.QtCore import QObject, QPoint, QTimer, pyqtSignal
```

**Why and verify:** Import coordinate conversion beside the existing timing decorator. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.15 — Centralize UTF-8/UTF-16 conversion and keep it independently testable.

**File:** `ruff_implementation/ruff_lsp_controller.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        )

    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Translate negotiated LSP units into QScintilla character columns."""
        if line < 0 or line >= self.editor.lines():
            return 0
        value = self.editor.text(line).rstrip("\r\n")
        column = max(0, int(column))
        encoding = getattr(self.client, "position_encoding", "utf-16")
        if encoding == "utf-8":
            raw = value.encode("utf-8")[:column]
            return len(raw.decode("utf-8", errors="ignore"))
        if encoding == "utf-16":
            raw = value.encode("utf-16-le")[: column * 2]
            return len(raw.decode("utf-16-le", errors="ignore"))
        return min(column, len(value))

    @timed("gui.ruff_publish")
```

**Exact old block:**

```python
    def _lsp_column_to_character(self, line: int, column: int) -> int:
        """Translate negotiated LSP units into QScintilla character columns."""
        if line < 0 or line >= self.editor.lines():
            return 0
        value = self.editor.text(line).rstrip("\r\n")
        column = max(0, int(column))
        encoding = getattr(self.client, "position_encoding", "utf-16")
        if encoding == "utf-8":
            raw = value.encode("utf-8")[:column]
            return len(raw.decode("utf-8", errors="ignore"))
        if encoding == "utf-16":
            raw = value.encode("utf-16-le")[: column * 2]
            return len(raw.decode("utf-16-le", errors="ignore"))
        return min(column, len(value))
```

**Code to REPLACE WITH:**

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

**AFTER — combined source:**

```python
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

    @timed("gui.ruff_publish")
```

**Why and verify:** Centralize UTF-8/UTF-16 conversion and keep it independently testable. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.16 — Avoid full-buffer encoding on every diagnostic hover.

**File:** `ruff_implementation/ruff_lsp_controller.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
        # Convert byte position to a zero-based line number. UTF-8 decode with
        # errors=ignore handles a pointer position inside a multi-byte character.
        prefix = self.editor.text().encode("utf-8")[:byte_position].decode(
            "utf-8",
            errors="ignore",
        )
        diagnostic = self.view.at_line(prefix.count("\n"))
```

**Exact old block:**

```python
        prefix = self.editor.text().encode("utf-8")[:byte_position].decode(
            "utf-8",
            errors="ignore",
        )
        diagnostic = self.view.at_line(prefix.count("\n"))
```

**Code to REPLACE WITH:**

```python
        line = self.editor.SendScintilla(self.editor.SCI_LINEFROMPOSITION, byte_position)
        diagnostic = self.view.at_line(line)
```

**AFTER — combined source:**

```python
        # Convert byte position to a zero-based line number. UTF-8 decode with
        # errors=ignore handles a pointer position inside a multi-byte character.
        line = self.editor.SendScintilla(self.editor.SCI_LINEFROMPOSITION, byte_position)
        diagnostic = self.view.at_line(line)
```

**Why and verify:** Avoid full-buffer encoding on every diagnostic hover. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.17 — Keep the hover explanation aligned with the native coordinate lookup.

**File:** `ruff_implementation/ruff_lsp_controller.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            return False

        # Convert byte position to a zero-based line number. UTF-8 decode with
        # errors=ignore handles a pointer position inside a multi-byte character.
        line = self.editor.SendScintilla(self.editor.SCI_LINEFROMPOSITION, byte_position)
```

**Exact old block:**

```python
        # Convert byte position to a zero-based line number. UTF-8 decode with
        # errors=ignore handles a pointer position inside a multi-byte character.
```

**Code to REPLACE WITH:**

```python
        # Ask Scintilla to map its own byte position to a line, without copying
        # or decoding the entire document for a hover event.
```

**AFTER — combined source:**

```python
            return False

        # Ask Scintilla to map its own byte position to a line, without copying
        # or decoding the entire document for a hover event.
        line = self.editor.SendScintilla(self.editor.SCI_LINEFROMPOSITION, byte_position)
```

**Why and verify:** Keep the hover explanation aligned with the native coordinate lookup. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.18 — Preserve existing diagnostics if a publication has invalid fields.

**File:** `ruff_implementation/ruff_lsp_controller.py`. **Operation:** REPLACE the exact old block, preserving neighboring lines.

**BEFORE — source context:**

```python
            return

        diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        self.view.render(diagnostics)
        # MainWindow owns the cat/XP state; the controller only reports data.
```

**Exact old block:**

```python
        diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        self.view.render(diagnostics)
```

**Code to REPLACE WITH:**

```python
        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self.view.render(diagnostics)
```

**AFTER — combined source:**

```python
            return

        try:
            diagnostics = [self._to_diagnostic(raw) for raw in raw_diagnostics]
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.client.server_error.emit("Ruff sent invalid diagnostic coordinates or fields.")
            return
        self.view.render(diagnostics)
        # MainWindow owns the cat/XP state; the controller only reports data.
```

**Why and verify:** Preserve existing diagnostics if a publication has invalid fields. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Run the behavioral tests after all integration edits.

### IMPLEMENTATION STEP 52.19 — Create transport and coordinate regression tests.

**File:** `tests/test_ruff_protocol.py`. **Operation:** CREATE. This file does not exist in the baseline.

**Code to ADD / AFTER — complete file:**

```python
"""Exercise actual transport methods with deterministic signals/process/timers.

These tests do not start Qt or Ruff. They verify routing and lifetime decisions;
the guide separately requires live QProcess/GUI acceptance tests.
"""
import ast
import json
import unittest
from pathlib import Path
from code_intelligence.lsp_coordinates import lsp_to_character

ROOT = Path(__file__).resolve().parents[1]


class Signal:
    def __init__(self):
        self.values = []
    def connect(self, callback):
        self.callback = callback
    def emit(self, *args):
        self.values.append(args)


class Timer:
    def __init__(self, parent=None):
        self.timeout = Signal()
        self.active = False
    def setSingleShot(self, value): pass
    def setInterval(self, value): self.interval = value
    def start(self, value=None): self.active = True
    def stop(self): self.active = False
    def deleteLater(self): self.deleted = True


class Process:
    Running, NotRunning, CrashExit, FailedToStart = 2, 0, 1, 0
    def __init__(self):
        self.writes, self.stdout = [], b""
        self.killed = False
    def state(self): return self.Running
    def write(self, data): self.writes.append(data)
    def readAllStandardOutput(self):
        value, self.stdout = self.stdout, b""
        return value
    def setWorkingDirectory(self, value): self.directory = value
    def start(self, program, arguments): self.launched = (program, arguments)
    def kill(self): self.killed = True


def client():
    """Load real methods without executing Qt imports or its constructor."""
    path = ROOT / "ruff_implementation/ruff_lsp_client.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    original = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    methods = [n for n in original.body if isinstance(n, ast.FunctionDef) and n.name != "__init__"]
    cls = ast.ClassDef(name="Client", bases=[], keywords=[], body=methods, decorator_list=[])
    ast.fix_missing_locations(cls)
    ns = {"QTimer": Timer, "QProcess": Process, "json": json}
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(path), "exec"), ns)
    obj = ns["Client"]()
    obj.process = Process()
    obj._pending_requests, obj._request_timers = {}, {}
    obj._next_request_id = 1
    obj._started, obj._initialized, obj._shutting_down = True, True, False
    obj._suppress_restart_once = False
    obj._restart_attempts, obj._max_restart_attempts = 0, 3
    obj._initialize_timer, obj._restart_timer, obj._stable_timer = Timer(), Timer(), Timer()
    obj.server_error, obj.server_ready, obj.server_stopped = Signal(), Signal(), Signal()
    obj.diagnostics_published = Signal()
    obj._read_buffer = bytearray()
    return obj


class RuffProtocolTests(unittest.TestCase):
    def test_unicode_coordinates(self):
        text = "ä😀x"
        self.assertEqual(lsp_to_character(text, 6, "utf-8"), 2)
        self.assertEqual(lsp_to_character(text, 3, "utf-16"), 2)
        self.assertEqual(lsp_to_character(text, 2, "utf-16"), 1)
        self.assertEqual(lsp_to_character(text, 999, "utf-8"), 3)
        with self.assertRaises(ValueError): lsp_to_character(text, -1, "utf-16")
        with self.assertRaises(ValueError): lsp_to_character(text, 1, "unknown")

    def test_start_does_not_wait(self):
        obj = client()
        obj._started = False
        obj.workspace_root = Path.cwd()
        obj.python_executable, obj.launch_arguments = "python", ["-m", "ruff", "server"]
        obj.start()
        self.assertTrue(obj._initialize_timer.active)
        self.assertEqual(obj.process.launched[1], obj.launch_arguments)
        # Process deliberately has no waitForStarted method.

    def test_response_finishes_once(self):
        obj = client(); results = []
        request = obj.request("example", {}, lambda *args: results.append(args))
        response = {"jsonrpc": "2.0", "id": request, "result": []}
        obj._handle_message(response); obj._handle_message(response)
        self.assertEqual(results, [([], None)])
        self.assertFalse(obj._request_timers)

    def test_timeout_rejects_late_response(self):
        obj = client(); results = []
        request = obj.request("example", {}, lambda *args: results.append(args))
        obj._request_expired(request)
        obj._handle_message({"jsonrpc": "2.0", "id": request, "result": "late"})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1]["code"], -32800)

    def test_malformed_does_not_clear_diagnostics(self):
        obj = client()
        for message in [[], None, 12, {"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics", "params": {"uri": "file:///a.py", "diagnostics": None}}]:
            obj._handle_message(message)
        self.assertFalse(obj.diagnostics_published.values)
        obj._handle_message({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics", "params": {"uri": "file:///a.py", "diagnostics": [], "version": 4}})
        self.assertEqual(obj.diagnostics_published.values, [("file:///a.py", [], 4)])

    def test_fragmented_unicode_frame(self):
        obj = client(); results = []
        request = obj.request("example", None, lambda *args: results.append(args))
        body = json.dumps({"jsonrpc": "2.0", "id": request, "result": "Größe 😀"}, ensure_ascii=False).encode("utf-8")
        frame = f"Content-Length: {len(body)}\r\n\r\n".encode() + body
        for byte in frame:
            obj.process.stdout = bytes([byte]); obj._read_stdout()
        self.assertEqual(results, [("Größe 😀", None)])

    def test_invalid_framing_stops_process(self):
        obj = client()
        obj.process.stdout = b"Content-Length: broken\r\n\r\n"
        obj._read_stdout()
        self.assertTrue(obj.process.killed)

    def test_stop_finishes_pending_and_bounds_retries(self):
        obj = client(); results = []
        obj.request("example", {}, lambda *args: results.append(args))
        obj._on_finished(1, Process.CrashExit)
        self.assertEqual(len(results), 1)
        self.assertIsNotNone(results[0][1])
        self.assertTrue(obj._restart_timer.active)
        obj._on_finished(1, Process.CrashExit)
        self.assertEqual(obj._restart_attempts, 1)
        obj._restart_timer.stop()
        obj._started = True; obj._restart_attempts = 3
        obj._on_finished(1, Process.CrashExit)
        self.assertFalse(obj._restart_timer.active)


if __name__ == "__main__":
    unittest.main()
```

**Why and verify:** Create transport and coordinate regression tests. Read the responsibility walkthrough above and the docstrings inside this step. After completing this file, run `python -m py_compile tests/test_ruff_protocol.py`. Run the behavioral tests after all integration edits.

## Expected behavior and verification

From the repository root:

```shell
python -m unittest discover -s tests -p test_ruff_protocol.py -v
```

**Executed here:** all 18 exact edits applied to the cumulative validation copy; all resulting Python modules parsed. All **eight new tests passed**. The cumulative suite collected 26 tests: **24 passed, two skipped** because the Cython extension is unavailable. Native Qt/Ruff execution was not available and is not claimed as tested.

The tests load the actual client methods through AST, excluding Qt imports and the constructor. Signal, Timer and Process are deterministic test doubles. They verify decisions, not real timer scheduling or OS process behavior. The fake process intentionally lacks waitForStarted, so the startup test catches reintroducing a blocking wait. The framing test delivers a Unicode response one byte at a time. Other cases cover malformed messages, invalid lengths, one-time callbacks, late replies, cleanup, retry bounds and coordinate conversion.

### Live acceptance

1. Launch with the normal selected interpreter and verify Ruff becomes ready and unsaved Python errors are underlined.
2. Temporarily select an unavailable interpreter in Settings, then restore it. The UI must remain responsive, errors must explain launch failure, and retries must stop at the configured bound. Do not delete an interpreter for this test.
3. Close the app during a pending restart. No new Ruff child should launch afterward.
4. Enter `print(undefined_name)` and a syntax error in an unsaved file. Verify the configured Ruff rules/syntax diagnostics appear and clear after correction. Rule selection still comes from the existing project configuration; this chapter does not force a new lint ruleset.
5. Put an umlaut and emoji before a diagnostic on the same line. Confirm its underline targets the correct character range. Test negotiated UTF-8 and UTF-16 in a controlled server fixture if available.
6. Hover repeatedly in main.py and compare Topic 34 timing captures. Startup improvement is not evidence that lexer/folding stalls are solved.

If Ruff starts but no diagnostics arrive, distinguish readiness, didOpen/didChange synchronization, lint configuration and publication versions. Do not change syntax colors to compensate for missing analysis. If errors are retained after a process failure, show the provider failure state; do not label the document clean.

## Knowledge check

Why does using QProcess not automatically prevent blocking? Why must failed requests report errors rather than empty diagnostics? What prevents a late response from completing twice? Why must a stability timer be stopped on process exit? Which coordinate system does each interface use?

## Lesson checkpoint

**Taught:** asynchronous process lifecycle, callback ownership, transport-vs-analysis failure and Unicode boundaries. **Implemented in this guide:** complete client/controller edits, coordinate helper and regression suite. **Verified:** exact source anchors, Python parsing, eight deterministic tests. **Pending:** live QProcess/Ruff/GUI acceptance and native Cython checks from earlier chapters. **Learner exercises:** not confirmed.

Next topics address diagnostic freshness/retention, provider-neutral Problems integration, Basedpyright name/member checking and bilingual spelling. This file completes Topic 52 only.

## References

- [LSP 3.17 specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/): lifecycle, framing, requests and position encodings.
- [Ruff editor settings](https://docs.astral.sh/ruff/editors/settings/): existing filesystem-first configuration, syntax-error reporting and log level.
- [Pinned source](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813): exact integration baseline.
