# Code Quest — Implementation Guide for M5 + M6

This guide continues [the M3 + M4 guide](../CodeQuest_M3_M4/00_Overview.md). It uses the same lesson pattern:

1. **From the behavior to the API.** What should happen, which library topic covers it, where the documentation is, and the original signature of every new function or method.
2. **Writing the small example.** A prose walkthrough in the order you type the lines.
3. **Complete small example.** A short runnable program in `playground/` that shows only the new API.
4. **Applying it to the project.** What changes between the example and the real file.
5. **Exact project implementation.** One `IMPLEMENTATION STEP` per file or per edit. New files are given complete. Edits to existing files show the exact lines **before** and **after**.
6. **Expected behavior and debugging.**
7. **Checkpoint.** What was taught, implemented and verified, and what is still open.

There are no exercises. Read the walkthrough first, then type the code yourself, then run the step's check.

## What M5 and M6 deliver

From [CodeQuest_Design.md](../CodeQuest_Design.md), sections 12 and 15:

| Milestone | Content | Chapters |
|---|---|---|
| **M5** | **Guide importer and Pack Studio.** Your implementation guides are split into topics (fence-aware, three guide formats). Explanations, guide quizzes and knowledge checks become explain cards, typed questions and the new self-graded **recall** questions. Drafts are written into the `editor-guides` pack in your user folder, never straight into play. **Pack Studio** lets you preview, play, edit, accept and reject them; decisions are kept by content hash. **Hot reload** loads changed content while the game runs. | 19, 20, 23–26 |
| **M6** | **Guide mode and generated questions.** OLD → NEW code becomes **diff** questions (`difflib` on tokens). Complete code becomes **auto-blank** questions (`ast` and imported API names). Guide code becomes typing texts in a **My guides** typing mode. **Guide mode** plays your accepted guide topics. | 21, 22, 27 |

At the end, **Guide mode** and **Pack Studio** are enabled in the main menu, and **Typing** has the mode **My guides**. All 86 tests pass (72 from M1–M4, 14 new).

**Scope.** This guide follows the core path you chose. Three parts of the design's section 12 are left for later and named again in Chapter 27: running guide example code at import time to make `output` questions, documentation cards and questions, and exercises with hints and solutions (they belong to the Workshop, M9).

## Decisions that differ from the design document

| Design document | This guide | Why |
|---|---|---|
| Chapters in milestone order | **Dependency order**: the M6 generators (Chapters 21–22) come before the M5 extractor (Chapter 23) | The extractor calls `diff_template` and `autoblank`; this way every chapter ends with a working, tested state. |
| Duplicate topics matched by **topic number** | Matched by a **normalized title key** (`title_key`, Chapter 19) | Several guides have no number in the title, and the same number means different topics in different guides: *Topic 03* is *Breadcrumb navigation* in the 30-topic guide and *Provider-neutral diagnostics* in the 63-topic guide. |
| `priority = [..., "MyCodeEditor_63_Topic.md", "*"]`, `skip = ["CodeQuest_Design.md"]`, a `[tags]` table | `priority` adds `MyCodeEditor_Topic_*` and the 30-topic guide; unmatched files rank last; `skip = ["CodeQuest_*"]`; no tags | Single-topic guides are more detailed than the collections. `CodeQuest_*` also skips the game's own guides. Tags belong to the track mapping, which needs the curriculum tracks 4–10 first. |
| Topics `editor.tNN` in track 10 | Topics `guides.<key>` in one track **"My guides"** (`guides`) | No topic numbers (see above); one track that Guide mode lists and Learning mode hides. |
| One module `importers/guides.py` | `guide_content.py`, `extract.py`, `drafts.py`, `guide_import.py` | One responsibility per file, each with its own test. |
| `diff` as a question kind | A diff question is a **`blank`** question, preceded by an **example** card with the OLD code | A question has one code block (Chapter 2). The player still sees OLD, then fills in NEW. |
| `recall` graded *Again / Hard / Good* (Leitner) | **I knew it / Not yet**, scored like first try / revealed | The Leitner boxes arrive with Review in M7. The two buttons map onto the score rules that exist now. |
| `checker` raises `ValueError` for recall | `is_correct` returns `False`, `solution` returns the passage | A screen can call both for every kind without a special case. |
| Auto-blank skips names that occur only once | Never blanks names **defined in the snippet**; blanks only the **first** use of a name | A name the snippet defines cannot be guessed from outside; a library name can be guessed on its first use. Chapter 22. |
| `python -m codequest import-guides` | `python -m tools.import_guides` | The same `tools/` pattern as `validate_bank` (Chapter 6); a `codequest` command module does not exist yet. |
| Pack Studio *Edit* | **E** opens the draft in the program Windows associates with it (MyCodeEditor) | You edit in your editor; hot reload and the ◐ *changed* status do the rest. |
| Hot reload with a *Play this topic* button | A status-bar message, and the top screen refreshes | Pack Studio's **P** already plays any draft. |
| The guide pack always loaded | Loaded only when its `pack.toml` exists (`cfg.pack_dirs()`) | Before the first import there is no guide pack, and no error for a missing folder. |
| — | The Arcade leaves out recall questions and code of 12 or more lines | Generated guide questions can be long; a panel that size covers half the field. Chapter 27. |

