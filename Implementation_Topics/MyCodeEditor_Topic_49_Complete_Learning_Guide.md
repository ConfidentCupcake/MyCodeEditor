# CHAPTER 49: Quiet background Git processes on Windows


## Goal, source alignment and milestone

This replaces the abbreviated Topic 49 with a complete teaching guide modeled on your Topic 37. The inspected baseline is MyCodeEditor commit `ffe96820d26c0598e4d2fc2e04f7d9246605fa09`; the two Git files below match its parent `9e709f8f274d6d53a143c83161f7802740f99813`. This topic can be applied independently of Topics 04/47/43/44/48. It uses your existing Git status and history workers and does not require Topic 34 instrumentation.

**Milestone:** launch the editor through its Windows GUI entry point, refresh file status and Git history, and observe the same results without transient background console windows. Cancellation and timeouts must continue to work. On Linux/macOS, the same calls must use zero creation flags.

This chapter addresses Windows process presentation. It does not claim to fix lexer delays or speed up Git's analysis. It keeps existing workers off the GUI thread and changes the process-creation option at their actual launch sites.

| File | Operation and responsibility |
| --- | --- |
| python_editor/git_integration.py | Add os import; replace GitStatusChecker._git with a documented version using the platform flag. |
| git_implementation/git_service.py | Add os import; replace GitHistoryWorker._run with the same flag while retaining cancellation/deadlines. |
| tests/test_git_creation_flags.py | Create six launch-boundary tests with subprocess doubles. |
| git_implementation/history.py | Keep existing history parsing and GitSnapshot data. |
| con_term terminal implementation | Keep interactive PTY/ConPTY process ownership. |
| main.py | No new wiring; it already starts these services and waits asynchronously for shutdown. |

The only new file is inside the existing tests directory. Both launch methods already exist; replace them once, without constructing another status worker or history service.


## LESSON 49.01: Threads, pipes and console windows solve different problems

GitStatusChecker and GitHistoryWorker are QThread workers. They keep their blocking subprocess work outside the GUI event handler. Redirected stdout/stderr lets the editor read command output. Neither fact alone chooses whether Windows creates a console window for the child.

creationflags controls process creation on Windows. CREATE_NO_WINDOW requests a child without a console window. The flag belongs on the actual subprocess.run or subprocess.Popen call, not on a later Qt signal or on the worker's start method.

### Small example: a conditional platform value

```python
import os
import subprocess
flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
```

Python evaluates the condition first and only evaluates the selected expression. On a non-Windows runtime the Windows-specific constant is not accessed. This matters because that attribute may not exist there. A nonzero Windows creation flag is not portable; zero is the ordinary subprocess default elsewhere.

### Why retain direct argument lists

Both repository call sites already pass a list such as ['git', 'status', '-z']. Keep that representation and the separate cwd argument. A path containing spaces is still one argument/value; it is not a shell command needing manual quoting. There is no reason to introduce shell=True or run cmd.exe to hide a console.

## LESSON 49.02: Follow the status path

GitStatusChecker.check receives a repository folder, refuses overlapping work, stores repo_path and starts the QThread. Its run method first resolves the repository root, then asks for porcelain status with NUL-separated records. _git is the shared launch helper used for both commands.

The root query needs decoded text. The status query passes binary=True because NUL-separated output and path decoding are handled by the existing parser. _git therefore supplies text=not binary, an encoding only in text mode, and a five-second timeout.

The new creation flag applies to both calls because both pass through _git. A nonzero exit still returns None; existing run handles that outcome. Missing Git and subprocess timeouts still flow to the existing error handling. This topic does not reinterpret those states or rewrite status parsing.

### Method-by-method walkthrough

| Method | Inputs, behavior and connection |
| --- | --- |
| GitStatusChecker.__init__ | Owns repo_path and shutdown state; does not launch Git. |
| check(repo_path) | Schedules one worker when no status run is already active. |
| run | Resolves root, reads porcelain output and emits the existing status dictionary. |
| _git(*args, binary=False) | Starts the background process, captures output and returns stdout or None. |
| shutdown | Requests interruption; the existing status command remains bounded by its timeout. |

The status worker cannot observe an interruption in the middle of subprocess.run. That is an existing limitation: it checks around commands and relies on the command timeout. Adding CREATE_NO_WINDOW does not alter this cancellation contract.

