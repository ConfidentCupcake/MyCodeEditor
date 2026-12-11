# CHAPTER 47: Basedpyright language-server transport


## Goal, prerequisites and source alignment

This is a replacement for the previously abbreviated guide, using the lesson-based depth of your attached Topic 37. Source was inspected at MyCodeEditor commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`; its relevant files match parent `9e709f8f274d6d53a143c83161f7802740f99813`.

The integration baseline includes the rewritten Topic 52 transport and Topic 03 Problems manager, plus the new guides in order **04 → 47 → 43 → 44 → 48**. Topic 49 is independent. Topic 34 need not be implemented for these changes. Existing Topic 37 lexer work stays separate from analysis. These are proposed edits, not a claim that your repository has been changed. If you applied an older abbreviated guide, reconcile it with the exact BEFORE sections; do not install a second provider.

**Milestone:** construct one stopped TypeClient, start it asynchronously, complete initialize/initialized, answer workspace configuration requests, and emit readiness only after settings have been sent. Topic 43 then connects actual documents. This chapter alone intentionally does not add a second document controller or duplicate underline renderer.

You will learn why a language server is persistent, how JSON-RPC distinguishes notifications from requests, how Python inheritance reuses the existing transport, and how the selected interpreter controls both process launch and import resolution.

**Required existing foundation:** rewritten Topic 52 must provide `launch_arguments`, `process.started → _initialize`, `_initialize_timer`, `_stable_timer`, `_suppress_restart_once`, request timeouts and asynchronous shutdown. This guide uses those concrete fields. Topic 04 changes controller actions, not this transport.

| File | Change |
| --- | --- |
| pyproject.toml | Add Basedpyright to the existing dependency array. |
| ruff_implementation/type_protocol.py | Create pure settings and server-request functions. |
| ruff_implementation/type_client.py | Create the transport specialization. |
| tests/test_type_protocol.py | Create six pure protocol tests. |
| ruff_implementation/ruff_lsp_client.py | Keep Topic 52's implementation; it owns framing and process lifecycle. |
| main.py | Keep unchanged in this chapter; Topic 43 installs the coordinator. |

The three new files go in the existing `ruff_implementation` and `tests` directories. They are absent from the inspected repository.


## LESSON 47.01: A persistent process, not a checker on each keypress

A language server owns analysis state across many changes. Starting it once allows it to retain imported-module and type information. Starting a fresh CLI checker from textChanged would repeat startup work and could block typing if the GUI waited for it.

The existing RuffLspClient already solves asynchronous process startup, framed stdin/stdout messages, request IDs, response callbacks, deadlines and bounded restart. TypeClient inherits those mechanisms. The class name of the base reflects its history; its transport operations are still usable for another LSP server.

The subclass overrides only what differs: process arguments, initialization capabilities, configuration and requests initiated by the server. It does not copy the framing implementation. Consequently a framing correction in the base applies to both providers.

### Small example: override one behavior

```python
class Transport:
    def start(self):
        return self.arguments()
    def arguments(self):
        return ['ruff', 'server']

class Types(Transport):
    def arguments(self):
        return ['basedpyright-langserver', '--stdio']

assert Types().start() == ['basedpyright-langserver', '--stdio']
```

Although start is defined in Transport, self is a Types instance. Calling self.arguments selects the override. In the repository, QProcess.started is connected to self._initialize in the inherited constructor; it resolves the TypeClient method. TypeClient then sets launch_arguments before anybody calls start.

### Selecting the executable

The editor can run under one Python and analyze a project using another. Use the project's selected interpreter for the child. The child looks up the package's registered console entry point using importlib.metadata and invokes it with --stdio. This avoids depending on whichever executable a shell happens to find on PATH. Each argument is supplied separately to QProcess; no shell quoting or shell command is involved.

The metadata lookup executes in the child process. It does not import Basedpyright into the GUI process. A missing package produces a child failure and an infrastructure message; it does not mean the current Python file has no errors.

## LESSON 47.02: Requests flow in both directions

An editor sends initialize and receives a response with the same id. Later the server can send workspace/configuration with its own id. That message needs a response from the editor, even though the editor never registered a callback for it.

A notification has no id and receives no reply. A response has an id and result or error but no method. Our helper recognizes only an envelope with jsonrpc='2.0', an integer/string id and a string method. Everything else continues to the existing transport router.

### Small example: preserve configuration item order

```python
settings = {'python': {'pythonPath': '/project/.venv/bin/python'}}
value = settings
for name in 'python.pythonPath'.split('.'):
    value = value.get(name) if isinstance(value, dict) else None
