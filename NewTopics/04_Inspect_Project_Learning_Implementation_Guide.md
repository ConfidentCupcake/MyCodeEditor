# CHAPTER 04: Automatic and manual Inspect Project for unopened files

**Prerequisites:** Chapters 01–03 installed in order on `main` commit `0972546b247e2a24babfa9b603050977fc11e210`. Python source only. These instructions are cumulative: the BEFORE blocks include the service-health integration, unused-code policy and identifier-spelling action.

**What you build:** an automatically scheduled, cancellable project inspector with an explicit **Inspect Project Now** command. Open buffers contribute their unsaved source to analysis context; unopened files are read from disk. Results appear in the existing Problems panel. The inspector never executes project source, saves edited files or applies fixes.

**Acceptance milestone:** create a Python file containing an undefined function without opening it in the editor. The automatic scan reports it. Navigate to the result. Change an imported module in an unsaved open tab: the inspector uses that buffer for analysis of another unopened file. Cancel or switch projects: late results cannot repopulate the old project.

**Validation status:** complete implementation applied in an isolated checkout; **131 tests passed** across all four chapters. Nothing has been pushed to GitHub or installed in your local project. Native Windows behavior and performance on your largest real workspace remain manual acceptance tasks.

## 1. Understanding the problem

Your live `ProviderBridge` associates diagnostics with open shared documents and rejects URIs outside that live map. Setting Basedpyright's diagnostic mode to workspace would not by itself make unopened-file findings appear correctly. The editor also needs ownership, source snapshots, result storage, stale-result rejection and navigation for files that have no widget.

A naive solution would open every project file as an editor tab or send duplicate `didOpen` messages through the live clients. The first is disruptive; the second makes two components compete for the same document lifecycle. When one closes a URI the other still owns, results can disappear or refer to the wrong text.

This implementation creates a separate persistent Ruff client and Basedpyright client for project inspection. The original live clients continue owning open-editor underlines. The inspection clients receive in-memory snapshots—including unsaved open Python buffers for import context—but publish additional Problems rows only for unopened files. This costs two extra server processes while project inspection is active; that is an explicit resource trade-off for clear ownership.

“Automatic” does not mean running a full project check on each keystroke. Source changes first update cheap metadata. After two seconds of quiet, a worker builds a bounded snapshot. Disk is sampled again every ten seconds. Unchanged text is not resent to the servers or respelled. Manual inspection forces a disk-content check and restarts inspection clients so project configuration is reloaded.

## 2. Learn the concepts

### LESSON 01 — A file without a widget still needs an identity

A project diagnostic needs a stable URI, the source text that was analysed, and a way to decide whether that text is still current. `ProjectSnapshot` is an immutable record containing path, source, digest, disk stamp, whether the file is open, and spelling results.

```python
# Runnable concept example.
from hashlib import sha256

first = sha256('value = 1\n'.encode('utf-8')).hexdigest()
second = sha256('value = 2\n'.encode('utf-8')).hexdigest()
assert first != second
```

A digest identifies contents rather than a file's name or character count. Two edits can have equal length and different meaning. A stat stamp `(mtime_ns, size)` is cheaper and useful for routine polling, but it cannot prove identical content if an external program preserves timestamps. Manual scans therefore read and hash source even when the stamp is unchanged.

The GUI captures open text only after the quiet period. A plain path-to-text mapping crosses into the worker; no `QsciScintilla`, QObject or DocumentState is accessed from that worker. A `None` overlay marks an open file excluded by large-file mode or size, preventing the inspector from silently analysing its older disk version instead.

### LESSON 02 — Overlay unsaved source instead of saving it

Suppose `dependency.py` on disk has a class without `attribute`, but the open tab adds that attribute without saving. `consumer.py` is unopened and reads `Value().attribute`. Analysing only disk would incorrectly report that member as missing.

The inspector sends the unsaved dependency source through `didOpen` or `didChange` on its own language-server connection. The consumer snapshot is sent on that same connection. The server can then reason about the unsaved dependency. No temporary project copy or source save is required.

The live providers still own findings for the open dependency. The project inspector suppresses its duplicate rows for that URI. Untitled buffers stay with the existing live providers; without a saved path they are not importable workspace modules.

An alternative is to build a temporary mirrored project and overlay text there before running command-line tools. That can work, but configuration, relative imports and path mapping become more complicated. The existing LSP transport already supports unsaved source and bounded process lifecycle, so we reuse it.

### LESSON 03 — Debounce, periodic sampling and coalescing

A 500 ms GUI timer observes revisions and advances completed work. A context change sets a two-second quiet deadline. With no changes, disk sampling is due every ten seconds. A manual request sets an immediate deadline and requests content verification.

There is at most one snapshot future. A new request does not enqueue a job per keystroke. It records that another scan is wanted and cancels obsolete work cooperatively. The executor contains a single worker; it builds immutable results off the GUI thread.

```python
# Illustrative scheduling arithmetic.
from time import monotonic
quiet_deadline = monotonic() + 2.0
# A later metadata change replaces this deadline; it does not append a new job.
```

Use `monotonic()` for deadlines because wall-clock time can change. Timer precision is not guaranteed; “two seconds” is a minimum quiet policy sampled by the event loop, not a real-time promise.

Cancellation sets an Event. The worker checks it during traversal and between file scans; it cannot forcibly interrupt an AST parse or filesystem read already executing. The GUI remains free to process events. Cancel also pauses automatic inspection, so the next periodic tick does not immediately restart work the user just stopped. Re-enable **Automatic Inspection** or use the manual command to continue.

### LESSON 04 — Keep work bounded and partial coverage visible

The default traversal inspects `.py`, `.pyw`, `.pyi`, `.md` and `.markdown`. It excludes hidden directories and common generated/environment directories, including `.git`, `.venv`, `venv`, `env`, `__pycache__`, `node_modules`, `build`, `dist`, `.tox` and tool caches. It skips `resources_rc.py` and does not follow symlink entries during traversal.

Bounds are deliberately explicit: **500 eligible files**, **2 MiB per UTF-8 source**, and **32 MiB total retained UTF-8 source per snapshot**. Overlays are prioritised within the file cap. File limits, unreadable files, oversized files, source that changes during reading, incomplete Python spelling and truncated spelling findings produce visible notices in the inspection status tooltip.

The counter says how many snapshots were accepted; it never declares a project clean. The collector does not parse every possible `.gitignore` pattern or inherit an entire build system's file-selection rules. These constants define its traversal scope. Ruff/Basedpyright still apply their project analysis settings. For a larger project, deliberately tune the limits and exclusions and repeat responsiveness tests; do not merely raise every bound without measurement.

Python files are decoded with `tokenize.detect_encoding`, honoring a BOM or coding cookie. Markdown uses UTF-8/BOM support. An unreadable file is a skipped file with a notice, not an empty successful analysis.

### LESSON 05 — Version results and reject late replies

Each sent document snapshot gets a monotonically increasing wire version. A reply must match the current client object, URI, source digest and wire version. The overall workspace/interpreter/document context must also still match.

This protects against several races: editing while a worker reads files, switching workspace during server startup, closing a tab so its disk source becomes authoritative, and an old server replying after restart. Cancelling clears accepted snapshots and retires the old clients; their callbacks cannot republish because their client identity no longer matches.

