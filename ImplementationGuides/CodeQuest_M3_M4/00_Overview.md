# Code Quest — Implementation Guide for M3 + M4

This guide continues [the M1 + M2 guide](../CodeQuest_M1_M2/00_Overview.md). It uses the same lesson pattern, so you already know how to read it:

1. **From the behavior to the API.** What should happen, which library topic covers it, where the documentation is, and the original signature of every new function or method.
2. **Writing the small example.** A prose walkthrough in the order you type the lines.
3. **Complete small example.** A short runnable program in `playground/` that shows only the new API.
4. **Applying it to the project.** What changes between the example and the real file.
5. **Exact project implementation.** One `IMPLEMENTATION STEP` per file or per edit. New files are given complete. Edits to existing files show the exact lines **before** and **after**.
6. **Expected behavior and debugging.**
7. **Checkpoint.** What was taught, implemented and verified, and what is still open.

There are no exercises. Read the walkthrough first, then type the code yourself, then run the step's check.

## What M3 and M4 deliver

From [CodeQuest_Design.md](../CodeQuest_Design.md), section 15:

| Milestone | Content | Chapters |
|---|---|---|
| **M3** | **Typing mode.** A Qt-free typing session with WPM, accuracy and consistency. Typing texts cut from `.py` files in the packs. Your own small syntax highlighter built on `tokenize`. A game loop in the window. A custom-painted typing view with a gliding caret. Time (15/30/60/120 s) and Snippet modes. A results screen with a chart. Personal bests saved. | 11–14 |
| **M4** | **Arcade.** A Qt-free Arcade run: falling questions, one hit per blank, lives, levels, combo multiplier. Code panels drawn in a `QGraphicsScene`, shots, particles, a HUD, a pause overlay, game over and a top-10 highscore table. | 15–18 |

At the end, **Typing** and **Arcade** are enabled in the main menu. All 72 tests pass (30 from M1 + M2, 42 new).

## Decisions that differ from the design document

| Design document | This guide | Why |
|---|---|---|
| Typing sub-modes Time, Snippet, Tokens, Memory, Weak spots, My guides, Zen | M3 builds **Time** and **Snippet**, as the milestone table says | The others need sources that come later (guide importer M5, weak-spot statistics M7). `TypingMode` is ready for them. |
| Mistake heatmap per token with *Practise these* | Not in M3. `TypingSession.error_at` already records the mistakes | It belongs to Weak spots (M7). |
| `ui/typing/typing_view.py`, `ui/typing/results_chart.py` | `ui/widgets/typing_view.py`, `ui/widgets/results_chart.py` | M2 put all reusable widgets in `ui/widgets/`. |
| A `typing` screen module | `ui/screens/typing_run.py` | A module named `typing.py` would hide the standard library module `typing` for anything run from that folder. Chapter 14 explains this. |
| `EnemyItem` draws a pre-rendered `QPixmap` | `EnemyItem.paint()` draws directly and Qt caches it (`DeviceCoordinateCache`) | Same speed, less code, and no pixel-ratio issues. Chapter 16. |
| Enemies at random positions | A new panel enters only when the one above it is fully inside the field | Code panels are large; this way they never overlap. Chapter 15. |
| Points `10 × difficulty × multiplier` | The same, booked **per hit**, so a panel with two blanks earns twice | One rule for every hit keeps the combo meaningful. |
| `TypingSession.type(char, now)` | `type_char(char, now)` | `type` is a builtin; a method with that name is legal but confusing to read. |

## Files you add or change

Every path is relative to `C:\Users\DaSchuhbauer\CodeQuest`.

```text
CodeQuest/
├── settings.py                 + SYNTAX colours, TypingMode, modes enabled     (Ch. 12, 14, 17)
├── core/
│   ├── typing_session.py       NEW  one typing run and its statistics          (Ch. 11)
│   ├── typing_texts.py         NEW  typing texts cut from .py files            (Ch. 12)
│   ├── highlight.py            NEW  colour category per character (tokenize)    (Ch. 12)
│   ├── packs.py                + loads packs/*/typing/*.py into bank.snippets  (Ch. 12)
│   ├── progress.py             + typing bests (Ch. 14), highscores (Ch. 15)
│   └── arcade.py               NEW  one Arcade run: enemies, hits, levels       (Ch. 15)
├── packs/core/typing/          NEW  python_basics.py, lexer.py, pyqt.py         (Ch. 12)
├── tools/validate_bank.py      + prints the snippet count                      (Ch. 12)
├── ui/
│   ├── window.py               + game loop (QTimer), replace()                 (Ch. 13)
│   ├── theme.py                + a few style rules                             (Ch. 14, 17)
│   ├── screens/
│   │   ├── base.py             + shortcut(), tick()                            (Ch. 13)
│   │   ├── menu.py             + Typing and Arcade entries                     (Ch. 14, 17)
│   │   ├── typing_menu.py      NEW  choose Time or Snippet                     (Ch. 14)
│   │   ├── typing_run.py       NEW  TypingScreen and TypingResultsScreen       (Ch. 14)
│   │   ├── arena.py            NEW  the Arcade screen                          (Ch. 17)
│   │   └── game_over.py        NEW  result and highscores                      (Ch. 17)
│   ├── widgets/
│   │   ├── typing_view.py      NEW  painted text, caret animation, keys        (Ch. 13)
│   │   ├── results_chart.py    NEW  WPM chart with QPainter                    (Ch. 14)
│   │   └── pause_overlay.py    NEW  see-through pause layer                    (Ch. 17)
│   └── arena/
│       ├── __init__.py         NEW                                             (Ch. 16)
│       ├── enemy_item.py       NEW  a falling code panel (QGraphicsObject)     (Ch. 16)
│       └── effects.py          NEW  shots and particles                        (Ch. 16)
└── tests/
    ├── test_typing_session.py  NEW                                             (Ch. 11)
    ├── test_typing_texts.py    NEW                                             (Ch. 12)
    ├── test_progress.py        + two tests                                     (Ch. 14, 15)
    ├── test_typing_ui.py       NEW                                             (Ch. 14)
    ├── test_arcade.py          NEW                                             (Ch. 15)
    └── test_arena_ui.py        NEW                                             (Ch. 18)
```

