# Code Quest M7–M12: the code

These files finish Code Quest: milestones M7 to M12 from `CodeQuest_Design.md`, section 15. They
start from the state at the end of the M5–M6 guide. They are code documents: complete new files and
exact find-and-replace edits, each with a short note on what it does and why. They are not
step-by-step lessons like the M1–M6 guides.

| File | Milestones | Steps | Tests after it |
|---|---|---|---|
| [01_M7_M8.md](01_M7_M8.md) | M7 Topic mode, Exam, Review + Leitner, weak spots, settings · M8 runnable examples, doc panel, skill map | 34 | 104 |
| [02_M9_M10.md](02_M9_M10.md) | M9 Workshop, Boss fights · M10 generators, stats, `cq.py` | 32 | 122 |
| [03_M11_M12.md](03_M11_M12.md) | M11 Build-Along (6 projects), *Use my lexer* · M12 `embed.py`, exe | 42 | 135 |
| [04_Embed_in_MyCodeEditor.md](04_Embed_in_MyCodeEditor.md) | The Code Quest dock in MyCodeEditor (5 edits in its `main.py`) | 5 | — |

## How to apply

- Work through 01, 02 and 03 in order, inside your Code Quest folder. Every stage ends in a working
  game with all tests green, so you can stop after any file.
- **new file** steps give the whole file.
- **edit** steps give *find this* / *replace it with* pairs. Each *find this* block occurs exactly
  once in the file at that point, so search for it.
  - The blocks assume your files match the end of the M5–M6 guide.
  - If one is not found, your file differs there. Compare it with that guide's step for the same
    file.
- **replace the whole file** steps are used where most of a file changed.
- Line endings do not matter. The topic `.md` files in `packs/core/topics` are CRLF; you can keep them
  that way.
- Do the edits of one step in the order given: later blocks may contain text that an earlier change
  added.

## What you need

| For | Package | Notes |
|---|---|---|
| everything | PyQt5, QScintilla, pytest, pytest-qt | as before |
| the doc panel showing real pages | `PyQtWebEngine` | optional: without it the panel shows the link and an *Open in browser* button |
| Build-Along project 5 (fast lexer) | `Cython` and the MSVC Build Tools | only that project's last step compiles |
| the exe | `pyinstaller` | only for `build_exe.ps1` |

All of them are in MyCodeEditor's `.venv` already (PyQt5 5.15.11, Python 3.14).

## Check each stage

Run these from the Code Quest folder.

After **01 (M7 + M8)**:

```powershell
python -m pytest -q
```
```powershell
python -m tools.validate_bank
```

Expected: `104 passed`, and the validator lists 3 tracks, 6 topics and 40 questions, with no errors.

After **02 (M9 + M10)**:

```powershell
python -m pytest -q
```
```powershell
python cq.py validate
```
```powershell
python cq.py generate
```
```powershell
python cq.py validate --all
```

Expected:
- pytest: `122 passed`.
- `cq.py validate`: 3 bosses and 3 challenges, and *all 3 fail on the starter and pass on the
  reference*.
- `generate`: writes `packs/generated` with 332 questions. Re-running it gives the same pack; use
  `--seed` for a different one.
- `validate --all`: 375 questions, no errors.

After **03 (M11 + M12)**:

```powershell
python -m pytest -q
```
```powershell
python -m tools.embed_demo
```
```powershell
.\build_exe.ps1
```

Expected:
- pytest: `135 passed`.
- The demo window shows Code Quest in a dock.
- The build ends with `Done: dist\CodeQuest\CodeQuest.exe`, after about a minute. The folder is
  about 100 MB.

The tests never touch your save: they use temporary folders.

## Your existing save

The game keeps `%APPDATA%\CodeQuest\progress.json`. A save from the M6 version loads unchanged: XP,
lessons, answer counts and highscores are kept, and the new fields are added on the next save.
Questions you answered before M7 have no Leitner history yet, so they start in box 0 (mastery 0)
and move up as you answer them again. This was checked on a copy of your current save file; the
file itself was not changed.

## Status

- **Implemented:** in a scratch build only. Nothing was written into
  `C:\Users\DaSchuhbauer\CodeQuest`, `MyCodeEditor\CodeQuest` or MyCodeEditor's code; only these
  Markdown files were added here.
- **Verified in that scratch build:**
  - These four files were applied to a copy of the M6 project. After each of 01, 02 and 03 the
    result was byte-for-byte the tested build (line endings ignored).
  - The test runs: 104, 122 and 135 passed. ruff (`E,F,W,B`, line length 110) is clean.
  - The validator passed and the challenge self-check passed.
  - `cq.py generate` gave 332 questions.
  - All six Build-Along projects ran: the console ones finished, and the window ones stayed open.
    The fast lexer measured Cython at about 10× pure Python.
  - The exe built and started (offscreen, with a temporary `APPDATA`).
  - The MyCodeEditor dock code ran against `embed.py` in a stand-in window.
- **Not verified:**
  - The GUI was checked through tests and offscreen screenshots, not by playing it on a screen.
  - The exe was not played.
  - MyCodeEditor was not started with the dock.
  - Your own copy of Code Quest has not been run with these changes.
- **Pending:** applying these files to your copy is your step. So are the MyCodeEditor edits, if you
  want the dock.