## LESSON 49.03: Follow the history path and preserve cancellation

GitService.refresh increments a request generation, asks older workers to interrupt and starts a GitHistoryWorker. The worker resolves root, branch and HEAD, then retrieves a bounded log. GitService publishes only the newest generation, so a late old result cannot replace newer history.

GitHistoryWorker uses Popen rather than run because it needs repeated short communicate timeouts. _run starts the process, establishes a 15-second deadline, checks interruption, then waits for at most 0.1 seconds before checking again.

On interruption it requests terminate, allows up to one second for completion, then kills if necessary and drains output. On overall timeout it kills the child and raises TimeoutExpired with its output. Successful completion returns a CompletedProcess, which _git_at interprets.

### Small example: one total deadline

```python
started = 10.0
deadline = started + 15.0
now = 12.5
remaining = deadline - now
assert remaining == 12.5
assert min(0.1, remaining) == 0.1
```

The deadline is created once per command. Recreating it on each loop iteration would keep extending the allowed runtime. time.monotonic measures elapsed time without depending on clock changes. The polling timeout is short so cancellation can be noticed between waits.

### History ownership map

| Component | Why it exists |
| --- | --- |
| GitService | Owns request generations, active workers and result publication. |
| GitHistoryWorker | Executes one bounded history snapshot outside the GUI. |
| _run | Owns the actual subprocess and its deadline/cancellation cleanup. |
| _git / _git_at | Translate nonzero exits into existing application errors. |
| parse_log / GitSnapshot | Convert successful output into the existing history model. |

The new flag changes only Popen construction. It must not skip communicate, detach ownership or bypass the existing shutdown wait. A hidden child still needs to be reaped.

## LESSON 49.04: Background commands and interactive terminals have different contracts

Status and history commands supply data to the editor and do not need a user-facing console. The editor's terminal is an interactive session managed by PTY/ConPTY. Its input, output, resizing and shell lifetime are owned by that subsystem.

Keep the flag local to these two Git helpers. Do not globally monkey-patch subprocess.Popen or add this option to every process in the application. A file-manager command, Python run, language server and interactive terminal each has its own launch contract.

## Step-by-step implementation


### IMPLEMENTATION STEP 49.01 — REPLACE in `python_editor/git_integration.py`

Add os beside the existing subprocess import.

**BEFORE — original neighboring source:**

```python
import subprocess
from pathlib import Path

from PyQt5.QtCore import QThread, pyqtSignal
```

**Exact OLD block:**

```python
import subprocess
```

**Code to REPLACE WITH:**

```python
import os
import subprocess
```

**AFTER — literal resulting section:**

```python
import os
import subprocess
from pathlib import Path

from PyQt5.QtCore import QThread, pyqtSignal
```

#### Code walkthrough

os.name chooses the Windows branch. No third-party dependency or installation command is needed.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 49.02 — REPLACE in `python_editor/git_integration.py`

Replace GitStatusChecker._git; keep its callers and run parser.

**BEFORE — original neighboring source:**

```python
        self._shutting_down = True
        self.requestInterruption()

    def _git(self, *args, binary=False):
        """Run a git command in repo_path. Returns stdout or None."""
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo_path,
            capture_output=True,
            text=not binary,
            encoding=None if binary else "utf-8",
            errors=None if binary else "replace",
            timeout=5,
        )
        if result.returncode != 0:
            return None
        return result.stdout
    
    def run(self):
```

**Exact OLD block:**

```python
    def _git(self, *args, binary=False):
        """Run a git command in repo_path. Returns stdout or None."""
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo_path,
            capture_output=True,
            text=not binary,
            encoding=None if binary else "utf-8",
            errors=None if binary else "replace",
            timeout=5,
        )
        if result.returncode != 0:
            return None
        return result.stdout
```

**Code to REPLACE WITH:**

```python
    def _git(self, *args, binary=False):
        """Run one quiet background Git command in the selected repository.

        Args:
            *args: Individual Git arguments; no shell parsing is performed.
            binary: Preserve stdout as bytes for NUL-separated status records.

        Returns:
            Captured stdout on exit status zero, otherwise None.

        Windows children use CREATE_NO_WINDOW; other platforms use zero flags.
        The existing five-second timeout and outer worker error handling remain
        in force. This method runs in the status worker, never the GUI thread.
        """
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo_path,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            capture_output=True,
            text=not binary,
            encoding=None if binary else "utf-8",
            errors=None if binary else "replace",
            timeout=5,
        )
        if result.returncode != 0:
            return None
        return result.stdout
```