## How the parts connect

```text
                     ┌──────────── core/ (no Qt) ────────────┐
packs/*/typing/*.py ─► typing_texts.chunks() ─► bank.snippets ─► TypingScreen ─► TypingSession
                       highlight.categories() ─────────────────► TypingView (colours)
bank.questions ─► arcade_questions() ─► ArcadeRun.update(dt) / answer(text)
                                              │ Event("spawned"/"landed"/"over"), Hit
                                              ▼
GameWindow._tick (QTimer, 16 ms) ─► top screen.tick(dt) ─► ArenaScreen ─► EnemyItem / Effects in a QGraphicsScene
                                                                 │
                     Progress.record_typing() / add_highscore() / record() ─► progress.json
```

The rule from M1 still holds: **everything that decides something lives in `core/` and is tested without a window.** The screens only show the state and pass key presses in.

## Chapters

| File | Chapter | Milestone |
|---|---|---|
| [11_Typing_Session.md](11_Typing_Session.md) | 11 — One typing run and its statistics | M3 |
| [12_Typing_Texts_and_Highlighting.md](12_Typing_Texts_and_Highlighting.md) | 12 — Texts from `.py` files and a `tokenize` highlighter | M3 |
| [13_Game_Loop_and_Typing_View.md](13_Game_Loop_and_Typing_View.md) | 13 — The game loop and a custom-painted typing widget | M3 |
| [14_Typing_Screens.md](14_Typing_Screens.md) | 14 — Typing menu, run, results chart, personal bests, UI tests | M3 |
| [15_Arcade_Core.md](15_Arcade_Core.md) | 15 — The Arcade rules without Qt, highscores | M4 |
| [16_Graphics_Scene.md](16_Graphics_Scene.md) | 16 — Code panels, shots and particles in a `QGraphicsScene` | M4 |
| [17_Arena_Screen.md](17_Arena_Screen.md) | 17 — The Arcade screen, pause overlay and game over | M4 |
| [18_Arcade_Tests_and_Checkpoint.md](18_Arcade_Tests_and_Checkpoint.md) | 18 — Arcade UI tests and the M3 + M4 checkpoint | M4 |

## Versions this guide was checked against

| Component | Version |
|---|---|
| Python | 3.14.10 |
| PyQt5 | 5.15.11 (Qt 5.15.2) |
| QScintilla | 2.14.1 |
| pytest / pytest-qt | 8.4.2 / 4.5.0 |
| ruff (only for the lint check) | 0.17.3 |

Qt links go to the **Qt 5** documentation, with one exception that is marked where it appears: the Qt 5 page for `QElapsedTimer` has no member section, so `restart()` links to the Qt 6 page. Its behavior in PyQt 5.15 was measured instead.

## The reference build

Before writing this guide, every file in it was built on top of the M2 reference and tested. On 2026-12-10 the results were:

- `python -m pytest` (offscreen): **72 passed**.
- `python -m tools.validate_bank`: 3 tracks, 6 topics, 40 questions, **13 typing snippets**, 0 errors.
- `ruff check --select E,F,W,B --line-length 110 .`: all checks passed.
- `python main.py` started and kept running until it was stopped after 5 s (offscreen).
- Typing mode and Arcade were driven by a script offscreen and rendered to PNG: a typing run with a mistake, the results chart, the Arcade field, a hit with its shot, the pause overlay and the game-over screen. They were inspected visually.
- The guide itself was checked by rebuilding the whole project **only from the code blocks of both guides** and comparing it file by file with the reference (0 differences). That rebuild passed 72 tests, the validator and ruff, and `main.py` started.
- The project was also rebuilt after every chapter from 11 to 17. The test counts matched each chapter's **Expected** line: 37, 51, 51, 56, 67, 67, 67. The builds after Chapters 14 and 17 started `main.py` without errors.
- In every INSERT and REPLACE step, the AFTER block is the BEFORE block with exactly the shown code added or replaced.
- All 146 links in Chapters 00 and 11–18 were opened, and every `#anchor` exists on its page (2026-12-11).
- The structure audit of the learning skill passes for every chapter except Step 17.2. There it flags the stylesheet rule `PauseOverlay QLabel {{ background: transparent; }}` as template placeholder text. The doubled braces are real code (escaped braces inside an f-string, Chapter 7), so the step was left as it is.

**Your copy in `C:\Users\DaSchuhbauer\CodeQuest` has not been run.** Nothing was written there. Each step's **Actual** line reports only what happened in the reference build.

## Progress record

"Implemented" means the files exist in *your* CodeQuest folder; "Verified" means you ran the step's check and saw the expected result.

| Chapter | Taught | Implemented | Verified | Evidence |
|---|---|---|---|---|
| 11 Typing session | Yes (this guide) | No | No | — |
| 12 Texts and highlighting | Yes | No | No | — |
| 13 Game loop and typing view | Yes | No | No | — |
| 14 Typing screens | Yes | No | No | — |
| 15 Arcade core | Yes | No | No | — |
| 16 Graphics scene | Yes | No | No | — |
| 17 Arena screen | Yes | No | No | — |
| 18 Arcade tests | Yes | No | No | — |
