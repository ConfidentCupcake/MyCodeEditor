<!-- mycodeeditor-guide:1 -->
# MyCodeEditor: build interactive learning guides and detachable tabs

**Learning implementation guide · 27 November 2026 · English explanations, with your requested exercise-card interaction**

**Source baseline:** [ConfidentCupcake/MyCodeEditor, commit 3db6786](https://github.com/ConfidentCupcake/MyCodeEditor/commit/3db6786f35abb522ddbf9fb461efcab2c1fc051a), inspected from `main`. This guide uses the code actually present at that commit. Your local changes may differ: compare the named method and surrounding source before editing.

You will build two connected features: a Markdown learning guide with an interactive preview in its own tab, and tabs that can move between the main window and floating windows on other monitors. The exercises teach the implementation. Small worked examples and expandable solutions support your work; there is no finished application to transcribe.

## Your agreed requirements

| Area | Target behavior |
| --- | --- |
| Learning | Substantial explanations; documentation-reading tasks; small examples; progressively harder programming exercises; section quizzes |
| Checkpoints | Click in the preview; update the Markdown source; use normal Save to persist progress |
| Solutions | Expandable hints and solutions; attempt the task before opening them |
| Quiz cards | Labelled text inputs, **Antworten überprüfen**, per-answer feedback, and **Zurücksetzen**, following your supplied example |
| Guide tab | Its own source/preview page, detachable just like a source-file tab |
| Tab movement | Reorder; drag into a floating window; combine tabs there; drag back |
| Closing | Close documents using unsaved-change prompts; closing a floating window does not automatically redock its tabs |
| Startup | Retain existing restoration for files in the main window; do not persist floating-window placement or reopen detached-only tabs |
| Documentation | Ordinary browser links and exact repository references; no new in-editor file/method navigation feature |
| Verification | Commands you run yourself; no command-execution button in the guide |

**Important starting point:** a `.md` file is content, not an application. The inspected preview currently has neither quiz evaluation nor checkpoint writeback. The `guide-quiz` blocks and checkpoint markers in this file define the small format you will implement. Until Chapters 05–08 are implemented and connected, read questions as text, expand solutions in a compatible viewer, and change `[ ]` to `[x]` in the source before saving. Existing MyCodeEditor also strips `<details>` from its preview; Chapter 05 addresses that. This document does not claim those controls already work.

Only checkpoint completion is persisted in the Markdown document. Quiz answers and feedback are temporary practice state; resetting a quiz clears its answers and feedback, not your checkpoints. This keeps the required progress saving separate from answer storage.

## Course route

| Chapter | You learn | Observable milestone |
| --- | --- | --- |
| [01](#chapter-01-read-the-editor-before-changing-it) | Read the actual architecture and API documentation | Trace a document from open through close |
| [02](#chapter-02-define-a-small-explicit-guide-format) | Parse checkpoint and quiz records without changing source | Stable IDs and exact source positions |
| [03](#chapter-03-make-checkpoints-undoable-and-saveable) | Edit a checkpoint through QScintilla | One undoable change, normal Save and conflict handling |
| [04](#chapter-04-build-answer-checking-with-useful-feedback) | Validate and evaluate quiz data | Correct, incorrect, and unanswered feedback |
| [05](#chapter-05-render-readable-lessons-and-exercise-cards) | Render Markdown plus trusted controls | Dropdowns and quiz cards in a local HTML shell |
| [06](#chapter-06-connect-the-preview-to-the-correct-document) | Connect JavaScript to Python | Preview clicks update the correct live document |
| [07](#chapter-07-give-a-guide-its-own-travelling-preview) | Separate tab pages from source editors | Guide preview travels with its source editor |
| [08](#chapter-08-coordinate-one-workspace-across-several-windows) | Route actions across windows | Save, lookup, and language services find detached editors |
| [09](#chapter-09-move-a-tab-as-one-reversible-transaction) | Transfer a live tab transactionally | Undo, document identity, flags, and services survive |
| [10](#chapter-10-turn-mouse-movement-into-tab-movement) | Implement mouse gestures and monitor placement | Drag out, combine, reorder, and return |
| [11](#chapter-11-close-safely-and-restore-only-the-main-window) | Coordinate closing and session persistence | Correct prompts and main-window-only restoration |
| [12](#chapter-12-integrate-and-prove-the-complete-behavior) | Integrate, package, and verify | An acceptance-tested feature in your own code |

Read in order. Early Qt exercises can run in a small local test harness before they are wired into `MainWindow`. Do not wire a call to a new class before writing and testing that class.

## Working setup

Run from your existing checkout, using the same virtual environment that already runs MyCodeEditor. These are PowerShell commands; they do not reset your changes:

```powershell
git status --short
git rev-parse HEAD
git switch -c feature/interactive-guides-detachable-tabs
python -m pip install -e ".[test]"
python -m pytest -q
```

The test extras come from the inspected `pyproject.toml`; they include pytest and pytest-qt. Record pre-existing failures before changing code. A baseline test failure is not automatically caused by this feature. If the branch already exists, switch to it rather than trying to create it twice. Do not overwrite uncommitted work to match the pinned commit.

Suggested location for this learning document: `ImplementationGuides/MyCodeEditor_Learning_Guide_Interactive_Guides_and_Detachable_Tabs.md`. This is a proposed new filename in an existing directory, not an already implemented feature.

## File inventory — build these gradually

| Operation | Exact project-relative path | Responsibility |
| --- | --- | --- |
| CREATE | `code_intelligence/guide_model.py` | Pure checkpoint/quiz parsing and answer comparison |
| CREATE | `code_intelligence/guide_render.py` | Markdown rendering and serializable presentation model |
| CREATE | `code_intelligence/guide_bridge.py` | Narrow WebChannel slots bound to one editor |
| CREATE | `code_intelligence/guide_tab.py` | Composite source/preview tab and controlled web page |
| CREATE | `code_intelligence/workspace_tabs.py` | QWidget facade over main and floating tab hosts |
| CREATE | `code_intelligence/floating_editor_window.py` | Lightweight floating window; no duplicate application services |
| CREATE | `code_intelligence/detachable_tab_bar.py` | Mouse gesture state, drop target detection, reorder requests |
| CREATE | `markdowneditor_assets/guide/shell.html` | Fixed local HTML shell |
| CREATE | `markdowneditor_assets/guide/guide.js` | Render controls, bridge calls, feedback, reset |
| CREATE | `markdowneditor_assets/guide/guide.css` | Readable lessons and exercise cards |
| MODIFY | `code_intelligence/multi_tab_view.py` | Explicit editor/page mapping and local tab-transfer helpers |
| MODIFY | `main.py` | Creation, action routing, preview integration, closing, main-only session |
| MODIFY | `python_editor/pythoneditor.py` | Use the stable application-service owner after detaching |
| MODIFY | `ruff_implementation/ruff_lsp_controller.py` | Clear diagnostics through the stable owner |
| MODIFY | `pyproject.toml` | Include new HTML, JS, and CSS runtime assets |
| MODIFY | `scripts/verify_wheel.py` | Verify new packaged assets and modules |
| CREATE | `tests/test_guide_model.py` | Pure parser/evaluator cases |
| CREATE | `tests/test_guide_bridge.py` | Revision, undo, and save behavior |
| CREATE | `tests/test_workspace_tabs.py` | Identity, routing, transfer, close/session regressions |
| CREATE | `tests/test_guide_render.py` | Sanitization and control rendering boundaries |
| KEEP | `code_intelligence/document_state.py` | Reuse shared identity and dirty-state ownership |
| KEEP | `markdown_editor/markdowneditor.py` | Reuse its existing editor as the guide's source buffer |
| KEEP | `ruff_implementation/provider_bridge.py`, `ruff_implementation/spelling.py` | Keep one application-level service instance |

All CREATE paths above were absent from the inspected repository. Do not edit `cozy/multi_tab_view.py`: `main.py` imports **`code_intelligence.multi_tab_view`**. Do not rename that package to the older spelling `code_inteligence` found in some historical material.

## Reading documentation without copying an application

For each API: identify its class, input types, result, ownership/lifetime effects, and emitted events. Write a two-line experiment that isolates the behavior. Then decide how it fits your method's contract.

Qt's public documentation currently resolves many pages to Qt 6. The project uses **PyQt5 / Qt 5.15**. The links below explain shared concepts, but check member availability in your installed PyQt5 and use PyQt5 imports and spelling: `QDrag.exec_()` if you explore native drag, `event.pos()` / `globalPos()` for mouse events, `Qt.MoveAction`, and `PyQt5.QtWebEngineWidgets.QWebEnginePage`. Do not copy Qt 6-only APIs or PySide6 imports.

```powershell
python -c "from PyQt5.QtCore import QT_VERSION_STR, PYQT_VERSION_STR; print(QT_VERSION_STR, PYQT_VERSION_STR)"
python -c "from PyQt5.QtWebChannel import QWebChannel; from PyQt5.QtWebEngineWidgets import QWebEnginePage; print(QWebChannel.__name__, QWebEnginePage.__name__)"
```

These checks confirm the selected interpreter can import the required bindings; they do not prove the GUI feature works.

# CHAPTER 01: Read the editor before changing it


## LESSON 01 — A document, an editor, and a tab are different things

**Prerequisite:** Python classes, objects, attributes, and method calls. **Goal:** explain what must survive a tab move.

The file on disk is a saved representation of text. The open buffer can contain unsaved edits. A QScintilla editor displays that buffer, and the tab group decides where the widget appears. Recreating an editor from the disk file during a move would replace the current buffer with an older saved representation. Even copying `editor.text()` into a new editor loses other state unless you rebuild it deliberately.

Your application already has a more useful model: `DocumentState` holds shared path/dirty/revision metadata, `TabState` holds per-view flags, and `_duplicate_view()` shares a `QsciDocument`. A move needs to preserve the same view. A duplicate creates another view over the same document. Closing removes a view and may transfer language-service ownership. These are three separate operations.

Read [`DocumentState` in `code_intelligence/document_state.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/document_state.py#L14), [`DocumentStateStore.attach` in `code_intelligence/document_state.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/document_state.py#L53), and [`MainWindow._duplicate_view` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3663). Write down where the text is stored: `DocumentState` does not itself contain the entire editable text buffer.

### Small example: identity versus equal content

```python
first = {"text": "unsaved change"}
same = first
copy = dict(first)
assert same is first
assert copy == first
assert copy is not first
```

`is` asks whether two variables refer to the same object. `==` asks whether values compare equal. A valid tab-transfer test needs identity checks as well as text equality. A text-only assertion could pass after the undo history and service owner were accidentally replaced.

### Trace the real call paths

| Concern | Read these existing symbols in order | Question to answer |
| --- | --- | --- |
| Open | `MainWindow.set_new_tab` → `_connect_editor` → `_attach_document_view` | When does the view become associated with shared state? |
| Dirty | `_on_editor_text_changed` → `DirtyViews.add` → `DocumentStateStore.set_dirty` | Who refreshes the title and revision? |
| Save | `save_file` → `_save_editor_to_path` → `_retarget_document` / `mark_editor_clean` | Where do external-change checks and atomic replacement happen? |
| Close | `close_editor` → `_detach_document_view` → `_dispose_editor` | Which calls would be harmful during a move? |
| Placement | `MultiTabView.add_editor` / `move_editor` | Which objects are moved and which metadata is copied? |

Source reference: [`MultiTabView.move_editor` in `code_intelligence/multi_tab_view.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/multi_tab_view.py#L245). Its destination is currently restricted to `self._groups`, so it moves between groups within that one host. `setMovable(True)` in `_create_group()` already enables tab reordering; it does not implement your floating windows.

### Documentation task

Open [QTabWidget](https://doc.qt.io/qt-6/qtabwidget.html), search for `removeTab`, then read `addTab` and `insertTab`. Write one sentence about whether removal deletes the page and one about who owns the page after insertion. Check those behaviors with two QTabWidgets in a small harness before touching the application.

## Jetzt bist du dran — three exercises

**A · Beginner:** Trace what happens when you type into an existing `.md` file and press Ctrl+S. List the responsible methods and the state transition from clean → dirty → clean. Success: you identify the disk write separately from title updates.

<details markdown="1">
<summary>Hint A</summary>

Start at `editor.textChanged.connect(...)` inside `_connect_editor`, not at the menu action.

</details>

<details markdown="1">
<summary>Solution A</summary>

`textChanged` reaches `_on_editor_text_changed`; `DirtyViews.add` delegates to `DocumentStateStore.set_dirty`. That emits state changes used for titles. `save_file` selects the target; `_save_editor_to_path` checks current disk data, encodes and atomically writes, then retargets and marks clean. The preview does not own the disk save.

</details>

**B · Intermediate:** In a scratch test, move a QWidget from one QTabWidget into another. Assert that the destination contains the original object. Then explain why this is only a learning experiment, not the completed editor-transfer implementation.

<details markdown="1">
<summary>Solution B</summary>

Record the source index, hold a reference to the page, remove that tab, and insert the same page in the destination. Compare with `is`. Your application also needs title/icon/tooltip, focus bookkeeping, signals, window lifetime, and failure rollback. The simple experiment intentionally isolates ownership only.

</details>

**C · Challenge:** Explain why calling `_detach_document_view` while dragging is wrong, despite the word “detach” in its name. Success: identify at least two concrete consequences in its body.

<details markdown="1">
<summary>Solution C</summary>

That method removes document/view associations and shuts down or transfers the Ruff synchronizer. It can also record a recently closed tab. Window detachment should do none of those things: the editor remains open and attached to its document.

</details>

### Verification

Record the baseline `python -m pytest -q` outcome. Add your identity experiment to a disposable harness or a focused pytest-qt test. Do not mark a feature implemented merely because the harness can move a plain QWidget.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which operator checks that two variables refer to the same Python object?
2. Which existing class owns shared dirty/path metadata?
3. Does QTabWidget.removeTab delete the page widget? Answer yes or no.

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-01",
  "title": "Jetzt bist du dran — Chapter 01",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which operator checks that two variables refer to the same Python object?",
      "accepted": [
        "is"
      ],
      "explanation": "Equal text does not prove that the editor or undo history survived."
    },
    {
      "id": "q2",
      "label": "Which existing class owns shared dirty/path metadata?",
      "accepted": [
        "DocumentState"
      ],
      "explanation": "TabState instead holds per-view pin and preview flags."
    },
    {
      "id": "q3",
      "label": "Does QTabWidget.removeTab delete the page widget? Answer yes or no.",
      "accepted": [
        "no"
      ],
      "explanation": "Removal and widget destruction are separate operations; keep a live reference during a transfer."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. is** — Equal text does not prove that the editor or undo history survived.

**2. DocumentState** — TabState instead holds per-view pin and preview flags.

**3. no** — Removal and widget destruction are separate operations; keep a live reference during a transfer.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c01-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c01-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c01-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 02: Define a small, explicit guide format


## LESSON 02 — Parse content without losing its source location

**Prerequisite:** Chapter 01; lists, dictionaries, regular expressions, dataclasses. **Goal:** identify a checkpoint reliably even after preceding paragraphs change.

The preview must send a stable identity, not a visual line number. A user can insert a paragraph above a task while a preview is still visible. A line number captured during an earlier render can then point at unrelated text. Give each checkpoint an explicit ID and reparse the current source before applying changes.

**CREATE `code_intelligence/guide_model.py`.** This module is pure Python: no Qt imports, widgets, disk writes, or JavaScript. That separation lets you test parsing without starting WebEngine.

### Format contract for this course

The first line is `<!-- mycodeeditor-guide:1 -->`. Checkpoints use one top-level line with a trailing marker:

```markdown
- [ ] I verified undo after moving a tab. <!-- checkpoint:move-undo -->
```

The ID contains ASCII letters, digits, `_` or `-`, begins with a letter, and is unique within the guide. `[x]` and `[X]` mean completed; a write uses lowercase `x`. Preserve the rest of the line exactly. Unmarked Markdown task lists remain ordinary document content.

Quizzes use a top-level HTML comment beginning with `<!-- guide-quiz:1` on its own line, followed by JSON and a closing `-->` on its own line. Its schema appears in Chapter 04. A normal Markdown viewer hides this data, so it does not expose the answer key before you open the solution. The source remains editable and readable. This is an application format defined by the course; `guide-quiz` is not a built-in Python-Markdown extension or a package to install. In JSON strings, encode `<` as `\u003c` when authoring quiz data, so markup-like answers cannot terminate or nest the HTML comment.

Recognize controls only outside ordinary fenced code. Track backtick and tilde fences, their opening length, and a closing run of the same character at least that long. Allow zero to three leading spaces. Do not treat indented code or blockquote/list-nested examples as active controls. Course controls live at the top level, outside raw HTML blocks such as `<pre>` and `<details>`; solutions may contain fenced examples, which remain examples. Detect the explicitly supported HTML containers and suppress control parsing inside them. This is a deliberately restricted authoring format, not an attempt to implement all of Markdown.

Use `splitlines(keepends=True)` so CRLF and LF are not normalized by the parser. Track each line's starting character offset in the original string. For a checkpoint, retain `id`, `label`, `checked`, the zero-based source line, and the character offset of the single marker character inside brackets. For quizzes retain the block's full start/end spans so rendering can replace it without reparsing HTML.

### Small example: match one eligible line

```python
import re

CHECKPOINT = re.compile(
    r"^ {0,3}- \[(?P<mark>[ xX])\] (?P<label>.+?) "
    r"<!-- checkpoint:(?P<id>[A-Za-z][A-Za-z0-9_-]*) -->[ \t]*$"
)
line = "- [ ] I tested undo. <!-- checkpoint:undo-test -->"
match = CHECKPOINT.fullmatch(line)
assert match is not None
assert match.group("id") == "undo-test"
assert match.start("mark") == 3
```

`r"..."` prevents Python string escaping from consuming the regex backslashes. Named groups make the data meaning explicit. `match.start("mark")` identifies the one character to replace. This regex handles **one already eligible line**; the fence/HTML scanner decides whether it is eligible. It is not the entire parser.

### Your method contracts

| Symbol to write | Contract |
| --- | --- |
| `Checkpoint` | Immutable record of ID, label, state, line, and marker character offset |
| `QuizField`, `Quiz` | Immutable validated records; defined in Chapter 04 |
| `GuideModel` | Checkpoints, quizzes, source spans, and parse errors for one source snapshot |
| `parse_guide(source: str)` | Scan once; collect records; reject duplicate IDs; return structured errors with line numbers |
| `checkpoint_edit(source, checkpoint_id, checked)` | Reparse, find exactly one eligible checkpoint, return a single-character replacement edit; do not write disk |

Use a specific `GuideFormatError` for invalid interactive data. Malformed controls should produce readable warnings and disabled interaction rather than aborting the entire editor. An unterminated quiz comment is an error; do not silently consume the rest of the course. Recognize the exact quiz opening marker before skipping ordinary HTML comments, and ignore control-like text inside other comments. Unknown IDs are errors, never “find the nearest task.”

Read [Python `re`](https://docs.python.org/3/library/re.html) and [dataclasses](https://docs.python.org/3/library/dataclasses.html). Locate `fullmatch`, named groups, `span`, and `frozen=True`; connect each to one field in your model.

## Jetzt bist du dran — three exercises

**A · Beginner:** Write a function that returns all checkpoint IDs from a source string. Input includes two tasks and a normal paragraph. Success: IDs appear in source order and the original text is unchanged.

<details markdown="1"><summary>Hint A</summary>

Separate “is this a control?” from “what values did the control contain?” Keep the line scanner separate from the record constructor.

</details>

<details markdown="1"><summary>Solution A</summary>

Enumerate the original lines with endings preserved. Update the fence/HTML state first. For each eligible line, remove only its line ending for matching; append a record using the cumulative source offset plus `match.start("mark")`. Keep that offset based on the original line including its ending.

</details>

**B · Intermediate:** Add a fenced Markdown example containing a fake checkpoint. Then add a real task after the fence. Success: only the real task is interactive; repeat with a four-backtick outer fence containing three backticks.

<details markdown="1"><summary>Solution B</summary>

A Boolean “in code” alone is insufficient. Store the fence character and run length. Three backticks do not close a four-backtick fence. Do not scan lines inside an ordinary fence for checkpoint syntax.

</details>

**C · Challenge:** Reject duplicate checkpoint IDs and duplicate quiz IDs; handle LF, CRLF, an empty file, raw HTML examples, and a missing quiz closing marker. Success: errors have source line numbers and no edit changes an ambiguous record.

<details markdown="1"><summary>Solution C</summary>

Maintain separate ID sets for checkpoint and quiz namespaces. Record an error on the second occurrence. A model with ambiguous controls may still render ordinary prose, but its bridge must reject edits until corrected. Test source preservation with exact string equality, not stripped text.

</details>

### Verification

**CREATE `tests/test_guide_model.py`.** Use fixtures with duplicate IDs, ordinary code fences, tilde fences, CRLF, and a checkpoint whose label contains non-ASCII characters. After implementing the parser, run:

```powershell
python -m pytest -q tests/test_guide_model.py
```

Expected: each fixture tests recognition and original-source positions. A syntax check alone cannot establish either.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. What identifies a checkpoint across paragraph insertions: its ID or its line number?
2. What splitlines keyword preserves existing line endings?
3. Should a checkpoint example inside an ordinary code fence be interactive? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-02",
  "title": "Jetzt bist du dran — Chapter 02",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "What identifies a checkpoint across paragraph insertions: its ID or its line number?",
      "accepted": [
        "ID",
        "its ID"
      ],
      "explanation": "Source positions can change; resolve the stable ID against the current source."
    },
    {
      "id": "q2",
      "label": "What splitlines keyword preserves existing line endings?",
      "accepted": [
        "keepends",
        "keepends=True"
      ],
      "explanation": "Keeping endings allows offsets to refer to the unmodified source."
    },
    {
      "id": "q3",
      "label": "Should a checkpoint example inside an ordinary code fence be interactive? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "Code examples must remain literal and must not affect progress."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. ID** — Source positions can change; resolve the stable ID against the current source.

**2. keepends** — Keeping endings allows offsets to refer to the unmodified source.

**3. no** — Code examples must remain literal and must not affect progress.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c02-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c02-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c02-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 03: Make checkpoints undoable and saveable


## LESSON 03 — A preview click is an ordinary document edit

**Prerequisite:** Chapter 02 and the dirty/save trace. **Goal:** ticking a task modifies one character in the existing source buffer, then follows the existing Save lifecycle.

Do not open the guide file from JavaScript or write it directly from the bridge. Doing that would bypass unsaved text, encoding choices, external-file conflict detection, and undo history. The active source editor remains the authority. The browser is a view of a particular source snapshot.

Read [`MarkdownEditor.setTextSafely` in `markdown_editor/markdowneditor.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/markdown_editor/markdowneditor.py#L119). That method intentionally suppresses signals and clears modified state for loading. It is the wrong method for a user checkpoint action. The correct action edits the existing Qsci buffer and lets the already connected `textChanged` path mark it dirty.

### Edit contract

Your pure `checkpoint_edit()` returns a record such as `(start_character_offset, end_character_offset, replacement)`. Only the character between `[` and `]` changes. A no-op request for the current value should return no edit, so it creates neither an undo entry nor a misleading dirty change.

QScintilla's underlying Scintilla positions are UTF-8 **byte offsets**, while Python slicing uses Unicode character offsets. Calculate the byte position from the exact prefix. This matters when a German paragraph, an emoji, or a non-ASCII heading precedes the checkbox.

```python
source = "Überblick\n- [ ] Done. <!-- checkpoint:done -->\n"
character_offset = source.index("[ ]") + 1
byte_offset = len(source[:character_offset].encode("utf-8"))
assert byte_offset > character_offset
```

The `.encode()` call is not saving the file: it calculates Scintilla's internal position. The file's chosen BOM/EOL handling still belongs to `_encode_editor_text` and `_save_editor_to_path`.

### Implementation task: apply a one-character edit

**CREATE the checkpoint application helper in `code_intelligence/guide_bridge.py`**, before defining the bridge class in Chapter 06. Its inputs are the bound source editor and a validated edit record. Required behavior:

1. Reject a read-only source. A visually disabled checkbox is helpful, but Python must also enforce it.
2. Calculate target start/end in UTF-8 bytes from the current source snapshot.
3. Begin one undo action; set Scintilla target start/end; replace the target; end the action in `finally`.
4. Preserve selection and viewport: record Scintilla anchor/current positions and scroll, then adjust positions by the edit's byte delta if they were after the replacement. This particular replacement is one ASCII byte for one ASCII byte, so its delta is zero.
5. Allow normal editor change signals to run. Do not call `_connect_editor` again and do not manually increment the revision a second time.

Use `QsciScintilla.SCI_SETTARGETSTART`, `SCI_SETTARGETEND`, and `SCI_REPLACETARGET` through `SendScintilla`, or a tested QScintilla selection/replacement equivalent. Read the installed class help for the overload accepting bytes; check with a minimal editor before application integration:

```powershell
python -c "from PyQt5.Qsci import QsciScintilla; help(QsciScintilla.SendScintilla)"
```

The Scintilla target range is separate from the visible selection. That is why target replacement is useful for a click in the preview while keeping the source caret where the learner was working. Preserve the source editor object throughout.

### Revision contract

Each full guide render gets a generation token owned by its GuideTab. A checkpoint request contains that token, the checkpoint ID, and a Boolean desired state. Before editing, confirm the token and confirm the rendered source still equals `editor.text()`. If either check fails, reject the stale click and render the current state. Reparse the current source by ID even after this check.

This is separate from `DocumentState.revision`: the document revision changes for saves and metadata too. A page-generation check prevents a delayed callback from an old HTML render from changing a new view.

## Jetzt bist du dran — three exercises

**A · Beginner:** Implement the pure function returning the replacement span. Test unchecked → checked, checked → unchecked, and checked → checked. Success: the no-op produces no edit and every other character is identical.

<details markdown="1"><summary>Solution A</summary>

After resolving one record, compare `record.checked` to the desired Boolean. Return no edit if equal. Otherwise return the stored marker offset, offset + 1, and `"x"` or `" "`. Never use a global string replacement of `[ ]` because it would affect other tasks and code examples.

</details>

**B · Intermediate:** Apply a checkpoint edit in a MarkdownEditor with German text before it. Undo, then redo. Success: only the intended marker changes, and the undo operation preserves surrounding prose and line endings.

<details markdown="1"><summary>Solution B</summary>

Use the UTF-8 prefix length for Scintilla's position. Bracket the target replacement with `beginUndoAction()` and `endUndoAction()`. Let `textChanged` notify MainWindow in the integrated version. Do not reset the whole document with `setTextSafely`.

</details>

**C · Challenge:** Render a guide, edit its source, then submit the old generation's click. Repeat on a read-only file. Success: both requests are rejected; neither changes the buffer nor writes disk.

<details markdown="1"><summary>Solution C</summary>

Validate generation, snapshot equality, editor lifetime, and read-only state before resolving the ID. Reply with a structured rejection and current render state. The JS handler restores the authoritative checkbox state; it must not leave a false success indication.

</details>

### Verification

**CREATE `tests/test_guide_bridge.py`.** Use a temporary guide file. Tick, observe dirty title, Ctrl+S, reopen, and confirm the task is checked. Then modify the file externally before saving another task and confirm existing conflict handling still runs. A checkpoint click alone changes the buffer; Ctrl+S makes it durable.

```powershell
python -m pytest -q tests/test_guide_model.py tests/test_guide_bridge.py
```

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which encoding is used to calculate Scintilla byte positions here?
2. Which existing method is unsuitable for a user checkpoint edit: setTextSafely or beginUndoAction?
3. What ordinary keyboard shortcut persists checkpoint changes to disk?

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-03",
  "title": "Jetzt bist du dran — Chapter 03",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which encoding is used to calculate Scintilla byte positions here?",
      "accepted": [
        "UTF-8",
        "utf8"
      ],
      "explanation": "Python character offsets and UTF-8 byte offsets differ before non-ASCII text."
    },
    {
      "id": "q2",
      "label": "Which existing method is unsuitable for a user checkpoint edit: setTextSafely or beginUndoAction?",
      "accepted": [
        "setTextSafely"
      ],
      "explanation": "It is a loading helper that suppresses signals and marks the editor clean."
    },
    {
      "id": "q3",
      "label": "What ordinary keyboard shortcut persists checkpoint changes to disk?",
      "accepted": [
        "Ctrl+S",
        "Control+S"
      ],
      "explanation": "Clicks edit the source buffer; the existing Save path writes it."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. UTF-8** — Python character offsets and UTF-8 byte offsets differ before non-ASCII text.

**2. setTextSafely** — It is a loading helper that suppresses signals and marks the editor clean.

**3. Ctrl+S** — Clicks edit the source buffer; the existing Save path writes it.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c03-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c03-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c03-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 04: Build answer checking with useful feedback


## LESSON 04 — Translate your example into a programming exercise card

**Prerequisite:** Chapter 02; JSON, validation, pure functions. **Goal:** reproduce the answer/check/reset interaction without pretending a text field can judge an arbitrary program.

Your subnetting example has a problem statement, several labelled inputs, a check button, and reset. For this course, the same pattern asks targeted questions about code: name the state owner, predict a Boolean result, identify an API, or calculate the number of live views after an operation. Longer programming tasks remain exercises with tests and expandable reasoning. A correct spelling of a method name is evidence of recall, not proof you can implement the method.

### The quiz schema

Each hidden `guide-quiz:1` comment in this file contains one JSON object with these fields:

| Field | Type and validation | Meaning |
| --- | --- | --- |
| `version` | Integer exactly `1`; reject Boolean values | Schema version |
| `id` | Unique stable ID with the same character rules as checkpoints | Quiz identity |
| `title` | Nonempty string | Card heading |
| `prompt` | String | Exercise instructions |
| `fields` | Nonempty list, bounded to 20 items | Answer fields |
| `fields[].id` | Unique within the quiz | Identity for feedback |
| `fields[].label` | Nonempty string | Visible input label |
| `fields[].accepted` | Nonempty list of nonempty strings | Explicit accepted answers |
| `fields[].explanation` | Nonempty string | Feedback explaining the answer |

Accept only those declared keys. Limit each string to a reasonable documented bound, such as 2,000 characters, and each quiz block to 32 KiB. These are implementation limits for this small format, not existing repository settings. Fail with a readable authoring error if exceeded. Use `json.loads`; never `eval` or `exec`. Keep answers as strings even when the answer looks numeric, so an API name or a hexadecimal value is not coerced unexpectedly.

### A complete small evaluator building block

```python
def normalize_answer(value: str) -> str:
    return " ".join(value.strip().casefold().split())

def answer_status(answer: str, accepted: tuple[str, ...]) -> str:
    normalized = normalize_answer(answer)
    if not normalized:
        return "unanswered"
    if any(normalized == normalize_answer(item) for item in accepted):
        return "correct"
    return "incorrect"

assert answer_status("  DocumentState  ", ("DocumentState",)) == "correct"
assert answer_status("", ("DocumentState",)) == "unanswered"
assert answer_status("TabState", ("DocumentState",)) == "incorrect"
```

`strip` removes surrounding whitespace. `casefold` makes matching case-insensitive. `split` and `join` collapse repeated whitespace. This is appropriate for these short conceptual answers; do not use it to claim Python programs are equivalent. Case matters in real Python identifiers, so explain the convention on the quiz card.

**EXTEND `guide_model.py`.** Write `validate_quiz(raw) -> Quiz` and `evaluate_quiz(quiz, answers) -> list[FieldResult]`. Return results in declared field order. Missing answers become unanswered. Reject unknown field IDs and non-string answer values. Feedback includes field ID, status, and explanation; the UI displays the accepted answer after checking. Before checking, the presentation payload contains labels and prompts, not the answer key. The original Markdown necessarily contains the key: this is self-study, not a secure examination system.

Read [Python JSON](https://docs.python.org/3/library/json.html), especially decoding and `JSONDecodeError`. Then look at `type(value) is int` versus `isinstance(value, int)`: Python Booleans are integer subclasses, but `true` should not be accepted as schema version 1.

## Jetzt bist du dran — three exercises

**A · Beginner:** Implement normalization and three-state checking. Success: blank, incorrect, and correct answers are distinguishable, including accepted aliases like `Ctrl+S` / `Control+S`.

<details markdown="1"><summary>Solution A</summary>

Use the small evaluator above as a reference after your attempt. Compare normalized complete strings. Substring matching would incorrectly accept `not DocumentState` merely because it contains a valid answer.

</details>

**B · Intermediate:** Validate a quiz with two fields. Introduce a duplicate field ID, empty accepted list, wrong schema version, Boolean version, and invalid JSON. Success: each failure is reported with the quiz/block location rather than crashing the UI.

<details markdown="1"><summary>Solution B</summary>

Parse JSON first, then validate shape and values. Check exact version type, required/unknown keys, list bounds, per-field keys and ID uniqueness. Catch `JSONDecodeError` at the parser boundary; report your own `GuideFormatError` for schema violations. Do not catch every exception and return an empty successful quiz.

</details>

**C · Challenge:** Write a reset operation for the browser card. Success: it clears only that quiz's inputs, feedback, and score. It must not alter checkpoint progress, other quizzes, or the Markdown source.

<details markdown="1"><summary>Solution C</summary>

Keep transient answers in a map keyed by quiz ID. Delete that entry and clear its associated DOM elements. Reset requires no file write and no Python buffer edit. Invalidate any pending feedback request for that card so a late result cannot undo the reset.

</details>

### Verification

Extend `tests/test_guide_model.py` with evaluation and validation cases. Add a test proving unknown IDs fail. Test reset later in the browser shell; a pure Python test cannot prove a DOM input cleared.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which Python function parses the quiz JSON: eval or json.loads?
2. What status should an empty answer receive?
3. Should resetting one quiz clear saved checkpoints? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-04",
  "title": "Jetzt bist du dran — Chapter 04",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which Python function parses the quiz JSON: eval or json.loads?",
      "accepted": [
        "json.loads"
      ],
      "explanation": "Quiz content is data; it must not execute as Python."
    },
    {
      "id": "q2",
      "label": "What status should an empty answer receive?",
      "accepted": [
        "unanswered"
      ],
      "explanation": "Give distinct feedback instead of silently treating an unattempted question as completed."
    },
    {
      "id": "q3",
      "label": "Should resetting one quiz clear saved checkpoints? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "Transient quiz practice and durable completion markers have different responsibilities."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. json.loads** — Quiz content is data; it must not execute as Python.

**2. unanswered** — Give distinct feedback instead of silently treating an unattempted question as completed.

**3. no** — Transient quiz practice and durable completion markers have different responsibilities.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c04-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c04-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c04-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 05: Render readable lessons and exercise cards


## LESSON 05 — Content and controls have different origins

**Prerequisite:** Chapters 02–04; basic HTML and DOM concepts. **Goal:** show prose, code, dropdowns, and quiz cards in a predictable local preview.

The existing renderer is [`MainWindow._render_markdown_safely` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3007). It converts Markdown and sanitizes the result before assigning `innerHTML`. Its allowlist does not include `details`, `summary`, `input`, or `button`. Simply placing HTML inputs in a guide therefore cannot implement your example. Allowing arbitrary document scripts would also make every Markdown file an application extension.

Use a fixed application-owned HTML shell. The document contributes sanitized prose and validated quiz/checkpoint data. The shell's own JavaScript creates the interactive controls. Only application assets contain event handlers and bridge code.

### Files and contracts to write

**CREATE `guide_render.py`:** `render_guide(source) -> RenderModel`, with sanitized HTML blocks and validated control records in source order. Give it its own Markdown converter instance; do not import `main` for constants or share `MainWindow.md` between guide views. Keep heading IDs/TOC conversion over the complete document where possible. Placeholder tokens should be generated per render, inserted only at parser-owned source spans, then replaced by DOM mount nodes from the validated model. User prose that resembles a placeholder is not a control.

**CREATE `shell.html`:** a static local page with a content root, an error/status region, a stylesheet link, the Qt WebChannel script, and `guide.js`. **CREATE `guide.css`:** responsive lesson width, readable code overflow, labelled inputs, visible keyboard focus, text feedback in addition to color, and a compact progress count.

**CREATE `guide.js`:** DOM builders for checkpoint controls and quiz cards; delegated events; per-quiz transient state; render-generation tracking. Buttons use `type="button"` so Enter does not navigate or reload a form. Each input has an associated `<label>`. Feedback uses an `aria-live` region. A visible “3 of 4 correct” count complements individual explanations.

### Small DOM example

```javascript
const label = document.createElement("label");
const input = document.createElement("input");
input.type = "text";
input.id = "quiz-chapter-01-q1";
label.htmlFor = input.id;
label.textContent = "Which operator checks identity?";
```

`createElement` creates an element without interpreting a text string as markup. `textContent` puts a label on the page literally. Use the same approach for feedback and quiz titles. Reserve `innerHTML` for the prose fragment that has already passed through the sanitizer. Do not interpolate learner answers into HTML.

### Dropdowns

The course uses `<details markdown="1">` with `<summary>`. Enable `md_in_html` through Python-Markdown's `extra` extension, or explicitly if using a smaller extension set. Allow `details` and `summary` in the **guide renderer's** sanitized tag list. The `markdown` parsing attribute is consumed by the converter. Keep `script`, inline event attributes, arbitrary styles, iframes, and executable URLs excluded.

Read [Markdown inside HTML](https://python-markdown.github.io/extensions/md_in_html/) to understand why the attribute matters, and [Bleach fragment sanitization](https://bleach.readthedocs.io/en/latest/clean.html) to distinguish HTML sanitization from JavaScript serialization. Add `id` only where needed for safe heading anchors; do not let user-provided IDs impersonate application control roots.

### Render order and repaint behavior

Parse the full source first. Replace quiz spans with unique mount placeholders and checkpoint markers with presentation placeholders without changing the authoritative source. Convert Markdown, sanitize, then mount controls using the validated model. Preserve the prose position of each control; appending all quizzes at the bottom loses the section-by-section progression.

When a checkpoint succeeds, update that control and progress count without replacing the whole DOM. On a full source rerender, preserve quiz input strings, open `<details>` states, focused input/selection, and scroll where the same IDs still exist. Invalidate feedback for changed question definitions. A rapid checkbox click should not erase an answer the learner was typing.

Extract `guide-quiz` comments from source before Markdown conversion and sanitization. The normal sanitizer removes HTML comments, which is correct for prose but would otherwise discard your quiz data. Code-highlighter output is not a source of control metadata.

## Jetzt bist du dran — three exercises

**A · Beginner:** Render a lesson with one fenced code example and a dropdown solution. Success: code remains literal, the solution expands, and the heading order stays intact.

<details markdown="1"><summary>Solution A</summary>

Use a converter with `extra`, then sanitize with a presentation allowlist that includes `details` and `summary`. Do not add script permission to make dropdowns work: native `<details>` does not require a document-supplied script.

</details>

**B · Intermediate:** Build a card with three inputs and check/reset buttons from validated quiz data. Success: Tab reaches controls in order, empty answers show “unanswered,” and resetting one card leaves another untouched.

<details markdown="1"><summary>Solution B</summary>

Construct each card with DOM APIs; key it by quiz ID, and key inputs by field ID. Register listeners once in the shell. Bind feedback to the same IDs instead of depending on element order after rerendering.

</details>

**C · Challenge:** Put `<script>`, an `onerror` attribute, and a fake quiz-control element in prose. Success: none becomes an active control or calls Python. Also check that an innocent `<details>` solution still works.

<details markdown="1"><summary>Solution C</summary>

Sanitize prose before insertion and do not allow the application's control data attributes through that sanitizer. The shell creates all active controls from validated records. A bridge request is checked against the current model even if the DOM were manipulated.

</details>

### Verification

**CREATE `tests/test_guide_render.py`.** Test the sanitized output and the control model separately. Manually verify keyboard navigation and card reset in a local browser/WebEngine harness. Pure HTML-string assertions do not establish visual behavior.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which HTML element provides a native expandable solution?
2. Which DOM property displays quiz labels literally: textContent or innerHTML?
3. Should guide-quiz extraction happen before or after Markdown conversion?

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-05",
  "title": "Jetzt bist du dran — Chapter 05",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which HTML element provides a native expandable solution?",
      "accepted": [
        "details",
        "\u003cdetails>"
      ],
      "explanation": "The summary labels the disclosure; the details element contains the hidden content."
    },
    {
      "id": "q2",
      "label": "Which DOM property displays quiz labels literally: textContent or innerHTML?",
      "accepted": [
        "textContent"
      ],
      "explanation": "Labels and feedback are text, while sanitized lesson prose is HTML."
    },
    {
      "id": "q3",
      "label": "Should guide-quiz extraction happen before or after Markdown conversion?",
      "accepted": [
        "before"
      ],
      "explanation": "Read the source comment before sanitization removes comments from the rendered prose."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. details** — The summary labels the disclosure; the details element contains the hidden content.

**2. textContent** — Labels and feedback are text, while sanitized lesson prose is HTML.

**3. before** — Read the source comment before sanitization removes comments from the rendered prose.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c05-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c05-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c05-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 06: Connect the preview to the correct document


## LESSON 06 — A small bridge with explicit lifetime

**Prerequisite:** Chapters 03–05; QObject signals/slots and asynchronous callbacks. **Goal:** the preview changes only its own source editor, including while another file has keyboard focus.

**EXTEND `guide_bridge.py` with `GuideBridge(QObject)`.** The constructor receives one source editor, access to its current validated model/render generation, and a reply/render callback. It must not look up `MainWindow.current_editor()` when the user ticks a guide: another source tab could be active then. Bind the bridge to the guide source at construction.

Use `QWebChannel` from `PyQt5.QtWebChannel` and expose the bridge with a fixed name such as `guideBridge`. Register it before loading the shell. Retain the channel and bridge as attributes of the owning guide tab. Qt parent ownership and Python references should both make the intended lifetime clear.

### Narrow API to implement

| Slot | Inputs | Result and side effects |
| --- | --- | --- |
| `setCheckpoint` | One JSON request: generation, ID, checked | Validate; apply one buffer edit; return current state or rejection |
| `checkQuiz` | One JSON request: generation, quiz ID, answers, request serial | Evaluate validated fields; return statuses and explanations; no buffer edit |
| `ready` | Shell-ready notification | Supply the latest model after channel initialization |

Declare JSON-string slots with `@pyqtSlot(str, result=str)` where a reply is needed. Decode the request, validate exact types (`checked` must be Boolean), and serialize a response. Keeping one JSON parameter simplifies the boundary and avoids accidental conversion of arbitrary JS objects. Limit request size and require known IDs. Give each pending quiz check a serial so reset/rerender can invalidate late replies.

### Small asynchronous example

```javascript
new QWebChannel(qt.webChannelTransport, function (channel) {
    const bridge = channel.objects.guideBridge;
    bridge.ready("{}", function (replyJson) {
        const reply = JSON.parse(replyJson);
        console.log(reply.status);
    });
});
```

This is a channel-initialization example; it is not a complete shell. The callback runs after the published objects are available. A bridge return value arrives through the callback, not as the immediate return from the JavaScript call. Disable checkpoint/quiz actions until both the page and channel are ready.

Read [QWebChannel](https://doc.qt.io/qt-6/qwebchannel.html) and [its JavaScript API](https://doc.qt.io/qt-6/qtwebchannel-javascript.html). Find `registerObject`, `qrc:///qtwebchannel/qwebchannel.js`, and the initialization callback. Use these concepts through the project's PyQt5 bindings.

### CREATE the controlled page in `guide_tab.py`

Define `GuideWebPage(QWebEnginePage)` before the full GuideTab widget. Load only the fixed local shell. Allow navigation to that shell and same-document fragments. For a user-clicked `http` or `https` documentation link, open the system browser using `QDesktopServices.openUrl`; reject navigation inside the privileged guide page. Reject other navigations, file-picker requests, and pop-up windows. Do not expose shell commands, arbitrary file paths, or Python evaluation slots.

Load the shell with its actual local file URL so relative `guide.js` and `guide.css` resolve. Keep the browser model independent of the Markdown file path. Put external documentation in the ordinary browser, where it cannot inherit this page's channel.

### Shutdown and delayed messages

On guide-tab shutdown, mark the bridge closed, invalidate the generation, stop the render timer, disconnect editor signals, deregister the bridge, and detach the channel before destroying the web page. A Python editor may have deferred worker cleanup; closing the guide shell must not destroy a source editor that the application is still retiring. Chapter 07 separates those lifetimes.

For queued callbacks, check that the tab is still alive and the generation/request serial still matches before applying UI updates. Avoid capturing a dead QWidget in a callback that will run later.

## Jetzt bist du dran — three exercises

**A · Beginner:** In a test shell, register a QObject with one slot that returns a string. Success: the page displays that reply only after channel initialization.

<details markdown="1"><summary>Solution A</summary>

Parent and retain both channel and bridge; call `page.setWebChannel(channel)`; load the Qt channel script; instantiate the JS channel once. Show “loading” until ready. A page `loadFinished` event alone does not prove the channel handshake completed.

</details>

**B · Intermediate:** Connect `setCheckpoint` to Chapter 03's helper. Open two guides and a Python file; interact with the first guide while the Python file was last active. Success: only the first guide changes.

<details markdown="1"><summary>Solution B</summary>

The bridge stores its own source-editor reference. It never obtains the target from the global current-editor selection. Global focus controls keyboard actions; the bridge's binding controls document edits from that page.

</details>

**C · Challenge:** Check a quiz and immediately reset it; close a guide while a reply is pending. Success: old feedback does not reappear and no deleted widget is accessed.

<details markdown="1"><summary>Solution C</summary>

Compare the response generation and request serial to current state. Reset increments the card's serial. Closing invalidates the page generation and closes the bridge. Reply handlers discard messages that no longer correspond to a live request.

</details>

### Verification

Run parser/render/bridge tests, then exercise the two-guide scenario manually. Confirm a checkbox changes the dirty title and can be undone; quiz checking does not dirty the file. Record WebChannel readiness failures separately from parser failures.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Should the guide bridge edit its bound source editor or the globally current editor?
2. What Qt class exposes the QObject bridge to the page?
3. Does checking a quiz need to modify the Markdown buffer? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-06",
  "title": "Jetzt bist du dran — Chapter 06",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Should the guide bridge edit its bound source editor or the globally current editor?",
      "accepted": [
        "bound source editor",
        "its bound source editor"
      ],
      "explanation": "The guide remains associated with its document while focus changes elsewhere."
    },
    {
      "id": "q2",
      "label": "What Qt class exposes the QObject bridge to the page?",
      "accepted": [
        "QWebChannel"
      ],
      "explanation": "The channel connects published QObject slots/signals to the JavaScript client."
    },
    {
      "id": "q3",
      "label": "Does checking a quiz need to modify the Markdown buffer? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "Quiz feedback is transient; only checkpoint changes edit the source."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. bound source editor** — The guide remains associated with its document while focus changes elsewhere.

**2. QWebChannel** — The channel connects published QObject slots/signals to the JavaScript client.

**3. no** — Quiz feedback is transient; only checkpoint changes edit the source.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c06-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c06-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c06-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 07: Give a guide its own travelling preview


## LESSON 07 — Composition without breaking existing editor APIs

**Prerequisite:** Chapters 01–06; QWidget layouts. **Goal:** make source and preview one movable tab page while keeping existing save, diagnostics, and editor functions connected to QScintilla.

In the baseline, `QTabWidget.widget(index)` is the editor itself. Many methods assume that widget has `.text()`, `.path`, `.getCursorPosition()`, and `.document()`. A `GuideTab(QWidget)` containing a source editor and QWebEngineView does not have that API. Passing it to `DocumentStateStore` would also create the wrong document identity.

Keep a clear distinction: **page** is the widget inserted into QTabWidget; **editor** is the existing QScintilla object used by application services. Ordinary source tabs may keep the editor as their page. A guide's page is a wrapper whose `source_editor` is the original MarkdownEditor.

### Build GuideTab

**EXTEND `code_intelligence/guide_tab.py` with `GuideTab(QWidget)`.** It owns `source_editor`, `web_view`, `bridge`, `channel`, and a single-shot render timer. Use a toolbar with Source / Preview / Split choices and a stacked/split layout. Default a recognized guide to Preview; the Source option gives you direct Markdown editing. In Split mode, source and preview remain inside the same detachable tab.

Recognize a guide by the exact first-line marker after decoding the optional UTF-8 BOM through the existing load path. Recognize only Markdown files, not `.py` files that happen to contain this comment. Offer a tab-context action “Open as Learning Guide” for an existing Markdown editor; this explicitly wraps the current buffer. On save/reopen, marker-bearing guides are recognized again. Do not classify every file inside `ImplementationGuides` as interactive solely by its folder name.

### Change MultiTabView deliberately

**MODIFY `code_intelligence/multi_tab_view.py`.** First add explicit helpers inside `MultiTabView`, after `active_group` and before `currentWidget`. Their contracts:

| New helper | Meaning |
| --- | --- |
| `page_for_editor(editor)` | Existing mapped tab page or the editor for an ordinary tab |
| `editor_for_page(page)` | `page.source_editor` for a known guide wrapper; otherwise the ordinary editor |
| `editor_at(group, index)` | Resolve a group's page to its source editor; return None for invalid index |
| `index_for_editor(group, editor)` | Call `group.indexOf(page_for_editor(editor))` |
| `wrap_guide(editor)` | Replace tab page in place without changing document attachment or reconnecting MainWindow signals |
| `release_page(editor)` | Remove placement mapping and return the page for transfer/cleanup; do not dispose its source |

Prefer an explicit map maintained by the tab host over guessing from arbitrary QWidget attributes. The guide wrapper is a known type. Keep the source → page and page → source associations synchronized when wrapping, unwrapping, moving, or converting a view.

Existing reference in [`MultiTabView.currentWidget` in `code_intelligence/multi_tab_view.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/multi_tab_view.py#L132):

```python
    def currentWidget(self):
        group = self.active_group()
        return group.currentWidget() if group is not None else None
```

After your helper exists, this compatibility method must resolve the page to an editor. `current_editor()` still returns the source editor. Apply the same translation in `all_editors`, `group_for_editor`, close-request handling, focus, title/tooltip access, move, and remove. `add_editor` gains an optional `page` argument, but still returns the editor. It must not reconnect an already connected `focused` signal on every transfer.

### Audit direct page access in MainWindow

| Existing method | Baseline expression to find | Required adaptation |
| --- | --- | --- |
| `_show_tab_context_menu` | `view = group.widget(index)` | Use `editor_at`; also translate the “Close to the Right” list |
| `_prepare_preview` | `view = group.widget(index)` | Resolve the source editor before querying `documents.tab(view)` |
| `_sort_tabs` | `group.widget(i)` and `group.indexOf(view)` | Sort editors, then move corresponding page indices |
| `_convert_editor` | `group.indexOf(view)` / `group.indexOf(new)` | Use editor/page helpers; preserve placement token across replacement |
| `_duplicate_view` | direct addition of newly shared editor | If duplicating a guide, create a fresh wrapper/bridge bound to the new view sharing the same QsciDocument |

Reference links: [`MainWindow._show_tab_context_menu` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L2301), [`MainWindow._prepare_preview` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3712), [`MainWindow._sort_tabs` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3743), [`MainWindow._convert_editor` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3067).

In `_convert_editor`, converting a guide's source to Python must release the guide wrapper and its bridge; the replacement becomes an ordinary Python page. Converting to Markdown does not make a guide unless the explicit guide rule applies. Preserve the current document-sharing semantics instead of constructing an independent text copy.

### Connect guide rendering in MainWindow

In `set_new_tab`, **after** `editor.setTextSafely(text)` and **after** `_connect_editor(editor)`, prepare the optional GuideTab page before the `add_editor` call. Do not change the existing reading/encoding transaction. The source still attaches to `DocumentStateStore` exactly once.

In `_on_current_editor_changed` and `render_preview`, suppress the main-window side preview for a source editor already hosted in a GuideTab. Its local preview handles rendering. In `sync_scroll`, likewise skip guide sources, so the main preview's scroll position is not changed by a detached guide.

The baseline `self._debounce` and `_preview_ready` belong to the **main** preview. Each GuideTab needs its own readiness and timer. Source changes schedule that tab's render even when it is inactive; dirty/read-only metadata changes update its controls too. There must be no dependency on “currently selected Markdown tab.”

## Jetzt bist du dran — three exercises

**A · Beginner:** Implement the mapping helpers and adapt `current_editor` / `all_editors`. Success: save/close still receive MarkdownEditor for a wrapped guide, never GuideTab.

<details markdown="1"><summary>Solution A</summary>

Translate at the tab-host boundary. `QTabWidget` continues to operate on pages; application code continues to operate on editors. Assert both identities explicitly in tests. Do not add dozens of forwarding methods such as `GuideTab.text()` to disguise the distinction.

</details>

**B · Intermediate:** Wrap an already-open, dirty guide without losing its undo history. Success: source is the same object before/after, document state is unchanged, and undo still works.

<details markdown="1"><summary>Solution B</summary>

Snapshot page position/title/icon/tooltip; remove only tab placement; parent the existing editor into the wrapper; insert the wrapper at that position; update mappings. Do not detach from the document store or call `_connect_editor` again.

</details>

**C · Challenge:** Duplicate a guide view, tick a checkpoint in one preview, then save from the other. Success: both previews reflect the shared source, both titles reflect dirty state, and saving persists once through existing document handling.

<details markdown="1"><summary>Solution C</summary>

Reuse `_duplicate_view`'s shared QsciDocument and DocumentState. Create one wrapper/channel per view. Each bridge checks its own render snapshot; a stale click on the second preview is rejected and refreshed. Never create an independent progress file per view.

</details>

### Verification

Test source/preview switching, dirty title, Save As, duplicate view, pinning, sorting, context menu close, and conversion. Use source object identity and document identity assertions. Verify only the guide's local preview refreshes after a checkbox action.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which object should DocumentStateStore track: GuideTab or its source editor?
2. What helper resolves a group/index to the source editor in this design?
3. Should wrapping an existing editor call _connect_editor again? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-07",
  "title": "Jetzt bist du dran — Chapter 07",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which object should DocumentStateStore track: GuideTab or its source editor?",
      "accepted": [
        "source editor",
        "its source editor"
      ],
      "explanation": "The store tracks the live editable view, not its visual wrapper."
    },
    {
      "id": "q2",
      "label": "What helper resolves a group/index to the source editor in this design?",
      "accepted": [
        "editor_at"
      ],
      "explanation": "Direct group.widget access returns the page, which may be a GuideTab."
    },
    {
      "id": "q3",
      "label": "Should wrapping an existing editor call _connect_editor again? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "Its MainWindow connections already exist; duplicate connections multiply side effects."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. source editor** — The store tracks the live editable view, not its visual wrapper.

**2. editor_at** — Direct group.widget access returns the page, which may be a GuideTab.

**3. no** — Its MainWindow connections already exist; duplicate connections multiply side effects.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c07-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c07-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c07-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 08: Coordinate one workspace across several windows


## LESSON 08 — Visual ownership is not service ownership

**Prerequisite:** Chapter 07 and Qt signal routing. **Goal:** add floating views without constructing another MainWindow and another set of application services.

Constructing `MainWindow()` for every floating tab would start more runners, watchers, language servers, settings/session owners, and shutdown paths. Instead, retain one MainWindow as application controller. A floating window is a lightweight QMainWindow with a MultiTabView host and window-local controls.

**CREATE `workspace_tabs.py` with `WorkspaceTabs(QWidget)`.** It contains `main_host = MultiTabView(self)` in a margin-free layout and a registry of additional hosts. Making it a QWidget preserves its use in the existing stacked widget and splitter. It is a facade: callers ask it for editors without needing to know which host owns their page.

**CREATE `floating_editor_window.py` with `FloatingEditorWindow(QMainWindow)`.** Its central host is another MultiTabView. Its constructor receives the workspace and the stable application controller. The workspace retains strong references to floating windows until cleanup. Reuse application styling, title, and icon; keep services on the controller. No session restoration takes place in this constructor.

### Required facade surface

| API | Scope/routing |
| --- | --- |
| `all_editors()`, `groups()` | Every registered host, in deterministic main-then-floating order |
| `main_editors()`, `main_groups()` | Main host only; session/welcome decisions |
| `current_editor()`, `active_group()` | Active host/group, with the last live editor retained while its menu or quiz input has focus |
| `host_for_editor`, `host_for_group` | Resolve the owning local host; no scanning external windows |
| `find_editor_by_path`, `focus_editor` | Search across all hosts; focusing raises/activates the owning window |
| `add_editor`, `remove_editor`, title/tooltip methods | Route to owning host, keeping public editor semantics |
| `editor_at`, `page_for_editor`, `index_for_editor` | Delegate the Chapter 07 mapping |
| `_create_group(after=None)`, `split_right`, `unsplit_active_group` | Route to the host owning `after` or the active editor |
| `register_host`, `unregister_host` | Connect host forwarding signals once; clean registry on destruction |
| `currentEditorChanged`, `closeEditorRequested`, `tabContextMenuRequested`, `editorMoved` | Facade signals using source-editor identity |

Do not make a local host's `all_editors()` recurse back through the workspace. Local hosts enumerate local groups. The workspace aggregates local results. When registering the initial host, avoid emitting callbacks into MainWindow before the rest of its UI is initialized.

### Exact MainWindow wiring point

**MODIFY imports in `main.py`:** replace the `MultiTabView` import with `WorkspaceTabs` from the new module after that class is implemented. Its only direct constructor use in the inspected `main.py` is in `set_up_body`.

Baseline:

```python
        self.tab_view = MultiTabView(self)
        self.tab_view.setContentsMargins(0, 0, 0, 0)
        self.tab_view.currentEditorChanged.connect(self._on_current_editor_changed)
```

Result for this small wiring edit:

```python
        self.tab_view = WorkspaceTabs(self)
        self.tab_view.setContentsMargins(0, 0, 0, 0)
        self.tab_view.currentEditorChanged.connect(self._on_current_editor_changed)
```

`WorkspaceTabs(self)` uses the MainWindow as both its QWidget parent and explicit controller, a contract you define in the new constructor. Keep the following close/context-menu signal connections, now connected to the facade. This is a dependency gate: make the facade's methods and signals available before applying this replacement.

### Fix the actual `.window()` dependencies

In [`MainWindow._connect_editor` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L878), assign a stable owner **before** `_attach_document_view`:

```python
        editor.application_controller = self
        self._attach_document_view(editor)
```

The inspected sources have three relevant lookups to adapt:

| File / method | Existing expression | Required stable lookup |
| --- | --- | --- |
| `python_editor/pythoneditor.py` / `contextMenuEvent` | `store = getattr(self.window(), "documents", None)` | Resolve `application_controller` first; get its document store |
| same file / `find_all_references` | `window = self.window()` | Use the stable controller for `_workspace_root` and `python_runner` |
| `ruff_implementation/ruff_lsp_controller.py` / `_clear_problem_rows` | `getattr(self.editor.window(), "diagnostics_manager", None)` | Get diagnostics manager from the editor's stable controller |

Keep a fallback to the actual window for editor-only harnesses that do not attach an application controller; explicitly handle an unavailable service instead of raising from a menu action. Reference: [`PythonEditor.find_all_references` in `python_editor/pythoneditor.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/python_editor/pythoneditor.py#L674) and [`RuffLspController._clear_problem_rows` in `ruff_implementation/ruff_lsp_controller.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/ruff_implementation/ruff_lsp_controller.py#L395).

### Focus and commands

Use host current-tab changes, editor focus, GuideTab activation, and floating `WindowActivate` events to update the workspace's active editor. A WebEngine input is a descendant of the guide page even though it is not the QScintilla source. Map its activation to that guide. Once set, preserve the last editor when the user clicks a menu/toolbar; do not return None simply because focus moved to a menu.

Audit Save, Save As, Undo/Redo, Copy/Cut/Paste, Find, Run, and conversion actions. When a quiz input has focus, text-editing shortcuts belong to that input; Ctrl+S still saves the guide source. Use the focused widget/web view for clipboard and local text operations, and use the workspace editor for file actions. Avoid duplicate application-wide shortcuts created once per floating window.

The existing FindReplaceBar belongs to MainWindow. For floating source editing, reparent that single bar to the active window before showing it, position it with coordinate mapping from the owning host, and retain the chosen target editor while bar inputs have focus. Before closing its current window, reparent the bar back to MainWindow. Its search handlers use the stable target rather than whatever another window last activated. For guide Preview, Ctrl+F can use WebEngine's `findText`; Source/Split uses the source find bar. See [`MainWindow.show_find_bar` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3122) and [`MainWindow._position_find_bar` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L2380). This keeps find functional without duplicating the application search implementation.

## Jetzt bist du dran — three exercises

**A · Beginner:** Aggregate editors from two local hosts. Success: each live editor appears exactly once and main-only enumeration excludes the second host.

<details markdown="1"><summary>Solution A</summary>

Keep an ordered host registry. Flatten each host's local result; assert an editor belongs to one host. If duplicates appear, repair registration/transfer ownership rather than hiding the bug with a set.

</details>

**B · Intermediate:** Open the same disk path while its editor lives in a floating host. Success: the existing editor's window is activated; no independent duplicate buffer is created.

<details markdown="1"><summary>Solution B</summary>

`set_new_tab` already asks `tab_view.find_editor_by_path`. Keep that call, but make the facade search every host and focus the matching window. Explicit “Duplicate View” remains the separate shared-buffer action.

</details>

**C · Challenge:** Move a Python view, invoke references and a quick fix, then save from its floating window. Success: the same service owner handles all three, with no second language-server instance.

<details markdown="1"><summary>Solution C</summary>

Use the stable controller attribute for service access. `editor.window()` should still return the correct visual top-level window for placement/dialog parenting; it should no longer be used to discover application services. Preserve language controller identity during a move.

</details>

### Verification

**CREATE `tests/test_workspace_tabs.py`.** Test routing with lightweight fake editors first; add real editor tests for the service-dependent paths. Check keyboard actions with the floating window active, not only by calling controller methods directly. Search the integrated code for remaining `.window()` service assumptions.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. How many application-level MainWindow service owners should this design create?
2. What new attribute keeps service ownership stable on an editor?
3. Should find_editor_by_path search only the main host or all hosts?

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-08",
  "title": "Jetzt bist du dran — Chapter 08",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "How many application-level MainWindow service owners should this design create?",
      "accepted": [
        "1",
        "one"
      ],
      "explanation": "Floating windows provide placement and local UI; services remain shared."
    },
    {
      "id": "q2",
      "label": "What new attribute keeps service ownership stable on an editor?",
      "accepted": [
        "application_controller"
      ],
      "explanation": "Visual reparenting changes window(), but this reference remains the application controller."
    },
    {
      "id": "q3",
      "label": "Should find_editor_by_path search only the main host or all hosts?",
      "accepted": [
        "all hosts",
        "all"
      ],
      "explanation": "Otherwise opening a detached file can create a second unsynchronized buffer."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. 1** — Floating windows provide placement and local UI; services remain shared.

**2. application_controller** — Visual reparenting changes window(), but this reference remains the application controller.

**3. all hosts** — Otherwise opening a detached file can create a second unsynchronized buffer.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c08-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c08-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c08-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 09: Move a tab as one reversible transaction


## LESSON 09 — Preserve the live page, then update placement

**Prerequisite:** Chapters 07–08. **Goal:** transfer a tab between registered hosts without recreating, closing, or reconnecting its editor.

**EXTEND MultiTabView with local extraction/insertion helpers** and **WorkspaceTabs with `transfer_editor(editor, destination_group, index=None)`**. The local helpers operate on placement only. The workspace orchestrates cross-host movement and reports one final active-editor state after all mappings agree.

Before writing code, define a `TabPlacement` record. It holds source host/group/index, page, editor, title, icon, tooltip, enabled state, tab text color/tab data if used, and destination insertion position. Pin/preview flags remain in `DocumentStateStore`; they should not be copied to a new TabState during a move.

Assign a process-local random token to each registered editor view and retain a token → live editor mapping in the workspace. The token survives movement and can survive editor-class replacement by updating the mapping. It is not a file path and is not serialized into the session. It gives gestures and close plans a stable way to refer to a view while tab indices change.

### Transaction algorithm to implement

1. Validate source membership and destination membership before any removal. Return a failure for a stale token or invalid group.
2. If source and destination are the same group, reorder using `tabBar().moveTab`; do not extract/reinsert or reconnect.
3. Snapshot placement and active-editor state. Mark the workspace as transferring so intermediate `currentChanged` events do not drive global UI or cleanup.
4. Remove the page from the source tab group while retaining Python references. Remove only source-host placement/focus tracking.
5. Insert the **same page** into the destination. Register its editor/page mapping and local focus tracking once. Restore title/icon/tooltip and other tab metadata.
6. On insertion failure, restore the source page at its original position and restore mappings/focus. Do not dispose anything.
7. On success, publish the final active editor, emit one editorMoved signal, then remove empty extra source groups. If the floating source window is now empty, schedule its cleanup after this event/gesture returns.
8. Clear transaction state in `finally`, including on rollback. Keep one empty group in an empty main host so it remains a valid drop target.

Qt tab-removal events fire while this is happening. Suppress aggregate side effects during the transaction and replay final state explicitly. Do not permanently block source-editor signals; source changes from unrelated actions must not be lost.

### Existing code to study, not paste wholesale

[`MultiTabView.move_editor` in `code_intelligence/multi_tab_view.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/multi_tab_view.py#L245) already records title, tooltip, and icon and moves the widget inside one host. Adapt those ideas into the local placement helpers. It currently rejects destinations outside its own `_groups`; merely deleting that check would leave event filters, group ownership, and active-host routing inconsistent.

[`MultiTabView._remove_empty_group` in `code_intelligence/multi_tab_view.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/code_intelligence/multi_tab_view.py#L289) removes and schedules deletion of an empty group. Delay this until insertion succeeds. If you delete the source group first, rollback has nowhere to return the page.

`add_editor()` currently connects `editor.focused`. For cross-host transfers, disconnect that specific old host slot before registering the new one, or centralize focus tracking so attachment happens once. Do not use a broad `disconnect()` that removes MainWindow's unrelated connections.

### What a move must never call

`_detach_document_view`, `_dispose_editor`, `editor.shutdown`, `setTextSafely`, and `MainWindow._connect_editor` are all inappropriate in this transaction. Their lifecycles are respectively document closure, destruction, worker shutdown, content loading, and initial application wiring. `DocumentState.views`, `analysis_owner`, QsciDocument, dirty flags, and undo history stay as they were.

### Test the invariant, not just the picture

```python
before_editor = editor
before_state = documents.document(editor)
before_controller = getattr(editor, "ruff_lsp", None)
# Perform your transfer here in the test harness.
assert editor is before_editor
assert documents.document(editor) is before_state
assert getattr(editor, "ruff_lsp", None) is before_controller
```

This is an assertion pattern, not a complete runnable transfer test. Your test must additionally verify destination membership, absence from the source, metadata, and undo behavior. For a guide, assert that its page and WebEngine view identities also survive.

## Jetzt bist du dran — three exercises

**A · Beginner:** Transfer an ordinary dirty source tab using a temporary “Move to test host” action. Success: text, selected range, and undo survive before implementing any mouse gesture.

<details markdown="1"><summary>Solution A</summary>

Make the action call the workspace transaction by editor identity. Proving movement independently of drag events makes later gesture failures much easier to diagnose. Remove the temporary harness action when the real gestures work.

</details>

**B · Intermediate:** Transfer a GuideTab with an expanded solution and a partly answered quiz. Success: the same page is reparented, preserving the preview's transient state and its bound source.

<details markdown="1"><summary>Solution B</summary>

Move the GuideTab page as a unit. Do not serialize its HTML or construct a new QWebEngineView from the Markdown file. Its channel, render generation, and DOM input state travel with it.

</details>

**C · Challenge:** Force destination insertion to fail in a test, then repeat 20 successful round trips. Success: rollback restores the original placement; later typing or clicking a checkbox triggers only one logical operation per view.

<details markdown="1"><summary>Solution C</summary>

Use a fake destination/helper that raises before committing insertion. Check both registries after rollback. For repeated transfers, count signal deliveries or observable edits rather than merely checking the absence of an exception. Duplicate focus/text connections often surface only after several moves.

</details>

### Verification

Run transfer tests without mouse simulation first. Include last-tab-out, last-tab-back, duplicate views sharing one document, dirty guide, read-only guide, and a pinned tab. Pinning changes close policy, not the fact that the page must retain its identity when moved.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Should a tab transfer move the same page or rebuild it from disk?
2. When should an empty source group be deleted: before or after successful insertion?
3. How many times should _connect_editor be called for an already connected editor during a move?

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-09",
  "title": "Jetzt bist du dran — Chapter 09",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Should a tab transfer move the same page or rebuild it from disk?",
      "accepted": [
        "same page",
        "the same page"
      ],
      "explanation": "Rebuilding can lose unsaved changes, undo history, preview state, and service ownership."
    },
    {
      "id": "q2",
      "label": "When should an empty source group be deleted: before or after successful insertion?",
      "accepted": [
        "after"
      ],
      "explanation": "Rollback must retain a valid original destination until the move commits."
    },
    {
      "id": "q3",
      "label": "How many times should _connect_editor be called for an already connected editor during a move?",
      "accepted": [
        "0",
        "zero"
      ],
      "explanation": "Movement changes placement, not initial application wiring."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. same page** — Rebuilding can lose unsaved changes, undo history, preview state, and service ownership.

**2. after** — Rollback must retain a valid original destination until the move commits.

**3. 0** — Movement changes placement, not initial application wiring.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c09-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c09-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c09-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 10: Turn mouse movement into tab movement


## LESSON 10 — Write the gesture as a state machine

**Prerequisite:** Chapter 09 must pass without mouse input. **Goal:** drag a tab out to another monitor, into an existing floating window, and back into the main window.

**CREATE `detachable_tab_bar.py` with `DetachableTabBar(QTabBar)`.** For this course, implement an application-local mouse gesture rather than a native file drag. Tabs are live widgets inside one process, and releasing over desktop space is an intentional “new window” action. This avoids treating every ignored native drag as a detach: a native ignored result could also mean Escape or an invalid drop.

Read [Qt drag concepts](https://doc.qt.io/qt-6/qdrag.html) as an alternative, then explain why this course keeps tab identity in a workspace registry rather than putting a filename into MIME data. You can later replace the gesture transport without rewriting Chapter 09's transaction.

### States and transitions

| State | Event | Next state / action |
| --- | --- | --- |
| Idle | Left press on a valid tab, excluding close button | Armed; remember token and global press position |
| Armed | Movement below drag threshold | Remain armed; normal click selection |
| Armed | Movement exceeds `QApplication.startDragDistance()` | Dragging; hold mouse capture and show a lightweight position indicator |
| Dragging | Mouse move | Resolve candidate group and insertion index using global coordinates |
| Dragging | Left release over a registered group | Call transfer/reorder transaction once |
| Dragging | Left release outside every application window | Create floating host, transfer, show on that screen |
| Dragging | Release inside the app but outside a valid target | Cancel; preserve placement |
| Armed/Dragging | Escape, source closed, lost capture, or application deactivation | Cancel and clear transient gesture state |
| Any completed/cancelled gesture | Cleanup | Idle; release capture/indicator |

Record the view token, not its tab index. If tabs are reordered while a gesture is armed, resolve the token to the live view before committing. A click on a close button must remain a close action. Middle/right clicks keep their existing behavior; they do not start a left-button drag.

### Precise integration point

In `MultiTabView._create_group`, create/install your custom bar before adding any tabs. The baseline begins:

```python
        group = QTabWidget(self)
        group.setTabsClosable(True)
        group.setMovable(True)
        group.setDocumentMode(True)
```

Your custom gesture handles both same-group reordering and cross-window moves. Set native movability to **False** for this implementation so two gesture engines do not compete. Construct `DetachableTabBar` with access to the workspace gesture coordinator and group; call `group.setTabBar(bar)` before tabs are inserted. The existing tab-context and close signals remain the source of menu/close behavior.

Implement `mousePressEvent`, `mouseMoveEvent`, and `mouseReleaseEvent` in that class. Install a temporary application event filter during an active gesture for Escape/cancellation and release it during cleanup. Preserve normal QTabBar behavior for a simple click; after a custom drag, reset the base pressed state without letting the base class perform a second move. Do not destroy the source tab bar inside its release handler; schedule empty-host cleanup after it returns.

### Target detection

Resolve `QApplication.widgetAt(global_position)` and walk parents to a registered group. A drop over that group's page body appends; a drop over its tab bar uses `tabAt` and the left/right half of the target tab to calculate insertion. Empty groups accept index 0. The workspace validates membership again just before committing.

Normalize a same-group destination when moving right because removal shifts subsequent indices. Alternatively use `moveTab(source_index, final_index)` directly after calculating the final position, which avoids remove/reinsert bookkeeping.

The main workspace must retain a reachable empty drop surface while floating tabs exist. If the welcome page hides that surface, either expose a drop target on the welcome page that resolves to `main_host`, or keep the empty workspace visible until the last floating tab closes. This guide uses the latter: the existing all-editor check in `_refresh_welcome` naturally keeps the workspace visible while any host has an editor.

### Multi-monitor coordinates

Mouse events inside a widget provide local coordinates. Convert or use `globalPos()` before comparing targets in different windows. Screens to the left or above the primary screen can have negative coordinates. Never clamp window X/Y to zero.

Use `QGuiApplication.screenAt(global_position)` with a primary-screen fallback. Place the new window near the release point and clamp its rectangle to that screen's `availableGeometry()`, accounting for window size. Show it and activate the moved editor after transfer succeeds. Do not persist this geometry; startup restoration is covered in Chapter 11.

## Jetzt bist du dran — three exercises

**A · Beginner:** Implement Armed versus Dragging with a threshold. Success: clicking a tab selects it and does not detach; tiny hand movement is still a click; the close button still closes normally.

<details markdown="1"><summary>Solution A</summary>

Compare the Manhattan distance between current global position and press position with `startDragDistance()`. Do not remove the tab during press or when merely entering Dragging. Keep visual drag state separate from the eventual transfer transaction.

</details>

**B · Intermediate:** Resolve drops into an existing window, including its empty tab group. Success: tabs combine in that window, order matches the drop position, and moving back works.

<details markdown="1"><summary>Solution B</summary>

Map the hovered widget to the registered group using parent relationships. Convert the global position to that group's tab-bar coordinates before calling `tabAt`. Use the workspace transaction for all actual moves; the gesture class should not independently mutate the document store.

</details>

**C · Challenge:** Test Escape, lost capture, dropping on a non-target toolbar, and a monitor left of the primary screen. Success: cancellations preserve the tab; desktop release creates one window at a visible position on the intended screen.

<details markdown="1"><summary>Solution C</summary>

Make cancellation an explicit state transition. Only a recorded left-button release outside all application windows can request a new window. Cleanup runs on every path. Negative screen coordinates are valid; clamp relative to the target screen's bounds, not the global origin.

</details>

### Verification

Test state transitions with QtTest/pytest-qt and fake positions/targets, then perform the real gesture on Windows across monitors. Headless tests cannot prove operating-system mouse capture, different DPI scaling, or actual second-monitor placement. Include repeated out/back gestures and closing a tab while a gesture is armed.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which QApplication method gives the platform drag threshold?
2. Which coordinates are shared across different windows: local or global?
3. Should Escape create a floating window? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-10",
  "title": "Jetzt bist du dran — Chapter 10",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which QApplication method gives the platform drag threshold?",
      "accepted": [
        "startDragDistance",
        "startDragDistance()"
      ],
      "explanation": "The threshold distinguishes ordinary clicks from deliberate dragging."
    },
    {
      "id": "q2",
      "label": "Which coordinates are shared across different windows: local or global?",
      "accepted": [
        "global"
      ],
      "explanation": "Local positions belong to one widget; targets in other windows need global positions."
    },
    {
      "id": "q3",
      "label": "Should Escape create a floating window? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "Cancellation leaves the tab in its original placement."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. startDragDistance** — The threshold distinguishes ordinary clicks from deliberate dragging.

**2. global** — Local positions belong to one widget; targets in other windows need global positions.

**3. no** — Cancellation leaves the tab in its original placement.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c10-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c10-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c10-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 11: Close safely and restore only the main window


## LESSON 11 — A floating window is not a new application

**Prerequisite:** Chapters 08–10; save and lifecycle tracing. **Goal:** window close respects unsaved text and application exit waits for existing workers, without saving a detached layout.

The baseline [`MainWindow.close_editor` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L2424) checks pinning, prompts when the last view of a dirty document is closed, detaches the document view, removes the tab, and disposes the editor. Its pinned branch returns True without removing the tab. A window-close implementation must therefore not interpret that return value alone as proof that every page closed.

### Extract explicit save targets

**MODIFY `main.py`** by extracting the existing `save_file` and `save_as` bodies into `save_editor(editor)` and `save_editor_as(editor)`. Keep `save_file()` and `save_as()` as menu wrappers that pass `current_editor()`. The save-to-path logic remains `_save_editor_to_path`; do not create a second writer for guides.

Read the complete existing [`MainWindow.save_as` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L2845) before changing it. Save As can change editor class and replace every view of a document. Make the workspace update its stable view-token mappings during `_convert_editor`; callers then resolve a token after saving instead of retaining a dead editor reference.

For ordinary single-tab closing, retain the existing pin behavior. Add an explicit window-close path that may close pinned tabs after appropriate document prompts: pinning prevents accidental tab close, not intentional application/window shutdown. Keep this distinction visible in method names/parameters rather than mutating pin flags temporarily.

### Preflight a floating-window close

In `FloatingEditorWindow.closeEvent`, ask the controller to close that host's view tokens. Implement a controller method such as `close_host(host) -> bool` with a two-phase plan:

1. Snapshot live tokens in the host and group them by shared DocumentState.
2. For each dirty document, prompt only if this close would remove its last live view across **all** hosts. Closing one duplicate while another stays open does not discard the shared buffer.
3. Save uses the explicit editor-save path. Cancel or a failed/cancelled save aborts removal of every planned tab. A save already completed stays saved; cancellation does not roll back successful disk writes.
4. Discard records a decision but does not clear global dirty state during preflight. If a later prompt is cancelled, the still-open buffer remains dirty.
5. After all decisions succeed, resolve the tokens again, remove their placements, detach document views, and dispose the editors. Allow window-close to close pinned pages. Do not prompt again during this commit phase.
6. Accept the window event only when the host has no pages. Otherwise ignore it. If the host was emptied by a transfer rather than close, use an internal cleanup flag so its empty close does not run this prompt path.

This requires explicit document/view scope. Prompting once per tab would ask twice about one shared buffer; checking only the active tab could lose another document's unsaved changes.

### Release wrappers and retire editors correctly

The workspace's final-removal API should return the removed page and editor. For a guide: stop its render timer, close/deregister the bridge, detach the source editor from the wrapper, then schedule the web page/wrapper for deletion. Pass the source editor to existing `_dispose_editor`. Ordinary editors have no extra wrapper to delete.

For Python, `_dispose_editor` retains the editor in `_retired_editors` until workers stop; do not let destruction of a floating window delete it first. Keep `_finalize_retired_editor` and `_background_work_running` as the application-level retirement mechanism. A placement transfer never enters this path.

### Main-window shutdown

Adapt [`MainWindow.closeEvent` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3379) to operate through the workspace's all-host enumeration. Its dirty document prompts already use `DirtyViews`; use explicit save targets to remove dependence on focus. Save the main session before destroying placements. Dispose all hosts' views, stop floating guide bridges, and close floating windows with an internal shutdown flag. Keep the existing application-service shutdown and worker polling; do not start an independent shutdown timer in each floating window.

Set a workspace closing flag after prompts succeed to reject new drags/open actions during shutdown. If prompts are cancelled, clear the flag and leave the workspace usable. Do not accept application exit while `_background_work_running()` reports live workers.

### Exact session-scope edit

In [`MainWindow.save_session` in `main.py`](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/main.py#L3435), these existing lines select what is persisted:

```python
        groups = list(self.tab_view.groups())
        views = self.tab_view.all_editors()
```

With Chapter 08's facade, replace them with:

```python
        groups = list(self.tab_view.main_groups())
        views = self.tab_view.main_editors()
```

Keep each record's existing path, mode, group, caret/scroll, and pin data. Use main-host group lookup when computing indices. Resolve the active record from `main_host.current_editor()` so a floating window's last focus cannot produce an invalid active index. Do not store floating IDs, monitor geometry, guide DOM, or quiz answers.

In `_restore_session`, explicitly create and index groups on `main_host`, and pass those groups to `set_new_tab` / `_duplicate_view`. At startup there are no floating hosts. A saved main-window guide is recognized from its Markdown marker when opened. Checkpoint completion is already part of its saved source.

The Recent Files menu and the session are different mechanisms. Keep recent-file history unchanged. A detached file may still appear in Recent Files, but it must not automatically reopen just because it was floating when you exited.

## Jetzt bist du dran — three exercises

**A · Beginner:** Close a floating window with one dirty guide. Try Save, Discard, and Cancel separately. Success: Save persists checkpoints, Discard leaves disk unchanged, Cancel leaves the guide open and dirty.

<details markdown="1"><summary>Solution A</summary>

Use the same source buffer and existing save transaction. The host close preflight makes the decision; page removal occurs only after it succeeds. Never auto-redock the guide to avoid handling the prompt.

</details>

**B · Intermediate:** Share a dirty document between main and floating views; close only the floating view. Success: no last-view discard prompt, the main view retains unsaved content, and the language-service owner transfers only if the actual owner was closed.

<details markdown="1"><summary>Solution B</summary>

Compare the close cohort against `document.views`, not the current host's tab count. Reuse `_detach_document_view` for the final closure stage; this is the lifecycle operation where that method is appropriate.

</details>

**C · Challenge:** Have A in main, B only floating, and C in both. Exit, restart, and cancel a multi-document floating close in a separate run. Success: startup restores A and main's C only; cancellation during preflight removes no planned tabs; pinned pages can close with the window.

<details markdown="1"><summary>Solution C</summary>

Persist the main-host records only. Deduplicate prompt decisions by shared document identity while keeping per-view tokens for removal. A saved file is not automatically a main-session member. Verify the session JSON, not just the number of visible tabs after one test.

</details>

### Verification

Add regression cases for cancelled Save As, failed file writes, an external modification before Save, pinned tabs, a guide with pending JS feedback, and a Python view with active workers. Test application exit separately from floating-window close: they have different scopes.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. Which enumeration belongs in save_session: all_editors or main_editors?
2. Should closing one duplicate discard a dirty shared document while another view remains? yes/no
3. During close preflight, should Discard immediately clear the shared dirty flag? yes/no

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-11",
  "title": "Jetzt bist du dran — Chapter 11",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "Which enumeration belongs in save_session: all_editors or main_editors?",
      "accepted": [
        "main_editors",
        "main_editors()"
      ],
      "explanation": "Detached-only tabs are excluded from startup restoration."
    },
    {
      "id": "q2",
      "label": "Should closing one duplicate discard a dirty shared document while another view remains? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "The shared buffer remains live through the other view."
    },
    {
      "id": "q3",
      "label": "During close preflight, should Discard immediately clear the shared dirty flag? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "A later Cancel must leave the still-open unsaved document accurately marked dirty."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. main_editors** — Detached-only tabs are excluded from startup restoration.

**2. no** — The shared buffer remains live through the other view.

**3. no** — A later Cancel must leave the still-open unsaved document accurately marked dirty.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c11-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c11-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c11-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# CHAPTER 12: Integrate and prove the complete behavior


## LESSON 12 — Finish the seams between individually working parts

**Prerequisite:** Chapters 01–11. **Goal:** demonstrate the full learning workflow, package its assets, and distinguish passing tests from checks still requiring your Windows desktop.

Most regressions in this feature happen between layers: a correct parser connected to the wrong editor, a correct move that loses one signal connection, or a correct session writer given all hosts instead of main. Review the following integration map before calling the feature complete.

### MainWindow integration map

| Existing location | Required final behavior |
| --- | --- |
| `set_up_body` | Construct the WorkspaceTabs QWidget facade; retain existing layout insertion and signal wiring |
| `_connect_editor` | Assign stable service owner; attach/connect source once |
| `set_new_tab` | Load as before; recognize guide marker; optionally create page; register source and page |
| `_on_current_editor_changed` | Source-based status/outline; no duplicate main preview for GuideTab or a floating source |
| `render_preview`, `sync_scroll` | Operate only on ordinary Markdown sources in main; guide pages own their rendering |
| `_show_tab_context_menu` | Page-to-editor translation; guide action; existing pin/close/duplicate operations |
| `_prepare_preview` | Resolve source before document/tab-state access; guide tabs remain ordinary permanent tabs after edits |
| `_sort_tabs`, `_convert_editor`, `_duplicate_view` | Explicit page/editor mapping; preserve tokens on replacement; fresh wrapper per duplicated guide view |
| `save_file`, `save_as` | Thin wrappers over explicit-target save methods |
| `save_all` | Visit each dirty shared document once across all hosts; do not save duplicate views twice |
| `close_editor`, `close_host`, `_dispose_editor` | Separate placement removal, document detach, wrapper cleanup, and worker retirement |
| `show_find_bar`, `show_replace_bar`, `_position_find_bar` | Target the active window/editor; reparent one find bar safely |
| `save_session`, `_restore_session` | Main-host records only; existing record fields retained |
| `_refresh_welcome` | Keep the empty main drop area visible while floating editors exist |
| `closeEvent` | Prompt all dirty documents, persist main session, dispose all hosts, retain existing worker shutdown checks |

`save_all` in the baseline loops views. Once multiple visible views share a document, use document identity to avoid duplicate saves: iterate `documents.all()` and select each dirty document's live owner/representative. Preserve the existing treatment of unnamed files and cancellation. This adjustment is directly relevant to the newly combined floating/duplicate-view workflow.

Also audit menu shortcut scope. Reuse or deliberately route the existing actions; do not bind two application-wide Ctrl+S actions. Test that Ctrl+C/Ctrl+V in quiz inputs operate on those inputs while Ctrl+S saves the guide source. Window-local menus/status indicators should reflect the owning host's current page.

### Packaging tasks

**MODIFY `pyproject.toml`, `[tool.setuptools.package-data]`, the `markdowneditor_assets` list.** Add these three patterns alongside the existing CSS/icon/theme patterns:

```toml
    "guide/*.html",
    "guide/*.js",
    "guide/*.css",
```

The new Python modules live under `code_intelligence`, which the current package discovery already includes. No new third-party package is required for the proposed design: Markdown, Bleach, PyQt5, PyQtWebEngine, and QScintilla are declared. Confirm `PyQt5.QtWebChannel` imports in the environment you build with.

Load assets with the existing `markdowneditor_assets.asset_path` / `resource_path` convention, not a path relative to the process working directory. A source checkout can hide missing package-data rules that fail in an installed build.

**MODIFY `scripts/verify_wheel.py`:** include `markdowneditor_assets/guide/shell.html`, `guide.js`, and `guide.css` in `REQUIRED_ASSETS`; include the new Python modules in `REQUIRED_RUNTIME_MODULES`. There is a baseline issue to fix in that same set before relying on this check:

```python
    "code_intelligence/snippet_parser.py"
    "git_implementation/git_service.py",
```

Those adjacent string literals concatenate because the first line lacks a comma. Add the comma after `snippet_parser.py` so the checker tests two real filenames. This is an inspected existing issue in the packaging check, not evidence that the new guide feature has failed.

### Verification commands

After writing the modules/tests listed in the inventory, run from repository root:

```powershell
python -m compileall -q code_intelligence main.py python_editor ruff_implementation
python -m pytest -q tests/test_guide_model.py tests/test_guide_render.py tests/test_guide_bridge.py tests/test_workspace_tabs.py
python -m pytest -q
python -m build --wheel
$guideWheel = Get-ChildItem .\dist\*.whl | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python scripts/verify_wheel.py $guideWheel.FullName
python main.py
```

Expected outcomes: syntax compilation succeeds; targeted assertions pass; full-suite results are compared with your recorded baseline; wheel verification finds new assets/modules; the GUI passes the manual matrix below. `compileall` does not execute imports or prove GUI behavior. Use the wheel generated by this run; confirm its path before testing if `dist` contains several builds.

### Acceptance matrix

| Scenario | Evidence required |
| --- | --- |
| Tick then save/reopen | One marker changed; correct dirty title; saved checkbox survives |
| Tick then undo/redo | One undoable source edit; previews agree |
| Edit source before a delayed click | Old generation rejected; no wrong-line edit |
| Read-only guide | Controls disabled and Python edit rejected |
| Quiz correct/wrong/blank | Distinct feedback and score; no source dirty change |
| Reset one quiz | Only its inputs/results clear; checkpoints unchanged |
| Repaint while answering | Inputs, open solutions, focus, and scroll reasonably preserved |
| Detach dirty Python tab | Same editor/document/controller; unsaved text and undo retained |
| Detach guide | Same source, web page, bridge, and in-progress answers |
| Combine tabs | Correct destination/order; no duplicate registration |
| Drag back to empty main | A reachable target exists; floating source cleans up |
| Escape/invalid drop | No new window; no misplaced/deleted tab |
| Left/above monitor and different DPI | Visible placement at the intended screen without negative-coordinate bugs |
| Open path already detached | Existing window activates; no independent duplicate buffer |
| Save/Find/clipboard in floating view | Correct target and input focus behavior |
| References/quick fixes after detach | Stable application services continue working |
| Floating close: Save/Discard/Cancel | Correct disk/buffer behavior, no forced redock |
| Close shared last/non-last view | Prompt once only where necessary; service retirement correct |
| Main exit with floating windows | All dirty docs considered; workers stop before destruction |
| Restart | Only main-session files restore; no floating layout restoration |
| Installed wheel | HTML/JS/CSS and Python modules are available outside checkout |

### Test design exercise

Use pytest-qt's `qtbot` fixture for QWidget lifetime and event-loop waiting. Test pure parser functions with ordinary pytest. For signal behavior, wait for a specific observable change instead of arbitrary sleeps. For close decisions, replace the dialog interaction with deterministic responses in tests, then verify real dialogs manually.

Keep parser/renderer tests independent of constructing MainWindow: its constructor starts unrelated services. Existing `tests/test_release_contract.py` demonstrates testing `_render_markdown_safely` with a small substitute object instead of launching the entire editor. Borrow that testing principle where useful.

## Jetzt bist du dran — three exercises

**A · Beginner:** Verify the wheel contains the three guide assets. Success: the installed path loads the shell even when the working directory is not the repository.

<details markdown="1"><summary>Solution A</summary>

Package the assets under `markdowneditor_assets/guide`, extend package-data patterns and required-asset assertions, build, then test in a separate environment/directory. Inspect the actual wheel contents rather than assuming a successful build includes all runtime resources.

</details>

**B · Intermediate:** Write a regression test that moves a dirty guide twice, ticks a task, saves, and closes it. Success: no duplicate edits, no source recreation, and no live bridge remains after close.

<details markdown="1"><summary>Solution B</summary>

Capture editor/page/document identities first. Transfer through the workspace API, submit a current-generation checkbox request, verify only the intended character changed, invoke explicit save, then close and assert registration/lifetime cleanup. This tests a cross-layer behavior rather than mirroring one method's implementation.

</details>

**C · Challenge — capstone:** Use this guide while implementing a small additional checkpoint label. Put the guide on your second monitor and source files in the main window. Explain your parser, bridge, transfer, and close design aloud, then run the full acceptance matrix. Success: you can diagnose a failure by layer without opening the solutions first.

<details markdown="1"><summary>Capstone review rubric</summary>

You should be able to explain (1) why progress lives in Markdown, (2) how source offsets differ from Scintilla positions, (3) why callbacks need generation checks, (4) why a page and editor need separate mappings, (5) why moving preserves objects, (6) why window() is not the application service owner, and (7) why session enumeration is main-only. Any answer you cannot explain becomes the next focused exercise.

</details>

### What is verified in this delivered guide

The repository paths, named integration points, and quoted source anchors were checked against the pinned commit. The guide's quiz JSON, IDs, links to inspected source symbols, and selected pure-Python examples are checked by the document-generation validation. The proposed application feature is **not applied** to your repository. Its Qt GUI, multi-monitor behavior, and your eventual implementation tests remain for you to run as part of the course. See the validation note at the end for the exact checks actually performed.

## Section quiz

In the completed Guide Preview, the embedded quiz data becomes labelled answer fields with **Antworten überprüfen** and **Zurücksetzen** buttons. In a standard Markdown viewer, use these questions for self-assessment; the answer-key data stays hidden in an HTML comment. Programming exercises are reviewed against their acceptance criteria; text matching does not grade arbitrary code.

1. What existing helper should locate packaged guide assets?
2. Does compileall prove multi-monitor drag behavior? yes/no
3. What is the authoritative stored representation of checkpoint progress?

<!-- guide-quiz:1
{
  "version": 1,
  "id": "chapter-12",
  "title": "Jetzt bist du dran — Chapter 12",
  "prompt": "Answer before opening the explanation. Check your answers, then explain each choice in your own words.",
  "fields": [
    {
      "id": "q1",
      "label": "What existing helper should locate packaged guide assets?",
      "accepted": [
        "asset_path",
        "resource_path"
      ],
      "explanation": "Use the project asset resolver rather than the process working directory."
    },
    {
      "id": "q2",
      "label": "Does compileall prove multi-monitor drag behavior? yes/no",
      "accepted": [
        "no"
      ],
      "explanation": "It checks syntax; event-loop and desktop behavior need other tests."
    },
    {
      "id": "q3",
      "label": "What is the authoritative stored representation of checkpoint progress?",
      "accepted": [
        "Markdown",
        "Markdown source",
        "the Markdown file"
      ],
      "explanation": "The preview reflects source state; Save persists that source through the existing writer."
    }
  ]
}
-->

<details markdown="1">
<summary>Quiz explanations — open after answering</summary>

**1. asset_path** — Use the project asset resolver rather than the process working directory.

**2. no** — It checks syntax; event-loop and desktop behavior need other tests.

**3. Markdown** — The preview reflects source state; Save persists that source through the existing writer.

</details>

## Lesson checkpoint

- [ ] I can explain this chapter without reading its solutions. <!-- checkpoint:c12-explain -->
- [ ] I completed the three programming/reasoning exercises. <!-- checkpoint:c12-practice -->
- [ ] I recorded the verification results, including failures. <!-- checkpoint:c12-verify -->

**Progress record:** Taught: this chapter. Implemented: fill in after coding. Verified: fill in after running the checks. Practiced: mark only after your own attempt. Pending: any failed acceptance criterion.

# Reference notebook and final self-review

## Documentation reading assignments

These links are references, not a requirement to migrate frameworks. Read the named members, explain their contract, then verify availability in PyQt5 before integrating.

| Reference | Find/read | Explain in your own words |
| --- | --- | --- |
| [QTabWidget](https://doc.qt.io/qt-6/qtabwidget.html) | `removeTab`, `insertTab`, `setTabBar` | Page ownership and placement |
| [QWidget](https://doc.qt.io/qt-6/qwidget.html) | `setParent`, `mapToGlobal`, `mapFromGlobal`, `grabMouse` | Parent lifetime and coordinates |
| [QTabBar](https://doc.qt.io/qt-6/qtabbar.html) | `tabAt`, `tabRect`, `moveTab`, mouse event handlers | Click/reorder/drop target calculation |
| [QApplication](https://doc.qt.io/qt-6/qapplication.html) | `startDragDistance`, `widgetAt`, `focusChanged` | Gesture threshold and focus routing |
| [QWebChannel](https://doc.qt.io/qt-6/qwebchannel.html) | `registerObject`, `deregisterObject` | Bridge lifetime |
| [WebChannel JS](https://doc.qt.io/qt-6/qtwebchannel-javascript.html) | initialization and callbacks | Why communication is asynchronous |
| [QWebEnginePage](https://doc.qt.io/qt-6/qwebenginepage.html) | `setWebChannel`, `acceptNavigationRequest`, `runJavaScript`, `findText` | Fixed shell, navigation policy, and search |
| [Python-Markdown extensions](https://python-markdown.github.io/extensions/) | `extra`, `fenced_code`, `md_in_html` | Ordinary Markdown versus this guide's custom control syntax |
| [Bleach clean](https://bleach.readthedocs.io/en/latest/clean.html) | tags, attributes, protocols | Sanitized fragments versus executable scripts |
| [Python JSON](https://docs.python.org/3/library/json.html) | `loads`, `dumps`, `JSONDecodeError` | Data interchange and readable schema errors |
| [Python regular expressions](https://docs.python.org/3/library/re.html) | `fullmatch`, named groups, match positions | Precise source spans |
| [pytest-qt tutorial](https://pytest-qt.readthedocs.io/en/latest/tutorial.html) | `qtbot`, widget registration and waiting | GUI tests without arbitrary sleeps |

## How to review your own implementation

For each new method, write its input, output, mutations, failure behavior, and owner. If you cannot state all five, split the method or clarify its contract before extending it. Especially check these boundaries:

- Parser: strings in, records/errors out; no widgets or disk writes.
- Renderer: validated source model in, sanitized prose/control data out; no document mutation.
- Bridge: validated requests in, controlled source edits or feedback out; one bound editor.
- GuideTab: page/widget lifetime and presentation; source remains the application's editor.
- Local tab host: placement of pages; no language-server restart.
- Workspace: host lookup, stable tokens, transfer transaction, active-editor routing.
- Controller: document saves, prompts, shared services, and shutdown.

## Extend the learning format after completing the course

Author a new section using: explanation → documentation task → tiny example → prediction → programming exercise → hidden hint → hidden solution → quiz → checkpoint. Keep programming solutions focused enough to explain rather than handing out an entire replacement application. For a new quiz, use a unique ID and explicit accepted short answers. For longer code, provide testable behavior and a review rubric rather than string-matching the student's program.

Add source references pinned to a commit when teaching against an existing repository, so future readers know what version your explanations describe. Keep original source anchors separate from code you propose. When code evolves, update the lesson and its tests together.

## Completion record

- [ ] My guide progress survives Save and reopen. <!-- checkpoint:final-progress -->
- [ ] Quizzes provide check/reset feedback and solutions remain expandable. <!-- checkpoint:final-quizzes -->
- [ ] Guides and source tabs move out, combine, and return without data loss. <!-- checkpoint:final-movement -->
- [ ] Unsaved-change prompts work across all windows and duplicate views. <!-- checkpoint:final-close -->
- [ ] Startup restores main-window files only. <!-- checkpoint:final-session -->
- [ ] I can explain the architecture and recorded my actual test results. <!-- checkpoint:final-understanding -->

Write your observations here, including failures and the next small task. Do not mark all boxes simply because the guide contains a solution.

| Date | What I implemented myself | Command/manual check | Actual result | What I will investigate next |
| --- | --- | --- | --- | --- |
| | | | | |


## Delivery validation note

Checked for this document: 12 chapters, 36 exercises, 12 schema-valid quizzes with 36 questions, 42 unique active checkpoint IDs, 50 balanced solution/hint dropdowns, and 22 pinned links resolving to inspected source definitions. All 13 Python snippet blocks passed syntax parsing; the four self-contained pure-Python examples were executed successfully. Ordinary Markdown rendering was checked for dropdown structure and hidden quiz-answer metadata.

These are checks of the **learning document and its examples**. No feature changes were applied or pushed to GitHub. The proposed Qt integration, WebChannel behavior, Windows drag gestures, and multi-monitor acceptance matrix have not been run here. Complete the chapter checks against your own implementation and record the actual results.
