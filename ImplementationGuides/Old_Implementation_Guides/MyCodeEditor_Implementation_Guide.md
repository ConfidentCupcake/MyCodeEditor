# MyCodeEditor — repository review and implementation guide

Reviewed 18 November 2026 using the **Learning, Coding & Implementing** workflow requested by the user.

Repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor). Baseline: `main` at **`c62a33fd993e2bfe0cb98260042bcaa32644a59d`**. All anchors and findings refer to this immutable commit, not a moving branch.

The highest-priority issues are the missing package in wheel discovery, broken fold calculations, incorrect snippet ranges, and failed document/UI callback paths. Fix these before performance tuning. This guide provides **36 exact edit steps across 13 existing files**, plus one complete regression-test file. The accompanying patch is proposed work: it was applied and tested in an isolated copy, **not committed or pushed to your repository**.

## How to use this guide

Read the review and connection map, then work through Chapters 01–06 in order. Each chapter has one complete lesson. The chapter numbering belongs to this review supplement; it does not renumber the repository's existing Topic 01–63 material. Those guides describe intentions at earlier stages; the pinned executable source governs every edit here.

Apply the individual steps for learning, or apply the accompanying patch once. Do not do both. If an anchor differs in your checkout, stop and reconcile the commit before pasting. The guide includes full replacement code and resulting context, so the patch is optional.

## Review scope and evidence

The repository tree contains **277 tracked files**, including **70 Python files, one Cython source, generated C/Qt resources, 12 historical guides, six theme JSON files, 162 PNGs and 21 SVGs**. All tracked files were retrieved at the same commit. Python source and runtime connections were reviewed; assets were structurally checked. Historical documents were inventoried and scanned for structure/source references, not executed as implementations. Generated C was reviewed for provenance and integration, not audited line by line as independently authored C.

`file_inventory.csv` records every tracked path, role, evidence, incoming/outgoing file links, disposition and pinned source URL. `file_connections.csv` records static Python imports, signal connections, literal file references and selected dynamic/build relationships. It does **not** claim to discover every possible reflective lookup, generated resource use or runtime signal path. Entries labelled sprite family describe family-level loading, not proof that every frame appears in an animation.

No runtime defect found in a file is not a correctness certificate. Full GUI, worker shutdown, platform PTY, wheel-installation and native-extension tests were not run: this environment lacks PyQt5/QScintilla, pytest and Cython. No user files were renamed, deleted or saved by the application.

### Verification actually completed

| Check | Baseline | Proposed isolated copy |
|---|---|---|
| Existing snippet unit tests | 5 run, 2 fail | 5 pass |
| New folding/package/token regression suite | Not part of baseline | 8 pass |
| Python syntax compilation | Source parsed during review | 71 files pass, including new test |
| PNG structure / chunk CRC / decompression | 162 pass | Assets unchanged |
| SVG XML | 21 parse | Assets unchanged |
| Six theme JSON files | Parse and style-key consistency checked | Theme JSON unchanged |
| GUI / full pytest / built wheel / Cython | Not run | Pending |

The token regression test extracts the actual methods' AST into a minimal harness, avoiding Qt imports. It tests the algorithm, not QObject ownership or widget rendering. The packaging test verifies discovery patterns; it is not a built-wheel test. Exact command output is in `verification.txt`.

## File connections that control behavior

```mermaid
flowchart TD
    A["main.py: application and documents"] --> B["MultiTabView: groups and views"]
    B --> C["PythonEditor"]
    B --> D["MarkdownEditor"]
    C --> E["Shared lexer theme base"]
    D --> E
    C --> F["Jedi and Ruff services"]
    C --> G["Folding and snippets"]
    D --> G
    A --> H["Disk watches and document state"]
    H --> B
```

| Flow | Files and contracts | Review implication |
|---|---|---|
| Startup / release | `pyproject.toml` → `main:main` → editor packages; `markdown_python_editor/__init__.py` supplies version | Source imports can work while packaged installation fails (F01). Most package directories are namespace packages without `__init__.py`; don't invent missing initializer requirements. |
| Shared document | `main.py` → `document_state.py` + `multi_tab_view.py` → two views of one QScintilla document | Disk identity, dirty state, BOM and encoding belong to the document. Visual selection and caret belong to a view (F09, F27). |
| Disk change | `file_watch_service.py` → MainWindow disk read/comparison → shared document reload → `_clean_document(owner)` | Updating text without updating baseline causes repeated conflict/reload behavior (F09, F11). |
| File tree move | `file_manager.py` rename callback → `main.py:on_file_rename` → view paths and watchers | Drop moves omit the callback used by ordinary rename (F17). |
| Intelligence | `pythoneditor.py` → completion, hover, signature, definition, references workers → `jedi_guard.py` → UI result consumers | Generation IDs and absence sentinels must agree across worker and UI lifetimes (F06, F07, F30). |
| Ruff | `main.py` workspace/client ownership → `ruff_lsp_client.py` process and JSON-RPC → per-editor controller → diagnostics manager/view/problems panel | Workspace reset must use the actual panel and invalidate old results (F08). Test restart and shutdown as a unit. |
| Folding | Both editors → `folding_controller.py` → `fold_model.py` → Scintilla fold flags | Pure models are testable without Qt; publishing and user expand/collapse still need GUI checks (F02–F04). |
| Snippets | Catalog → parser character spans → controller UTF-8 positions → editor key handler | Correct ranges and the correct controller attribute are both required (F05). |
| Styling | Selected theme / user override → NeutronLexer → Python or Markdown lexer → editor-wide style reapplication | Keep style IDs separate from Scintilla's predefined IDs; apply explicit overrides last (F13–F14, F19). |
| Native styling | `.pyx` → `python_editor/setup.py` → `lexer_fast` import, otherwise pure fallback | Generated C is not the source of truth. Native availability and algorithm parity are separate release contracts (F21–F22). |
| Run / terminal | PythonRunner QProcess → console; separate PTY → pyte → terminal widget | Process-output chunks are not Unicode character boundaries; terminal rendering is a different pipeline (F24, F26). |
| Git history | Git service → history data/lane model → commit graph → MainWindow comparison/draft paths | Comparison failures break several features, not just a standalone dialog (F12). |
| Preview | Markdown text change → debounce → sanitized renderer → web view | Preserve sanitizer behavior while optimizing repeated scheduling. Full existing release tests cover this but could not run here. |
| Assets | Active asset resolver + icon provider / sprite loaders; `.qrc` → `resources_rc.py`; package-data globs → wheel | Keep packaged paths and user-editable theme overrides separate. Unused alternate resolver is a maintenance issue, not the active path. |

The CSV connection list includes individual signal expressions and source line numbers so each callback can be followed without guessing from filenames. Static import edges include both production and test/tool callers; an incoming edge is not proof that a module is used at application startup.

## Prioritized findings

Severity reflects user impact, not a security rating. “Source-confirmed” means the mismatch is visible in the inspected code; it does not imply a Qt reproduction was run. Deferred items are diagnosed follow-up work, not silently included in the patch.

| ID | Priority | Location | Problem and trigger | Evidence | Action |
|---|---|---|---|---|---|

| F01 | High | pyproject.toml:45; scripts/verify_wheel.py | Installed package can omit code_intelligence because discovery spells it code_inteligence. Source-tree runs conceal it. | Source-confirmed; pattern regression test; wheel build pending | Ch. 01 |
| F02 | High | code_intelligence/fold_model.py:28–86 | Space indentation never counts; Python returns inside its first loop iteration; multiline tokens can index an unfinished result. | Pure regression tests | Ch. 02 |
| F03 | High | code_intelligence/fold_model.py:91 | heading_stack is int rather than a list; Markdown fold calculation raises TypeError. | Direct reproduction and regression test | Ch. 02 |
| F04 | Medium | code_intelligence/fold_model.py:12; folding_controller.py:64 | async/finally spellings and foldLine casing break header recognition and expand/collapse. Digest cached before success prevents retry. | Model tests; Qt action pending | Ch. 02 |
| F05 | High | code_intelligence/snippet_parser.py:42; markdown_editor/markdowneditor.py:101 | Defaults omitted from range lengths; Markdown navigation accesses nonexistent self.snippet. | Existing suite has 2 failures; parser fix passes; key events pending | Ch. 02 |
| F06 | High | code_intelligence/references_finder.py:84 | False survives the None sentinel check and reaches pending request tuple unpacking. | Source-confirmed lifecycle mismatch | Ch. 03 |
| F07 | Medium | python_editor/pythoneditor.py:277 | Hover timer guard runs for non-Python/shutting-down state instead of normal Python state. | Source-confirmed guard inversion | Ch. 03 |
| F08 | High | main.py:939,2315 | Workspace/interpreter changes and Copy Path refer to nonexistent attributes/methods. | Definitions and call sites cross-checked | Ch. 03 |
| F09 | High | main.py:3862 | External reload calls _clean_document without owner; text may change before metadata/clean-state update fails. | Signature/caller cross-check | Ch. 03 |
| F10 | Medium | main.py:3417 | Session writes sesssion but restore reads session; recent state fails to restore. | Read/write keys cross-checked | Ch. 03; legacy migration pending |
| F11 | Medium | code_intelligence/file_watch_service.py:55 | str(p.parents) is not a watched directory path; retain unnecessarily removes parent watches. | Source-confirmed | Ch. 03 |
| F12 | High | side_bar_widgets/comparison_dialog.py:41,48,60 | Bad reject and findBlock method names stop dialogs; scroll formula maps most positions close to zero. | Source-confirmed; proportional arithmetic checked | Ch. 03 |
| F13 | Medium | markdown_editor/markdowncustomlexer.py:72–76; both editors brace setup | Markdown uses reserved Scintilla styles 32–35; unmatched brace foreground is written twice and first color lacks #; lexer swaps need palette reapplied. | Source plus official style definitions; visual verification pending | Ch. 04 |
| F14 | Medium | python_editor/custompythonlexer.py:986 | Explicit paper color loses to per-style paper-color in theme JSON. | Precedence traced through settings and lexer | Ch. 04 |
| F15 | Medium | python_editor/custompythonlexer.py:1070–1083 | Repeated token_list.pop(0) shifts remaining tokens, producing quadratic traversal cost. | Algorithmic analysis; behavior regression test; no measured UI speedup claimed | Ch. 05 |
| F16 | Medium | main.py:2733–2734 | Save conflict detection reads the same file twice; compared digest and displayed bytes can come from different snapshots. | Source-confirmed; SHA-256 matches existing disk_digest | Ch. 05; save race remains |
| F17 | High | side_bar_widgets/file_manager.py:364–445 → main.py:on_file_rename | Drop moves do not notify open documents through on_file_rename. Open buffers may retain old paths and recreate moved sources on save. | Source-confirmed missing integration path; destructive fixture testing pending | Deferred D01 |
| F18 | High | side_bar_widgets/file_manager.py:dropEvent | Two sources with equal basenames pass preflight when destination is initially absent; batch destination collisions are not rejected. Partial copytree failure leaves an unrecorded destination outside completed rollback. | Source-confirmed missing validation/cleanup; platform overwrite behavior varies | Deferred D01 |
| F19 | Medium | main.py:open_settings and _write_theme_editor | Changing theme and font together writes font into the previously active theme before the new selection is saved. Directory creation/copy happen outside the error handler. | State-flow cross-check | Deferred D02 |
| F20 | Medium | main.py:_apply_editor_settings | Repeated settings applications create parented lexer objects; old QObject children can remain until editor destruction. API objects also change with lexer. | Lifecycle risk; object-count measurement needed | Deferred D02 |
| F21 | Medium | python_editor/custompythonlexer.py:179,478; lexer_fast.pyx:256,614 | While inside triple strings, either quote type can terminate the string; closing must match the opening delimiter. Single-line state reconstruction also needs newline parity. | Source-confirmed delimiter omission; native/fallback parity tests pending | Deferred D03 |
| F22 | Medium | python_editor/custompythonlexer.py optional import; python_editor/setup.py; pyproject.toml | Optional native extension is built separately and imported as top-level lexer_fast; root wheel config has no extension integration. Do not assume a release uses Cython acceleration. | Build/import wiring review; platform builds pending | Deferred D03 |
| F23 | Medium | main.py:_connect_editor and _on_editor_text_changed | Both signal paths update word count and restart Markdown preview debounce. Shared views can multiply work further. | Source-confirmed duplicate scheduling | Deferred D04 |
| F24 | Medium | con_term/terminal_widget.py:_feed_text; con_term/console_widget.py | Terminal output causes full history reconstruction; selection and responsiveness need load testing. Console output retention is unbounded. | Source cost model; no benchmark yet | Deferred D04 |
| F25 | Medium | main.py:2399–2400 and edit shortcuts; fuzzy_searcher.py supplies matches | Application-wide edit commands can act on editor while another input owns focus. Search selection followed by setCursorPosition can collapse the selected match. | Focus/selection integration risks; Qt fixtures pending | Deferred D05 |
| F26 | Medium | python_editor/python_runner.py:156,160 | Independent UTF-8 decoding of process chunks can replace a multibyte character split across readyRead events. | Source-confirmed streaming boundary risk | Deferred D05 |
| F27 | Medium | main.py document encoding/EOL actions and shared views | Per-view encoding/BOM/EOL preferences need a single document-owned source when two views share text. Otherwise a save through a sibling may use stale metadata. | Ownership risk; split-view integration tests needed | Deferred D06 |
| F28 | Low | cozy/power_mode.py; markdowneditor_assets/icon_provider.py | Repeated shake captures an already shifted window origin; stopping glow may leave alpha set. Icon cache has stacked cache decorators. | Source review; effect replay pending | Deferred D07 |
| F29 | Low | cozy/multi_tab_view.py; markdowneditor_assets/paths.py; title_bar.py | Duplicate tab code and unused alternate helpers create maintenance ambiguity. Duplicate tab file matches active source byte-for-byte. | Import graph plus duplicate comparison | Deferred D07 |
| F30 | Medium | code_intelligence/documentation_popup.py; hover_helper.py integration | Popup-wide mouse dismissal and stale documentation requests need tests for copying text, dragging the scrollbar and editing while a request runs. | UI/lifecycle risks, not runtime-confirmed defects here | Deferred D05 |

