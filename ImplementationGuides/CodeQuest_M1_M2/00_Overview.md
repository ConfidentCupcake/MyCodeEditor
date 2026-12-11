# Code Quest — Implementation Guide for M1 + M2

You write every file of Code Quest yourself. This guide tells you which file comes next, why it comes next, which documented functions and classes it uses, and how to write it from the first import to the last line. Each chapter follows the same pattern:

1. **From the behavior to the API.** What should happen, which library topic covers it, where the documentation is, and the original signature of every new function or method.
2. **Writing the small example.** A prose walkthrough in the order you type the lines.
3. **Complete small example.** A short runnable program in `playground/` that shows only the new API.
4. **Applying it to the project.** What changes between the example and the real file.
5. **Exact project implementation.** One `IMPLEMENTATION STEP` per file. Each step has a writing walkthrough, then the complete file contents, then an AFTER state and a check.
6. **Expected behavior and debugging.**
7. **Checkpoint.** What was taught, what you implemented, what was verified, and what is still open.

There are no exercises. The complete code is always in the step. Read the walkthrough first, then type the file yourself rather than copy it, and run the check at the end of each step.

## What M1 and M2 deliver

From [CodeQuest_Design.md](../CodeQuest_Design.md), section 15:

| Milestone | Content | Chapters |
|---|---|---|
| **M1** | The Qt-free core: questions, blanks, the answer checker, the topic-file parser, the pack loader, progress and score. The core pack with 40 questions in 3 tracks. A validator command. pytest tests. | 1–6 |
| **M2** | The window with a screen stack, the main menu, track and topic selection, and Learning mode without animation: explanation cards, examples, a code view with highlighted blanks, an answer field, multiple-choice buttons and feedback. UI tests with pytest-qt. | 7–10 |

At the end you can run `python main.py`, choose **Learning mode → Python basics → Strings, slices and bytes**, and play a whole lesson with the keyboard. XP and finished lessons are saved in `%APPDATA%\CodeQuest\progress.json`.

## Decisions that differ from the design document

| Design document | This guide | Why |
|---|---|---|
| Topic files start with YAML front matter between `---` lines | **TOML front matter between `+++` lines**, read with the standard library's `tomllib` | YAML needs the third-party PyYAML package; `tomllib` ships with Python 3.11+. Hugo uses the same `+++` convention. |
| Many question kinds (`order`, `diff`, `bug`, …) | M1 implements `typed`, `choice`, `blank`, `line` and `output` | These five cover the 40 core questions. Each later milestone adds kinds to the same `Kind` enum. |
| `self.window` inside screens | `self.game` | `QWidget` already has a method `window()`; an attribute with that name would hide it. Chapter 7 explains this trap. |

## Folder you will build

The project lives **outside** MyCodeEditor, in `C:\Users\DaSchuhbauer\CodeQuest`. Every path in this guide is relative to that folder.

```text
CodeQuest/
├── pyproject.toml              dependencies and pytest settings          (Ch. 1)
├── settings.py                 paths, colours, game modes                (Ch. 1)
├── main.py                     starts the game                           (Ch. 7)
├── core/                       no Qt imports anywhere in here
│   ├── __init__.py
│   ├── blanks.py               {?answer?} templates                      (Ch. 2)
│   ├── question.py             Question, Card, Topic, Track, Kind         (Ch. 2)
│   ├── checker.py              is_correct(), solution()                  (Ch. 3)
│   ├── pack_markdown.py        reads one topic .md file                  (Ch. 4)
│   ├── progress.py             saved XP and finished lessons             (Ch. 5)
│   ├── score.py                points of one lesson                      (Ch. 5)
│   └── packs.py                loads all packs into a Bank               (Ch. 6)
├── packs/core/
│   ├── pack.toml               the tracks                                (Ch. 6)
│   └── topics/{python,lexer,pyqt}/*.md   40 questions                    (Ch. 6)
├── tools/
│   ├── __init__.py
│   └── validate_bank.py        python -m tools.validate_bank             (Ch. 6)
├── ui/
│   ├── __init__.py
│   ├── theme.py                stylesheet, fonts                         (Ch. 7)
│   ├── window.py               GameWindow with the screen stack          (Ch. 7)
│   ├── screens/
│   │   ├── __init__.py
│   │   ├── base.py             Screen base class, Esc = back             (Ch. 7)
│   │   ├── menu.py             main menu                                 (Ch. 7, changed in Ch. 9)
│   │   ├── track_select.py     tracks and topics                         (Ch. 9)
│   │   └── lesson.py           Learning mode                             (Ch. 9)
│   └── widgets/
│       ├── __init__.py
│       ├── code_view.py        QScintilla code with marked blanks        (Ch. 8)
│       ├── answer_input.py     ">>>" answer field                        (Ch. 8)
│       └── choice_bar.py       multiple-choice buttons                   (Ch. 8)
├── tests/                      pytest                                    (every chapter)
└── playground/                 the small examples; not part of the game
```

## How the parts connect