**AFTER — literal resulting section:**

```python
        self._shutting_down = True
        self.requestInterruption()

    def _git(self, *args, binary=False):
        """Run one quiet background Git command in the selected repository.

        Args:
            *args: Individual Git arguments; no shell parsing is performed.
            binary: Preserve stdout as bytes for NUL-separated status records.

        Returns:
            Captured stdout on exit status zero, otherwise None.

        Windows children use CREATE_NO_WINDOW; other platforms use zero flags.
        The existing five-second timeout and outer worker error handling remain
        in force. This method runs in the status worker, never the GUI thread.
        """
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo_path,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            capture_output=True,
            text=not binary,
            encoding=None if binary else "utf-8",
            errors=None if binary else "replace",
            timeout=5,
        )
        if result.returncode != 0:
            return None
        return result.stdout
    
    def run(self):
```

#### Code walkthrough

creationflags is forwarded by subprocess.run to Popen. The binary/text options and five-second timeout are unchanged. result.stdout still has the caller-selected str/bytes type. The returncode branch still returns None on failure, so the existing worker behavior remains compatible.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 49.03 — REPLACE in `git_implementation/git_service.py`

Add os beside subprocess in the history service module.

**BEFORE — original neighboring source:**

```python
"""Asynchronously retrieve bounded Git history without invoking a shell."""

from pathlib import Path
import subprocess
import time

from PyQt5.QtCore import QObject, QThread, pyqtSignal
```

**Exact OLD block:**

```python
import subprocess
```

**Code to REPLACE WITH:**

```python
import os
import subprocess
```

**AFTER — literal resulting section:**

```python
"""Asynchronously retrieve bounded Git history without invoking a shell."""

from pathlib import Path
import os
import subprocess
import time

from PyQt5.QtCore import QObject, QThread, pyqtSignal
```

#### Code walkthrough

Keep the module docstring first and the existing imports. This module makes its own platform decision at its own launch boundary.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 49.04 — REPLACE in `git_implementation/git_service.py`

Replace GitHistoryWorker._run with the fully documented launch contract.

**BEFORE — original neighboring source:**

```python
        ) as error:
            self.failed.emit(str(error))

    def _run(
        self,
        cwd: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[str]:
        """Run Git with a timeout that remains responsive to cancellation.

        ``subprocess.run()`` cannot observe ``requestInterruption()`` while it
        waits. Short ``communicate()`` timeouts let shutdown terminate a Git
        child before Qt destroys the worker thread.
        """
        command = ["git", *arguments]
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + 15

        while True:
            if self.isInterruptionRequested():
                process.terminate()
                try:
                    process.communicate(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise InterruptedError("Git history refresh was cancelled")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.kill()
                stdout, stderr = process.communicate()
                raise subprocess.TimeoutExpired(
                    command,
                    15,
                    output=stdout,
                    stderr=stderr,
                )

            try:
                stdout, stderr = process.communicate(
                    timeout=min(0.1, remaining)
                )
            except subprocess.TimeoutExpired:
                continue

            return subprocess.CompletedProcess(
                command,
                process.returncode,
                stdout,
                stderr,
            )

    def _git(self, *arguments: str) -> str:
```

**Exact OLD block:**

```python
    def _run(
        self,
        cwd: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[str]:
        """Run Git with a timeout that remains responsive to cancellation.

        ``subprocess.run()`` cannot observe ``requestInterruption()`` while it
        waits. Short ``communicate()`` timeouts let shutdown terminate a Git
        child before Qt destroys the worker thread.
        """
        command = ["git", *arguments]
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + 15

        while True:
            if self.isInterruptionRequested():
                process.terminate()
                try:
                    process.communicate(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise InterruptedError("Git history refresh was cancelled")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.kill()
                stdout, stderr = process.communicate()
                raise subprocess.TimeoutExpired(
                    command,
                    15,
                    output=stdout,
                    stderr=stderr,
                )

            try:
                stdout, stderr = process.communicate(
                    timeout=min(0.1, remaining)
                )
            except subprocess.TimeoutExpired:
                continue

            return subprocess.CompletedProcess(
                command,
                process.returncode,
                stdout,
                stderr,
            )
```