## CHAPTER 01: Make release contents match runtime imports

Prerequisites: Python 3.11+, a disposable checkout at the pinned commit, and completion of earlier chapters. GUI verification additionally requires the declared Qt dependencies.

Objectives: understand the contract, apply the exact edits, and separate pure checks from integration checks.

Acceptance milestone: A built wheel contains the core package and launches from outside the source checkout.

### LESSON 01: Package discovery is a contract

A source checkout places local folders on Python's import path. A wheel contains only files selected by the build configuration. A misspelled selector can therefore pass development checks and fail for users.

```python
from fnmatch import fnmatchcase
assert fnmatchcase("code_intelligence", "code_intelligence*")
assert not fnmatchcase("code_intelligence", "code_inteligence*")
```

`fnmatchcase` returns a boolean. The star accepts suffixes; it cannot repair a spelling mismatch. We keep namespace discovery and correct its selector. An explicit package list is an alternative, but requires maintenance whenever a package is added.

### Code walkthrough

The example introduces the same invariant used below. Each edit states its exact symbol and why the old value/control flow violates that invariant. No example execution is claimed unless recorded in verification.txt.

### Step-by-step implementation

Implementation inventory, in edit order: `pyproject.toml`, `scripts/verify_wheel.py`. All other files are KEEP for this chapter. No imports or helper definitions are implied beyond the explicit edits below.

#### Step 01 — REPLACE `pyproject.toml`

Target: `module`; line approximately 45 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```toml
where = ["."]
include = [
    "code_inteligence*",
    "code_settings*",
```

**OLD — exact block to replace**

```toml
    "code_inteligence*",
```

**CODE TO REPLACE — complete replacement**

```toml
    "code_intelligence*",
```

**AFTER — literal combined source**

```toml
where = ["."]
include = [
    "code_intelligence*",
    "code_settings*",
```

**WHY AND VERIFY:** The wheel discovery pattern must match the package imported by main.py. Running from a source checkout hides this release failure. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 02 — REPLACE `pyproject.toml`

Target: `module`; line approximately 88 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```toml
combine-as-imports = true
known-first-party = [
    "code_inteligence",
    "code_settings",
```

**OLD — exact block to replace**

```toml
    "code_inteligence",
```

**CODE TO REPLACE — complete replacement**

```toml
    "code_intelligence",
```

**AFTER — literal combined source**

```toml
combine-as-imports = true
known-first-party = [
    "code_intelligence",
    "code_settings",
```

**WHY AND VERIFY:** Keep the lint first-party list consistent; this entry itself does not control packaging. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 03 — REPLACE `scripts/verify_wheel.py`