assert value == '/project/.venv/bin/python'
```

split produces a sequence of dictionary keys. The isinstance check prevents accessing get on a scalar. A missing key becomes None, which json.dumps emits as JSON null. A workspace/configuration response contains one result per requested item in the same order; missing settings do not remove positions from that list.

### Why explicit errors matter

A success reply to an unsupported workspace/applyEdit or dynamic-registration request would claim the editor implemented something it did not do. server_reply returns MethodNotFound for such requests. Malformed configuration items return InvalidParams. The GUI event handler can send those results without raising an AttributeError on bad data.

This client does not advertise dynamic registration, progress display or workspace-edit application. Ordinary diagnostics and current editor completion remain separate. Supporting more LSP features later requires both the capability and the corresponding implementation.

## LESSON 47.03: Ready means the handshake finished

A running OS process is not yet a usable language server. TypeClient._initialize sends the request once the child starts. _on_initialized validates its capabilities, accepts UTF-16 explicitly or by the protocol default, sends initialized, marks the transport initialized, sends settings, starts the stability timer, then emits server_ready.

Topic 43 listens to that last signal before sending didOpen. This ordering gives document synchronization a precise starting point. QProcess preserves queued write order; configuration is queued before document-open messages. The server can also ask for settings using workspace/configuration, which receives the same settings tree.

Initialization failure stops the deadline timer, reports the failure and terminates the child. A protocol mismatch sets _suppress_restart_once because endlessly repeating an incompatible handshake would not fix it. A normal crash continues to use Topic 52's bounded restart policy.

### Method and ownership map

| Method/function | Purpose and connection |
| --- | --- |
| settings_for | Builds independent nested dictionaries; used by both configuration paths. |
| server_reply | Pure request classification and reply construction; no Qt or process I/O. |
| TypeClient.__init__ | Owns launch configuration; base class owns QProcess and timers. |
| configuration | Binds the pure settings builder to the selected interpreter. |
| _folders | Supplies the same single-workspace URI during initialize and later requests. |
| _initialize | Advertises only implemented client features. |
| _on_initialized | Validates readiness and orders configuration before document synchronization. |
| _handle_message | Intercepts server requests; leaves diagnostic notifications and response callbacks to the base. |

### Analysis settings and project configuration

Use openFilesOnly to report problems for open buffers. This is not a promise that imports require no analysis; the type checker still needs enough dependency information to infer types. Standard checking supplies useful Python errors without changing syntax colours. Project-level configuration can override analysis defaults, so inspect pyrightconfig.json or an existing [tool.basedpyright] section if a diagnostic is suppressed.

`setVisibly` versus `setVisible` is a member-resolution issue. Topic 43 will provide the receiving object's type and publish that result. A spelling dictionary cannot decide whether an API member exists.

## Step-by-step implementation


### IMPLEMENTATION STEP 47.01 — REPLACE in `pyproject.toml`

Add the dependency inside [project].dependencies, immediately after Ruff.

**BEFORE — original neighboring source:**

```toml
    "PyQt5>=5.15,<6",
    "PyQtWebEngine>=5.15,<6",
    "QScintilla>=2.14,<3",
    "ruff>=0.12,<1",
    "ptyprocess>=0.7,<1; sys_platform != 'win32'",
    "pyte>=0.8.2,<1",
```

**Exact OLD block:**

```toml
    "ruff>=0.12,<1",
```

**Code to REPLACE WITH:**

```toml
    "ruff>=0.12,<1",
    "basedpyright>=1.31,<2",
```

**AFTER — literal resulting section:**

```toml
    "PyQt5>=5.15,<6",
    "PyQtWebEngine>=5.15,<6",
    "QScintilla>=2.14,<3",
    "ruff>=0.12,<1",
    "basedpyright>=1.31,<2",
    "ptyprocess>=0.7,<1; sys_platform != 'win32'",
    "pyte>=0.8.2,<1",
```

#### Code walkthrough

The comma is required because this is a TOML array. The bound selects the 1.x package API used here. Install with `python -m pip install -e .` in the editor development environment. If analysis uses another interpreter, install `basedpyright>=1.31,<2` in that environment too. Do not install packages automatically when a tab opens.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 47.02 — CREATE `ruff_implementation/type_protocol.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Define the pure protocol behavior before the Qt client imports it.

**Code to ADD / AFTER — complete new file:**