A queue sends one document per Qt event turn through a zero-delay timer. This yields between JSON messages instead of serializing an entire project in one callback. The queue stores identities, not fresh source copies; dispatch checks that the intended digest still matches before sending.

The routine cache retains previously accepted diagnostics for unchanged source. Basedpyright can issue additional updates when dependency analysis changes. As with live editing, this is eventual asynchronous analysis, not an atomic whole-program transaction. Do not interpret intermediate counts as a final proof of consistency.

### LESSON 06 — Coordinates and provider ownership

Basedpyright uses UTF-16 coordinates. Ruff can negotiate UTF-8 or UTF-16. The inspector normalizes a Ruff UTF-8 range into UTF-16 and then reuses the repository's strict `convert_types()` helper to obtain application character coordinates. Invalid boundaries, malformed rows and invalid ranges produce an infrastructure message; they do not generate guessed underlines.

Project providers have distinct names: `project-ruff`, `project-basedpyright`, `project-spelling` and `project-identifier-spelling`. Clearing them does not erase the live providers. Unopened files have no view to underline, so their extra findings appear in Problems. Once a file opens, the live providers take responsibility for editor paint.

A selected project result is validated against the current context, recorded digest and current disk stamp before navigation or dictionary acceptance. A stale row asks for a new inspection. Stat validation is a practical boundary: external edits that preserve both timestamp and size require manual reinspection to verify the digest.

### LESSON 07 — Shutdown and shared dictionary ownership

The snapshot worker and inspection servers outlive individual callbacks. `shutdown()` stops scheduling, cancels reads, disables actions and begins server shutdown. MainWindow's existing `_background_work_running()` barrier now includes this inspector, so running children are not destroyed prematurely.

Live spelling and project spelling share the same cached English/German dictionary. A small `serialized_scan` wrapper guards complete scans with an RLock. Both callers are background workers; the GUI never takes this lock. It avoids concurrent access to a third-party dictionary object without claiming that object is thread-safe. Cancellation is checked after acquiring the lock by the existing scanner.

Do not call `future.result()` until `done()` is true. Do not call `waitForFinished()` or join a worker from a GUI callback. Do not use a daemon thread as a substitute for lifecycle ownership.

## 3. Explore documentation