Target: `module`; line approximately 20 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    "markdowneditor_assets/themes/theme.json",
}
REQUIRED_RUNTIME_MODULES = {
    "git_implementation/git_service.py",
```

**OLD — exact block to replace**

```python
REQUIRED_RUNTIME_MODULES = {
```

**CODE TO REPLACE — complete replacement**

```python
REQUIRED_RUNTIME_MODULES = {
    "code_intelligence/fold_model.py",
    "code_intelligence/folding_controller.py",
    "code_intelligence/multi_tab_view.py",
    "code_intelligence/snippet_parser.py",
```

**AFTER — literal combined source**

```python
    "markdowneditor_assets/themes/theme.json",
}
REQUIRED_RUNTIME_MODULES = {
    "code_intelligence/fold_model.py",
    "code_intelligence/folding_controller.py",
    "code_intelligence/multi_tab_view.py",
    "code_intelligence/snippet_parser.py",
    "git_implementation/git_service.py",
```

**WHY AND VERIFY:** Make the existing release verifier detect omission of the core namespace package. A clean installed-wheel smoke test is still required. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

### Expected behavior and debugging

From the repository root:

```bash
python -m compileall -q scripts
python -m build
python -c "from pathlib import Path; from scripts.verify_wheel import verify_wheel; [verify_wheel(p) for p in Path('dist').glob('*.whl')]"
```

Packaging selector is covered by the new test. Wheel build, archive verifier and clean launch remain pending. After Chapter 06 creates the test file, run its suite too. For Chapter 01, install the declared test extras/build tool first; an empty dist directory must not be interpreted as a passed archive check. Confirm a wheel was produced. Any traceback, missing package, reversed scroll mapping or unchanged field selection fails the milestone.

### Practice exercises

- **Beginner:** Explain why running main.py from the checkout misses this defect. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Intermediate:** Add a test that a deliberately misspelled selector excludes the namespace, without changing production config. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Challenge:** Build a wheel in a disposable environment, install it into a second environment and launch from a directory outside the repository. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

### Knowledge check

Explain the contract repaired in this chapter. Predict one failure if only the caller or only the producer is updated. Which check requires a running Qt event loop, and which can run without Qt?

### Lesson checkpoint

- **Taught:** the concept and its project connection.
- **Implemented:** exact edits applied only in the isolated review copy.
- **Verified:** Packaging selector is covered by the new test. Wheel build, archive verifier and clean launch remain pending.
- **Learner practiced:** not confirmed.
- **Still pending:** desktop acceptance and any deferred findings; apply to your own branch only after matching the source anchors.

Chapter integration exercise: reproduce the listed trigger, apply all chapter edits, and repeat it. Acceptance requires both the automated checks and the relevant desktop rows in Chapter 06. The next chapter builds on these contracts.

## CHAPTER 02: Repair pure models and editor integration

Prerequisites: Python 3.11+, a disposable checkout at the pinned commit, and completion of earlier chapters. GUI verification additionally requires the declared Qt dependencies.

Objectives: understand the contract, apply the exact edits, and separate pure checks from integration checks.

Acceptance milestone: Every logical source line has a fold record; Markdown does not crash; snippet fields select their full defaults.

### LESSON 01: Build data before consuming it

Folding first constructs one record per line; only then can a multiline token safely index those records. A snippet placeholder is a half-open interval: start is included, end is excluded.

```python
text = "é name"
start = 2
end = start + len("name")
assert text[start:end] == "name"
assert len(text[:start].encode("utf-8")) == 3
```

Python string indices count Unicode characters. QScintilla positions count UTF-8 bytes. Keep the parser's character contract and let the existing controller perform the conversion. Computing byte ranges inside the parser is an alternative only if every consumer changes with it; that is unnecessary here. Folding remains a tolerant indentation heuristic because the user frequently edits invalid Python. A full AST alone would reject those intermediate states.

### Code walkthrough

The example introduces the same invariant used below. Each edit states its exact symbol and why the old value/control flow violates that invariant. No example execution is claimed unless recorded in verification.txt.

### Step-by-step implementation

Implementation inventory, in edit order: `code_intelligence/fold_model.py`, `code_intelligence/folding_controller.py`, `code_intelligence/snippet_parser.py`, `markdown_editor/markdowneditor.py`. All other files are KEEP for this chapter. No imports or helper definitions are implied beyond the explicit edits below.

#### Step 04 — REPLACE `code_intelligence/fold_model.py`

Target: `module`; line approximately 12 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
_PYTHON_HEADER = re.compile(
    r"^(?:anync\s+def|def|class|if|elif|else|for|while|try|except|fianlly|with|match|case)\b.*:\s*(?:#.*)?$"
)
```

**OLD — exact block to replace**

```python
anync\s+def|def|class|if|elif|else|for|while|try|except|fianlly|with|match|case
```

**CODE TO REPLACE — complete replacement**

```python
async\s+(?:def|for|with)|def|class|if|elif|else|for|while|try|except|finally|with|match|case
```

**AFTER — literal combined source**

```python
_PYTHON_HEADER = re.compile(
    r"^(?:async\s+(?:def|for|with)|def|class|if|elif|else|for|while|try|except|finally|with|match|case)\b.*:\s*(?:#.*)?$"
)
```

**WHY AND VERIFY:** Recognize real Python compound statement spellings; this remains a resilient indentation heuristic, not a complete parser. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 05 — REPLACE `code_intelligence/fold_model.py`

Target: `_indent_columns`; line approximately 32 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    width: int = 0
    for character in line:
        if character == "":
            width += 1
```

**OLD — exact block to replace**

```python
        if character == "":
```

**CODE TO REPLACE — complete replacement**

```python
        if character == " ":
```

**AFTER — literal combined source**

```python
    width: int = 0
    for character in line:
        if character == " ":
            width += 1
```

**WHY AND VERIFY:** Leading spaces must contribute to indentation; an iterated character is never the empty string. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 06 — REPLACE `code_intelligence/fold_model.py`

Target: `python_fold_lines`; line approximately 40 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    return width

def python_fold_lines(text: str) -> list[FoldLine]:
    """Infer resilient indentation folds without requiring valid Python syntax."""
    lines = text.splitlines() or [""]
    significant = [index for index, line in enumerate(lines) if line.strip()]
    next_significant = {
        current: following for current, following in zip(significant, significant[1:])
    }
    indents = [_indent_columns(line) for line in lines]
    indentation_stack = [0]
    result: list[FoldLine] = []

    for index, line in enumerate(lines):
        if line.strip():
            indent = indents[index]
            while len(indentation_stack) > 1 and indent < indentation_stack[-1]:
                indentation_stack.pop()
            if indent > indentation_stack[-1]:
                indentation_stack.append(indent)
            depth = len(indentation_stack) -1 
        else:
            depth = result[-1].depth if result else 0

        following = next_significant.get(index)
        stripped = line.strip()
        header = (
            following is not None and indents[following] > indents[index] and _PYTHON_HEADER.match(stripped)
        )
        result.append(FoldLine(depth, header))
        # A complete multiline string is a usefull fold when indentation does
        # not change. Tokenization may fail for temporarily incomplete source, so 
        # preserve the resilient indentation result when it does.
        try:
            for token in tokenize.generate_tokens(StringIO(text).readline):
                start = token.start[0] - 1
                end = token.end[0] - 1
                if token.type != tokenize.STRING or start >= end:
                    continue
                base_depth = result[start].depth
                result[start] = FoldLine(base_depth, True)
                for line_number in range(start + 1, min(end + 1, len(result))):
                    current = result[line_number]
                    result[line_number] = FoldLine(
                        max(current.depth, base_depth + 1), current.header
                    )
        except (tokenize.TokenError, IndentationError):
            pass
        return result

def markdown_fold_lines(text: str) -> list[FoldLine]:
    """Calculate heading hierarchy and fence-block folds for Markdown."""
```

**OLD — exact block to replace**

```python
def python_fold_lines(text: str) -> list[FoldLine]:
    """Infer resilient indentation folds without requiring valid Python syntax."""
    lines = text.splitlines() or [""]
    significant = [index for index, line in enumerate(lines) if line.strip()]
    next_significant = {
        current: following for current, following in zip(significant, significant[1:])
    }
    indents = [_indent_columns(line) for line in lines]
    indentation_stack = [0]
    result: list[FoldLine] = []

    for index, line in enumerate(lines):
        if line.strip():
            indent = indents[index]
            while len(indentation_stack) > 1 and indent < indentation_stack[-1]:
                indentation_stack.pop()
            if indent > indentation_stack[-1]:
                indentation_stack.append(indent)
            depth = len(indentation_stack) -1 
        else:
            depth = result[-1].depth if result else 0

        following = next_significant.get(index)
        stripped = line.strip()
        header = (
            following is not None and indents[following] > indents[index] and _PYTHON_HEADER.match(stripped)
        )
        result.append(FoldLine(depth, header))
        # A complete multiline string is a usefull fold when indentation does
        # not change. Tokenization may fail for temporarily incomplete source, so 
        # preserve the resilient indentation result when it does.
        try:
            for token in tokenize.generate_tokens(StringIO(text).readline):
                start = token.start[0] - 1
                end = token.end[0] - 1
                if token.type != tokenize.STRING or start >= end:
                    continue
                base_depth = result[start].depth
                result[start] = FoldLine(base_depth, True)
                for line_number in range(start + 1, min(end + 1, len(result))):
                    current = result[line_number]
                    result[line_number] = FoldLine(
                        max(current.depth, base_depth + 1), current.header
                    )
        except (tokenize.TokenError, IndentationError):
            pass
        return result


```

**CODE TO REPLACE — complete replacement**

```python
def python_fold_lines(text: str) -> list[FoldLine]:
    """Infer indentation folds even while Python source is incomplete."""
    lines = text.splitlines() or [""]
    significant = [index for index, line in enumerate(lines) if line.strip()]
    next_significant = dict(zip(significant, significant[1:]))
    indents = [_indent_columns(line) for line in lines]
    indentation_stack = [0]
    result: list[FoldLine] = []
    for index, line in enumerate(lines):
        if line.strip():
            indent = indents[index]
            while len(indentation_stack) > 1 and indent < indentation_stack[-1]:
                indentation_stack.pop()
            if indent > indentation_stack[-1]:
                indentation_stack.append(indent)
            depth = len(indentation_stack) - 1
        else:
            depth = result[-1].depth if result else 0
        following = next_significant.get(index)
        header = bool(
            following is not None
            and indents[following] > indents[index]
            and _PYTHON_HEADER.match(line.strip())
        )
        result.append(FoldLine(depth, header))

    # The full line model must exist before tokens index into it.
    try:
        for token in tokenize.generate_tokens(StringIO(text).readline):
            start, end = token.start[0] - 1, token.end[0] - 1
            if token.type != tokenize.STRING or start >= end:
                continue
            base_depth = result[start].depth
            result[start] = FoldLine(base_depth, True)
            for line_number in range(start + 1, min(end + 1, len(result))):
                current = result[line_number]
                result[line_number] = FoldLine(
                    max(current.depth, base_depth + 1), current.header
                )
    except (tokenize.TokenError, IndentationError):
        pass
    return result


```

**AFTER — literal combined source**

```python
    return width

def python_fold_lines(text: str) -> list[FoldLine]:
    """Infer indentation folds even while Python source is incomplete."""
    lines = text.splitlines() or [""]
    significant = [index for index, line in enumerate(lines) if line.strip()]
    next_significant = dict(zip(significant, significant[1:]))
    indents = [_indent_columns(line) for line in lines]
    indentation_stack = [0]
    result: list[FoldLine] = []
    for index, line in enumerate(lines):
        if line.strip():
            indent = indents[index]
            while len(indentation_stack) > 1 and indent < indentation_stack[-1]:
                indentation_stack.pop()
            if indent > indentation_stack[-1]:
                indentation_stack.append(indent)
            depth = len(indentation_stack) - 1
        else:
            depth = result[-1].depth if result else 0
        following = next_significant.get(index)
        header = bool(
            following is not None
            and indents[following] > indents[index]
            and _PYTHON_HEADER.match(line.strip())
        )
        result.append(FoldLine(depth, header))

    # The full line model must exist before tokens index into it.
    try:
        for token in tokenize.generate_tokens(StringIO(text).readline):
            start, end = token.start[0] - 1, token.end[0] - 1
            if token.type != tokenize.STRING or start >= end:
                continue
            base_depth = result[start].depth
            result[start] = FoldLine(base_depth, True)
            for line_number in range(start + 1, min(end + 1, len(result))):
                current = result[line_number]
                result[line_number] = FoldLine(
                    max(current.depth, base_depth + 1), current.header
                )
    except (tokenize.TokenError, IndentationError):
        pass
    return result

def markdown_fold_lines(text: str) -> list[FoldLine]:
    """Calculate heading hierarchy and fence-block folds for Markdown."""
```

**WHY AND VERIFY:** Build every line before scanning multiline tokens. Tokenization runs once and return occurs after both phases. bool prevents Match/None objects from leaking into FoldLine.header. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 07 — REPLACE `code_intelligence/fold_model.py`

Target: `markdown_fold_lines`; line approximately 86 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    """Calculate heading hierarchy and fence-block folds for Markdown."""
    lines = text.splitlines() or [""]
    heading_stack: list[int] = int
    active_fence: str | None = None
```

**OLD — exact block to replace**

```python
    heading_stack: list[int] = int
```

**CODE TO REPLACE — complete replacement**

```python
    heading_stack: list[int] = []
```

**AFTER — literal combined source**

```python
    """Calculate heading hierarchy and fence-block folds for Markdown."""
    lines = text.splitlines() or [""]
    heading_stack: list[int] = []
    active_fence: str | None = None
```

**WHY AND VERIFY:** A type annotation does not construct a list. The old value was the int class, which cannot be indexed or appended to. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 08 — REPLACE `code_intelligence/folding_controller.py`

Target: `FoldingController.set_all`; line approximately 64 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
                if current != expanded:
                    self.editor.foldline(line)

```

**OLD — exact block to replace**

```python
self.editor.foldline(line)
```

**CODE TO REPLACE — complete replacement**

```python
self.editor.foldLine(line)
```

**AFTER — literal combined source**

```python
                if current != expanded:
                    self.editor.foldLine(line)

```

**WHY AND VERIFY:** Use the case-sensitive QScintilla method. Verify expand and collapse on the desktop. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 09 — REPLACE `code_intelligence/folding_controller.py`

Target: `FoldingController.recalculate`; line approximately 47 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        if digest == self._last_digest:
            return
        self._last_digest = digest
        model = python_fold_lines(text) if self.language == "python" else markdown_fold_lines(text)
        for line_number in range(self.editor.lines()):
```

**OLD — exact block to replace**

```python
        self._last_digest = digest
        model =
```

**CODE TO REPLACE — complete replacement**

```python
        model =
```

**AFTER — literal combined source**

```python
        if digest == self._last_digest:
            return
        model = python_fold_lines(text) if self.language == "python" else markdown_fold_lines(text)
        for line_number in range(self.editor.lines()):
```

**WHY AND VERIFY:** Do not cache success before calculation/application succeeds. The next step records the digest only after publishing all levels. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 10 — REPLACE `code_intelligence/folding_controller.py`

Target: `FoldingController.recalculate`; line approximately 53 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
            if item.header:
               level |= SC_FOLDLEVELHEADERFLAG
            self.editor.SendScintilla(SCI_SETFOLDLEVEL, line_number, level)

```

**OLD — exact block to replace**

```python
            self.editor.SendScintilla(SCI_SETFOLDLEVEL, line_number, level)
```

**CODE TO REPLACE — complete replacement**

```python
            self.editor.SendScintilla(SCI_SETFOLDLEVEL, line_number, level)
        self._last_digest = digest
```

**AFTER — literal combined source**

```python
            if item.header:
               level |= SC_FOLDLEVELHEADERFLAG
            self.editor.SendScintilla(SCI_SETFOLDLEVEL, line_number, level)
        self._last_digest = digest

```

**WHY AND VERIFY:** A failed calculation can now be retried with identical text. Apply both digest edits together. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 11 — REPLACE `code_intelligence/snippet_parser.py`

Target: `parse_snippet`; line approximately 40 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        chunks.extend((literal, default))
        rendered_length += len(literal)
        start = rendered_length
        placeholders.append(Placeholder(int(match.group(1)), start, rendered_length))
        source_end = match.end()
```

**OLD — exact block to replace**

```python
        start = rendered_length
        placeholders.append
```

**CODE TO REPLACE — complete replacement**

```python
        start = rendered_length
        rendered_length += len(default)
        placeholders.append
```

**AFTER — literal combined source**

```python
        chunks.extend((literal, default))
        rendered_length += len(literal)
        start = rendered_length
        rendered_length += len(default)
        placeholders.append(Placeholder(int(match.group(1)), start, rendered_length))
        source_end = match.end()
```

**WHY AND VERIFY:** Record a half-open character interval covering the default, then carry its length into later fields. The controller already converts these character offsets to UTF-8 byte offsets. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 12 — REPLACE `markdown_editor/markdowneditor.py`

Target: `MarkdownEditor.keyPressEvent`; line approximately 101 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        """Consume active snippet navigation keys, then preserve existing completion and editing behavior."""
        if event.key() == Qt.Key.Key_Tab and self.snippet.handle_tab(False):
            return
```

**OLD — exact block to replace**

```python
self.snippet.handle_tab(False)
```

**CODE TO REPLACE — complete replacement**

```python
self.snippets.handle_tab(False)
```

**AFTER — literal combined source**

```python
        """Consume active snippet navigation keys, then preserve existing completion and editing behavior."""
        if event.key() == Qt.Key.Key_Tab and self.snippets.handle_tab(False):
            return
```

**WHY AND VERIFY:** Use the SnippetController attribute actually constructed in this editor. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 13 — REPLACE `markdown_editor/markdowneditor.py`

Target: `MarkdownEditor.keyPressEvent`; line approximately 103 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
            return
        if event.key() == Qt.Key.Key_Backtab and self.snippet.handle_tab(True):
            return
```

**OLD — exact block to replace**

```python
self.snippet.handle_tab(True)
```

**CODE TO REPLACE — complete replacement**

```python
self.snippets.handle_tab(True)
```

**AFTER — literal combined source**

```python
            return
        if event.key() == Qt.Key.Key_Backtab and self.snippets.handle_tab(True):
            return
```

**WHY AND VERIFY:** Use the SnippetController attribute actually constructed in this editor. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 14 — REPLACE `markdown_editor/markdowneditor.py`

Target: `MarkdownEditor.keyPressEvent`; line approximately 105 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
            return
        if event.key() == Qt.Key.Key_Escape and self.snippet.active:
            self.snippets.cancel()
```

**OLD — exact block to replace**

```python
self.snippet.active
```

**CODE TO REPLACE — complete replacement**

```python
self.snippets.active
```

**AFTER — literal combined source**

```python
            return
        if event.key() == Qt.Key.Key_Escape and self.snippets.active:
            self.snippets.cancel()
```

**WHY AND VERIFY:** Use the SnippetController attribute actually constructed in this editor. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

### Expected behavior and debugging

From the repository root:

```bash
python -m unittest discover -s tests -p test_snippet_parser.py -v
python -m compileall -q code_intelligence markdown_editor
```

Existing parser tests and new pure fold tests pass. QScintilla key handling and fold publication remain pending. After Chapter 06 creates the test file, run its suite too. For Chapter 01, install the declared test extras/build tool first; an empty dist directory must not be interpreted as a passed archive check. Confirm a wheel was produced. Any traceback, missing package, reversed scroll mapping or unchanged field selection fails the milestone.

### Practice exercises

- **Beginner:** Predict the range of the field in "é ${1:😀}" and verify it with parse_snippet. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Intermediate:** Add blank-line and nested-indent fold fixtures; require boolean header values and no exceptions. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Challenge:** Exercise duplicate views with active snippets, undo and Tab navigation; record which state belongs to the shared document versus each view. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

### Knowledge check

Explain the contract repaired in this chapter. Predict one failure if only the caller or only the producer is updated. Which check requires a running Qt event loop, and which can run without Qt?

### Lesson checkpoint

- **Taught:** the concept and its project connection.
- **Implemented:** exact edits applied only in the isolated review copy.
- **Verified:** Existing parser tests and new pure fold tests pass. QScintilla key handling and fold publication remain pending.
- **Learner practiced:** not confirmed.
- **Still pending:** desktop acceptance and any deferred findings; apply to your own branch only after matching the source anchors.

Chapter integration exercise: reproduce the listed trigger, apply all chapter edits, and repeat it. Acceptance requires both the automated checks and the relevant desktop rows in Chapter 06. The next chapter builds on these contracts.

## CHAPTER 03: Restore callback and persistence contracts

Prerequisites: Python 3.11+, a disposable checkout at the pinned commit, and completion of earlier chapters. GUI verification additionally requires the declared Qt dependencies.

Objectives: understand the contract, apply the exact edits, and separate pure checks from integration checks.

Acceptance milestone: References invalidation, workspace reset, Copy Path, session save, reload and comparison paths reach real targets.

### LESSON 01: Names, arguments and sentinels must agree

Signals and persisted keys are interfaces even when there is no formal interface class. A sentinel is a unique value that means no request exists.

```python
pending = None
if pending is not None:
    source, line = pending
```

`is not None` tests identity, not truthiness. Replacing None with False does not satisfy this guard: False would be unpacked and raise TypeError. A dedicated request dataclass is a good future improvement, but using the existing None contract is the smallest coherent repair. Similarly, method names are case-sensitive and callback arguments must match their definitions.

### Code walkthrough

The example introduces the same invariant used below. Each edit states its exact symbol and why the old value/control flow violates that invariant. No example execution is claimed unless recorded in verification.txt.

### Step-by-step implementation

Implementation inventory, in edit order: `code_intelligence/references_finder.py`, `python_editor/pythoneditor.py`, `main.py`, `code_intelligence/file_watch_service.py`, `side_bar_widgets/comparison_dialog.py`. All other files are KEEP for this chapter. No imports or helper definitions are implied beyond the explicit edits below.

#### Step 15 — REPLACE `code_intelligence/references_finder.py`

Target: `ReferencesFinder.invalidate`; line approximately 84 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self._generation += 1
        self._pending = False

```

**OLD — exact block to replace**

```python
self._pending = False
```

**CODE TO REPLACE — complete replacement**

```python
self._pending = None
```

**AFTER — literal combined source**

```python
        self._generation += 1
        self._pending = None

```

**WHY AND VERIFY:** None is the absence sentinel tested by _start_pending; False otherwise reaches tuple unpacking in the worker. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 16 — REPLACE `python_editor/pythoneditor.py`

Target: `PythonEditor.mouseMoveEvent`; line approximately 277 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        """Update diagnostic hover without requesting or hiding documentation."""
        if not self.is_python_file or self._shutting_down:
            self._last_mouse_pos = e.pos()
            self._ruff_hover_timer.start()
```

**OLD — exact block to replace**

```python
        if not self.is_python_file or self._shutting_down:
            self._last_mouse_pos
```

**CODE TO REPLACE — complete replacement**

```python
        if self.is_python_file and not self._shutting_down:
            self._last_mouse_pos
```

**AFTER — literal combined source**

```python
    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        """Update diagnostic hover without requesting or hiding documentation."""
        if self.is_python_file and not self._shutting_down:
            self._last_mouse_pos = e.pos()
            self._ruff_hover_timer.start()
```

**WHY AND VERIFY:** Only start diagnostic hover for an active Python editor. The old condition excluded normal operation. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 17 — REPLACE `main.py`

Target: `MainWindow._restart_ruff`; line approximately 939 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.diagnostics_manager.clear_provider("ruff")
        self.reference_panel.set_locations([])
        for view in self.tab_view.all_editors():
```

**OLD — exact block to replace**

```python
self.reference_panel.set_locations([])
```

**CODE TO REPLACE — complete replacement**

```python
self.references_panel.set_locations([])
```

**AFTER — literal combined source**

```python
        self.diagnostics_manager.clear_provider("ruff")
        self.references_panel.set_locations([])
        for view in self.tab_view.all_editors():
```

**WHY AND VERIFY:** Match the references panel attribute created by MainWindow; workspace/interpreter changes invoke this path. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 18 — REPLACE `main.py`

Target: `MainWindow._show_tab_context_menu`; line approximately 2315 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        elif selected is copy:
            self.copy_tab_path(view)
        elif selected is reveal:
```

**OLD — exact block to replace**

```python
self.copy_tab_path(view)
```

**CODE TO REPLACE — complete replacement**

```python
self._copy_tab_path(view)
```

**AFTER — literal combined source**

```python
        elif selected is copy:
            self._copy_tab_path(view)
        elif selected is reveal:
```

**WHY AND VERIFY:** Connect the menu branch to the implemented method. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 19 — REPLACE `main.py`

Target: `MainWindow._on_disk_result`; line approximately 3862 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        if isinstance(owner, PythonEditor) and owner.ruff_lsp:
            owner.ruff_lsp.sync_from_editor()
        self._clean_document()

```

**OLD — exact block to replace**

```python
        self._clean_document()
```

**CODE TO REPLACE — complete replacement**

```python
        self._clean_document(owner)
```

**AFTER — literal combined source**

```python
        if isinstance(owner, PythonEditor) and owner.ruff_lsp:
            owner.ruff_lsp.sync_from_editor()
        self._clean_document(owner)

```

**WHY AND VERIFY:** Advance the reloaded document baseline and dirty state using its owning editor. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 20 — REPLACE `main.py`

Target: `MainWindow.save_session`; line approximately 3417 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
                           "pinned": self.documents.tab(view).pinned})
        self.settings.setValue("sesssion", json.dumps({"tabs": records, "active_view": active, "python_mode": self.python_editor_active}))

```

**OLD — exact block to replace**

```python
self.settings.setValue("sesssion",
```

**CODE TO REPLACE — complete replacement**

```python
self.settings.setValue("session",
```

**AFTER — literal combined source**

```python
                           "pinned": self.documents.tab(view).pinned})
        self.settings.setValue("session", json.dumps({"tabs": records, "active_view": active, "python_mode": self.python_editor_active}))

```

**WHY AND VERIFY:** Write the same key that _restore_session reads. Existing data under the misspelled key is not automatically migrated by this minimal fix. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 21 — REPLACE `code_intelligence/file_watch_service.py`

Target: `FileWatchService.retain`; line approximately 55 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
                self.watcher.removePath(raw)
        parents = {str(p.parents) for p in wanted}

```

**OLD — exact block to replace**

```python
parents = {str(p.parents) for p in wanted}
```

**CODE TO REPLACE — complete replacement**

```python
parents = {str(p.parent) for p in wanted}
```

**AFTER — literal combined source**

```python
                self.watcher.removePath(raw)
        parents = {str(p.parent) for p in wanted}

```

**WHY AND VERIFY:** Compare directory paths, not the representation of a sequence of ancestors. This avoids removing and re-adding all retained parent watches. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 22 — REPLACE `side_bar_widgets/comparison_dialog.py`

Target: `ComparisonDialog.__init__`; line approximately 41 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
            accept.clicked.connect(self.accept)
        buttons.rejected.connect(self.rejext)
        layout.addWidget(buttons)
```

**OLD — exact block to replace**

```python
self.rejext
```

**CODE TO REPLACE — complete replacement**

```python
self.reject
```

**AFTER — literal combined source**

```python
            accept.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
```

**WHY AND VERIFY:** Connect Close to QDialog.reject. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 23 — REPLACE `side_bar_widgets/comparison_dialog.py`

Target: `ComparisonDialog._highlight`; line approximately 60 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
                    selection = QTextEdit.ExtraSelection()
                    selection.cursor = QTextCursor(view.document().findBlckByNumber(line))
                    selection.format.setBackground(QColor("#593b40" if side == 0 else "#304d3f"))
```

**OLD — exact block to replace**

```python
findBlckByNumber
```

**CODE TO REPLACE — complete replacement**

```python
findBlockByNumber
```

**AFTER — literal combined source**

```python
                    selection = QTextEdit.ExtraSelection()
                    selection.cursor = QTextCursor(view.document().findBlockByNumber(line))
                    selection.format.setBackground(QColor("#593b40" if side == 0 else "#304d3f"))
```

**WHY AND VERIFY:** Changed-line highlighting needs the real QTextDocument lookup method. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 24 — REPLACE `side_bar_widgets/comparison_dialog.py`

Target: `ComparisonDialog._scroll`; line approximately 48 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        bar.blockSignals(True)
        bar.setValue(round(value / max(1, source.verticalScrollBar().maximum() * bar.maximum())))
        bar.blockSignals(False)
```

**OLD — exact block to replace**

```python
round(value / max(1, source.verticalScrollBar().maximum() * bar.maximum()))
```

**CODE TO REPLACE — complete replacement**

```python
round(value / max(1, source.verticalScrollBar().maximum()) * bar.maximum())
```

**AFTER — literal combined source**

```python
        bar.blockSignals(True)
        bar.setValue(round(value / max(1, source.verticalScrollBar().maximum()) * bar.maximum()))
        bar.blockSignals(False)
```

**WHY AND VERIFY:** Normalize source position first, then multiply by the target range. For 50/100 and target maximum 200, the result must be 100. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

### Expected behavior and debugging

From the repository root:

```bash
python -m compileall -q main.py python_editor code_intelligence side_bar_widgets
```

Syntax and call-site checks completed. Desktop lifecycle, QSettings persistence and comparison interaction remain pending. After Chapter 06 creates the test file, run its suite too. For Chapter 01, install the declared test extras/build tool first; an empty dist directory must not be interpreted as a passed archive check. Confirm a wheel was produced. Any traceback, missing package, reversed scroll mapping or unchanged field selection fails the milestone.

### Practice exercises

- **Beginner:** Trace _pending from invalidation through _start_pending and explain why False is wrong. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Intermediate:** In a disposable settings profile, save two tabs, restart and confirm active view and paths restore. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Challenge:** Queue references, switch workspace, close the editor and assert that late results do not update a destroyed or unrelated view. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

### Knowledge check

Explain the contract repaired in this chapter. Predict one failure if only the caller or only the producer is updated. Which check requires a running Qt event loop, and which can run without Qt?

### Lesson checkpoint

- **Taught:** the concept and its project connection.
- **Implemented:** exact edits applied only in the isolated review copy.
- **Verified:** Syntax and call-site checks completed. Desktop lifecycle, QSettings persistence and comparison interaction remain pending.
- **Learner practiced:** not confirmed.
- **Still pending:** desktop acceptance and any deferred findings; apply to your own branch only after matching the source anchors.

Chapter integration exercise: reproduce the listed trigger, apply all chapter edits, and repeat it. Acceptance requires both the automated checks and the relevant desktop rows in Chapter 06. The next chapter builds on these contracts.

## CHAPTER 04: Keep theme and editor styles distinct

Prerequisites: Python 3.11+, a disposable checkout at the pinned commit, and completion of earlier chapters. GUI verification additionally requires the declared Qt dependencies.

Objectives: understand the contract, apply the exact edits, and separate pure checks from integration checks.

Acceptance milestone: Markdown comments/emoji no longer reuse brace slots, and explicit paper/brace colors survive a theme change.

### LESSON 01: Style identifiers are an allocation

A numeric style ID identifies a slot. Two meanings cannot safely share one slot. Scintilla predefines styles 32–39, including line numbers and matched/unmatched braces. Markdown's custom tokens used part of that range.

```python
reserved = set(range(32, 40))
custom = {40, 41, 42, 43}
assert reserved.isdisjoint(custom)
```

`isdisjoint` checks that the sets share no members. Moving symbolic IDs keeps the theme-name mapping intact. An enum could make allocation clearer later; hard-coded IDs remain acceptable when tested. Explicit paper-color overrides are applied after theme defaults. Brace colors are reapplied when the lexer changes, because recreating a lexer can reset style state.

### Code walkthrough

The example introduces the same invariant used below. Each edit states its exact symbol and why the old value/control flow violates that invariant. No example execution is claimed unless recorded in verification.txt.

### Step-by-step implementation

Implementation inventory, in edit order: `markdown_editor/markdowncustomlexer.py`, `python_editor/custompythonlexer.py`, `markdown_editor/markdowneditor.py`, `python_editor/pythoneditor.py`. All other files are KEEP for this chapter. No imports or helper definitions are implied beyond the explicit edits below.

#### Step 25 — REPLACE `markdown_editor/markdowncustomlexer.py`

Target: `MarkdownCustomLexer._init_theme_vars`; line approximately 72 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.ALERT = 31
        self.MENTION = 32
        self.ISSUE_REF = 33
```

**OLD — exact block to replace**

```python
self.MENTION = 32
```

**CODE TO REPLACE — complete replacement**

```python
self.MENTION = 40
```

**AFTER — literal combined source**

```python
        self.ALERT = 31
        self.MENTION = 40
        self.ISSUE_REF = 33
```

**WHY AND VERIFY:** Scintilla reserves IDs 32–39 for predefined styles, including line numbers and brace indicators. Keep custom lexical styles outside that range. Theme lookup uses these symbolic attributes. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 26 — REPLACE `markdown_editor/markdowncustomlexer.py`

Target: `MarkdownCustomLexer._init_theme_vars`; line approximately 73 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.MENTION = 40
        self.ISSUE_REF = 33
        self.EMOJI = 34
```

**OLD — exact block to replace**

```python
self.ISSUE_REF = 33
```

**CODE TO REPLACE — complete replacement**

```python
self.ISSUE_REF = 41
```

**AFTER — literal combined source**

```python
        self.MENTION = 40
        self.ISSUE_REF = 41
        self.EMOJI = 34
```

**WHY AND VERIFY:** Scintilla reserves IDs 32–39 for predefined styles, including line numbers and brace indicators. Keep custom lexical styles outside that range. Theme lookup uses these symbolic attributes. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 27 — REPLACE `markdown_editor/markdowncustomlexer.py`

Target: `MarkdownCustomLexer._init_theme_vars`; line approximately 74 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.ISSUE_REF = 41
        self.EMOJI = 34

```

**OLD — exact block to replace**

```python
self.EMOJI = 34
```

**CODE TO REPLACE — complete replacement**

```python
self.EMOJI = 42
```

**AFTER — literal combined source**

```python
        self.ISSUE_REF = 41
        self.EMOJI = 42

```

**WHY AND VERIFY:** Scintilla reserves IDs 32–39 for predefined styles, including line numbers and brace indicators. Keep custom lexical styles outside that range. Theme lookup uses these symbolic attributes. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 28 — REPLACE `markdown_editor/markdowncustomlexer.py`

Target: `MarkdownCustomLexer._init_theme_vars`; line approximately 76 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python

        self.COMMENTS = 35  # HTML comments <!-- ... -->

```

**OLD — exact block to replace**

```python
self.COMMENTS = 35
```

**CODE TO REPLACE — complete replacement**

```python
self.COMMENTS = 43
```

**AFTER — literal combined source**

```python

        self.COMMENTS = 43  # HTML comments <!-- ... -->

```

**WHY AND VERIFY:** Scintilla reserves IDs 32–39 for predefined styles, including line numbers and brace indicators. Keep custom lexical styles outside that range. Theme lookup uses these symbolic attributes. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 29 — REPLACE `python_editor/custompythonlexer.py`

Target: `NeutronLexer._init_theme`; line approximately 986 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
                self.setColor(QColor(body["color"]), getattr(self, name.upper()))

            paper_hex = body.get("paper-color", default_paper)
            self.setPaper(QColor(paper_hex), getattr(self, name.upper()))
```

**OLD — exact block to replace**

```python
            paper_hex = body.get("paper-color", default_paper)
```

**CODE TO REPLACE — complete replacement**

```python
            paper_hex = (default_paper if self.paper_override is not None
                         else body.get("paper-color", default_paper))
```

**AFTER — literal combined source**

```python
                self.setColor(QColor(body["color"]), getattr(self, name.upper()))

            paper_hex = (default_paper if self.paper_override is not None
                         else body.get("paper-color", default_paper))
            self.setPaper(QColor(paper_hex), getattr(self, name.upper()))
```

**WHY AND VERIFY:** An explicit editor paper override must win over a per-style background. Without an override, preserve the theme style background. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 30 — REPLACE `markdown_editor/markdowneditor.py`

Target: `MarkdownEditor.__init__`; line approximately 35 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        # Unmatched brackets
        self.setUnmatchedBraceForegroundColor(QColor("FFFFFF"))
        self.setUnmatchedBraceForegroundColor(QColor("#8B2028"))
        # indentation
```

**OLD — exact block to replace**

```python
        self.setUnmatchedBraceForegroundColor(QColor("FFFFFF"))
        self.setUnmatchedBraceForegroundColor(QColor("#8B2028"))
```

**CODE TO REPLACE — complete replacement**

```python
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
```

**AFTER — literal combined source**

```python
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        # Unmatched brackets
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
        # indentation
```

**WHY AND VERIFY:** Use a valid hex color and set the background rather than overwriting the foreground. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 31 — REPLACE `markdown_editor/markdowneditor.py`

Target: `MarkdownEditor._apply_theme_editor_style`; line approximately 95 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.setMarginsForegroundColor(
            lexer.editor_color("margin-foreground", "#ff888888"))
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))

```

**OLD — exact block to replace**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
```

**CODE TO REPLACE — complete replacement**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        self.setMatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
```

**AFTER — literal combined source**

```python
        self.setMarginsForegroundColor(
            lexer.editor_color("margin-foreground", "#ff888888"))
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        self.setMatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))