```python
"""Pure configuration and server-request handling for the Basedpyright adapter."""
from __future__ import annotations
from typing import Any


def settings_for(interpreter: str) -> dict[str, Any]:
    """Return a fresh settings tree for one selected Python environment.

    python.pythonPath selects import resolution. basedpyright.analysis selects
    analysis behavior. Project configuration can override analysis defaults.
    Returning new dictionaries prevents one request mutating later replies.
    """
    return {
        "python": {"pythonPath": interpreter},
        "basedpyright": {
            "disableOrganizeImports": True,
            "analysis": {
                "diagnosticMode": "openFilesOnly",
                "typeCheckingMode": "standard",
                "autoSearchPaths": True,
                "useLibraryCodeForTypes": True,
            },
        },
    }


def server_reply(message: Any, settings: dict[str, Any], folders: list[dict]) -> dict | None:
    """Build a JSON-RPC response for a server request; otherwise return None.

    Inputs are decoded JSON, the workspace settings tree and workspace folders.
    Only requests with a string method and integer/string ID are intercepted.
    Configuration items preserve request order. Missing sections produce null.
    Unknown methods receive MethodNotFound, rather than false acknowledgement.
    Invalid configuration parameters receive InvalidParams, never an exception
    in the GUI event loop. Responses and notifications go to the base router.
    """
    if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
            or "id" not in message or not isinstance(message.get("method"), str)
            or type(message["id"]) not in (int, str)):
        return None
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    method = message["method"]
    if method == "workspace/workspaceFolders":
        reply["result"] = folders
        return reply
    if method != "workspace/configuration":
        reply["error"] = {"code": -32601, "message": "Unsupported client request"}
        return reply
    params = message.get("params")
    items = params.get("items") if isinstance(params, dict) else None
    if (not isinstance(items, list) or any(not isinstance(item, dict)
            or (item.get("section") is not None
                and not isinstance(item["section"], str)) for item in items)):
        reply["error"] = {"code": -32602, "message": "Invalid configuration items"}
        return reply
    values = []
    for item in items:
        section = item.get("section")
        value: Any = settings
        if section:
            for part in section.split("."):
                value = value.get(part) if isinstance(value, dict) else None
        values.append(value)
    reply["result"] = values
    return reply
```


#### Code walkthrough

settings_for returns a new dictionary on every call. pythonPath is inside python, while analysis is inside basedpyright. server_reply validates the outer envelope before using it. It then handles workspace folders, rejects unknown methods, validates the entire items list, and walks each dotted section. The result list preserves even missing values. Returning None is reserved for messages the helper did not intercept; returning a dictionary means the caller must send that response.

**Verify:** `python -m py_compile ruff_implementation/type_protocol.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 47.03 — CREATE `ruff_implementation/type_client.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create the one-process transport specialization. Topic 43 will own its instance.

**Code to ADD / AFTER — complete new file:**