| Reference | What to read | Apply it to |
|---|---|---|
| [LSP document synchronization](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/#textDocument_didOpen) | didOpen/didChange/didClose and versions | Separate client ownership and unsaved overlays. |
| [Python concurrent futures](https://docs.python.org/3/library/concurrent.futures.html) | `ThreadPoolExecutor`, `done`, `result`, shutdown | One background snapshot, no GUI wait. |
| [Python threading](https://docs.python.org/3/library/threading.html) | Event and RLock | Cooperative cancellation and shared dictionary use. |
| [Python tokenize](https://docs.python.org/3/library/tokenize.html#tokenize.detect_encoding) | Detect source encoding | Read real Python source without assuming UTF-8. |
| [Qt QProcess](https://doc.qt.io/archives/qt-5.15/qprocess.html) | Asynchronous process state and signals | Retain retiring clients until stopped. |
| [Python pathlib](https://docs.python.org/3/library/pathlib.html) | `resolve`, `as_uri`, `is_relative_to`, stat | Workspace identity and eligible saved paths. |

Documentation task: trace how an unsaved snapshot becomes authoritative on one LSP connection, then explain why a second subsystem must not independently close that same document on the live connection.

## 4. Plan your implementation

| Operation | File | Responsibility |
|---|---|---|
| CREATE | `ruff_implementation/project_snapshot.py` | Read-only traversal, overlays, decoding, bounds and spelling cache |
| CREATE | `ruff_implementation/project_inspector.py` | GUI scheduling, dedicated servers, result ownership, navigation and shutdown |
| REPLACE / INSERT | `ruff_implementation/spelling_core.py` | Serialize scans across the two background workers |
| INSERT | `main.py` | Construction, close barrier, shutdown, result navigation and dictionary routing |
| REPLACE condition | `side_bar_widgets/problems_panel.py` | Offer dictionary acceptance for project spelling rows |
| CREATE | `tests/test_project_inspector.py` | Snapshot, real-server, automatic/manual and lifecycle regressions |

The existing live controllers, lexer, completion system, document-store format and diagnostic painter are kept. No new runtime dependency is needed. This feature uses two additional long-lived server processes only when eligible Python snapshots exist; cancel and application shutdown retire them.

| Method or function | Responsibility and connection |
|---|---|
| `disk_stamp` | Read cheap change metadata; used by collector and explicit result validation. |
| `collect_project` | Build a bounded immutable workspace snapshot in a worker; return notices alongside accepted files. |
| `ProjectInspector.__init__` | Own menu actions, status button, timers, worker and lifecycle state once. |
| `_key` | Capture workspace, interpreter, vocabulary generation and document identities/revisions without text copies. |
| `_automatic`, `start`, `cancel` | Translate explicit UI intent into scheduling state. Manual scans reload server configuration; cancel pauses auto. |
| `_retire_servers` | Shut down clients and retain them until exit, clearing obsolete dispatch identities. |
| `tick` | Observe context, consume finished futures, enforce result deadlines and start one due snapshot task. |
| `_accept` | Retire deleted URIs, publish spelling, restore unchanged cached results and enqueue Python work. |
| `_ensure_clients`, `_ready`, `_error`, `_stopped` | Manage inspection-owned transport lifecycle and current-client-only callbacks. |
| `_enqueue`, `_send_next` | Dispatch one still-current document per event turn with a unique wire version. |
| `_receive` | Validate client/context/version, convert ranges, cache and publish unopened-file findings. |
| `_validated`, `open_problem`, `accept_word` | Revalidate a user action before navigating or appending approved vocabulary. |
| `is_running`, `shutdown` | Integrate with the application's asynchronous close barrier. |

## 5. Write it yourself

1. Implement `ProjectSnapshot` and the collector independently of Qt. Test a temporary Python file, then provide an unsaved overlay and prove disk bytes are unchanged.
2. Add deterministic directory exclusions and bounds. Return notices rather than silently truncating a success result. Test source decoding and a disappearing file.
3. Cache spelling by source digest and project vocabulary digest. Routine polling may trust unchanged stat metadata; a forced manual scan must read contents.
4. Add a single executor and metadata-only context key. Implement quiet-period scheduling before adding language servers. Cancel old results when document identities or revisions change.
5. Create two inspection-owned clients using the actual selected interpreter and workspace. Capture the client in each callback and compare it with the current owner before using a response.
6. Send Python snapshots, including open-buffer overlays, one at a time through a timer queue. Do not publish the inspector's duplicate findings for open files.
7. Convert returned ranges strictly and store project providers separately. Preserve live editor collections when clearing a project scan.
8. Implement navigation and dictionary approval only after snapshot validation. A failure to validate should request a new scan, not move the caret to an assumed location.
9. Wire construction after the existing services. Add shutdown and the close barrier together; neither is optional.
10. Verify on tiny temporary projects before trying the full editor repository. Measure first-scan cost and subsequent unchanged scans separately.

## 6. Exercises and verification

### Beginner — Overlay without saving

**Task:** write `value = 1` to a temporary file, pass `value = 2` as its overlay, and compare snapshot text with disk text. **Success:** the snapshot contains 2 and disk still contains 1.

<details><summary>Hint</summary>Pass ordinary text to the worker; do not pass an editor widget.</details>
<details><summary>Solution</summary>

```python
from threading import Event
path = tmp_path / 'example.py'
path.write_text('value = 1\n')
values, notices = collect_project(tmp_path, {str(path): 'value = 2\n'}, {}, Event())
assert values[path.as_uri()].text == 'value = 2\n'
assert path.read_text() == 'value = 1\n'
```

`tmp_path` is pytest's temporary-directory fixture. This test writes only its disposable input fixture; the collector does not write anything.
</details>

### Intermediate — Make unchanged work observable

**Task:** run two routine snapshots with no changes. **Success:** the second snapshot reuses the original spelling result, and accepting an unchanged snapshot does not increase the inspector's wire counter.

<details><summary>Hint</summary>Test identity of cached spelling objects and the number of messages issued, not elapsed time alone.</details>
<details><summary>Solution</summary>

```python
first, _ = collect_project(tmp_path, {}, {}, Event())
second, _ = collect_project(tmp_path, {}, first, Event())
uri = next(iter(first))
assert second[uri].spelling is first[uri].spelling
```

The reference real-server test records `inspector.wire`, accepts an unchanged snapshot with `forced=False`, drains its queue and asserts the counter did not grow.
</details>

### Challenge — Reject late results after cancellation

**Task:** obtain a valid diagnostic, retain the old client/version, cancel the scan, then simulate a late response. **Success:** no project findings return and automatic scanning remains paused.

<details><summary>Hint</summary>Disconnecting only UI signals is insufficient; the receiver must validate ownership.</details>
<details><summary>Solution</summary>
`cancel()` retires clients and clears accepted snapshots. `_receive()` first compares the callback's client with `self.clients.get(name)`, so the old response is rejected. The reference regression `test_cancel_rejects_late_server_result` exercises the real lifecycle and then invokes that stale callback explicitly.
</details>

**Knowledge check:** Why are unsaved overlays needed even for a scan of unopened files? Why does changing diagnosticMode alone not solve ownership? Which tasks run on the GUI thread and which on the worker? What does a stat fingerprint fail to prove? Why does cancellation pause automatic scanning?

```powershell
python -m pip install -e ".[test]"
python -m pytest tests/test_project_inspector.py -q
python -m pytest tests -q
```

**Executed:** the complete cumulative suite passed **131 tests in 17.21 seconds** in Linux/offscreen mode. Twelve project-inspector tests cover unsaved overlays without writes, exclusions/cache reuse, Python encoding, cancelled discovery, size limits, real unopened-file Ruff and Basedpyright results, stale navigation, automatic triggering, cancellation, unsaved dependency context, unchanged-send suppression, forced verification of timestamp-preserving edits, late callbacks and workspace retirement. Some tests cover multiple behaviors. Real probes used Ruff 0.17.6 and Basedpyright 1.40.2. Documentation-only docstring additions after this run were compile-checked.

### Manual acceptance on your Windows source build

- Start `python main.py`; automatic inspection is enabled initially. Open a small project and wait for its quiet-period scan.
- Put `missing_function()` in an unopened Python file. Confirm project Ruff/Basedpyright findings in Problems and navigate to one.
- Keep a dependency open, add a member without saving, and verify a closed importer can resolve it. Confirm the disk dependency remains unchanged.
- Edit rapidly: the automatic snapshot should wait for quiet. Use Inspect Project Now to request an explicit scan.
- Cancel while a scan is active. Automatic Inspection becomes unchecked and old project rows disappear. Manually scan again or re-enable automatic mode deliberately.
- Switch projects or interpreters during analysis. No old-project findings should return.
- Delete or modify a file before activating its old diagnostic. The action should reject stale data and request inspection again.
- Right-click a project spelling finding and explicitly accept its word. Only the project dictionary changes; source files remain untouched.
- Close the application during reading and during server analysis. The existing close barrier should retain work until it stops.

### Limits and operational behavior

This is bounded inspection, not a claim that every project file was checked. See the status tooltip for limits, failures and skipped files. A 30-second deadline exposes missing document responses. Manual inspection restarts the dedicated clients and reloads project configuration; changing a config file alone does not guarantee automatic reload by this transport. Automatic disk detection uses a ten-second sampling schedule and can be delayed by ongoing work.

Two extra servers and project-wide spelling consume memory/CPU. The tests establish correctness on controlled projects, not a universal responsiveness guarantee for huge monorepos. The worker cannot forcibly interrupt a single filesystem read or AST parse. Per-file/total bounds limit exposure. A project that exceeds them needs a deliberate scope/configuration extension, not an unlabelled “complete” result.

Open-buffer metadata changes invalidate all current project rows until a fresh snapshot arrives, favoring correctness over retaining potentially stale references. Current-source diagnostic caches are republished for unchanged files; dependency results settle asynchronously as the server analyses updated overlays. The Problems panel is the existing implementation and can rebuild when collections change; very large result sets may need a separate incremental UI improvement.

The automatic scanner itself performs no writes. Language servers may maintain their own caches. The explicit Add to project dictionary command is a separate user action and is the only new authoring operation. No `--fix`, format-on-scan, autosave or execution of inspected Python code is added.

**Checkpoint:** all four features implemented/tested in the validation copy; four learning guides delivered separately. Learner exercises, Windows native acceptance and real-project performance measurement remain pending. Source edits are instructional and have not been pushed to your repository.

## 7. Complete reference implementation

Apply after Chapters 01–03. New modules are supplied in dependency order, followed by exact integration replacements and the complete regression file.

### IMPLEMENTATION STEP 04.01: CREATE `ruff_implementation/project_snapshot.py`

**File / where:** `ruff_implementation/project_snapshot.py`, new file in the existing `ruff_implementation` directory. **BEFORE:** this file does not exist in the chapter baseline. **Why:** provide the complete feature implementation before wiring its imports.

**Code to ADD; complete AFTER state:**

```python
"""Read-only bounded project snapshots, built away from Qt widgets."""
from concurrent.futures import CancelledError
from dataclasses import dataclass
from hashlib import sha256
import io
import os
from pathlib import Path
import tokenize

from ruff_implementation.spelling_core import SpellingResult, scan

EXCLUDED = {'.git', '.venv', 'venv', 'env', '__pycache__', 'node_modules',
            'build', 'dist', '.tox', '.mypy_cache', '.ruff_cache', '.pytest_cache'}
SUFFIXES = {'.py', '.pyw', '.pyi', '.md', '.markdown'}
MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES = 500, 2 * 1024**2, 32 * 1024**2


@dataclass(frozen=True)
class ProjectSnapshot:
    """Immutable source and spelling facts; no widget or parser object is retained."""
    path: Path
    text: str
    digest: str
    stamp: tuple[int, int] | None
    opened: bool
    spelling: SpellingResult
    vocabulary: str

    @property
    def python(self):
        return self.path.suffix.lower() in {'.py', '.pyw', '.pyi'}


def disk_stamp(path):
    """Return a cheap external-change fingerprint; manual scans also hash contents."""
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


def collect_project(root, overlays, previous, cancelled, force=False):
    """Snapshot eligible files, overlay unsaved buffers, and cache unchanged scans.

    overlays is a path->text mapping copied on the GUI thread after quiet time.
    Read Python using its declared encoding; Markdown uses UTF-8 with BOM support.
    Never follow symlinks. Excluded directories and generated resources are not
    analysed; limits and read failures are returned as visible notices. Only
    current, bounded snapshots are retained. No original or temporary file is written.
    """
    root = Path(root).resolve()
    notices, paths = [], set()
    def check_cancel():
        if cancelled.is_set():
            raise CancelledError()
    for folder, dirs, files in os.walk(root, followlinks=False):
        check_cancel()
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not d.startswith('.')
                         and not (Path(folder) / d).is_symlink())
        for name in sorted(files):
            path = Path(folder) / name
            if path.suffix.lower() in SUFFIXES and name != 'resources_rc.py' and not path.is_symlink():
                paths.add(path)
                if len(paths) >= MAX_FILES:
                    notices.append(f'File limit reached ({MAX_FILES}); inspection is partial.')
                    dirs[:] = []
                    break
        if len(paths) >= MAX_FILES:
            break
    # Open saved-path buffers may have no disk file yet. Untitled buffers remain
    # handled by the existing live providers and are not importable project files.
    for key in overlays:
        path = Path(key)
        if path.is_relative_to(root) and path.suffix.lower() in SUFFIXES:
            paths.add(path)
    vocabulary_path = root / '.markdowneditor-spelling.txt'
    vocabulary = sha256(vocabulary_path.read_bytes() if vocabulary_path.exists() else b'').hexdigest()
    result, used = {}, 0
    # Prioritise overlays, then deterministic relative paths within the cap.
    ordered = sorted(paths, key=lambda p: (str(p) not in overlays, str(p)))
    if len(ordered) > MAX_FILES:
        notices.append(f'File limit reached ({MAX_FILES}); inspection is partial.')
    for path in ordered[:MAX_FILES]:
        check_cancel()
        key = str(path)
        opened = key in overlays
        old = previous.get(path.as_uri())
        try:
            stamp = disk_stamp(path) if path.exists() else None
            if opened:
                text = overlays[key]
                if text is None:
                    notices.append(f'Skipped open large-file view: {path.relative_to(root)}')
                    continue
            else:
                if stamp is None:
                    notices.append(f'Disappeared before reading: {path.relative_to(root)}')
                    continue
                if stamp[1] > MAX_FILE_BYTES:
                    notices.append(f'Skipped oversized file: {path.relative_to(root)}')
                    continue
                if old and not old.opened and old.stamp == stamp and not force:
                    text = old.text
                else:
                    raw = path.read_bytes()
                    if disk_stamp(path) != stamp:
                        notices.append(f'Changed while reading: {path.relative_to(root)}')
                        continue
                    encoding = (tokenize.detect_encoding(io.BytesIO(raw).readline)[0]
                                if path.suffix.lower() in {'.py', '.pyw', '.pyi'} else 'utf-8-sig')
                    text = raw.decode(encoding)
            raw_text = text.encode('utf-8')
            if len(raw_text) > MAX_FILE_BYTES or used + len(raw_text) > MAX_TOTAL_BYTES:
                notices.append(f'Skipped by byte budget: {path.relative_to(root)}')
                continue
            used += len(raw_text)
            digest = sha256(raw_text).hexdigest()
            spelling = (old.spelling if old and old.digest == digest and old.vocabulary == vocabulary
                        else scan(text, path.suffix.lower() in {'.md', '.markdown'}, root, cancelled))
            if not spelling.complete:
                notices.append(f'Spelling waits for valid Python: {path.relative_to(root)}')
            if spelling.limited:
                notices.append(f'Spelling findings truncated: {path.relative_to(root)}')
            result[path.as_uri()] = ProjectSnapshot(path, text, digest, stamp, opened, spelling, vocabulary)
        except (OSError, UnicodeError, SyntaxError, LookupError) as error:
            notices.append(f'{path.relative_to(root)}: {error}')
    check_cancel()
    return result, notices
```

**Verify:** run the focused tests in Section 6 after the integration steps. Each class and method is explained in the lessons and its docstring.

### IMPLEMENTATION STEP 04.02: CREATE `ruff_implementation/project_inspector.py`

**File / where:** `ruff_implementation/project_inspector.py`, new file in the existing `ruff_implementation` directory. **BEFORE:** this file does not exist in the chapter baseline. **Why:** provide the complete feature implementation before wiring its imports.

**Code to ADD; complete AFTER state:**

```python
"""Automatic/manual inspection of unopened files, with unsaved import overlays."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic

from PyQt5.QtCore import QObject, QProcess, QTimer
from PyQt5.QtWidgets import QPushButton

from ruff_implementation.diagnostics_model import Diagnostic, DiagnosticSeverity, Position, SourceRange
from ruff_implementation.identifier_spelling import add_project_word
from ruff_implementation.project_snapshot import collect_project, disk_stamp, MAX_FILE_BYTES
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.type_client import TypeClient
from ruff_implementation.type_diagnostics import convert_types

PROVIDERS = ('project-ruff', 'project-basedpyright', 'project-spelling', 'project-identifier-spelling')


class ProjectInspector(QObject):
    """Own one snapshot worker and two separate persistent inspection servers.

    Existing live providers own open-editor underlines. Inspection servers receive
    the same unsaved Python overlays for import context, but publish only unopened
    file rows. Independent clients avoid competing didOpen/didClose ownership.
    Automatic scans wait 2 seconds after metadata changes, then resample disk every
    10 seconds. Unchanged source is not resent or respelled. Cancel pauses automatic
    inspection; no scan saves or fixes source files.
    """
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.closed = False
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='project-snapshot')
        self.job = None
        self.current = {}
        self.cache = {}
        self.results = {}
        self.clients = {}
        self.retired = []
        self.sent = {}
        self.pending = {}
        self.queue = []
        self.wire = 0
        self.context = None
        self.environment = None
        self.due = monotonic() + 2
        self.requested = False
        self.force = False
        self.notices = []
        self.failures = {}
        self.button = QPushButton('Inspect: waiting', window)
        self.button.clicked.connect(self.start)
        window.statusBar().addPermanentWidget(self.button)
        menu = window.menuBar().addMenu('Inspect')
        self.run_action = menu.addAction('Inspect Project Now')
        self.run_action.triggered.connect(self.start)
        self.cancel_action = menu.addAction('Cancel Inspection (pause automatic)')
        self.cancel_action.triggered.connect(self.cancel)
        self.auto_action = menu.addAction('Automatic Inspection')
        self.auto_action.setCheckable(True)
        self.auto_action.setChecked(True)
        self.auto_action.toggled.connect(self._automatic)
        self.send_timer = QTimer(self)
        self.send_timer.setSingleShot(True)
        self.send_timer.timeout.connect(self._send_next)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def _key(self):
        """Read cheap live identities/revisions; no text copies while typing."""
        w = self.window
        docs = tuple((id(d), str(d.path), d.revision, id(d.analysis_owner)) for d in w.documents.all())
        return str(Path(w._workspace_root).resolve()), str(w.python_runner.interpreter), w.spelling.generation, docs

    def _automatic(self, enabled):
        """Re-enabling automatic work begins a fresh quiet period, not an immediate burst."""
        if enabled:
            self.due = monotonic() + 2

    def _clear_rows(self):
        """Retire only inspection-owned collections; keep all live-editor diagnostics."""
        for provider in PROVIDERS:
            self.window.diagnostics_manager.clear_provider(provider)

    def start(self):
        """Request a content-verifying scan, coalescing rather than queueing jobs."""
        if not self.closed:
            if self.job:
                self.job[1].set()
            # Manual scans reload project configuration as well as disk contents.
            self._retire_servers()
            self.results.clear()
            self.failures.clear()
            self._clear_rows()
            self.requested = self.force = True
            self.due = monotonic()
            self.window.problems_dock.show()
            self.tick()

    def cancel(self):
        """Pause automatic scans, invalidate results and cooperatively cancel reads."""
        self.auto_action.setChecked(False)
        self.requested = False
        if self.job:
            self.job[1].set()
        self._retire_servers()
        self.current.clear()
        self._clear_rows()
        self.button.setText('Inspect: paused')

    def _retire_servers(self):
        """Retain shutting-down processes until they exit; obsolete callbacks are ignored."""
        for client in self.clients.values():
            client.shutdown()
            self.retired.append(client)
        self.clients = {}
        self.sent.clear()
        self.pending.clear()
        self.queue.clear()
        self.send_timer.stop()

    def tick(self):
        """Advance lifecycle without waiting; reject snapshots captured before edits."""
        if self.closed:
            return
        for client in self.retired[:]:
            if client.process.state() == QProcess.NotRunning:
                self.retired.remove(client)
                client.deleteLater()
        key = self._key()
        if key != self.context:
            if self.job:
                self.job[1].set()
            self._clear_rows()
            self.queue.clear()
            # Forget accepted sources immediately so late replies cannot repaint them.
            self.current = {}
            self.pending.clear()
            if self.environment != key[:2]:
                self._retire_servers()
                self.environment = key[:2]
                self.cache = {}
                self.results = {}
                self.failures.clear()
            self.context = key
            self.due = monotonic() if self.requested else monotonic() + 2
        if self.job and self.job[0].done():
            future, cancelled, captured, forced = self.job
            self.job = None
            try:
                values, notices = future.result()
            except CancelledError:
                pass
            except Exception as error:
                self.failures['snapshot'] = str(error)
            else:
                if not cancelled.is_set() and captured == self._key():
                    self.failures.pop('snapshot', None)
                    self._accept(values, notices, forced)
        now = monotonic()
        for identity, deadline in list(self.pending.items()):
            if now > deadline:
                self.pending.pop(identity, None)
                self.failures[identity[0]] = 'Timed out waiting for document diagnostics; restart inspection to retry.'
        if not self.job and now >= self.due and (self.requested or self.auto_action.isChecked()):
            overlays = {}
            for doc in self.window.documents.all():
                if doc.path is not None and doc.analysis_owner is not None:
                    editor = doc.analysis_owner
                    overlays[str(Path(doc.path).resolve())] = None
                    if editor.length() <= MAX_FILE_BYTES and not getattr(editor, 'large_file_mode', False):
                        overlays[str(Path(doc.path).resolve())] = editor.text()
            event = Event()
            future = self.pool.submit(collect_project, Path(key[0]), overlays,
                                      dict(self.cache), event, self.force)
            self.job = future, event, key, self.force
            self.requested = self.force = False
            self.due = now + 10
        state = 'reading' if self.job else 'analysing' if self.queue or self.pending else 'attention' if self.failures or self.notices else f'{len(self.current)} files'
        if not self.auto_action.isChecked() and not self.job and not self.pending and not self.current:
            state = 'paused'
        self.button.setText('Inspect: ' + state)
        self.button.setToolTip('\n'.join([*(f'{k}: {v}' for k,v in self.failures.items()), *self.notices]) or 'Read-only project inspection; click to scan now')

    def _accept(self, values, notices, forced=False):
        """Publish spelling, retire deleted URIs and enqueue changed Python snapshots."""
        for name, client in self.clients.items():
            for uri in list(self.sent.get(name, {})):
                if uri not in values:
                    client.close_document(uri)
                    self.sent[name].pop(uri, None)
                    self.pending.pop((name, uri), None)
        self.current = values
        self.cache = values
        self.results = {k: v for k, v in self.results.items() if k[1] in values}
        self.notices = notices
        self._clear_rows()
        for uri, snapshot in values.items():
            if not snapshot.opened:
                for name in ('project-ruff', 'project-basedpyright'):
                    cached = self.results.get((name, uri))
                    if cached and cached[0] == snapshot.digest:
                        self.window.diagnostics_manager.replace(name, uri, cached[1])
            if snapshot.opened or not snapshot.spelling.complete:
                continue
            for name, findings in (('project-spelling', snapshot.spelling.findings),
                                   ('project-identifier-spelling', snapshot.spelling.identifier_findings)):
                rows = [Diagnostic(name, uri, snapshot.path,
                    SourceRange(Position(line, start), Position(line, end)), DiagnosticSeverity.INFORMATION,
                    name, f'Unknown word: {word}', None, {'digest': snapshot.digest, 'word': word})
                    for line, start, end, word in findings]
                self.window.diagnostics_manager.replace(name, uri, rows)
        if any(s.python for s in values.values()):
            self._ensure_clients()
            for name, client in self.clients.items():
                if client.is_ready:
                    self._enqueue(name, client, force=forced)

    def _ensure_clients(self):
        """Start inspection-owned servers once per workspace/interpreter lifetime."""
        if self.clients:
            return
        for name, cls in (('project-ruff', RuffLspClient), ('project-basedpyright', TypeClient)):
            client = cls(self.environment[1], Path(self.environment[0]), self)
            self.clients[name] = client
            self.sent[name] = {}
            client.server_ready.connect(lambda n=name, c=client: self._ready(n, c))
            client.server_error.connect(lambda message, n=name, c=client: self._error(n, c, message))
            client.server_stopped.connect(lambda n=name, c=client: self._stopped(n, c))
            client.diagnostics_published.connect(lambda uri, rows, v, n=name, c=client: self._receive(n, c, uri, rows, v))
            client.start()

    def _error(self, name, client, message):
        """Retain an infrastructure failure only from the currently owned client."""
        if self.clients.get(name) is client:
            self.failures[name] = message

    def _stopped(self, name, client):
        """Forget the stopped session ledger; readiness will reopen current snapshots."""
        if self.clients.get(name) is client:
            self.sent[name] = {}
            self.window.diagnostics_manager.clear_provider(name)

    def _ready(self, name, client):
        """Reopen all current Python snapshots after a new handshake, once per queue."""
        if self.clients.get(name) is client:
            self.sent[name] = {}
            self.queue = [item for item in self.queue if item[0] != name]
            self.failures.pop(name, None)
            self._enqueue(name, client, force=True)

    def _enqueue(self, name, client, force=False):
        """Queue immutable identities; the dispatch timer sends one file per event turn."""
        for uri, snapshot in self.current.items():
            if snapshot.python:
                self.queue.append((name, client, uri, snapshot.digest, force))
        if self.queue and not self.send_timer.isActive():
            self.send_timer.start(0)

    def _send_next(self):
        """Send one still-current snapshot and issue a unique wire version.

        A zero-delay timer yields between documents. Digest equality avoids
        routine unchanged sends; forced manual requests deliberately resubmit.
        GUI widgets are never passed to the language-server process.
        """
        if self.closed or not self.queue:
            return
        name, client, uri, digest, force = self.queue.pop(0)
        snapshot = self.current.get(uri)
        if self.clients.get(name) is client and client.is_ready and snapshot and snapshot.digest == digest:
            old = self.sent[name].get(uri)
            if force or old is None or old[0] != digest:
                self.wire += 1
                self.sent[name][uri] = digest, self.wire
                self.pending[name, uri] = monotonic() + 30
                if old is None:
                    client.open_document(uri, snapshot.text, self.wire)
                else:
                    client.change_document(uri, snapshot.text, self.wire)
        if self.queue:
            self.send_timer.start(0)

    def _receive(self, name, client, uri, rows, revision):
        """Require current client, source digest and wire version before publishing."""
        if self.closed or self.clients.get(name) is not client or self._key() != self.context:
            return
        snapshot = self.current.get(uri)
        if snapshot is None or type(revision) is not int or self.sent[name].get(uri) != (snapshot.digest, revision):
            return
        self.pending.pop((name, uri), None)
        if snapshot.opened:
            return
        try:
            # Basedpyright is UTF-16. Ruff may select UTF-8; normalize its ranges.
            converted_rows = rows
            lines = snapshot.text.split('\n')
            if client.position_encoding == 'utf-8':
                converted_rows = []
                for raw in rows:
                    value = dict(raw)
                    span = {}
                    for edge in ('start', 'end'):
                        point = raw['range'][edge]
                        line, column = point['line'], point['character']
                        text = lines[line].rstrip('\r')
                        if not 0 <= column <= len(text.encode()):
                            raise ValueError('Invalid UTF-8 column')
                        prefix = text.encode()[:column].decode()
                        span[edge] = {'line': line, 'character': len(prefix.encode('utf-16-le')) // 2}
                    value['range'] = span
                    converted_rows.append(value)
            diagnostics = convert_types(converted_rows, uri, snapshot.path, revision, len(lines), lambda n: lines[n])
        except (ValueError, TypeError, UnicodeError, KeyError, IndexError) as error:
            self.failures[name] = f'Invalid diagnostic snapshot: {error}'
            return
        for row in diagnostics:
            row.provider = name
            row.revision = None
            row.provider_data = {'digest': snapshot.digest}
        self.results[name, uri] = snapshot.digest, diagnostics
        self.window.diagnostics_manager.replace(name, uri, diagnostics)
        self.failures.pop(name, None)

    def _validated(self, row):
        """Check source identity before navigation/approval; stale rows never edit anything."""
        snapshot = self.current.get(row.uri)
        if self._key() != self.context or snapshot is None or not isinstance(row.provider_data, dict):
            return None
        if row.provider_data.get('digest') != snapshot.digest:
            return None
        try:
            if disk_stamp(snapshot.path) != snapshot.stamp:
                return None
        except OSError:
            return None
        return snapshot

    def open_problem(self, row):
        """Navigate a validated disk snapshot using the existing file-opening helper."""
        snapshot = self._validated(row)
        if snapshot is None:
            self.window.statusBar().showMessage('Project result is stale; inspect again.', 4000)
            return
        point = row.source_range.start
        self.window._open_file_at_position(str(snapshot.path), point.line, point.column)

    def accept_word(self, row):
        """Approve a selected closed-file spelling finding, then invalidate vocabulary.

        This explicit action appends only to the project dictionary. Automatic
        and manual scans never call it or write source files.
        """
        snapshot = self._validated(row)
        if snapshot is None:
            self.window.statusBar().showMessage('Project spelling result is stale.', 4000)
            return
        try:
            add_project_word(Path(self.context[0]), row.provider_data['word'])
        except (OSError, UnicodeError, ValueError, KeyError) as error:
            self.window.statusBar().showMessage(str(error), 5000)
            return
        self.window.spelling.reload()
        self.start()

    def is_running(self):
        """Expose unfinished work to MainWindow without waiting on its GUI thread."""
        return bool((self.job and not self.job[0].done()) or any(
            c.process.state() != QProcess.NotRunning for c in [*self.clients.values(), *self.retired]))

    def shutdown(self):
        """Stop timers/actions, request cancellation and retain children for close wait."""
        self.closed = True
        self.timer.stop()
        self.cancel()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.button.setEnabled(False)
        self.run_action.setEnabled(False)
        self.cancel_action.setEnabled(False)
        self.auto_action.setEnabled(False)
```

**Verify:** run the focused tests in Section 6 after the integration steps. Each class and method is explained in the lessons and its docstring.

### IMPLEMENTATION STEP 04.03: REPLACE in `ruff_implementation/spelling_core.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling_core.py`. **Why and connection:** Serialize dictionary access from the live and project worker without any GUI-thread wait.

**Existing neighboring code (BEFORE):**

```python
from concurrent.futures import CancelledError
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
```

**Exact OLD block:**

```python
from functools import lru_cache
```

**Code to REPLACE WITH:**

```python
from functools import lru_cache, wraps
from threading import RLock
```

**Result with neighboring code (AFTER):**

```python
from concurrent.futures import CancelledError
from dataclasses import dataclass
from functools import lru_cache, wraps
from threading import RLock
from pathlib import Path
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.04: REPLACE in `ruff_implementation/spelling_core.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/spelling_core.py`. **Why and connection:** Both automatic project work and live spelling enter through scan(); hold the dictionary guard only in worker code.

**Existing neighboring code (BEFORE):**

```python


def scan(source: str, markdown: bool, root: Path, cancelled) -> SpellingResult:
    """Read the project allow-list in the worker, then inspect the supplied text.
```

**Exact OLD block:**

```python
def scan(source: str, markdown: bool, root: Path, cancelled) -> SpellingResult:
```

**Code to REPLACE WITH:**

```python
_SCAN_LOCK = RLock()


def serialized_scan(function):
    """Share one dictionary safely between background callers; GUI never acquires this lock."""
    @wraps(function)
    def run(*args, **kwargs):
        with _SCAN_LOCK:
            return function(*args, **kwargs)
    return run


@serialized_scan
def scan(source: str, markdown: bool, root: Path, cancelled) -> SpellingResult:
```

**Result with neighboring code (AFTER):**

```python


_SCAN_LOCK = RLock()


def serialized_scan(function):
    """Share one dictionary safely between background callers; GUI never acquires this lock."""
    @wraps(function)
    def run(*args, **kwargs):
        with _SCAN_LOCK:
            return function(*args, **kwargs)
    return run


@serialized_scan
def scan(source: str, markdown: bool, root: Path, cancelled) -> SpellingResult:
    """Read the project allow-list in the worker, then inspect the supplied text.
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.05: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Import the independent project lifecycle coordinator after supplying its full module.

**Existing neighboring code (BEFORE):**

```python
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
from ruff_implementation.identifier_spelling import add_project_word
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Exact OLD block:**

```python
from ruff_implementation.identifier_spelling import add_project_word
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.identifier_spelling import add_project_word
from ruff_implementation.project_inspector import ProjectInspector
```

**Result with neighboring code (AFTER):**

```python
from ruff_implementation.spelling import SpellingProvider
from ruff_implementation.service_health import ServiceHealth
from ruff_implementation.identifier_spelling import add_project_word
from ruff_implementation.project_inspector import ProjectInspector
from side_bar_widgets.breadcrumbs import Breadcrumbs
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.06: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Start automatic scheduling only after documents, diagnostics, spelling and UI owners exist.

**Existing neighboring code (BEFORE):**

```python
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self.service_health = ServiceHealth(self)
        self._install_command_palette()
```

**Exact OLD block:**

```python
        self.service_health = ServiceHealth(self)
        self._install_command_palette()
```

**Code to REPLACE WITH:**

```python
        self.service_health = ServiceHealth(self)
        self.project_inspector = ProjectInspector(self)
        self._install_command_palette()
```

**Result with neighboring code (AFTER):**

```python
        self.providers = ProviderBridge(self)
        self.spelling = SpellingProvider(self)
        self.service_health = ServiceHealth(self)
        self.project_inspector = ProjectInspector(self)
        self._install_command_palette()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.07: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Include the snapshot future and retained inspection servers in the existing asynchronous close barrier.

**Existing neighboring code (BEFORE):**

```python
        must only inspect state and must never block the GUI thread.
        """
        if self.spelling.is_running():
            return True
```

**Exact OLD block:**

```python
        if self.spelling.is_running():
            return True
```

**Code to REPLACE WITH:**

```python
        if self.project_inspector.is_running():
            return True
        if self.spelling.is_running():
            return True
```

**Result with neighboring code (AFTER):**

```python
        must only inspect state and must never block the GUI thread.
        """
        if self.project_inspector.is_running():
            return True
        if self.spelling.is_running():
            return True
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.08: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Stop scheduling, cancel reads and retire inspection-owned servers before waiting for close.

**Existing neighboring code (BEFORE):**

```python
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.service_health.shutdown()
        self.spelling.shutdown()
        self.providers.shutdown()
```

**Exact OLD block:**

```python
        self.service_health.shutdown()
        self.spelling.shutdown()
```

**Code to REPLACE WITH:**

```python
        self.project_inspector.shutdown()
        self.service_health.shutdown()
        self.spelling.shutdown()
```

**Result with neighboring code (AFTER):**

```python
            # Compatibility until Fix 5 replaces PythonRunner.
            self.python_runner.stop()
        self.project_inspector.shutdown()
        self.service_health.shutdown()
        self.spelling.shutdown()
        self.providers.shutdown()
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.09: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Route explicit dictionary acceptance for unopened files through project snapshot validation.

**Existing neighboring code (BEFORE):**

```python
    def _add_spelling_word(self, diagnostic: Any) -> None:
        """Approve one current finding explicitly; never learn identifiers on typing."""
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers().get(diagnostic.uri)
        if key is None or key[2] != diagnostic.revision or key[4] != self._workspace_root:
```

**Exact OLD block:**

```python
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers()
```

**Code to REPLACE WITH:**

```python
        if diagnostic.provider in ("project-spelling", "project-identifier-spelling"):
            self.project_inspector.accept_word(diagnostic)
            return
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers()
```

**Result with neighboring code (AFTER):**

```python
    def _add_spelling_word(self, diagnostic: Any) -> None:
        """Approve one current finding explicitly; never learn identifiers on typing."""
        if diagnostic.provider in ("project-spelling", "project-identifier-spelling"):
            self.project_inspector.accept_word(diagnostic)
            return
        if diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        key = self.spelling.buffers().get(diagnostic.uri)
        if key is None or key[2] != diagnostic.revision or key[4] != self._workspace_root:
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.10: REPLACE in `main.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `main.py`. **Why and connection:** Validate unopened-file results against the current project and disk identity before navigation.

**Existing neighboring code (BEFORE):**

```python
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider in ("spelling", "identifier-spelling"):
            key = self.spelling.buffers().get(diagnostic.uri)
```

**Exact OLD block:**

```python
        point = diagnostic.source_range.start
        if diagnostic.provider in ("spelling", "identifier-spelling"):
```

**Code to REPLACE WITH:**

```python
        point = diagnostic.source_range.start
        if diagnostic.provider.startswith("project-"):
            self.project_inspector.open_problem(diagnostic)
            return
        if diagnostic.provider in ("spelling", "identifier-spelling"):
```

**Result with neighboring code (AFTER):**

```python
    def _open_problem(self, diagnostic: Any) -> None:
        """Navigate to a live URI owner, including an unsaved Python document."""
        point = diagnostic.source_range.start
        if diagnostic.provider.startswith("project-"):
            self.project_inspector.open_problem(diagnostic)
            return
        if diagnostic.provider in ("spelling", "identifier-spelling"):
            key = self.spelling.buffers().get(diagnostic.uri)
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.11: REPLACE in `side_bar_widgets/problems_panel.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `side_bar_widgets/problems_panel.py`. **Why and connection:** Offer the existing dictionary action for project spelling findings as well as live findings.

**Existing neighboring code (BEFORE):**

```python
        item = self.itemAt(point)
        diagnostic = item.data(0, Qt.UserRole) if item is not None else None
        if diagnostic is None or diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
        menu = QMenu(self)
```

**Exact OLD block:**

```python
        if diagnostic is None or diagnostic.provider not in ("spelling", "identifier-spelling"):
            return
```

**Code to REPLACE WITH:**

```python
        if diagnostic is None or diagnostic.provider not in (
            "spelling", "identifier-spelling", "project-spelling", "project-identifier-spelling"
        ):
            return
```

**Result with neighboring code (AFTER):**

```python
        item = self.itemAt(point)
        diagnostic = item.data(0, Qt.UserRole) if item is not None else None
        if diagnostic is None or diagnostic.provider not in (
            "spelling", "identifier-spelling", "project-spelling", "project-identifier-spelling"
        ):
            return
        menu = QMenu(self)
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 04.12: CREATE `tests/test_project_inspector.py`

**Where:** new test module under `tests/`. **BEFORE:** file does not exist. **Why:** protect the behavior introduced in this chapter. **Code to ADD / complete AFTER:**

```python
from dataclasses import replace
from pathlib import Path
from threading import Event
from time import monotonic
from types import SimpleNamespace

import pytest
from PyQt5.QtWidgets import QDockWidget, QMainWindow

from ruff_implementation.diagnostics_manager import DiagnosticsManager
from ruff_implementation.project_snapshot import collect_project
from ruff_implementation.project_inspector import ProjectInspector


def test_snapshot_prefers_unsaved_text_without_writing_disk(tmp_path):
    path = tmp_path / 'sample.py'; path.write_text('value = 1\n')
    values, notices = collect_project(tmp_path, {str(path): 'value = 2\n'}, {}, Event())
    assert values[path.as_uri()].text == 'value = 2\n'
    assert values[path.as_uri()].opened
    assert path.read_text() == 'value = 1\n'
    assert not notices


def test_discovery_excludes_builds_and_reuses_unchanged_spelling(tmp_path):
    (tmp_path / 'build').mkdir(); (tmp_path / 'build/skip.py').write_text('bad(')
    p = tmp_path / 'sample.py'; p.write_text('value = 1\n')
    first, _ = collect_project(tmp_path, {}, {}, Event())
    second, _ = collect_project(tmp_path, {}, first, Event())
    assert set(first) == {p.as_uri()}
    assert second[p.as_uri()].spelling is first[p.as_uri()].spelling


def test_snapshot_honors_python_source_encoding(tmp_path):
    p = tmp_path / 'latin.py'
    p.write_bytes(b'# coding: latin-1\nname = "gr\xfcner Baum"\n')
    values, notices = collect_project(tmp_path, {}, {}, Event())
    assert '\u00fc' in values[p.as_uri()].text
    assert not notices


def test_cancelled_discovery_is_not_empty_success(tmp_path):
    from concurrent.futures import CancelledError
    stop = Event(); stop.set()
    with pytest.raises(CancelledError):
        collect_project(tmp_path, {}, {}, stop)


def test_byte_limits_and_large_open_buffers_are_visible(tmp_path, monkeypatch):
    import ruff_implementation.project_snapshot as module
    monkeypatch.setattr(module, 'MAX_FILE_BYTES', 8)
    p = tmp_path / 'big.py'; p.write_text('very_long_name = 1\n')
    values, notices = collect_project(tmp_path, {}, {}, Event())
    assert not values and any('oversized' in text for text in notices)
    values, notices = collect_project(tmp_path, {str(p): None}, {}, Event())
    assert not values and any('large-file' in text for text in notices)


def create_inspector(qtbot, tmp_path, docs=None):
    import sys
    w = QMainWindow(); qtbot.addWidget(w)
    w._workspace_root = tmp_path
    w.python_runner = SimpleNamespace(interpreter=sys.executable)
    w.spelling = SimpleNamespace(generation=0, reload=lambda: None)
    w.documents = SimpleNamespace(all=lambda: docs or [])
    w.diagnostics_manager = DiagnosticsManager(w)
    w.problems_dock = QDockWidget(w)
    w._open_file_at_position = lambda *args: None
    inspector = ProjectInspector(w)
    return w, inspector


def finish(qtbot, inspector):
    inspector.shutdown()
    qtbot.waitUntil(lambda: not inspector.is_running(), timeout=10_000)


def test_manual_inspection_reports_unopened_file_and_rejects_stale_navigation(qtbot, tmp_path):
    path = tmp_path / 'bad.py'; path.write_text('missing_function()\n')
    w, inspector = create_inspector(qtbot, tmp_path)
    try:
        inspector.start()
        qtbot.waitUntil(lambda: any(r.provider == 'project-ruff' and r.code == 'F821'
                                   for r in w.diagnostics_manager.all()), timeout=25_000)
        qtbot.waitUntil(lambda: any(r.provider == 'project-basedpyright' and r.code == 'reportUndefinedVariable'
                                   for r in w.diagnostics_manager.all()), timeout=25_000)
        row = next(r for r in w.diagnostics_manager.all() if r.code == 'F821')
        calls = []; w._open_file_at_position = lambda *args: calls.append(args)
        inspector.open_problem(row)
        assert calls and calls[0][0] == str(path)
        path.write_text('value = 123\n')
        calls.clear(); inspector.open_problem(row)
        assert not calls
        assert path.read_text() == 'value = 123\n'
    finally:
        finish(qtbot, inspector)


def test_automatic_scan_runs_without_manual_request(qtbot, tmp_path):
    (tmp_path / 'bad.py').write_text('missing_function()\n')
    w, inspector = create_inspector(qtbot, tmp_path)
    try:
        qtbot.waitUntil(lambda: any(r.code == 'F821' for r in w.diagnostics_manager.all()), timeout=25_000)
        assert inspector.auto_action.isChecked()
        inspector.cancel()
        assert not inspector.auto_action.isChecked()
        assert not w.diagnostics_manager.all()
    finally:
        finish(qtbot, inspector)


def test_unsaved_import_overlay_affects_closed_file_analysis(qtbot, tmp_path):
    dependency = tmp_path / 'dependency.py'; dependency.write_text('class Value:\n    pass\n')
    consumer = tmp_path / 'consumer.py'; consumer.write_text('from dependency import Value\nprint(Value().attribute)\n')
    text = 'class Value:\n    attribute: int = 1\n'
    editor = SimpleNamespace(text=lambda: text, length=lambda: len(text), large_file_mode=False)
    doc = SimpleNamespace(path=dependency, revision=1, analysis_owner=editor)
    w, inspector = create_inspector(qtbot, tmp_path, [doc])
    try:
        inspector.start()
        uri = consumer.as_uri()
        qtbot.waitUntil(lambda: ('project-basedpyright', uri) in inspector.results, timeout=25_000)
        rows = inspector.results['project-basedpyright', uri][1]
        assert not any(r.code == 'reportAttributeAccessIssue' for r in rows)
        assert not any(r.uri == dependency.as_uri() for r in w.diagnostics_manager.all())
        assert dependency.read_text() == 'class Value:\n    pass\n'
    finally:
        finish(qtbot, inspector)


def test_repeated_unchanged_scan_does_not_resend_to_servers(qtbot, tmp_path):
    (tmp_path / 'bad.py').write_text('missing_function()\n')
    w, inspector = create_inspector(qtbot, tmp_path)
    try:
        inspector.start()
        qtbot.waitUntil(lambda: len(inspector.results) >= 2 and not inspector.pending, timeout=25_000)
        wire = inspector.wire
        values, notices = collect_project(tmp_path, {}, inspector.cache, Event())
        inspector._accept(values, notices, forced=False)
        qtbot.waitUntil(lambda: not inspector.queue, timeout=5_000)
        assert inspector.wire == wire
        assert any(r.code == 'F821' for r in w.diagnostics_manager.all())
    finally:
        finish(qtbot, inspector)


def test_manual_scan_detects_content_change_with_preserved_timestamp(tmp_path):
    import os
    path = tmp_path / 'sample.py'; path.write_text('value = 1\n')
    original = path.stat()
    first, _ = collect_project(tmp_path, {}, {}, Event())
    path.write_text('value = 2\n')
    os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
    forced, _ = collect_project(tmp_path, {}, first, Event(), force=True)
    assert forced[path.as_uri()].digest != first[path.as_uri()].digest


def test_cancel_rejects_late_server_result(qtbot, tmp_path):
    path = tmp_path / 'bad.py'; path.write_text('missing_function()\n')
    w, inspector = create_inspector(qtbot, tmp_path)
    try:
        inspector.start()
        qtbot.waitUntil(lambda: ('project-ruff', path.as_uri()) in inspector.results, timeout=25_000)
        old = inspector.clients['project-ruff']
        version = inspector.sent['project-ruff'][path.as_uri()][1]
        inspector.cancel()
        inspector._receive('project-ruff', old, path.as_uri(), [], version)
        assert not w.diagnostics_manager.all()
        assert not inspector.current
    finally:
        finish(qtbot, inspector)


def test_workspace_change_retires_old_servers_and_results(qtbot, tmp_path):
    old_root = tmp_path / 'old'; old_root.mkdir()
    new_root = tmp_path / 'new'; new_root.mkdir()
    path = old_root / 'bad.py'; path.write_text('missing_function()\n')
    w, inspector = create_inspector(qtbot, old_root)
    try:
        inspector.start()
        qtbot.waitUntil(lambda: any(r.code == 'F821' for r in w.diagnostics_manager.all()), timeout=25_000)
        inspector.auto_action.setChecked(False)
        w._workspace_root = new_root
        inspector.tick()
        assert not inspector.clients and not inspector.current
        assert not w.diagnostics_manager.all()
    finally:
        finish(qtbot, inspector)
```

**Verify:** run the exact pytest commands from Section 6; keep all existing tests.