```

**WHY AND VERIFY:** Reapply the existing brace palette after every lexer swap, alongside other editor-wide styles. Theme-customizable brace colors are a separate future feature. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 32 — REPLACE `python_editor/pythoneditor.py`

Target: `PythonEditor.__init__`; line approximately 83 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        # Unmatched brackets
        self.setUnmatchedBraceForegroundColor(QColor("FFFFFF"))
        self.setUnmatchedBraceForegroundColor(QColor("#8B2028"))
        # Indentations
```

**OLD — exact block to replace**

```python
        self.setUnmatchedBraceForegroundColor(QColor("FFFFFF"))
        self.setUnmatchedBraceForegroundColor(QColor("#8B2028"))
```

**CODE TO REPLACE — complete replacement**

```python
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
```

**AFTER — literal combined source**

```python
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        # Unmatched brackets
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
        # Indentations
```

**WHY AND VERIFY:** Use a valid hex color and set the background rather than overwriting the foreground. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 33 — REPLACE `python_editor/pythoneditor.py`

Target: `PythonEditor._apply_theme_editor_style`; line approximately 233 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.setMarginsForegroundColor(
            lexer.editor_color("margin-foreground", "#ff888888"))
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        if hasattr(self, "documentation_popup") and self.documentation_popup:
```

**OLD — exact block to replace**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
```

