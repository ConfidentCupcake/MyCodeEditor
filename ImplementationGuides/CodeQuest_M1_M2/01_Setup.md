# CHAPTER 1: Project folder, virtual environment and settings

## LESSON 1: A project that runs its own interpreter and its own tests

**Behavior:** A folder `C:\Users\DaSchuhbauer\CodeQuest` with its own Python environment. PyQt5, QScintilla, pytest and pytest-qt are installed there. One `settings.py` holds every path, colour and game mode. `pytest` runs from the project root and finds the packages `core` and `ui`.
**Baseline:** The folder does not exist yet. Python 3.14.10 is installed (`py -0p` lists 3.14, 3.13 and 3.12). MyCodeEditor's own `.venv` already contains PyQt5 5.15.11 and QScintilla 2.14.1, but Code Quest gets its own environment so the two projects cannot break each other.

### 1. From the behavior to the API

The requirement "an isolated set of packages per project" is what the standard library calls a **virtual environment**. Search terms: *python venv*, *pip install requirements*, *pytest configuration pyproject*.

| Needed behavior | Tool / module / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Isolated interpreter and packages | `python -m venv .venv` | Creates `.venv\Scripts\python.exe` with an empty `site-packages` | [venv](https://docs.python.org/3/library/venv.html). Standard library, no install needed. |
| Install the four dependencies | `python -m pip install ...` | Downloads wheels into `.venv` | [PyQt5 on PyPI](https://pypi.org/project/PyQt5/), [pytest-qt on PyPI](https://pypi.org/project/pytest-qt/) |
| Tell pytest where the code is | `[tool.pytest.ini_options] pythonpath`, `testpaths` | Adds the project root to `sys.path` and collects only `tests/` | [confval-pythonpath](https://docs.pytest.org/en/stable/reference/reference.html#confval-pythonpath), [confval-testpaths](https://docs.pytest.org/en/stable/reference/reference.html#confval-testpaths) |
| Settings that cannot be changed by accident | `@dataclass(frozen=True)` | Generates `__init__`; assigning a field later raises `FrozenInstanceError` | [dataclasses.dataclass](https://docs.python.org/3/library/dataclasses.html#dataclasses.dataclass) |
| Paths that work on every OS | `pathlib.Path`, `Path(__file__).resolve().parent`, `Path.home()` | Builds paths with `/` | [pathlib](https://docs.python.org/3/library/pathlib.html#pathlib.Path.home) |
| The per-user folder on Windows | `os.environ.get("APPDATA")` | `C:\Users\<you>\AppData\Roaming`, or `None` on Linux | [os.environ](https://docs.python.org/3/library/os.html#os.environ) |

**Original declaration: `dataclasses.dataclass`**

```text
@dataclasses.dataclass(*, init=True, repr=True, eq=True, order=False, unsafe_hash=False,
                       frozen=False, match_args=True, kw_only=False, slots=False, weakref_slot=False)
```

**Documentation:** [dataclasses.dataclass](https://docs.python.org/3/library/dataclasses.html#dataclasses.dataclass) (Python 3 docs).
**Use case:** `GameMode` holds four strings per menu entry. The decorator writes `__init__`, `__repr__` and `__eq__` from the annotated class attributes, so you do not write them yourself.
**Parameters:** All keyword-only. The only one changed here is `frozen=True`. Assigning to a field after construction then raises [`dataclasses.FrozenInstanceError`](https://docs.python.org/3/library/dataclasses.html#dataclasses.FrozenInstanceError), and the instance becomes hashable. `init`, `repr` and `eq` stay `True`, so you get a constructor, a readable `repr` and value comparison. `order`, `slots` and `kw_only` stay `False`.
**Return value / effects:** It returns the same class with generated methods. A field with a default (`milestone: str = ""`) must come after the fields without one.
**Connections:** `settings.MODES` is a tuple of `GameMode` objects. The menu in Chapter 7 stores each one in a list item and reads `.title`, `.blurb` and `.milestone` from it.
**Our call:** `@dataclass(frozen=True)` above `class GameMode:`.

**Original declaration: `pathlib.Path` operations used here**

```text
class pathlib.Path(*pathsegments)
Path.resolve(strict=False)
classmethod Path.home()
PurePath.parent          (property)
PurePath / other         (the "/" operator joins paths)
```

**Documentation:** [pathlib](https://docs.python.org/3/library/pathlib.html), [Path.home](https://docs.python.org/3/library/pathlib.html#pathlib.Path.home).
**Use case:** `__file__` is the path of `settings.py`. `Path(__file__).resolve().parent` is the project root, whatever folder you start Python from. That is why `packs/core` is found both by `python main.py` and by `pytest`.
**Connections:** `PACK_DIRS` is passed to `load_bank()` in Chapter 6. `PROGRESS_FILE` is passed to `Progress.load()` in Chapter 5.

### 2. Writing the small example, from the first line

The first program checks that the environment really contains what the next nine chapters need.

Start with `import sys`, because the Python version lives in `sys.version`. Then import three version strings. `PyQt5.QtCore` exports `PYQT_VERSION_STR` (the binding) and `QT_VERSION_STR` (the C++ Qt library it was built against). `PyQt5.Qsci` exports `QSCINTILLA_VERSION_STR`. If the import line for `PyQt5.Qsci` fails, QScintilla is missing, and Chapter 8 would fail much later with a more confusing error.

Print the Python version first. `sys.version` is a long string such as `3.14.10 (tags/...) [MSC v.1944 64 bit]`. `.split()[0]` keeps the part before the first space. Then print the three versions on one line.

### 3. Complete small runnable example

Create `playground/versions.py`:

```python
import sys

from PyQt5.Qsci import QSCINTILLA_VERSION_STR
from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR

print("Python", sys.version.split()[0])
print("PyQt", PYQT_VERSION_STR, "| Qt", QT_VERSION_STR, "| QScintilla", QSCINTILLA_VERSION_STR)
```

**Run** (from `C:\Users\DaSchuhbauer\CodeQuest`, after Step 1.2):

```powershell
.\.venv\Scripts\python.exe playground\versions.py
```

**Expected:**

```text
Python 3.14.10
PyQt 5.15.11 | Qt 5.15.2 | QScintilla 2.14.1
```

Newer patch versions are fine. **Actual:** Run with MyCodeEditor's venv (same versions) on 2026-12-09, and the output was exactly the two lines above. It has not been run with your new `.venv`.

**What it proves:** the imports work. It does not prove that a window can open. Chapter 7 checks that.

### 4. Applying the example to the project

The example only reads versions. The project needs three more things:

- A `pyproject.toml` that records the dependencies and tells pytest that the project root is on `sys.path`. Without `pythonpath = ["."]`, `import core.blanks` inside `tests/test_blanks.py` fails with `ModuleNotFoundError`, because pytest's working directory is not automatically importable in every import mode.
- Empty `__init__.py` files so `core`, `ui`, `ui.screens`, `ui.widgets` and `tools` are regular packages.
- `settings.py` with every value other modules must agree on. The colours are used by the stylesheet (Chapter 7) and the code view (Chapter 8). `MODES` is used by the menu (Chapter 7).

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 1.1 | CREATE | `CodeQuest/` and subfolders | folders | Everything else lives here | Confirmed absent: `C:\Users\DaSchuhbauer\CodeQuest` does not exist |
| 1.2 | CREATE | `.venv/` | virtual environment | Isolated packages | new |
| 1.3 | CREATE | `pyproject.toml` | whole file | Dependencies, pytest settings | new |
| 1.4 | CREATE | `core/__init__.py`, `ui/__init__.py`, `ui/screens/__init__.py`, `ui/widgets/__init__.py`, `tools/__init__.py` | empty files | Regular packages | new |
| 1.5 | CREATE | `settings.py` | whole file | Paths, colours, modes | new |

**Source baseline:** No existing source. Every file is new. The reference build of 2026-12-09 is described in [00_Overview.md](00_Overview.md#the-reference-build).

---

### IMPLEMENTATION STEP 1.1 — Create the project folders

**Operation:** CREATE
**File:** `C:\Users\DaSchuhbauer\CodeQuest\` with the subfolders `core`, `ui\screens`, `ui\widgets`, `tools`, `tests`, `playground`, `packs\core\topics\python`, `packs\core\topics\lexer` and `packs\core\topics\pyqt`
**Where:** Your user folder, next to `MyCodeEditor` and `Pygame_Linux_Test`.
**Why:** Code Quest is its own program. Section 14 of the design document embeds it into MyCodeEditor later, through an import and not by copying files.

**BEFORE (original source):** The folder does not exist.

**Sources and API choice:** `New-Item -ItemType Directory -Force` is PowerShell's `mkdir -p`. It creates every missing parent and does nothing if the folder already exists.

**Original method and explanation:** Not a Python API. One command creates all the folders, so none can be forgotten.

**Writing walkthrough:** Open a PowerShell terminal. Change into your user folder with `cd $HOME`. Then create all folders in one command; `-Force` creates the parents (`CodeQuest`, `CodeQuest\ui`, `CodeQuest\packs\core\topics`) on the way. Finally `cd CodeQuest`. Every later command in this guide runs from here.

**CODE TO ADD (PowerShell, run once):**

```powershell
cd $HOME
New-Item -ItemType Directory -Force CodeQuest\core, CodeQuest\ui\screens, CodeQuest\ui\widgets, CodeQuest\tools, CodeQuest\tests, CodeQuest\playground, CodeQuest\packs\core\topics\python, CodeQuest\packs\core\topics\lexer, CodeQuest\packs\core\topics\pyqt
cd CodeQuest
```

**AFTER:**

```text
CodeQuest/
├── core/
├── packs/core/topics/{lexer,pyqt,python}/
├── playground/
├── tests/
├── tools/
└── ui/{screens,widgets}/
```

**Explanation:** The `packs\core\topics\...` folders hold the content files of Chapter 6. Their subfolder names are only for your overview: the loader finds every `.md` file below `topics`, at any depth.

**Verify:** `Get-ChildItem -Recurse -Directory | Select-Object -ExpandProperty FullName`
**Expected:** Thirteen folders below `CodeQuest`, including `packs\core\topics\pyqt`.
**Actual:** Not run on your machine. The reference build used the same layout.
**Common failure:** Running the command from another folder creates `CodeQuest` there. Check with `Get-Location`.

---

### IMPLEMENTATION STEP 1.2 — Create the virtual environment and install the dependencies

**Operation:** CREATE
**File:** `.venv\` (generated, never edited by hand)
**Where:** Project root.
**Why:** Every `python`, `pip` and `pytest` call in this guide uses `.\.venv\Scripts\python.exe`. That way the game always runs with the packages listed in `pyproject.toml`.

**BEFORE (original source):** No `.venv` folder.

**Sources and API choice:** [`python -m venv`](https://docs.python.org/3/library/venv.html) creates the environment. `py -3.14` is the Windows Python launcher; it picks the 3.14 interpreter that `py -0p` lists. `-m pip install` uses the pip that belongs to that exact interpreter. Package names on PyPI: `PyQt5`, `QScintilla`, `pytest`, `pytest-qt`.

**Original method and explanation:**

```text
python -m venv [--clear] [--upgrade-deps] ENV_DIR
```

`ENV_DIR` is `.venv`. Neither option is needed for a new folder. The command creates `.venv\Scripts\python.exe` and an empty `.venv\Lib\site-packages`.

**Writing walkthrough:** First create the environment with the launcher, so you get 3.14 even if another Python comes first on `PATH`. Then call that environment's interpreter by its path and upgrade pip, because an old pip may not find the newest wheels. Then install the four packages in one command. The version ranges match `pyproject.toml` (Step 1.3): PyQt5 below 6, so a future PyQt6 can never be pulled in, and QScintilla 2.14 or later in the 2.x line. PyQt5 also installs `PyQt5-Qt5` (the Qt DLLs) and `PyQt5_sip` automatically. Finally run the version check from the small example.

You never need `Activate.ps1`. Calling `.\.venv\Scripts\python.exe` directly avoids PowerShell's script execution policy.

**CODE TO ADD (PowerShell, from `CodeQuest`):**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install "PyQt5>=5.15,<6" "QScintilla>=2.14,<3" "pytest>=8" "pytest-qt>=4.4"
```

**AFTER:** `.venv\Scripts\python.exe` exists. `.\.venv\Scripts\python.exe -m pip list` shows `PyQt5`, `PyQt5-Qt5`, `PyQt5_sip`, `QScintilla`, `pytest` and `pytest-qt`.

**Explanation:** The quotes around `"PyQt5>=5.15,<6"` are needed because `<` and `>` are redirection operators in PowerShell.

**Verify:** Save `playground\versions.py` from section 3, then run `.\.venv\Scripts\python.exe playground\versions.py`.
**Expected:** `Python 3.14.x` and `PyQt 5.15.x | Qt 5.15.x | QScintilla 2.14.x`.
**Actual:** Not run on your machine. The install itself was not tested in a fresh venv. MyCodeEditor's venv, which has the same Python 3.14.10 and the same package versions, works.
**Common failure:** `No matching distribution found for PyQt5`. The interpreter is older than the wheels or is 32-bit. Check `.\.venv\Scripts\python.exe -c "import struct; print(struct.calcsize('P') * 8)"`; it must print `64`. A fallback is to use MyCodeEditor's interpreter `..\MyCodeEditor\.venv\Scripts\python.exe` for all commands.

---

### IMPLEMENTATION STEP 1.3 — Create `pyproject.toml`

**Operation:** CREATE
**File:** `pyproject.toml`
**Where:** Project root.
**Why:** It records the dependencies, and pytest reads its `[tool.pytest.ini_options]` table. Without it, `tests/test_blanks.py` could not import `core`.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** [Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) describes the `[project]` table. The pytest options are [pythonpath](https://docs.pytest.org/en/stable/reference/reference.html#confval-pythonpath) and [testpaths](https://docs.pytest.org/en/stable/reference/reference.html#confval-testpaths).

**Original method and explanation:**

```text
[tool.pytest.ini_options]
pythonpath = <list of directories>   # inserted into sys.path, relative to the rootdir
testpaths  = <list of directories>   # where pytest looks when no path is given
```

`pythonpath = ["."]` puts the folder that contains `pyproject.toml` on `sys.path`, so `import core.blanks` works inside tests. `testpaths = ["tests"]` makes a bare `pytest` look only into `tests/` and not into `playground/` or `.venv/`.

**Writing walkthrough:** Start with the `[project]` table: a `name` (the distribution name may contain a hyphen), a `version` and a one-line `description`. `requires-python = ">=3.11"` documents the real minimum: `tomllib` and `enum.StrEnum` arrived in 3.11. `dependencies` lists the two runtime packages with the same ranges you just installed. Test-only tools go into `[project.optional-dependencies]` under a group named `test`, so a player never needs pytest. Last comes the pytest table.

There is deliberately **no `[build-system]` table**. Code Quest is started with `python main.py` and is not installed as a package, so `pip install -e .` is not part of this guide.

**CODE TO ADD (complete new file):**

```toml
[project]
name = "code-quest"
version = "0.1.0"
description = "A game that teaches Python, lexers, parsers and PyQt"
requires-python = ">=3.11"
dependencies = [
    "PyQt5>=5.15,<6",
    "QScintilla>=2.14,<3",
]

[project.optional-dependencies]
test = [
    "pytest>=8",
    "pytest-qt>=4.4",
]

[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

**AFTER:** `pyproject.toml` contains exactly the block above.

**Explanation:** TOML arrays may span lines and may end with a trailing comma. `[project.optional-dependencies]` is a table whose keys are group names.

**Verify:** `.\.venv\Scripts\python.exe -m pytest`
**Expected:** `no tests ran`. pytest exits with code 5, which means it was configured correctly but found no tests yet. The header line shows `configfile: pyproject.toml`.
**Actual:** Not run on your machine. In the reference build the same file made 30 tests collect from `tests/`.
**Common failure:** `configfile:` is missing from the header. You started pytest from another folder, or the file name is misspelled.

---

### IMPLEMENTATION STEP 1.4 — Create the package markers

**Operation:** CREATE
**File:** `core/__init__.py`, `ui/__init__.py`, `ui/screens/__init__.py`, `ui/widgets/__init__.py`, `tools/__init__.py`
**Where:** One empty file in each of these folders.
**Why:** An `__init__.py` makes a folder a regular package. Imports such as `from ui.widgets.code_view import CodeView` then resolve the same way from `main.py`, from `python -m tools.validate_bank` and from pytest.

**BEFORE (original source):** The folders exist (Step 1.1) and are empty.

**Sources and API choice:** [Regular packages](https://docs.python.org/3/reference/import.html#regular-packages) in the import system reference.

**Original method and explanation:** An empty file is enough. Python runs it on the first import of the package.

**Writing walkthrough:** Create the five files with one PowerShell command. `New-Item -ItemType File` creates empty files. Do **not** create `tests/__init__.py`: pytest then imports each test file by its own name, and the project root comes from `pythonpath`.

**CODE TO ADD (PowerShell, from `CodeQuest`):**

```powershell
New-Item -ItemType File core\__init__.py, ui\__init__.py, ui\screens\__init__.py, ui\widgets\__init__.py, tools\__init__.py
```

**AFTER:** Five files of 0 bytes.

**Explanation:** `ui/__init__.py` and `ui/screens/__init__.py` are both needed. A dotted import walks through every level.

**Verify:** `.\.venv\Scripts\python.exe -c "import core, ui.screens, ui.widgets, tools; print('packages ok')"`
**Expected:** `packages ok`
**Actual:** Not run on your machine. The reference build has the same five files.
**Common failure:** Windows Explorer saved the file as `__init__.py.txt`. `Get-ChildItem core` shows the real name.

---

### IMPLEMENTATION STEP 1.5 — Create `settings.py`

**Operation:** CREATE
**File:** `settings.py`
**Where:** Project root, next to `pyproject.toml`.
**Why:** One place for values that several modules must agree on. Linux-Quiz's `settings.py` has the same role.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `dataclass(frozen=True)` and `pathlib.Path` as explained in section 1. `os.environ.get("APPDATA")` returns the roaming application-data folder on Windows and `None` elsewhere ([os.environ](https://docs.python.org/3/library/os.html#os.environ)). `Path.home() / ".config"` is the usual fallback on Linux.

**Original method and explanation:** `os.environ` is a mapping, so `.get(key)` returns `None` when the variable is missing. `None or other` evaluates to `other`, so the expression picks APPDATA when it exists and `~/.config` otherwise.

**Writing walkthrough:** Begin with the docstring. Import `os` for the environment, `dataclass` for `GameMode`, and `Path`.

Write the paths first, because they are values other modules read. `TITLE` is the window title. `BASE_DIR = Path(__file__).resolve().parent` is the project root. `PACK_DIRS` is a **tuple** of pack folders: M1 has one, `packs/core`. Later, user packs from `%APPDATA%\CodeQuest\packs` are added to this tuple, and the loader in Chapter 6 already loops over it. `USER_DIR` is the per-user folder, and `PROGRESS_FILE` is the file inside it. Nothing is created here; `Progress.save()` creates the folder when it first writes.

Then come the nine colour constants. They are GitHub's dark palette, so a long reading session is easy on the eyes. `BG` is the window background. `PANEL` is the background of lists, the text area and the code. `BORDER`, `TEXT` and `DIM` are for secondary text. `GREEN`, `RED`, `YELLOW` and `BLUE` carry meaning: right, wrong, an open blank, and links/info.

Last comes `GameMode` and the `MODES` tuple. `key` is the internal name the menu checks (`"learn"`). `milestone` is empty for modes you can play now. For the others it names the milestone that adds them, and the menu shows them greyed out as "coming in M3". When you build Typing in M3, you only delete `"M3"` here.

**CODE TO ADD (complete new file):**

```python
"""Everything tunable in one place: paths, colours and the game modes."""
import os
from dataclasses import dataclass
from pathlib import Path

TITLE = "Code Quest"
BASE_DIR = Path(__file__).resolve().parent
PACK_DIRS = (BASE_DIR / "packs" / "core",)
# Per-user folder outside the project, like Linux-Quiz
USER_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeQuest"
PROGRESS_FILE = USER_DIR / "progress.json"

BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
DIM = "#8b949e"
GREEN = "#3fb950"
RED = "#f85149"
YELLOW = "#e3b341"
BLUE = "#58a6ff"


@dataclass(frozen=True)
class GameMode:
    key: str
    title: str
    blurb: str
    milestone: str = ""   # empty: playable now; otherwise the milestone that adds it


MODES = (
    GameMode("learn", "Learning mode", "Lessons with explanations, examples and questions. Unlocks topics."),
    GameMode("typing", "Typing", "Type real Python code. WPM, accuracy, weak spots.", "M3"),
    GameMode("arcade", "Arcade", "Complete the code, answer the questions. Faster every level.", "M4"),
    GameMode("guides", "Guide mode", "Your MyCodeEditor implementation guides as courses.", "M6"),
    GameMode("topic", "Topic mode", "One topic. Missed questions return until you know them.", "M7"),
    GameMode("exam", "Exam", "20 questions, 10 minutes, one try each, grade at the end.", "M7"),
)
```

**AFTER:** `settings.py` contains exactly the block above.

**Explanation:** `(BASE_DIR / "packs" / "core",)` needs the trailing comma: without it the parentheses are only grouping and `PACK_DIRS` would be a single `Path`, which the loader would then iterate character by character. Other modules import the file as `import settings as cfg`, so call sites read `cfg.GREEN`.

**Verify:** `.\.venv\Scripts\python.exe -c "import settings as s; print(s.PACK_DIRS[0].name, s.PROGRESS_FILE, len(s.MODES))"`
**Expected:** `core C:\Users\DaSchuhbauer\AppData\Roaming\CodeQuest\progress.json 6`
**Actual:** Not run on your machine. The reference `settings.py` is identical, and the core pack test (Chapter 6) loads `PACK_DIRS` successfully.
**Common failure:** `FrozenInstanceError` while experimenting in the REPL, for example `cfg.MODES[0].title = "x"`. That is the intended protection.

### 6. Expected behavior and debugging

- `.\.venv\Scripts\python.exe -m pytest` prints `no tests ran` with `configfile: pyproject.toml`. The tests arrive in Chapter 2.
- If an import works in the REPL but fails in pytest, look for `rootdir:` in pytest's header. It must be your `CodeQuest` folder, because `pythonpath` is relative to it.

### 7. Checkpoint

- **Taught:** virtual environments, the `[project]` and pytest tables of `pyproject.toml`, package markers, frozen dataclasses, `pathlib` paths, and the per-user folder.
- **Implemented:** Not yet. Steps 1.1–1.5 are ready for you to apply.
- **Verified:** In the reference build only (same file contents). Your installation is not verified.
- **Pending:** Chapter 2 creates the first real module and the first tests.
