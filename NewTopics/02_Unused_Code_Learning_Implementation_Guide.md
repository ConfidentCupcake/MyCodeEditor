# CHAPTER 02: Flag unused code, including `_names`

**Prerequisite:** Chapter 01 applied. Starting source is `main` commit `0972546b247e2a24babfa9b603050977fc11e210` plus Chapter 01. This chapter changes diagnostic policy, not Python syntax colouring. The complete solution is at the end so you can first implement the small changes yourself.

**Milestone:** inside a function, `_names = []` is warned about when never read; returning `_names` removes the warning; `_ = value` remains an intentional discard. Existing warning squiggles, margins and the Problems panel display the finding. This meets your request to flag unused names; this version does not recolour them as comments.

## 1. Understanding the problem

Your editor already receives Ruff `F841` unused-local diagnostics and paints warnings. The missing underline on an underscore-prefixed name can be a policy decision rather than a broken painter. Ruff's default dummy-variable expression exempts underscore-prefixed names. Merely making a warning brighter cannot display a diagnostic the engine never emitted.

Basedpyright also reports many unused-code findings as hints under your current standard configuration. Your adapter maps hints to information. This chapter promotes selected unused-code rules to warnings without switching the entire project to strict type checking.

There are three separate layers: detection decides whether a finding exists; severity decides its importance; presentation draws it. Keep these layers distinct when debugging. No lexer or completion change is required.

**Scope matters:** Ruff F841 operates in function scopes. A module-level name can be exported and used elsewhere. In the tested Basedpyright version, a module-level `_names` was not reported even with `reportUnusedVariable = warning`. This guide does not falsely claim all module names, attributes, public APIs or dynamic references can be proven unused. The live regression suite records that boundary explicitly. If you require a whole-program unused-export analysis, that is a separate feature with different evidence requirements.

## 2. Learn the concepts

### LESSON 01 — Write, read and intentional discard

```python
# Illustrative source to inspect, not a replacement for an editor method.
def example():
    _names = ["Alice"]
    return 3
```

The assignment writes a local binding. Nothing reads it. Its leading underscore usually signals intentional non-use, but your desired policy is different: only the exact name `_` should have that meaning.

Now change `return 3` to `return _names`. A semantic inspection should remove the warning because there is a real use. Searching for the string `_names` would be insufficient: the name appears in the assignment, comments might mention it, and another function might have a different variable with the same spelling. Reuse Ruff's scope-aware analysis rather than implementing name counting.

The narrower expression is `^_$`. The caret anchors the start, `_` matches one literal underscore, and `$` anchors the end. `_names` cannot match because it has extra characters. `_` does match. This is a regular-expression policy, not Python code executed in the edited file.

### LESSON 02 — Selection and exemption are separate

`F` is already selected in your project. Adding F841 to the same rule list again would not defeat the dummy-name exemption. You must change the exemption separately.

`ARG` enables unused-argument rules, including ordinary functions and other callable categories. `extend-select` adds that family to the existing list. Replacing `select` with only ARG would accidentally disable other analysis you already use.

Arguments required by a framework or an overridden method may intentionally be unused. Do not automatically delete them. A diagnostic is a request for review, not authorization to change an API. A targeted suppression can be appropriate for externally required signatures. The exact `_` discard remains useful, but Python does not permit giving multiple parameters the same name, so it is not a universal callback-signature solution.

### LESSON 03 — Scope of configuration

There are two legitimate sources of settings: the project and the editor's fallback. Your current Ruff client uses `filesystemFirst`. We preserve that precedence. The chapter updates this repository's `pyproject.toml` and supplies inline fallback settings for projects without their own Ruff configuration.

An existing project's `ruff.toml` can deliberately restore its own underscore exemption. That is not a failed installation: project policy wins. The tests create exactly such a project and confirm the override. To use this policy in another configured project, add `extend-select = ["ARG"]` and `dummy-variable-rgx = "^_$"` to its existing Ruff lint section, preserving its other settings. Do not create a duplicate TOML table.