**CODE TO REPLACE — complete replacement**

```python
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        self.setMatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
```

**AFTER — literal combined source**

```python
        self.setMarginsForegroundColor(
            lexer.editor_color("margin-foreground", "#ff888888"))
        self.setMarginsBackgroundColor(
            lexer.editor_color("margin-background", "#1e1f22"))
        self.setMatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setMatchedBraceBackgroundColor(QColor("#6040A0"))
        self.setUnmatchedBraceForegroundColor(QColor("#FFFFFF"))
        self.setUnmatchedBraceBackgroundColor(QColor("#8B2028"))
        if hasattr(self, "documentation_popup") and self.documentation_popup:
```

**WHY AND VERIFY:** Reapply the existing brace palette after every lexer swap, alongside other editor-wide styles. Theme-customizable brace colors are a separate future feature. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

### Expected behavior and debugging

From the repository root:

```bash
python -m compileall -q python_editor markdown_editor
```

Source allocation and syntax checked. Appearance and QScintilla style behavior remain pending desktop verification. After Chapter 06 creates the test file, run its suite too. For Chapter 01, install the declared test extras/build tool first; an empty dist directory must not be interpreted as a passed archive check. Confirm a wheel was produced. Any traceback, missing package, reversed scroll mapping or unchanged field selection fails the milestone.