**Code to REPLACE WITH:**

```python
    def _run(
        self,
        cwd: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[str]:
        """Run one quiet Git child while observing interruption and a deadline.

        Args:
            cwd: Repository folder, passed separately from the argument list.
            *arguments: Individual Git command arguments without shell parsing.

        Returns:
            CompletedProcess containing the exit code and decoded output.

        Raises:
            InterruptedError: Worker cancellation was requested.
            subprocess.TimeoutExpired: The fifteen-second command deadline expired.
            OSError: The process could not be started.

        This worker owns and drains the child through communicate(). Short waits
        allow interruption checks; terminate is followed by kill if necessary.
        CREATE_NO_WINDOW affects Windows presentation, not pipes or ownership.
        """
        command = ["git", *arguments]
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + 15

        while True:
            if self.isInterruptionRequested():
                process.terminate()
                try:
                    process.communicate(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise InterruptedError("Git history refresh was cancelled")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.kill()
                stdout, stderr = process.communicate()
                raise subprocess.TimeoutExpired(
                    command,
                    15,
                    output=stdout,
                    stderr=stderr,
                )

            try:
                stdout, stderr = process.communicate(
                    timeout=min(0.1, remaining)
                )
            except subprocess.TimeoutExpired:
                continue

            return subprocess.CompletedProcess(
                command,
                process.returncode,
                stdout,
                stderr,
            )
```

**AFTER — literal resulting section:**

```python
        ) as error:
            self.failed.emit(str(error))

    def _run(
        self,
        cwd: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[str]:
        """Run one quiet Git child while observing interruption and a deadline.

        Args:
            cwd: Repository folder, passed separately from the argument list.
            *arguments: Individual Git command arguments without shell parsing.

        Returns:
            CompletedProcess containing the exit code and decoded output.

        Raises:
            InterruptedError: Worker cancellation was requested.
            subprocess.TimeoutExpired: The fifteen-second command deadline expired.
            OSError: The process could not be started.

        This worker owns and drains the child through communicate(). Short waits
        allow interruption checks; terminate is followed by kill if necessary.
        CREATE_NO_WINDOW affects Windows presentation, not pipes or ownership.
        """
        command = ["git", *arguments]
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + 15

        while True:
            if self.isInterruptionRequested():
                process.terminate()
                try:
                    process.communicate(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise InterruptedError("Git history refresh was cancelled")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.kill()
                stdout, stderr = process.communicate()
                raise subprocess.TimeoutExpired(
                    command,
                    15,
                    output=stdout,
                    stderr=stderr,
                )

            try:
                stdout, stderr = process.communicate(
                    timeout=min(0.1, remaining)
                )
            except subprocess.TimeoutExpired:
                continue

            return subprocess.CompletedProcess(
                command,
                process.returncode,
                stdout,
                stderr,
            )

    def _git(self, *arguments: str) -> str:
```

#### Code walkthrough

The platform option is next to cwd in Popen. All cancellation/deadline branches below remain intact. communicate drains both pipes together, avoiding a separate wait that could leave full pipes blocking the child. CompletedProcess preserves the existing downstream _git_at and run interfaces.

**Verify:** perform this edit exactly once. Finish the chapter before running its integration checks.

### IMPLEMENTATION STEP 49.05 — CREATE `tests/test_git_creation_flags.py`

**BEFORE:** this file does not exist at the inspected baseline. Create it at the exact repository-relative path above. Its parent directory already exists, unless the inventory says to create it.

Create launch-boundary tests against the actual method bodies.

**Code to ADD / AFTER — complete new file:**