## Files you add or change

Every path is relative to `C:\Users\DaSchuhbauer\CodeQuest`. The guide pack itself is written by the import command into `%APPDATA%\CodeQuest\packs\editor-guides\`, not into the project.

```text
CodeQuest/
├── settings.py                 + guide pack paths, pack_dirs()                 (Ch. 24)
│                               + Pack Studio, Guide mode, My guides typing       (Ch. 26, 27)
├── main.py                     + loads and watches pack_dirs()                  (Ch. 25)
├── core/
│   ├── question.py             + Kind.RECALL                                    (Ch. 23)
│   ├── pack_markdown.py        + a recall question needs its passage            (Ch. 23)
│   ├── checker.py              + recall in is_correct() and solution()          (Ch. 23)
│   └── packs.py                + GUIDE_PACK_ID, bank.guide_snippets             (Ch. 24)
├── importers/
│   ├── __init__.py             NEW                                              (Ch. 19)
│   ├── guide_formats.py        NEW  sections and topics, fence-aware            (Ch. 19)
│   ├── guide_content.py        NEW  code blocks, paragraphs, quizzes, questions (Ch. 20)
│   ├── diffquiz.py             NEW  OLD/NEW → blank template (difflib)          (Ch. 21)
│   ├── autoblank.py            NEW  guessable blanks (ast, API names)           (Ch. 22)
│   ├── extract.py              NEW  guide topic → draft cards and typing texts  (Ch. 23)
│   ├── drafts.py               NEW  draft topic files, review decisions         (Ch. 23)
│   ├── guides.toml             NEW  sources, priority, skip                     (Ch. 24)
│   └── guide_import.py         NEW  the whole import                            (Ch. 24)
├── tools/import_guides.py      NEW  the command                                 (Ch. 24)
├── ui/
│   ├── pack_watcher.py         NEW  QFileSystemWatcher + debounce               (Ch. 25)
│   ├── window.py               + watcher, set_bank(), reload_content()          (Ch. 25)
│   └── screens/
│       ├── lesson.py           + recall buttons, record=False previews          (Ch. 25)
│       ├── pack_studio.py      NEW  review drafts                               (Ch. 26)
│       ├── guide_select.py     NEW  Guide mode                                  (Ch. 27)
│       ├── menu.py             + Pack Studio, Guide mode                        (Ch. 26, 27)
│       ├── track_select.py     + hides the guides track                         (Ch. 27)
│       ├── typing_run.py       + texts by the mode's source                     (Ch. 27)
│       └── arena.py            + fits_arcade()                                  (Ch. 27)
└── tests/
    ├── guide_sample.py         NEW  a small guide in every format the importer reads (Ch. 19)
    ├── test_guide_formats.py   NEW                                              (Ch. 19)
    ├── test_guide_content.py   NEW                                              (Ch. 20)
    ├── test_diffquiz.py        NEW                                              (Ch. 21)
    ├── test_autoblank.py       NEW                                              (Ch. 22)
    ├── test_drafts.py          NEW                                              (Ch. 23)
    ├── test_guide_import.py    NEW                                              (Ch. 24)
    └── test_guide_screens.py   NEW, extended                                    (Ch. 25, 26, 27)
```

## How the parts connect

```text
guides.toml ─► Config ─► guides (*.md) ─► split_topics() ─► choose_topics() (priority, duplicates)
                                              │ GuideTopic
                                              ▼
            extract_topic(): paragraphs ─► explain · quizzes ─► typed · knowledge checks ─► recall
                             OLD/NEW ─► diff_template() · complete code ─► autoblank() · chunks() ─► typing
                                              │ DraftTopic
                                              ▼
            render_topic() ─► %APPDATA%\CodeQuest\packs\editor-guides\drafts\  (validated with load_topic)
                                              │
            Pack Studio: Review.accept() ─► topics\ , typing\  ─────┐   decisions in review.json
                                                                    ▼
            PackWatcher (QFileSystemWatcher, 300 ms) ─► load_bank(cfg.pack_dirs()) ─► GameWindow.set_bank()
                                                                    │
                      Guide mode · Learning (core tracks) · Typing "My guides" · Arcade (fits_arcade)