```python
"""A Basedpyright specialization of the asynchronous Topic 52 LSP transport."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from PyQt5.QtCore import QObject
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.type_protocol import server_reply, settings_for


class TypeClient(RuffLspClient):
    """Own one type-server process; leave document/view ownership to Topic 43.

    The inherited transport supplies framing, request deadlines, bounded
    restarts and asynchronous shutdown. This subclass supplies only launch,
    capability negotiation and server-specific configuration.
    """

    def __init__(self, interpreter: str, root: Path, parent: QObject | None = None) -> None:
        """Configure a stopped client using an absolute selected interpreter.

        interpreter must have basedpyright installed. The metadata lookup runs
        in that interpreter, never on the GUI thread. No child starts until
        start() is called. root is resolved by the base transport.
        """
        super().__init__(interpreter, root, parent)
        self.analysis_interpreter = interpreter
        self.launch_arguments = [
            "-c",
            "from importlib.metadata import distribution; "
            "next(e for e in distribution('basedpyright').entry_points "
            "if e.group == 'console_scripts' and e.name == 'basedpyright-langserver')"
            ".load()()",
            "--stdio",
        ]

    def configuration(self) -> dict[str, Any]:
        """Return the settings tree for initialization and configuration requests."""
        return settings_for(self.analysis_interpreter)

    def _folders(self) -> list[dict[str, str]]:
        """Describe this client's single workspace in LSP URI form."""
        return [{"uri": self.workspace_root.as_uri(), "name": self.workspace_root.name}]

    def _initialize(self) -> None:
        """Send initialize after QProcess.started, advertising implemented features.

        Only UTF-16 is offered so the Topic 43 conversion has one explicit
        contract. Dynamic registration, progress UI, completion and workspace
        edits are not advertised. Existing editor completion remains unchanged.
        """
        self.request("initialize", {
            "processId": None,
            "rootUri": self.workspace_root.as_uri(),
            "workspaceFolders": self._folders(),
            "capabilities": {
                "general": {"positionEncodings": ["utf-16"]},
                "workspace": {"configuration": True, "workspaceFolders": True},
                "textDocument": {
                    "synchronization": {"dynamicRegistration": False},
                    "publishDiagnostics": {"versionSupport": True},
                },
            },
        }, self._on_initialized)

    def _on_initialized(self, result: Any, error: Any) -> None:
        """Validate the handshake, send settings, then announce readiness.

        A failure kills this process without retrying an incompatible protocol.
        A missing positionEncoding means UTF-16 under LSP. Settings are sent
        before server_ready lets Topic 43 open documents. No widget is accessed.
        """
        self._initialize_timer.stop()
        if self._shutting_down or not self._started:
            return
        caps = result.get("capabilities") if isinstance(result, dict) else None
        if (error is not None or not isinstance(caps, dict)
                or caps.get("positionEncoding", "utf-16") != "utf-16"):
            self.server_error.emit(f"Basedpyright initialization failed: {error or 'invalid capabilities/encoding'}")
            self._suppress_restart_once = True
            self.process.kill()
            return
        self.position_encoding = "utf-16"
        self.notify("initialized", {})
        self._initialized = True
        self.notify("workspace/didChangeConfiguration", {"settings": self.configuration()})
        self._stable_timer.start()
        self.server_ready.emit()

    def _handle_message(self, message: Any) -> None:
        """Answer supported server requests or delegate to the transport router.

        The pure helper never consumes diagnostics or responses to our own
        requests. Those retain the inherited timeout and callback behavior.
        """
        reply = server_reply(message, self.configuration(), self._folders())
        if reply is not None:
            self._send(reply)
            return
        super()._handle_message(message)
```


#### Code walkthrough

__init__ calls super first so process/timers exist, then replaces only launch_arguments and retains the analysis interpreter. The adjacent string literals form one Python -c argument; --stdio is a separate child argument. configuration and _folders return protocol data without I/O. _initialize uses the inherited request mechanism, including its deadline. _on_initialized checks shutdown/start flags because a delayed response can arrive during termination. It validates the capability dictionary before reading its encoding. _handle_message sends a helper-produced response exactly once or calls super for normal routing. Inherited infrastructure messages may still mention Ruff; Topic 43 prefixes and relabels those messages for the type provider.

**Verify:** `python -m py_compile ruff_implementation/type_client.py` checks syntax. The behavioral suite below exercises the relevant contracts.

### IMPLEMENTATION STEP 47.04 — CREATE `tests/test_type_protocol.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create regression tests that exercise the actual pure helper.

**Code to ADD / AFTER — complete new file:**

```python
"""Run without Qt or a live server: python -m unittest discover -s tests -p test_type_protocol.py."""
import unittest
from ruff_implementation.type_protocol import server_reply, settings_for


class TypeProtocolTests(unittest.TestCase):
    """Exercise configuration routing, null results and malformed requests."""

    def request(self, params):
        """Construct a configuration request with a stable string ID."""
        return server_reply({"jsonrpc": "2.0", "id": "config-1",
                             "method": "workspace/configuration", "params": params},
                            settings_for("/selected/python"), [])

    def test_sections_preserve_order_and_unknown_is_null(self):
        result = self.request({"items": [{"section": "python.pythonPath"},
                                        {"section": "basedpyright.analysis.diagnosticMode"},
                                        {"section": "unknown"}]})
        self.assertEqual(result["result"], ["/selected/python", "openFilesOnly", None])

    def test_empty_items_succeeds(self):
        self.assertEqual(self.request({"items": []})["result"], [])

    def test_bad_items_fail_without_becoming_success(self):
        for params in (None, [], {}, {"items": [None]}, {"items": [{"section": 7}]}):
            self.assertEqual(self.request(params)["error"]["code"], -32602)

    def test_responses_are_not_consumed(self):
        self.assertIsNone(server_reply({"jsonrpc": "2.0", "id": 2, "result": None}, {}, []))

    def test_unknown_request_gets_error(self):
        result = server_reply({"jsonrpc": "2.0", "id": 3,
                               "method": "workspace/applyEdit"}, {}, [])
        self.assertEqual(result["error"]["code"], -32601)

    def test_settings_are_independent(self):
        first = settings_for("a")
        first["basedpyright"]["analysis"]["typeCheckingMode"] = "off"
        self.assertEqual(settings_for("b")["basedpyright"]["analysis"]["typeCheckingMode"], "standard")


if __name__ == "__main__":
    unittest.main()
```