An alternative is to force editor settings above every project's rules. That would make local diagnostics disagree with teammates' CLI/CI behavior. This implementation keeps the distinction visible rather than silently overriding project intent.

### LESSON 04 — Make severity deliberate

Basedpyright's `diagnosticSeverityOverrides` dictionary maps named rules to levels. The returned dictionary is recreated for each settings request; do not share a mutable nested dictionary that one caller could accidentally modify for everyone.

```python
# Illustrative dictionary shape.
overrides = {"reportUnusedVariable": "warning"}
assert overrides["reportUnusedVariable"] == "warning"
```

Square brackets retrieve the value for a key. The string `warning` configures the language server; it is not the numeric application enum. On the wire, LSP warning severity is 2. Your existing conversion maps that number into `DiagnosticSeverity.WARNING`, and your diagnostic layer paints the warning style.

We also promote unused imports, private functions and private classes. This does not remove those rules' scope restrictions or turn unknown types into known ones. A project `pyrightconfig.json` or `[tool.basedpyright]` can override editor defaults. Follow that project's configuration when it intentionally differs.

### LESSON 05 — Verify the real server, not just a dictionary

An assertion that a Python dictionary contains `"^_$"` only proves the dictionary was built. It does not prove Ruff accepts the initialization setting or applies it to unsaved source. The reference tests start your actual Ruff/TypeClient classes, send `didOpen` for an unsaved file and wait for version-1 diagnostics.

The tests never save the sample source, run `--fix`, or execute the edited program. The language servers analyse text. This separation matters: a code editor should be able to flag mistakes without running potentially broken project code.

The helper waits for a result or an infrastructure error with a deadline. In `finally`, it shuts down the child and pumps Qt until the process has exited. Otherwise a failed assertion could leave a child process alive or destroy an active QProcess.

## 3. Explore documentation