### Practice exercises

- **Beginner:** Explain why changing only the brace RGB values would not resolve a shared style ID. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Intermediate:** In each of the six themes, compare comments, emoji, line numbers and matched/unmatched braces before and after switching themes. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Challenge:** Design a style-ID uniqueness test for both lexer classes without requiring a screenshot; separately test visual contrast with the actual Qt fonts. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

### Knowledge check

Explain the contract repaired in this chapter. Predict one failure if only the caller or only the producer is updated. Which check requires a running Qt event loop, and which can run without Qt?

### Lesson checkpoint

- **Taught:** the concept and its project connection.
- **Implemented:** exact edits applied only in the isolated review copy.
- **Verified:** Source allocation and syntax checked. Appearance and QScintilla style behavior remain pending desktop verification.
- **Learner practiced:** not confirmed.
- **Still pending:** desktop acceptance and any deferred findings; apply to your own branch only after matching the source anchors.

Chapter integration exercise: reproduce the listed trigger, apply all chapter edits, and repeat it. Acceptance requires both the automated checks and the relevant desktop rows in Chapter 06. The next chapter builds on these contracts.

## CHAPTER 05: Remove avoidable work without changing contracts

Prerequisites: Python 3.11+, a disposable checkout at the pinned commit, and completion of earlier chapters. GUI verification additionally requires the declared Qt dependencies.

Objectives: understand the contract, apply the exact edits, and separate pure checks from integration checks.

Acceptance milestone: Token order, UTF-8 lengths and lookahead are unchanged; save conflicts use a single read snapshot.

### LESSON 01: Measure algorithms and I/O separately

Removing the first item of a Python list shifts every remaining item. Traversing N items this way can require roughly N²/2 shifts. An index advances without moving the remaining data.

```python
tokens = ["a", "+", "b"]
index = 0
token = tokens[index]
index += 1
assert token == "a" and tokens[index] == "+"
```

The list stays stable and lookahead uses index + offset. A deque supports cheap popleft, but arbitrary indexed lookahead gets less convenient. For save conflict checks, hashing the bytes already read avoids duplicate disk I/O and keeps the digest tied to the displayed snapshot. It does not make check-then-save atomic.

### Code walkthrough

The example introduces the same invariant used below. Each edit states its exact symbol and why the old value/control flow violates that invariant. No example execution is claimed unless recorded in verification.txt.

### Step-by-step implementation

Implementation inventory, in edit order: `python_editor/custompythonlexer.py`, `main.py`. All other files are KEEP for this chapter. No imports or helper definitions are implied beyond the explicit edits below.

#### Step 34 — REPLACE `python_editor/custompythonlexer.py`

Target: `NeutronLexer.__init__`; line approximately 867 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
        self.paper_override = paper          # QColor or None

        self.token_list = []
        self.keyword_list = []
```

**OLD — exact block to replace**

```python
        self.token_list = []
```

**CODE TO REPLACE — complete replacement**

```python
        self.token_list = []
        self._token_index = 0
```

**AFTER — literal combined source**

```python
        self.paper_override = paper          # QColor or None

        self.token_list = []
        self._token_index = 0
        self.keyword_list = []
```

**WHY AND VERIFY:** Initialize a cursor for token traversal. A list front-pop shifts every remaining element. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 35 — REPLACE `python_editor/custompythonlexer.py`

Target: `NeutronLexer token helpers`; line approximately 1072 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
    #  its styling runs through lexer_fast / the pure-Python fallback.
    # ------------------------------------------------------------------ #
    def generate_token(self, text):
        p = re.compile(r"\s+|\w+|\W")
        self.token_list = [(token, len(bytearray(token, "utf-8"))) for token in p.findall(text)]

    def next_tok(self):
        if self.token_list:
            return self.token_list.pop(0)
        return None

    def peek_tok(self, n=0):
        try:
            return self.token_list[n]
        except IndexError:
            return ("", 0)

    def skip_space_peek(self):
        i = 0
```

**OLD — exact block to replace**

```python
    def generate_token(self, text):
        p = re.compile(r"\s+|\w+|\W")
        self.token_list = [(token, len(bytearray(token, "utf-8"))) for token in p.findall(text)]

    def next_tok(self):
        if self.token_list:
            return self.token_list.pop(0)
        return None

    def peek_tok(self, n=0):
        try:
            return self.token_list[n]
        except IndexError:
            return ("", 0)


```

**CODE TO REPLACE — complete replacement**

```python
    def generate_token(self, text):
        pattern = re.compile(r"\s+|\w+|\W")
        self.token_list = [(token, len(token.encode("utf-8")))
                           for token in pattern.findall(text)]
        self._token_index = 0

    def next_tok(self):
        if self._token_index < len(self.token_list):
            token = self.token_list[self._token_index]
            self._token_index += 1
            return token
        return None

    def peek_tok(self, n=0):
        index = self._token_index + n
        if 0 <= index < len(self.token_list):
            return self.token_list[index]
        return ("", 0)


```

**AFTER — literal combined source**

```python
    #  its styling runs through lexer_fast / the pure-Python fallback.
    # ------------------------------------------------------------------ #
    def generate_token(self, text):
        pattern = re.compile(r"\s+|\w+|\W")
        self.token_list = [(token, len(token.encode("utf-8")))
                           for token in pattern.findall(text)]
        self._token_index = 0

    def next_tok(self):
        if self._token_index < len(self.token_list):
            token = self.token_list[self._token_index]
            self._token_index += 1
            return token
        return None

    def peek_tok(self, n=0):
        index = self._token_index + n
        if 0 <= index < len(self.token_list):
            return self.token_list[index]
        return ("", 0)

    def skip_space_peek(self):
        i = 0
```

**WHY AND VERIFY:** Indexing preserves lookahead and makes token consumption linear in token count overall. The old pop(0) loop could do quadratic element shifting. A deque is an alternative, but repeated indexed lookahead is cheaper with this cursor. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

#### Step 36 — REPLACE `main.py`

Target: `MainWindow._save_editor_to_path`; line approximately 2734 in the cumulative state. Use the exact OLD block as the anchor. Later steps in the same file assume earlier steps are applied.

**BEFORE — neighboring source**

```python
            try:
                external_bytes = target.read_bytes()
                actual = disk_digest(target)
            except OSError as error:
```

**OLD — exact block to replace**

```python
                actual = disk_digest(target)
```

**CODE TO REPLACE — complete replacement**

```python
                actual = hashlib.sha256(external_bytes).digest()
```

**AFTER — literal combined source**

```python
            try:
                external_bytes = target.read_bytes()
                actual = hashlib.sha256(external_bytes).digest()
            except OSError as error:
```

**WHY AND VERIFY:** Hash the bytes already read for the conflict dialog: one read, and the digest corresponds to that exact snapshot. This does not remove the race between checking and a later save. Run this chapter's checks below after completing its edits. Syntax checks do not prove Qt behavior.

### Expected behavior and debugging

From the repository root:

```bash
python -m compileall -q main.py python_editor
```

Token behavior test passes; hash algorithm matches existing helper. No GUI performance numbers or save-race guarantee claimed. After Chapter 06 creates the test file, run its suite too. For Chapter 01, install the declared test extras/build tool first; an empty dist directory must not be interpreted as a passed archive check. Confirm a wheel was produced. Any traceback, missing package, reversed scroll mapping or unchanged field selection fails the milestone.

### Practice exercises

- **Beginner:** Consume a three-token input and explain the cursor after each call. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Intermediate:** Compare old and new traversal on 1k, 10k and 100k tokens using time.perf_counter; report medians across repeated runs. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

- **Challenge:** Profile typing in a 1 MB document and terminal output separately; choose one measured bottleneck and define an acceptable latency budget before changing it. Constraint: use disposable files/profiles and preserve production behavior. Expected result and success criterion: demonstrate the stated invariant with a reproducible observation or assertion.

  Hint: start from the concrete trigger in the findings table; isolate one input before adding concurrent actions. No solution is pre-marked complete.

### Knowledge check

Explain the contract repaired in this chapter. Predict one failure if only the caller or only the producer is updated. Which check requires a running Qt event loop, and which can run without Qt?

### Lesson checkpoint

- **Taught:** the concept and its project connection.
- **Implemented:** exact edits applied only in the isolated review copy.
- **Verified:** Token behavior test passes; hash algorithm matches existing helper. No GUI performance numbers or save-race guarantee claimed.
- **Learner practiced:** not confirmed.
- **Still pending:** desktop acceptance and any deferred findings; apply to your own branch only after matching the source anchors.

Chapter integration exercise: reproduce the listed trigger, apply all chapter edits, and repeat it. Acceptance requires both the automated checks and the relevant desktop rows in Chapter 06. The next chapter builds on these contracts.

## CHAPTER 06: Verify the integrated result

### LESSON 01: Tests are executable contracts

Prerequisites: Chapters 01–05. Objective: preserve the repaired behavior without requiring the GUI for pure algorithms. Milestone: all 13 targeted tests pass, then the desktop acceptance rows pass in an environment with the declared dependencies.

```python
assert [0, 1, 1, 0][1] == 1
```

This tiny assertion checks a known output; the real tests below call production algorithms with representative inputs. `subTest` labels cases without stopping at the first one. `ast` extraction is used only for token helper methods whose enclosing Qt class cannot be imported here. A real Qt integration test is the stronger alternative for widget behavior and remains necessary.

### Code walkthrough

Fold tests cover indentation, full-line coverage, async/finally headers, multiline strings, incomplete input and Markdown hierarchy. The release test checks the actual TOML pattern. The token test consumes, peeks, checks UTF-8 lengths and resets the stream. Existing snippet tests remain unchanged.

### Step-by-step implementation

**CREATE `tests/test_review_regressions.py`.** This file does not exist in the baseline. Place it beside `tests/test_snippet_parser.py`; leave all four existing test files unchanged. No external packages are needed for these two unittest modules. This block is the full new file and its AFTER state.