#### Code walkthrough

The request fixture supplies a string ID to check that IDs are preserved without assuming integers. Tests distinguish an empty successful configuration list, a null setting, a malformed request and an unsupported operation. The independence test mutates one settings tree to prove later requests receive fresh defaults. The suite imports no Qt widgets and launches no child process.

**Verify:** `python -m py_compile tests/test_type_protocol.py` checks syntax. The behavioral suite below exercises the relevant contracts.

## Expected behavior, verification and debugging

Run from the repository root:

```shell
python -m pip install -e .
python -m unittest discover -s tests -p test_type_protocol.py -v
python -m py_compile ruff_implementation/type_client.py
```

Use the selected analysis interpreter for this package check:

```shell
python -m pip show basedpyright
python -c "from importlib.metadata import distribution; print([(e.name, e.value) for e in distribution('basedpyright').entry_points if e.group == 'console_scripts'])"
```

The list must include basedpyright-langserver. Substitute the selected interpreter's absolute executable for python if it differs from your shell environment. Do not assume pip from PATH installs into that interpreter.

**Validation performed for this guide:** the dependency anchor matched exactly once, TOML loaded, Python source parsed, and all six pure protocol tests passed. A live Basedpyright process and Qt signals were not executed here. Topic 43 includes the document-level acceptance sequence.

| Symptom | Follow the concrete boundary |
| --- | --- |
| PackageNotFoundError in child stderr | Check package installation using the same interpreter configured in the editor. |
| Process starts, but no readiness | Inspect initialize response/error and Topic 52's deadline; OS process state alone is insufficient. |
| Wrong imported environment | Inspect python.pythonPath in the configuration response and project configuration overrides. |
| Unknown client request | Read its method; implement the behavior before advertising support. Do not return success merely to suppress the error. |
| No editor underlines yet | Complete Topic 43. This chapter creates transport, not document wiring. |

## Practice exercises

### Beginner — classify messages

Classify `{'id': 2, 'result': None}`, `{'method': 'initialized'}` and `{'id': 's1', 'method': 'workspace/configuration'}` by their id/method structure. Assume jsonrpc='2.0' is present. Success means explaining which needs a reply.

<details><summary>Hint</summary>Requests have both id and method.</details>
<details><summary>Solution</summary>The first is a response, the second a notification and the third a request. Only the third needs a new reply. The inherited router handles the first two.</details>

### Intermediate — unknown nested setting

Add a test for basedpyright.analysis.missingSetting. Keep one result slot rather than removing it. Success means a null value with a successful response, not InvalidParams.

<details><summary>Hint</summary>A syntactically valid request can ask for an unknown setting.</details>
<details><summary>Solution</summary>Call request with one item whose section is that path, then assert result['result'] == [None]. The request shape is valid; the setting simply does not exist.</details>

### Challenge — explain handshake order

Move server_ready.emit conceptually before didChangeConfiguration and trace what Topic 43 could do synchronously. Do not make this change in production. Success means identifying the resulting order of queued LSP writes.

<details><summary>Hint</summary>Connected Qt slots in the same thread can run during emit.</details>
<details><summary>Solution</summary>The slot could queue didOpen before settings. Emitting readiness after the settings notification gives document synchronization a stable configuration boundary. Configuration requests remain supported independently.</details>

## Knowledge check

Why does subclass construction not start a process? Why does a server request need handling separate from a response callback? Why is an unsupported operation an error instead of a successful null result? Which interpreter must contain the Basedpyright package?

## Lesson checkpoint

**Taught:** process specialization, bidirectional JSON-RPC, settings and handshake ordering. **Implemented:** complete proposed files and one dependency edit; only an isolated validation copy was changed. **Verified:** six pure tests, syntax and TOML. **Learner practiced:** not confirmed. **Still pending:** real process startup and document integration in Topic 43.

## Sources

- [Inspected MyCodeEditor baseline](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09).
- [Basedpyright language-server settings](https://docs.basedpyright.com/latest/configuration/language-server-settings/) — setting names and configuration precedence.
- [Basedpyright package entry points](https://github.com/DetachHead/basedpyright/blob/main/pyproject.toml) — console_scripts registration.
- [LSP specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) — initialization and configuration request structure.