| Reference | Reading task | Apply it here |
|---|---|---|
| [Ruff dummy-variable-rgx](https://docs.astral.sh/ruff/settings/#lint_dummy-variable-rgx) | Compare the default with `^_$` | Explain why `_names` was exempt. |
| [Ruff F841](https://docs.astral.sh/ruff/rules/unused-variable/) | Read its function-scope limitation | Avoid promising global dead-code proof. |
| [Ruff unused arguments](https://docs.astral.sh/ruff/rules/unused-function-argument/) | Distinguish parameters from local assignments | Decide why ARG must be enabled separately. |
| [Ruff editor settings](https://docs.astral.sh/ruff/editors/settings/) | Read inline `configuration` and precedence | Keep project-first behavior. Inline JSON is supported within the repository's declared Ruff range. |
| [Basedpyright server settings](https://docs.basedpyright.com/latest/configuration/language-server-settings/) | Find `diagnosticSeverityOverrides` | Promote selected rules without broad strictness. |
| [Basedpyright rule scopes](https://docs.basedpyright.com/latest/configuration/config-files/) | Read unused variable/function/class descriptions | Understand exemptions and project overrides. |

## 4. Plan your implementation

| Operation | File | Responsibility |
|---|---|---|
| REPLACE configuration entries | `pyproject.toml` | This project's lint policy |
| INSERT fallback configuration | `ruff_implementation/ruff_lsp_client.py` | Unconfigured projects in the editor |
| INSERT severity overrides | `ruff_implementation/type_protocol.py` | Default unused-code importance |
| CREATE | `tests/test_unused_policy.py` | Real server, scope and precedence checks |
| KEEP | Ruff view, generic diagnostic layer, lexer, completion | They already display warning diagnostics; do not paint fake findings. |

Configuration is consumed on server startup. This client does not implement Ruff's dynamic configuration watching, so use the Chapter 01 restart action or restart the application after changing policy. A separate command-line checker will read project configuration; it does not automatically inherit your editor-only defaults.

## 5. Write it yourself

1. Find the existing `[tool.ruff.lint]` table. Preserve its selected families and E501 exception. Add ARG and the narrow discard expression.
2. Find the Ruff initialize settings. Add inline lint configuration next to `configurationPreference`, retaining filesystem-first precedence. Do not put it in a VS Code settings file—MyCodeEditor does not read that file for this feature.
3. Extend `settings_for()` with a fresh severity dictionary. Preserve interpreter selection, standard mode and the existing open-file setting.
4. Restart through the health panel. Inspect a function with an unused `_names`, then use that variable and observe the warning disappear.
5. Write server tests for an unused name, a used name, an intentional `_`, an unused argument and a project override. Add an explicit test showing the module-scope limitation rather than pretending every scope behaves identically.

## 6. Exercises and verification

### Beginner — Predict the discard policy

**Task:** classify `_`, `_names`, `names_`, and `__cache` against `^_$`. **Success:** only `_` matches. Remember that matching is not the same as being unused.

<details><summary>Hint</summary>Both anchors require the entire identifier to match.</details>
<details><summary>Solution</summary>Only `_` is an intentional discard under this expression. Whether the other names are reported also depends on scope, actual use, selected rules and suppressions.</details>

### Intermediate — Demonstrate project precedence

**Task:** in a disposable temporary project, configure `dummy-variable-rgx = "^_.*$"`, then send the unused `_names` function to the server. **Success:** F841 is absent despite the editor fallback.

<details><summary>Hint</summary>The fallback does not override an existing project file under filesystemFirst.</details>
<details><summary>Solution</summary>The reference `test_explicit_project_dummy_policy_wins` writes a temporary `ruff.toml`, sends unsaved source and asserts F841 is absent. It does not modify your repository configuration.</details>

### Challenge — Keep live findings fresh

**Task:** expand a server test to send version 2 where the formerly unused name is returned. **Constraint:** accept only the publication for version 2. **Success:** the second snapshot has no unused-variable finding, and the edited source was never saved or fixed.

<details><summary>Hint</summary>Record the version argument of `diagnostics_published`; a version-1 reply is not evidence about version 2.</details>
<details><summary>Solution</summary>After receiving the initial result, clear your result list, connect a filter for `v == 2`, call `change_document(uri, updated_source, 2)`, wait with a deadline and assert no F841 in the accepted snapshot. Keep shutdown in `finally`.</details>

**Knowledge check:** Why is adding F841 again insufficient? Why does a warning-level override not remove a rule's exemptions? Why is a dictionary assertion weaker than a real-server test? Why should a project override be tested rather than forbidden?

```powershell
python -m pip install -e ".[test]"
python -m pytest tests/test_unused_policy.py -q
python -m pytest tests -q
```

The tests require Ruff and Basedpyright in the Python running pytest, just as your selected interpreter needs those tools at runtime. The repository dependency declaration supplies them. A missing tool must be an explicit test failure, not a silent skip that claims analysis worked.

**Executed:** the cumulative suite passes **109 tests** in Linux/offscreen validation, including seven new tests. Live probes used Ruff 0.17.6 and Basedpyright 1.40.2. The first attempted module-private-name assertion failed; inspecting the real result established the exemption, so the final tests and this guide explicitly describe that limitation. No source code was executed, saved or auto-fixed by these probes.

**Manual check on Windows:** restart services; create a function containing `_names = []` and `return 1`; wait for the warning; change the return to `_names`; confirm removal. Try `_ = 1` and an unused parameter. Check both editor underlines and Problems. If results differ, inspect the selected interpreter, health panel and nearest project config before changing painter code.

**Presentation:** warnings use your existing warning underline and marker. Grey text would need an independent indicator that overrides foreground drawing without rewriting lexer styles; it is not necessary for this flagged-name implementation. Ruff and Basedpyright may report overlapping unused findings. This chapter preserves provider identities and does not introduce speculative message-based deduplication.

**Checkpoint:** detection and severity policy implemented/tested in the validation copy; learner exercises and Windows acceptance pending. Next: a separate identifier-spelling inspection with explicit project vocabulary.

## 7. Complete reference implementation

Apply these steps after Chapter 01. The new test file is supplied in full. No lexer rebuild is required.

### IMPLEMENTATION STEP 02.01: REPLACE in `pyproject.toml`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `pyproject.toml`. **Why and connection:** Enable unused-argument rules and reserve only a bare underscore as an intentional discard. `_names` is no longer exempt from Ruff unused-local checks.

**Existing neighboring code (BEFORE):**

```toml

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "C4", "RUF"]
ignore = ["E501"]
fixable = ["ALL"]
```

**Exact OLD block:**

```toml
select = ["E", "F", "I", "UP", "B", "SIM", "C4", "RUF"]
ignore = ["E501"]
```

**Code to REPLACE WITH:**

```toml
select = ["E", "F", "I", "UP", "B", "SIM", "C4", "RUF"]
extend-select = ["ARG"]
dummy-variable-rgx = "^_$"
ignore = ["E501"]
```

**Result with neighboring code (AFTER):**

```toml

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "C4", "RUF"]
extend-select = ["ARG"]
dummy-variable-rgx = "^_$"
ignore = ["E501"]
fixable = ["ALL"]
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 02.02: REPLACE in `ruff_implementation/ruff_lsp_client.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/ruff_lsp_client.py`. **Why and connection:** Supply defaults for projects without their own Ruff configuration; explicit filesystem configuration remains authoritative.

**Existing neighboring code (BEFORE):**

```python
            "initializationOptions": {
                "settings": {
                    "configurationPreference": "filesystemFirst",
                    # Explicitly retain real-time parser/syntax diagnostics.
                    "showSyntaxErrors": True,
```

**Exact OLD block:**

```python
                    "configurationPreference": "filesystemFirst",
                    # Explicitly retain real-time parser/syntax diagnostics.
```

**Code to REPLACE WITH:**

```python
                    "configurationPreference": "filesystemFirst",
                    "configuration": {
                        "lint": {"extend-select": ["ARG"], "dummy-variable-rgx": "^_$"},
                    },
                    # Explicitly retain real-time parser/syntax diagnostics.
```

**Result with neighboring code (AFTER):**

```python
            "initializationOptions": {
                "settings": {
                    "configurationPreference": "filesystemFirst",
                    "configuration": {
                        "lint": {"extend-select": ["ARG"], "dummy-variable-rgx": "^_$"},
                    },
                    # Explicitly retain real-time parser/syntax diagnostics.
                    "showSyntaxErrors": True,
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 02.03: REPLACE in `ruff_implementation/type_protocol.py`

**Operation:** REPLACE the exact OLD block below, inside the displayed context. **File:** `ruff_implementation/type_protocol.py`. **Why and connection:** Promote unused-code hints to warnings without making unrelated type rules strict. Project configuration can still override these defaults.

**Existing neighboring code (BEFORE):**

```python
            "analysis": {
                "diagnosticMode": "openFilesOnly",
                "typeCheckingMode": "standard",
                "autoSearchPaths": True,
                "useLibraryCodeForTypes": True,
```

**Exact OLD block:**

```python
                "typeCheckingMode": "standard",
                "autoSearchPaths": True,
```

**Code to REPLACE WITH:**

```python
                "typeCheckingMode": "standard",
                "diagnosticSeverityOverrides": {
                    "reportUnusedImport": "warning",
                    "reportUnusedVariable": "warning",
                    "reportUnusedFunction": "warning",
                    "reportUnusedClass": "warning",
                },
                "autoSearchPaths": True,
```

**Result with neighboring code (AFTER):**

```python
            "analysis": {
                "diagnosticMode": "openFilesOnly",
                "typeCheckingMode": "standard",
                "diagnosticSeverityOverrides": {
                    "reportUnusedImport": "warning",
                    "reportUnusedVariable": "warning",
                    "reportUnusedFunction": "warning",
                    "reportUnusedClass": "warning",
                },
                "autoSearchPaths": True,
                "useLibraryCodeForTypes": True,
```

**Verify:** compare indentation and ensure the old block occurs once before replacing. Continue in order, then run Section 6. Other surrounding code remains unchanged.

### IMPLEMENTATION STEP 02.04: CREATE `tests/test_unused_policy.py`

**Where:** new test module under `tests/`. **BEFORE:** file does not exist. **Why:** protect the behavior introduced in this chapter. **Code to ADD / complete AFTER:**

```python
"""Exercise the configured Ruff server on unsaved text, without auto-fixing it."""
import sys
from pathlib import Path

from PyQt5.QtCore import QProcess
from ruff_implementation.ruff_lsp_client import RuffLspClient
from ruff_implementation.type_client import TypeClient
from ruff_implementation.type_protocol import settings_for


def collect(qtbot, cls, root, source):
    client = cls(sys.executable, root)
    uri = (root / 'unused_probe.py').as_uri()
    results, errors = [], []
    client.server_error.connect(errors.append)
    client.diagnostics_published.connect(
        lambda u, rows, v: results.append(rows) if u == uri and v == 1 else None)
    client.server_ready.connect(lambda: client.open_document(uri, source, 1))
    client.start()
    try:
        qtbot.waitUntil(lambda: bool(results or errors), timeout=20_000)
        assert not errors, errors
        return results[-1]
    finally:
        client.shutdown()
        qtbot.waitUntil(lambda: client.process.state() == QProcess.NotRunning, timeout=5_000)


def test_named_underscore_local_is_reported_but_bare_discard_is_not(qtbot, tmp_path):
    source = 'def work():\n    _names = []\n    _ = 1\n    return 2\n'
    rows = collect(qtbot, RuffLspClient, tmp_path, source)
    unused = [r for r in rows if r.get('code') == 'F841']
    assert len(unused) == 1
    assert '_names' in unused[0]['message']
    assert not (tmp_path / 'unused_probe.py').exists()


def test_used_named_underscore_local_is_not_reported(qtbot, tmp_path):
    rows = collect(qtbot, RuffLspClient, tmp_path,
                   'def work():\n    _names = []\n    return _names\n')
    assert not any(r.get('code') == 'F841' for r in rows)


def test_unused_argument_enabled_in_fallback(qtbot, tmp_path):
    rows = collect(qtbot, RuffLspClient, tmp_path, 'def work(value):\n    return 1\n')
    assert any(r.get('code') == 'ARG001' for r in rows)


def test_explicit_project_dummy_policy_wins(qtbot, tmp_path):
    (tmp_path / 'ruff.toml').write_text('[lint]\nselect = ["F"]\ndummy-variable-rgx = "^_.*$"\n')
    rows = collect(qtbot, RuffLspClient, tmp_path,
                   'def work():\n    _names = []\n    return 2\n')
    assert not any(r.get('code') == 'F841' for r in rows)


def test_unused_local_is_a_basedpyright_warning(qtbot, tmp_path):
    rows = collect(qtbot, TypeClient, tmp_path, 'def work():\n    names: list[str] = []\n    return 1\n')
    assert any(r.get('code') == 'reportUnusedVariable' and r.get('severity') == 2 for r in rows)


def test_module_underscore_exemption_is_not_claimed_as_detected(qtbot, tmp_path):
    rows = collect(qtbot, TypeClient, tmp_path, '_names: list[str] = []\n')
    assert not any(r.get('code') == 'reportUnusedVariable' for r in rows)


def test_configuration_is_fresh_for_each_request():
    settings = settings_for('python')
    settings['basedpyright']['analysis']['diagnosticSeverityOverrides'].clear()
    assert settings_for('python')['basedpyright']['analysis']['diagnosticSeverityOverrides']['reportUnusedVariable'] == 'warning'
```

**Verify:** run the exact pytest commands from Section 6; keep all existing tests.