```python
"""Regression tests for pure review fixes; no Qt application is constructed."""
import ast
import fnmatch
from pathlib import Path
import re
import tomllib
import unittest

from code_intelligence.fold_model import _indent_columns, markdown_fold_lines, python_fold_lines

ROOT = Path(__file__).resolve().parents[1]


class FoldRegressionTests(unittest.TestCase):
    def test_spaces_and_tab_stops(self):
        self.assertEqual(_indent_columns("    x"), 4)
        self.assertEqual(_indent_columns(" \tx"), 8)

    def test_python_has_every_line(self):
        model = python_fold_lines("def f():\n    x = 1\n    return x\ny = 2")
        self.assertEqual([item.depth for item in model], [0, 1, 1, 0])
        self.assertIs(model[0].header, True)
        self.assertTrue(all(type(item.header) is bool for item in model))

    def test_async_and_finally_headers(self):
        for header in ("async def f():", "async for x in xs:", "async with ctx:", "finally:"):
            with self.subTest(header=header):
                self.assertTrue(python_fold_lines(header + "\n    pass")[0].header)

    def test_multiline_string_after_first_line(self):
        source = 'x = 1\ns = """hello\nworld\nend"""'
        model = python_fold_lines(source)
        self.assertEqual(len(model), 4)
        self.assertTrue(model[1].header)
        self.assertEqual(model[2].depth, model[1].depth + 1)

    def test_incomplete_source(self):
        self.assertEqual(len(python_fold_lines("def f():\n    value = (")), 2)

    def test_markdown_hierarchy_and_fence(self):
        model = markdown_fold_lines("# A\ntext\n## B\n```py\nx = 1\n```")
        self.assertEqual([item.depth for item in model], [0, 1, 1, 2, 3, 2])
        self.assertTrue(model[0].header)
        self.assertTrue(model[3].header)


class ReleaseAndTokenTests(unittest.TestCase):
    def test_discovery_includes_core_package(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text())
        patterns = config["tool"]["setuptools"]["packages"]["find"]["include"]
        self.assertTrue(any(fnmatch.fnmatchcase("code_intelligence", p) for p in patterns))

    def test_token_order_lookahead_utf8_and_reset(self):
        # Extract unchanged method ASTs to test algorithms without importing Qt.
        tree = ast.parse((ROOT / "python_editor/custompythonlexer.py").read_text())
        methods = {"generate_token", "next_tok", "peek_tok", "skip_space_peek"}
        nodes = [node for cls in tree.body if isinstance(cls, ast.ClassDef)
                 for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in methods]
        self.assertEqual(len(nodes), 4)
        module = ast.Module(body=[ast.ClassDef(name="Harness", bases=[], keywords=[],
                            body=nodes, decorator_list=[])], type_ignores=[])
        namespace = {"re": re}
        exec(compile(ast.fix_missing_locations(module), "token-harness", "exec"), namespace)
        lexer = namespace["Harness"]()
        lexer.generate_token("é + x")
        self.assertEqual(lexer.next_tok(), ("é", 2))
        self.assertEqual(lexer.peek_tok(), (" ", 1))
        self.assertEqual(lexer.skip_space_peek(), (("+", 1), 1))
        self.assertEqual([lexer.next_tok() for _ in range(4)], [(" ", 1), ("+", 1), (" ", 1), ("x", 1)])
        self.assertIsNone(lexer.next_tok())
        self.assertEqual(lexer.peek_tok(), ("", 0))
        lexer.generate_token("new")
        self.assertEqual(lexer.next_tok(), ("new", 3))


if __name__ == "__main__":
    unittest.main()

```

**WHY AND VERIFY:** the tests target behavior rather than spelling of the new implementation. Token-method extraction is explicitly limited to algorithm verification. From the repository root:

```bash
python -m unittest discover -s tests -p test_snippet_parser.py -v
python -m unittest discover -s tests -p test_review_regressions.py -v
```

Observed in the proposed copy: 5 pass and 8 pass. Full source syntax compilation also passed for 71 Python files. The complete output is bundled as `verification.txt`.

### Expected behavior and debugging

For the complete application test environment, the following commands are instructions, **not commands successfully run during this review**:

```bash
python -m venv .venv
python -m pip install -e ".[test]"
python -m pytest -q
python -m build
python -c "from pathlib import Path; from scripts.verify_wheel import verify_wheel; wheels = list(Path('dist').glob('*.whl')); assert wheels; [verify_wheel(p) for p in wheels]"
```

Activate `.venv` using your platform's normal activation command before invoking pip. Use a clean checkout/build directory to avoid stale wheels. Install the newly produced wheel into a second environment and run `markdown-editor` from outside the checkout. On Linux, Qt/WebEngine may need system libraries and a display; an offscreen plugin alone is not proof that terminal/WebEngine integration works.

If using the patch instead of manual steps, on a clean branch at the baseline run:

```bash
git apply --check /path/to/MyCodeEditor_Review_Fixes.patch
git apply /path/to/MyCodeEditor_Review_Fixes.patch
git diff --check
```

Replace the patch path with its extracted location. These are application instructions, not a claim this review changed your GitHub branch.

### Desktop acceptance matrix

| Area | Reproduction / expected result | Status |
|---|---|---|
| Startup and wheel | Install clean wheel; start outside source; open Python and Markdown files | Pending |
| Folding | Nested blocks, async headers, incomplete Python, multiline string after line 1, Markdown headings/fences; collapse and expand all | Pure models pass; GUI pending |
| Snippets | Insert Markdown link; Tab/Backtab cycle defaults; Escape ends mode; repeat with Unicode and undo | Parser pass; GUI pending |
| References | Type/move cursor during active search, switch workspace, close tab; no False unpack or stale result | Pending |
| Workspace / Copy Path | Change interpreter and workspace; use tab Copy Path; correct path and no attribute error | Pending |
| External reload | Edit an unmodified open file externally; reload updates every view and baseline once; dirty file still prompts | Pending |
| Sessions | Save two split groups and active view; restart in same profile; verify state | Pending; old sesssion key not migrated |
| Comparison | Open differing and identical snapshots; Close works; panes at proportional halfway positions | Pending |
| Theme | Switch all six themes; test paper override, comments, emoji, margins and braces; repeat settings changes | Pending |
| Save snapshot | Conflict dialog describes bytes hashed; cancel preserves dirty text; later external changes remain a known race | Pending |
| Existing suites | Python runner, terminal, release contract and sanitizer tests | Not run here |
| Performance | Record typing/scroll latency, CPU, allocations and terminal throughput before/after on same hardware | Not measured |

### Practice exercises

- **Beginner:** deliberately revert the snippet length edit in a disposable copy. Expect exactly the relevant range assertions to fail. Hint: the existing tests already expose two cases.
- **Intermediate:** add an empty-document and trailing-newline fold case. Preserve the model/controller line-count contract. Expect no indexing errors. Hint: Scintilla may expose a trailing empty line even when splitlines omits it; the controller currently supplies a default record.
- **Challenge:** build real Qt tests for split-view external reload and pending-reference shutdown. Use temporary directories and isolated settings. Expect no stale UI writes or modifications to real user files. Hint: control event-loop timing and worker completion explicitly.

### Knowledge check

Why can syntax compilation pass while `self.rejext` still fails at runtime? Why is a selector test weaker than installing a wheel? What behavior does the extracted token-method test deliberately not cover?

### Lesson checkpoint

**Taught:** test layers and their limits. **Implemented:** complete new test file in isolated copy. **Verified:** 13 targeted tests and 71 syntax checks pass. **Learner practiced:** unconfirmed. **Still pending:** full GUI suite, clean wheel installation, native parity and the deferred work below.

## Deferred work: diagnosis, implementation boundaries and acceptance criteria

These are follow-up specifications, not incomplete paste-in implementation steps. They are **not** included in the patch. Do not infer that Chapters 01–06 repair them.

### D01 — File operations and open-document identity (F17–F18)

Treat a drop batch as a plan before mutation: reject nonlocal URLs, duplicate destinations and overlapping parent/child selections; preserve symlink identity. After a successful move batch, notify the same MainWindow document-renaming path used by explicit rename. Capture document identities before filesystem changes rather than relying on a symlink's resolved path after it has moved. Track partially created destinations as well as completed operations, without deleting pre-existing paths during rollback. Filesystem operations are not a database transaction: concurrent writers and cross-device moves need an explicit failure policy.

Acceptance fixtures: two files with the same basename from different directories; a moved open file; a moved folder with open children; symlink file/folder; injected failure midway through copytree; parent and child both selected. After success, saving an open buffer must target the new path and must not recreate the old one. After failure, originals remain recoverable and any leftovers are reported. Use only a temporary directory tree. This is the next highest-priority implementation task.

### D02 — Theme settings as one operation (F19–F20)

Pass the newly selected theme explicitly to the font writer, rather than reading the old QSettings value. Read the selected theme/override, update only its font section, atomically replace the user override, then save settings and refresh the effective values. Put directory creation, copying/loading and writing under the same error boundary. A failure must not be overwritten by a misleading “Settings saved” message. Preserve the old selection if its target write fails. Clarify the policy for theme-only changes versus changing theme and font together.

Rebind APIs to the new lexer, then release the old parented lexer safely. Before optimizing to reuse a lexer, measure child-object count after 100 theme changes. Acceptance: theme A stays unchanged when selecting B with a new font; reopening B retains that font; unwritable configuration produces a visible failure and consistent active settings; QObject counts stabilize. QSettings and a JSON file are two stores, so partial failure handling must be designed rather than assumed atomic.

### D03 — Native/fallback lexer parity (F21–F22)

Match a triple-string closer to the saved opening delimiter in **both** state reconstruction and styling, in **both** Python and Cython. Preserve scanner progress on the opposite quote character: simply changing the outer quote branch can create a zero-progress loop because the inner scanner currently stops on either quote. Also compare newline recovery for unterminated single-line strings and Unicode identifier handling. Keep generated C derived from `.pyx`; regenerate with the chosen Cython version instead of hand-editing it.

Acceptance: mixed triple quotes, escaped delimiters, f-string expressions, non-ASCII identifiers, every chunk boundary around three closing quotes, and full-versus-incremental styling produce matching spans/states. Build the native extension on supported platforms and explicitly report whether `_HAS_CYTHON` is true. Decide whether native acceleration ships in the root wheel or remains optional; test the chosen import path. No percentage speedup in setup comments should be accepted without a reproducible benchmark.

### D04 — Profile interactive work (F23–F24)

First remove duplicate word-count/preview scheduling while preserving background-tab dirty tracking and all outline/breadcrumb updates. Then debounce costly whole-document work and share document-level calculations across duplicate views. In the lexer, cache/invalidate state from the earliest edited line rather than repeatedly scanning from byte zero; prove parity before introducing a cache. In the terminal, coalesce output rendering, update changed rows and preserve user selection/scroll position. Bound console retention with a documented policy; limiting blocks alone does not bound a single newline-free output stream.

Benchmark matrix: 1 KB, 100 KB and 1 MB Python/Markdown documents; long single-line input; two views of one document; sustained terminal output with 5,000 history lines. Measure median and p95 input latency, CPU and peak memory. Optimize only after a baseline. No measured speedup is claimed by this review; the included token traversal change has an algorithmic justification.

### D05 — Focus, text streams and request lifetime (F25–F26, F30)

Route edit commands to the focused supported text widget, including find/settings/console inputs; preserve terminal control-key semantics. Keep search result selections after navigation instead of immediately collapsing them. Decode stdout and stderr with separate incremental UTF-8 decoders, flushing/resetting at process boundaries. Test documentation text selection and scrollbar dragging before changing global dismissal rules; invalidate results when document generation changes. Assess expensive regular expressions and cancellation in workspace search with disposable inputs.

Acceptance: Ctrl+A/C/X/V/Z acts on the focused field; a match remains selected; a multibyte character split at every possible byte boundary appears exactly once without replacement characters; old documentation never appears for changed text or a destroyed view. These are separate integration fixes and should be committed independently.

### D06 — Shared document metadata and save concurrency (F16, F27)

Move encoding, BOM, EOL and disk baseline ownership into shared document state, or synchronize every sibling view consistently. Define whether undoing to the saved state clears dirty state; textChanged alone cannot establish that. Recheck external bytes immediately before the actual replacement, particularly after format-on-save subprocess work. A recheck narrows but does not fully eliminate races; document the policy for concurrent external writers and filesystem failures.

Acceptance: open two views, select encoding/BOM/EOL in one, save through the other, and inspect actual bytes. Repeat with undo to the save point. Inject an external write while Ruff runs and require an explicit conflict decision rather than silently overwriting newer bytes.

### D07 — Maintenance and effects (F28–F29)