```python
"""Exercise actual Git launch methods with subprocess doubles, without native Qt."""
import ast
import subprocess
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]


def load_method(path, class_name, method_name, platform_name, process_api):
    """Compile one inspected production method with injected platform/process APIs."""
    tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == method_name)
    method.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    namespace = {'os': SimpleNamespace(name=platform_name), 'subprocess': process_api,
                 'Path': Path, 'time': time}
    exec(compile(module, str(ROOT / path), 'exec'), namespace)
    return namespace[method_name]


class GitLaunchTests(unittest.TestCase):
    """Validate flags, arguments, binary mode and cancellation at the launch boundary."""

    def status(self, platform_name, binary=False, returncode=0):
        """Run the real status helper against a recording subprocess.run double."""
        output = b' M file.py\0' if binary else 'repository\n'
        run = Mock(return_value=SimpleNamespace(returncode=returncode, stdout=output))
        api = SimpleNamespace(run=run)
        if platform_name == 'nt':
            api.CREATE_NO_WINDOW = 0x08000000
        method = load_method('python_editor/git_integration.py', 'GitStatusChecker', '_git', platform_name, api)
        result = method(SimpleNamespace(repo_path='workspace with spaces'), 'status', '-z', binary=binary)
        return result, run

    def history(self, platform_name, interrupted=False):
        """Run the real history helper against one controllable Popen double."""
        process = Mock()
        process.returncode = 0
        process.communicate.return_value = ('history', '')
        popen = Mock(return_value=process)
        api = SimpleNamespace(Popen=popen, PIPE=subprocess.PIPE,
                              TimeoutExpired=subprocess.TimeoutExpired, CompletedProcess=subprocess.CompletedProcess)
        if platform_name == 'nt':
            api.CREATE_NO_WINDOW = 0x08000000
        method = load_method('git_implementation/git_service.py', 'GitHistoryWorker', '_run', platform_name, api)
        owner = SimpleNamespace(isInterruptionRequested=lambda: interrupted)
        return method, owner, popen, process

    def test_status_windows_flag_and_text_output(self):
        result, run = self.status('nt')
        self.assertEqual(result, 'repository\n')
        self.assertEqual(run.call_args.args[0], ['git', 'status', '-z'])
        self.assertEqual(run.call_args.kwargs['creationflags'], 0x08000000)
        self.assertEqual(run.call_args.kwargs['cwd'], 'workspace with spaces')
        self.assertEqual(run.call_args.kwargs['timeout'], 5)

    def test_status_posix_does_not_access_windows_constant(self):
        result, run = self.status('posix', binary=True)
        self.assertEqual(result, b' M file.py\0')
        self.assertEqual(run.call_args.kwargs['creationflags'], 0)
        self.assertFalse(run.call_args.kwargs['text'])
        self.assertIsNone(run.call_args.kwargs['encoding'])

    def test_status_nonzero_still_returns_none(self):
        result, _ = self.status('nt', returncode=1)
        self.assertIsNone(result)

    def test_history_windows_flag_and_completed_result(self):
        method, owner, popen, process = self.history('nt')
        result = method(owner, Path('workspace with spaces'), 'log', '--max-count=5')
        self.assertEqual(popen.call_args.args[0], ['git', 'log', '--max-count=5'])
        self.assertEqual(popen.call_args.kwargs['creationflags'], 0x08000000)
        self.assertEqual(result.stdout, 'history')
        self.assertEqual(result.returncode, 0)
        self.assertLessEqual(process.communicate.call_args.kwargs['timeout'], 0.1)

    def test_history_posix_flag(self):
        method, owner, popen, _ = self.history('posix')
        method(owner, Path('.'), 'log')
        self.assertEqual(popen.call_args.kwargs['creationflags'], 0)
        self.assertNotIn('shell', popen.call_args.kwargs)

    def test_history_cancellation_still_terminates_child(self):
        method, owner, _, process = self.history('nt', interrupted=True)
        with self.assertRaises(InterruptedError):
            method(owner, Path('.'), 'log')
        process.terminate.assert_called_once_with()
        process.communicate.assert_called_once_with(timeout=1)


if __name__ == '__main__':
    unittest.main()
```


#### Code walkthrough

The AST loader reads the edited source and injects a platform object plus recording subprocess API. On the POSIX branch the double intentionally has no CREATE_NO_WINDOW attribute, proving the conditional does not access it. The history cancellation test checks that termination and output draining remain reachable. This suite verifies call construction and control flow, not actual Windows window visibility.

**Verify:** `python -m py_compile tests/test_git_creation_flags.py` checks syntax. The behavioral suite below exercises the relevant contracts.

## Expected behavior, verification and debugging

Run from the repository root:

```shell
python -m unittest discover -s tests -p test_git_creation_flags.py -v
python -m py_compile python_editor/git_integration.py git_implementation/git_service.py
```