```

The rule from M1 still holds: **everything that decides something lives outside the screens and is tested without a window.** `importers/` uses no Qt at all; only `ui/pack_watcher.py` and the screens do.

## Chapters

| File | Chapter | Milestone |
|---|---|---|
| [19_Guide_Sections_and_Topics.md](19_Guide_Sections_and_Topics.md) | 19 — Fence-aware sections, and one topic per chapter | M5 |
| [20_Guide_Content.md](20_Guide_Content.md) | 20 — Prose, code blocks, guide quizzes and knowledge checks | M5 |
| [21_Diff_Questions.md](21_Diff_Questions.md) | 21 — Diff questions from OLD and NEW code | M6 |
| [22_Auto_Blanks.md](22_Auto_Blanks.md) | 22 — Auto-blanks: which names can a player guess? | M6 |
| [23_Draft_Topics_and_Review.md](23_Draft_Topics_and_Review.md) | 23 — Draft topics, recall cards and review decisions | M5 |
| [24_Import_Command.md](24_Import_Command.md) | 24 — Importing all guides into the `editor-guides` pack | M5 |
| [25_Hot_Reload_and_Recall.md](25_Hot_Reload_and_Recall.md) | 25 — Hot reload and recall cards in lessons | M5 |
| [26_Pack_Studio.md](26_Pack_Studio.md) | 26 — Pack Studio | M5 |
| [27_Guide_Mode_and_Checkpoint.md](27_Guide_Mode_and_Checkpoint.md) | 27 — Guide mode, guide typing, the Arcade filter, and the M5 + M6 checkpoint | M6 |

## Versions this guide was checked against

| Component | Version |
|---|---|
| Python | 3.14.10 |
| PyQt5 | 5.15.11 (Qt 5.15.2) |
| QScintilla | 2.14.1 |
| pytest / pytest-qt | 8.4.2 / 4.5.0 |
| ruff (only for the lint check) | 0.17.3 |

Python links in this guide go to the **3.14** documentation (`docs.python.org/3.14/`), not `/3/`: since the release of Python 3.15, `/3/` shows 3.15, whose signatures differ in places (for example, `json.loads` has a new `array_hook` parameter). Qt links go to the **Qt 5** documentation.

## The reference build

Before writing this guide, every file in it was built on top of the M4 reference and tested. On 2026-12-11 the results were:

- `python -m pytest` (offscreen): **86 passed**.
- `python -m tools.validate_bank`: 3 tracks, 6 topics, 40 questions, 13 typing snippets, 0 errors (the core pack; there is no guide pack before the first import).
- `ruff check --select E,F,W,B --line-length 110 .`: all checks passed.
- `python main.py` started and kept running until it was stopped after 8 s (offscreen). No `%APPDATA%\CodeQuest` folder was created.
- The import command ran on your 33 guides, writing into a scratch folder instead of `%APPDATA%`: 135 topics, 37 duplicates skipped, **47 draft topics** (297 explain, 13 example, 57 diff, 35 blank, 36 typed, 28 recall cards) and **180 typing texts** in 54 files, in 1.5 s, with 0 invalid drafts. With every draft accepted, the game loaded 53 topics and 196 questions with 0 content errors; 90 of the 156 guide questions fit the Arcade.
- Pack Studio, Guide mode and a diff question in a lesson were rendered offscreen to PNG and inspected visually.
- The guide itself was checked by rebuilding the whole project **only from the code blocks of all three guides** (Chapters 1–27) and comparing it file by file with the reference (0 differences). That rebuild passed 86 tests, the validator and ruff, and `main.py` started.
- The project was also rebuilt after every chapter from 19 to 27. The test counts matched each chapter's **Expected** line: 74, 75, 76, 77, 78, 79, 81, 83, 86, and ruff passed every time. The checks inside chapters matched too: 77 tests after Step 23.4, `typing: 13 snippets` after Step 24.3 and `True` after Step 24.4, 79 tests after Step 25.5.
- In every INSERT and REPLACE step, the AFTER block is the BEFORE block with exactly the shown code added or replaced.
- All 148 links (89 different addresses) in Chapters 00 and 19–27 were fetched, and every `#anchor` exists on its page. The two relative links of this overview were checked against the `ImplementationGuides` folder.
- The structure audit of the learning skill passes for every chapter.

**Your copy in `C:\Users\DaSchuhbauer\CodeQuest` has not been run.** Nothing was written there, and nothing was written to your `%APPDATA%\CodeQuest` folder: the import was tested into a scratch folder. Each step's **Actual** line reports only what happened in the reference build.

## Progress record

"Implemented" means the files exist in *your* CodeQuest folder; "Verified" means you ran the step's check and saw the expected result.

| Chapter | Taught | Implemented | Verified | Evidence |
|---|---|---|---|---|
| 19 Guide sections and topics | Yes (this guide) | No | No | — |
| 20 Guide content | Yes | No | No | — |
| 21 Diff questions | Yes | No | No | — |
| 22 Auto-blanks | Yes | No | No | — |
| 23 Draft topics and review | Yes | No | No | — |
| 24 Import command | Yes | No | No | — |
| 25 Hot reload and recall | Yes | No | No | — |
| 26 Pack Studio | Yes | No | No | — |
| 27 Guide mode and checkpoint | Yes | No | No | — |