Keep the active tab implementation in `code_intelligence/multi_tab_view.py`; after testing imports, remove or deliberately redirect the identical unused `cozy` copy. Consolidate the asset resolver after comparing traversal/resource behavior. Confirm the unused title bar is not a planned public entry point before deletion. Remove redundant icon-cache layering only after choosing a single documented cache policy. Capture shake origin only when starting a new inactive animation, restore it when disabling, and reset glow alpha on stop. Respect disabled particles for run-completion effects too.

Acceptance: no unexpected window drift after rapid typing; disabling effects leaves no residual glow; active imports and packaging tests still pass; no asset or source file is removed solely because its name resembles an unused file.

## Implementation quality gate

- Actual source inspected and pinned; no invented paths or baseline anchors.
- Every proposed existing-file edit has BEFORE, exact OLD, full replacement, AFTER and verification explanation.
- The one new test file appears in full, in its implementation lesson.
- All references to new state are initialized; no unshown imports or helper bodies are needed.
- Existing-file edits are cumulative; the patch represents their final combined state.
- Isolated-copy tests are distinguished from GUI checks and learner progress.
- No repository push, real file operation or completed learner exercise is claimed.

## Source references

Repository links in `file_inventory.csv` point to the pinned commit, including source and historical guides. The current source, not comments saying “BUGFIX” or a historical guide's completion claims, is the evidence for implementation status.

External API fact used for style allocation: [Scintilla documentation — predefined styles](https://www.scintilla.org/ScintillaDoc.html#StyleDefinition). IDs 32–39 are reserved; matched/unmatched braces use 34/35. Desktop behavior must still be verified against the QScintilla version installed for this application.

## Complete file inventory

The table below covers all 277 tracked files. The CSV adds evidence, incoming/outgoing paths and clickable pinned source URLs. “No patch” does not mean no risk: consult the findings and deferred specifications.

| File | Role | Disposition |
|---|---|---|

| `.gitignore` | Generated/local file exclusion policy | No patch |
| `ImplementationGuides/CodeEditor_Implementation_11.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/CodeEditor_Implementation_12.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_COMPLETE_IMPLEMENTATION_GUIDE.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_COMPLETE_IMPLEMENTATION_GUIDE_2026-10-05.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_COMPLETE_NEW_IMPLEMENTATION_GUIDE_2026-10-28.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_DIAGNOSTICS_AND_HIGHLIGHTING_FIX_GUIDE (1).md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_DIAGNOSTICS_AND_HIGHLIGHTING_FIX_GUIDE.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_FEATURE_IMPLEMENTATION_GUIDE.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MarkdownEditor_TYPE_AND_SPELLING_IMPLEMENTATION_GUIDE (2).md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MyCodeEditor_30_Topic_Implementation_Guide_211ac365.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MyCodeEditor_63_Topic.md` | Historical instructional document; reference, not executable implementation | No patch |
| `ImplementationGuides/MyCodeEditor_Topic_03_Breadcrumb_Styling_Fix.md` | Historical instructional document; reference, not executable implementation | No patch |
| `code_intelligence/autocompleter.py` | Jedi completion worker | No patch |
| `code_intelligence/breadcrumb_symbols.py` | Python symbol ancestry for breadcrumbs | No patch |
| `code_intelligence/command_palette.py` | Command filtering and activation UI | No patch |
| `code_intelligence/command_registry.py` | Command metadata, availability and execution | No patch |
| `code_intelligence/definition_finder.py` | Jedi definition navigation worker | No patch |
| `code_intelligence/document_state.py` | Shared document identity, dirty views and disk metadata | No patch |
| `code_intelligence/documentation_popup.py` | Documentation popup and global event filter | No patch |
| `code_intelligence/file_watch_service.py` | File and parent-directory watches | Proposed edit |
| `code_intelligence/find_replace.py` | Document search and replacement UI | No patch |
| `code_intelligence/fold_model.py` | Pure Python and Markdown fold-level calculation | Proposed edit |
| `code_intelligence/folding_controller.py` | Debounced fold model to Scintilla fold metadata | Proposed edit |
| `code_intelligence/hover_helper.py` | Jedi documentation worker | No patch |
| `code_intelligence/indentation_helper.py` | Editor indentation key handling | No patch |
| `code_intelligence/jedi_guard.py` | Serialization boundary for Jedi operations | No patch |
| `code_intelligence/locations_panel.py` | Reference/definition result navigation UI | No patch |
| `code_intelligence/multi_tab_view.py` | Active split groups, tabs and editor ownership | No patch |
| `code_intelligence/references_finder.py` | Queued Jedi reference lookup and request invalidation | Proposed edit |
| `code_intelligence/signature_helper.py` | Jedi call-signature worker | No patch |
| `code_intelligence/snippet_catalog.py` | Python and Markdown snippet definitions | No patch |
| `code_intelligence/snippet_controller.py` | Snippet insertion, UTF-8 ranges and Tab navigation | No patch |
| `code_intelligence/snippet_parser.py` | Pure Unicode placeholder parser | Proposed edit |
| `code_settings/contrast.py` | Color contrast calculations | No patch |
| `code_settings/design_settings.py` | Preference parsing, persistence and editor application | No patch |
| `code_settings/settings_dialog.py` | Settings controls and returned values | No patch |
| `con_term/console_widget.py` | Process-output console UI | No patch |
| `con_term/terminal_widget.py` | PTY backend, pyte screen and Qt terminal rendering | No patch |
| `cozy/cat_controller.py` | Cat animation behavior and timers | No patch |
| `cozy/multi_tab_view.py` | Unused duplicate of active tab implementation | No patch |
| `cozy/neko.py` | Sprite loading and cat state | No patch |
| `cozy/overlays.py` | Visual effects overlays | No patch |
| `cozy/power_mode.py` | Typing effects, particles, glow and window shake | No patch |
| `git_implementation/git_service.py` | Git command boundary and repository status operations | No patch |
| `git_implementation/history.py` | History records and graph/lane model | No patch |
| `git_ui/commit_graph.py` | Commit history graph and selection UI | No patch |
| `main.py` | Application composition; actions, settings, documents, saves, sessions, preview, shutdown | Proposed edit |
| `markdown_editor/markdowncustomlexer.py` | Markdown token styling using shared theme/token base | Proposed edit |
| `markdown_editor/markdowneditor.py` | Markdown QScintilla widget, folds and snippets | Proposed edit |
| `markdown_python_editor/__init__.py` | Canonical application version | No patch |
| `markdowneditor_assets/__init__.py` | Active packaged asset resolver | No patch |
| `markdowneditor_assets/css/style.qss` | Application widget stylesheet | No patch |
| `markdowneditor_assets/icon_provider.py` | QIcon loading and caching | No patch |
| `markdowneditor_assets/icons/app-icon-256.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/app-icon.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/app-icon.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/cat/alert_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/alert_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/alert_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/alert_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/attack_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_10.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_11.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_10.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_11.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_idle_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/box_pop_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/cry_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/cry_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/cry_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/cry_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_10.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_11.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/dead_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/hurt_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/idle_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_10.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_11.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/jump_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/lay_down_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/party_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/party_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/party_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/party_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/sleep_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/sleep_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/sleep_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/sleep_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_6.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_7.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_8.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/stretch_9.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/type_excited_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/type_excited_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/type_excited_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_4.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/walk_5.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/wiggle_0.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/wiggle_1.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/wiggle_2.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat/wiggle_3.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/alert.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/attack.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/box.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/box_idle.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/box_pop.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/cry.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/hurt.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/idle.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/jump.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/lay_down.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/party.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/run_lay.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/sleep.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/stretch.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/type_excited.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/walk.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/cat_sheets/wiggle.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/checklist-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/checklist-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/checklist.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/checklist.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/close-icon.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/code-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/code-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/code.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/code.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/console-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/console-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/console.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/console.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/file.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/file.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/folder-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/folder-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/folder-icon-blue.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/folder.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/folder.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/outline-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/outline-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/outline.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/outline.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/resources.qrc` | Qt resource manifest | No patch |
| `markdowneditor_assets/icons/search-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/search-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/search-icon.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/search.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/search.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/settings-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/settings-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/settings.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/settings.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/terminal-active.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/terminal-active.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/icons/terminal.png` | Raster icon/sprite; PNG chunk CRC and compressed data checked | No patch |
| `markdowneditor_assets/icons/terminal.svg` | Vector UI asset; XML structure checked | No patch |
| `markdowneditor_assets/paths.py` | Unused alternate asset resolver | No patch |
| `markdowneditor_assets/themes/bloodmoon_.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/forest_.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/hacker.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/midnight_.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/sunset_.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/theme.json` | Packaged selectable theme; JSON schema/style keys checked | No patch |
| `markdowneditor_assets/themes/theme_factory.py` | Theme JSON generation | No patch |
| `pyproject.toml` | Build, dependency, package-data, entry-point and lint configuration | Proposed edit |
| `python_editor/custompythonlexer.py` | Theme base class, Python fallback lexer, optional Cython routing | Proposed edit |
| `python_editor/git_integration.py` | Editor integration with Git operations | No patch |
| `python_editor/lexer_fast.c` | Generated Cython output, provenance and integration review only | No patch |
| `python_editor/lexer_fast.pyx` | Optional native Python-lexer algorithm | No patch |
| `python_editor/python_runner.py` | QProcess Python execution and output signals | No patch |
| `python_editor/pythoneditor.py` | Python QScintilla widget, diagnostics and intelligence integration | Proposed edit |
| `python_editor/setup.py` | Optional Cython extension build | No patch |
| `resources_rc.py` | Generated Qt resource module | No patch |
| `ruff_implementation/diagnostics_manager.py` | Merged provider diagnostic state | No patch |
| `ruff_implementation/diagnostics_model.py` | Diagnostic records and severity helpers | No patch |
| `ruff_implementation/ruff_diagnostics_model.py` | Ruff protocol diagnostic conversion | No patch |
| `ruff_implementation/ruff_diagnostics_view.py` | Scintilla markers, annotations and diagnostic ranges | No patch |
| `ruff_implementation/ruff_lsp_client.py` | Ruff process, JSON-RPC transport and lifecycle | No patch |
| `ruff_implementation/ruff_lsp_controller.py` | Per-document Ruff synchronization and requests | No patch |
| `ruff_implementation/workspace_edit.py` | LSP edit conversion and application | No patch |
| `scripts/preview_git_history.py` | Git history preview utility | No patch |
| `scripts/verify_wheel.py` | Release archive content/version assertions | Proposed edit |
| `side_bar_widgets/breadcrumbs.py` | Path and symbol breadcrumb UI | No patch |
| `side_bar_widgets/code_outline.py` | Python outline model and navigation | No patch |
| `side_bar_widgets/comparison_dialog.py` | Immutable before/after comparison panes | Proposed edit |
| `side_bar_widgets/empty_states.py` | Reusable empty-state UI | No patch |
| `side_bar_widgets/file_manager.py` | Project tree, rename, staged delete and drop operations | No patch |
| `side_bar_widgets/fuzzy_searcher.py` | Workspace search worker and result navigation | No patch |
| `side_bar_widgets/problems_panel.py` | Merged diagnostics UI and navigation | No patch |
| `side_bar_widgets/status_item.py` | Clickable status-bar items | No patch |
| `tests/test_python_runner.py` | Regression tests: python runner | No patch |
| `tests/test_release_contract.py` | Regression tests: release contract | No patch |
| `tests/test_snippet_parser.py` | Regression tests: snippet parser | No patch |
| `tests/test_terminal_widget.py` | Regression tests: terminal widget | No patch |
| `title_bar.py` | Unused custom title-bar widget | No patch |