```text
packs/core/**/*.md ──load_topic()──► Topic(cards, questions) ──load_bank()──► Bank
                                                                              │
main.py ─► GameWindow(bank, progress) ─► MenuScreen ─► TrackSelectScreen ─► LessonScreen
                                                                              │
                         player's answer ──► checker.is_correct(question, given, step)
                                                                              │
                                       Score.add() ──► Progress.record()/save() ──► progress.json
```

Everything left of `GameWindow` is plain Python and is tested without a window. This separation is the main architectural rule. `core/` never imports PyQt5, so Arcade (M4), Typing (M3) and the guide importer (M6) can reuse it unchanged.

## Chapters

| File | Chapter | Milestone |
|---|---|---|
| [01_Setup.md](01_Setup.md) | 1 — Project folder, virtual environment, `pyproject.toml`, `settings.py` | M1 |
| [02_Blanks_and_Questions.md](02_Blanks_and_Questions.md) | 2 — Blank templates and the content model | M1 |
| [03_Checker.md](03_Checker.md) | 3 — Deciding whether an answer is right | M1 |
| [04_Topic_Parser.md](04_Topic_Parser.md) | 4 — Reading a topic Markdown file | M1 |
| [05_Progress_and_Score.md](05_Progress_and_Score.md) | 5 — Saving progress, counting points | M1 |
| [06_Packs_and_Content.md](06_Packs_and_Content.md) | 6 — Pack loader, validator and the 40 core questions | M1 |
| [07_Window_and_Menu.md](07_Window_and_Menu.md) | 7 — Theme, window, screen stack, main menu, `main.py` | M2 |
| [08_Widgets.md](08_Widgets.md) | 8 — Code view, answer input and choice buttons | M2 |
| [09_Learning_Mode.md](09_Learning_Mode.md) | 9 — Track selection and the lesson screen | M2 |
| [10_UI_Tests_and_Checkpoint.md](10_UI_Tests_and_Checkpoint.md) | 10 — pytest-qt tests and the final checkpoint | M2 |

## Versions this guide was checked against

| Component | Version | How it was checked |
|---|---|---|
| Python | 3.14.10 | The interpreter in `MyCodeEditor\.venv` |
| PyQt5 | 5.15.11 (Qt 5.15.2) | `pip list` in the same venv |
| QScintilla | 2.14.1 | same |
| pytest / pytest-qt | 8.4.2 / 4.5.0 | same |

All Qt links point to the **Qt 5** documentation (`doc.qt.io/qt-5/...`), because PyQt5 wraps Qt 5. The Qt 6 pages differ in places; for example, `exec_()` exists only in PyQt5 and `QShortcut` moved to `QtGui` in Qt 6. The PyQt5-specific behavior (signals, `exec_`) is linked to Riverbank's PyQt5 documentation. QScintilla is linked to Riverbank's QScintilla 2.14.1 class reference.

**Reading a Qt C++ signature as a Python call.** The documentation shows C++ signatures such as `void QWidget::setFocusProxy(QWidget *w)`. In PyQt5 you drop the type names, the `*` and the `&`, and call `widget.setFocusProxy(other_widget)`. `const QString &` becomes a Python `str`. `bool` stays `bool`. `[signal]` entries are attributes you `.connect()` to. To see the Python signature directly, use the docstring: `python -c "from PyQt5.QtWidgets import QWidget; print(QWidget.setFocusProxy.__doc__)"` prints `setFocusProxy(self, a0: Optional[QWidget])`.

**Finding an inherited method.** A class page in the Qt documentation lists only what the class itself adds. `QListWidget` has no `setFocus()` entry. Click **"List of all members, including inherited members"** at the top of the class page, or follow the **Inherits:** line (`QListWidget → QListView → … → QWidget`) until you find it.

## The reference build

A complete reference copy of every file in this guide was built and tested before the guide was written. On 2026-12-09, with the versions above, the results were:

- `python -m pytest`: **30 passed** (26 core tests and 4 UI tests). The UI tests ran with `QT_QPA_PLATFORM=offscreen`.
- `python -m tools.validate_bank`: **3 tracks, 6 topics, 40 questions, 0 errors**.
- `ruff check --select E,F,W,B --line-length 110`: no findings.
- The screens were rendered offscreen to PNG and inspected visually.

That reference copy lives in a temporary folder. **Your own copy in `C:\Users\DaSchuhbauer\CodeQuest` has not been run.** Each step's **Actual** line reports only what happened in the reference build.

## Progress record

Update this table as you go. "Implemented" means the file exists in *your* CodeQuest folder; "Verified" means you ran the step's check and saw the expected result.

| Chapter | Taught | Implemented | Verified | Evidence |
|---|---|---|---|---|
| 1 Setup | Yes (this guide) | No | No | — |
| 2 Blanks and questions | Yes | No | No | — |
| 3 Checker | Yes | No | No | — |
| 4 Topic parser | Yes | No | No | — |
| 5 Progress and score | Yes | No | No | — |
| 6 Packs and content | Yes | No | No | — |
| 7 Window and menu | Yes | No | No | — |
| 8 Widgets | Yes | No | No | — |
| 9 Learning mode | Yes | No | No | — |
| 10 UI tests | Yes | No | No | — |