**Performed:** the two import edits and two full-method replacements matched once, resulting Python parsed, and all six launch-boundary tests passed. These tests use real method bodies with process doubles. Windows console visibility and native Git process cancellation were not exercised on this host.

### Windows acceptance sequence

1. Launch the installed editor through its GUI entry point, not only from an already-open console. Open an existing disposable Git repository.
2. Refresh file status and open/refresh the history view repeatedly. Existing status icons and commit rows should update without a temporary console window appearing.
3. Use a repository path containing spaces. The separate cwd argument should continue to work without adding manual quote characters.
4. Close the editor during a history refresh. The existing asynchronous shutdown should allow cancellation and process cleanup; there should be no QThread-destroyed-while-running warning.
5. Open the interactive terminal and type a harmless command. Its PTY/ConPTY behavior should be unchanged because its launch path was not edited.

On Linux/macOS, refresh status and history to confirm the zero-flags branch. A mocked platform test cannot substitute for this native cross-platform check.

### Troubleshooting

| Symptom | Inspect |
| --- | --- |
| Console still flashes only for history | Verify creationflags was added to GitHistoryWorker._run's Popen, not just status. |
| Console still flashes only for status | Verify the option is inside GitStatusChecker._git's subprocess.run call. |
| AttributeError on non-Windows | Ensure the constant is inside the conditional expression, not assigned unconditionally at import time. |
| Unsupported creation flags on POSIX | Check that the false branch returns integer zero. |
| Output parsing changes | Compare binary/text arguments and argument lists; this feature needs no parser changes. |
| Typing remains slow | Profile text-change work, lexer, minimap, folding and diagnostics separately. Hiding a console does not establish a performance improvement. |
| History shutdown waits unexpectedly | Inspect the pre-existing terminate/kill/communicate path and worker ownership, not only window flags. |

## Practice exercises

### Beginner — predict the platform branch

On a fake platform named posix with no CREATE_NO_WINDOW attribute, predict whether the conditional raises. Success means explaining evaluation order.

<details><summary>Hint</summary>Only one branch expression is evaluated.</details>
<details><summary>Solution</summary>It returns zero. The unavailable Windows attribute is never accessed.</details>

### Intermediate — preserve binary status

Inspect the status test with binary=True. Explain why stdout remains bytes and why a console flag should not change encoding or NUL parsing.

<details><summary>Hint</summary>Window creation and pipe decoding are independent subprocess options.</details>
<details><summary>Solution</summary>text=False and encoding=None preserve raw bytes. creationflags changes Windows process presentation. The existing parser continues to split NUL-separated records.</details>

### Challenge — trace cancellation

Walk through _run when interruption is requested before the next communicate wait and the child ignores terminate. Predict the cleanup sequence. Do not create an uncooperative real process for this exercise; use a double.

<details><summary>Hint</summary>The terminate attempt has a separate one-second communicate timeout.</details>
<details><summary>Solution</summary>terminate is called, communicate(timeout=1) raises TimeoutExpired, kill is called, communicate drains the child, then InterruptedError reaches the worker's existing error path. CREATE_NO_WINDOW does not remove ownership or cleanup.</details>

## Knowledge check

Why are output pipes insufficient to specify Windows console creation? Why does history use Popen while status uses run? Where is the total command deadline created? Why should the interactive terminal not inherit this local change?

## Lesson checkpoint

**Taught:** platform-specific child presentation, separate output/cancellation concerns and the existing Git service flow. **Implemented:** complete proposed edits and tests in an isolated copy. **Verified:** six launch-boundary tests, exact anchors and syntax. **Learner practiced:** unconfirmed. **Still pending:** Windows GUI launch and native cross-platform checks.

This completes the requested sequence: Topic 04 quick fixes, Topic 47 transport, Topic 43 type diagnostics, Topic 44 spelling, Topic 48 pending underlines and Topic 49 background Git consoles.

## Sources

- [MyCodeEditor baseline](https://github.com/ConfidentCupcake/MyCodeEditor/tree/ffe96820d26c0598e4d2fc2e04f7d9246605fa09).
- [Python subprocess](https://docs.python.org/3/library/subprocess.html) — creationflags, CREATE_NO_WINDOW, run and Popen.
- [Git status porcelain format](https://git-scm.com/docs/git-status#_porcelain_format).
- [Git log](https://git-scm.com/docs/git-log).
