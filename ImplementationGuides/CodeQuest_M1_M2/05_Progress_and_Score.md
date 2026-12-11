# CHAPTER 5: Saving progress, counting points

## LESSON 5: A save file that survives crashes and a score that rewards the first try

**Behavior:**
 
- Finished lessons, total XP and per-question statistics are stored in `%APPDATA%\CodeQuest\progress.json`.
- On the very first start the file does not exist, and the game starts with 0 XP without an error.
- If the file is damaged (not valid JSON), the game keeps a copy named `progress.broken.json` for inspection and starts fresh. It never crashes.
- Saving must never leave a half-written file behind, even if the game is killed in the middle of saving.
- A lesson's score gives `10 × difficulty` points for a question solved on the first try, `5 × difficulty` after mistakes, and `0` when the answer was revealed.

**Baseline:** Chapters 1–4 are done; 19 tests pass. Linux-Quiz has the same responsibilities in `progress.py`. This chapter ports its atomic-save idea to plain JSON.

### 1. From the behavior to the API

"Store dicts and lists as text" → **`json`** (`dumps` and `loads`, see the json topic you will write in Chapter 6). "Never a half-written file" → write to a temporary file first, then *rename* it over the real one. On the same drive a rename is atomic: other programs see either the old file or the new one, never a mix. The portable rename that also overwrites an existing target is **`os.replace`**. `os.rename` fails on Windows if the target exists.

Search terms: *python atomic write file*, *os.replace vs os.rename windows*.

| Needed behavior | Import / class / member | Arguments and effect | Source and reason |
|---|---|---|---|
| Text → dict | `json.loads(s)` | `dict`; `json.JSONDecodeError` (a `ValueError`) on bad input | [json.loads](https://docs.python.org/3/library/json.html#json.loads) |
| dict → text | `json.dumps(obj, indent=2)` | Readable JSON string | [json.dumps](https://docs.python.org/3/library/json.html#json.dumps) |
| Create the user folder | `Path.mkdir(parents=True, exist_ok=True)` | Creates missing parents, no error if it exists | [Path.mkdir](https://docs.python.org/3/library/pathlib.html#pathlib.Path.mkdir) |
| `progress.json` → `progress.tmp` | `PurePath.with_suffix(".tmp")` | Same folder, other suffix | [with_suffix](https://docs.python.org/3/library/pathlib.html#pathlib.PurePath.with_suffix) |
| Write text | `Path.write_text(data, encoding="utf-8")` | Creates or overwrites | [Path.write_text](https://docs.python.org/3/library/pathlib.html#pathlib.Path.write_text) |
| Atomic replace | `os.replace(src, dst)` | Renames, overwriting `dst` | [os.replace](https://docs.python.org/3/library/os.html#os.replace) |
| Keep a broken copy | `shutil.copyfile(src, dst)` | Copies the file's contents | [shutil.copyfile](https://docs.python.org/3/library/shutil.html#shutil.copyfile) |
| Per-question counters | `dict.setdefault(key, default)` | Returns the existing value or inserts `default` | [dict.setdefault](https://docs.python.org/3/library/stdtypes.html#dict.setdefault) |
| Alternative constructor | `@classmethod` | `Progress.load(path)` returns a new instance | [classmethod](https://docs.python.org/3/library/functions.html#classmethod) |

**Original declaration: `os.replace`**

```text
os.replace(src, dst, *, src_dir_fd=None, dst_dir_fd=None)
```

**Documentation:** [os.replace](https://docs.python.org/3/library/os.html#os.replace).
**Use case:** The last step of `Progress.save()`.
**Parameters:** `src` is the freshly written `progress.tmp`, and `dst` is `progress.json`. Both are in the same folder, which keeps the operation a rename and not a copy. The `*_dir_fd` options are for relative paths and are not used.
**Return value / effects:** Returns `None`. If `dst` exists it is replaced. The documentation states that a successful rename is an atomic operation (a POSIX requirement). It raises `OSError` on failure, for example if the folder is read-only.
**Connections:** It runs only after `write_text` has completed. If writing the tmp file fails, the old `progress.json` is untouched.
**Our call:** `os.replace(temporary, self.path)`.

**Original declaration: `json.loads` and `json.dumps`**

```text
json.loads(s, *, cls=None, object_hook=None, parse_float=None, parse_int=None,
           parse_constant=None, object_pairs_hook=None, **kw)
json.dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True, allow_nan=True,
           cls=None, indent=None, separators=None, default=None, sort_keys=False, **kw)
```

**Documentation:** [json.loads](https://docs.python.org/3/library/json.html#json.loads), [json.dumps](https://docs.python.org/3/library/json.html#json.dumps). The keyword lists above are the ones documented for Python 3.14. Newer documentation versions may list additional keywords.
**Use case:** Reading and writing `progress.json`.
**Parameters:** For `loads`, only `s` is used. For `dumps`, `indent=2` makes the file readable when you open it to check your progress. All other options keep their defaults.
**Return value / effects:** `loads` returns the Python value. Invalid JSON raises `json.JSONDecodeError`, which the json documentation lists as a subclass of `ValueError`. So `except ValueError` catches it without importing the special class.
**Our call:** `json.loads(path.read_text(encoding="utf-8"))` and `json.dumps(data, indent=2)`.

**Why `except OSError` and `except ValueError` are separate.** A missing file (`FileNotFoundError`, a subclass of `OSError`) is normal on the first start: start fresh and copy nothing. A file that exists but is not JSON is a bug or corruption: keep a copy. The copy itself can fail (a full disk, no permission), so it has its own `try`. The game must start in every case.

### 2. Writing the small example, from the first line

`playground/atomic_save.py` performs one atomic save into a throw-away folder and shows that invalid JSON is a `ValueError`.

Import `json`, `os` and `tempfile`, then `Path`. `tempfile.mkdtemp()` ([mkdtemp](https://docs.python.org/3/library/tempfile.html#tempfile.mkdtemp)) creates a new empty folder and returns its path, so the example never touches your real save file.

Build the target path and the temporary path with `with_suffix(".tmp")`. Write the JSON to the temporary file, then `os.replace` it onto the target. Print the target's content and the folder listing. Only `progress.json` must remain, because the tmp file was renamed, not copied.

Then call `json.loads` on broken text inside `try`/`except ValueError`, and print the exception's class name and whether it is a `ValueError`.

### 3. Complete small runnable example

`playground/atomic_save.py`:

```python
import json
import os
import tempfile
from pathlib import Path

folder = Path(tempfile.mkdtemp())
target = folder / "progress.json"
temporary = target.with_suffix(".tmp")
temporary.write_text(json.dumps({"xp": 10}), encoding="utf-8")
os.replace(temporary, target)
print(target.read_text(encoding="utf-8"), sorted(path.name for path in folder.iterdir()))

try:
    json.loads("{not json")
except ValueError as exc:
    print(type(exc).__name__, "is a ValueError:", isinstance(exc, ValueError))
```

**Run:**

```powershell
.\.venv\Scripts\python.exe playground\atomic_save.py
```

**Expected (and actual, 2026-12-09):**

```text
{"xp": 10} ['progress.json']
JSONDecodeError is a ValueError: True
```

### 4. Applying the example to the project

| Example | Project | Change |
|---|---|---|
| Module-level statements | `class Progress` | Data in attributes, `load()` as a classmethod, and `save()` returns `True`/`False` instead of raising |
| `{"xp": 10}` | `{"xp", "lessons", "questions"}` | `lessons` is a `set` in memory and a **sorted list** on disk (JSON has no sets; sorting keeps the file stable) |
| `json.loads` in `try` | `load()` with `OSError` / `ValueError` branches | Backup copy on `ValueError` |
| — | `record(question_id, correct)` | `{"seen": n, "correct": m}` per question; M7's review mode reads it |
| — | `class Score` | In memory only, per lesson |

`Progress.__init__` takes the already-parsed `data` dict. That makes the class easy to test: `Progress(path, {"xp": 5})` needs no file. Every value is converted defensively (`int(...)`, `set(...)`, `dict(...)`), so an old or hand-edited file with the right keys but odd types still loads.

### 5. Exact project implementation

| Sequence | Operation | File | Symbol/location | Why | Existing/new |
|---|---|---|---|---|---|
| 5.1 | CREATE | `core/progress.py` | `Progress` | Persistent player data | new |
| 5.2 | CREATE | `core/score.py` | `Score` | Points of one lesson | new |
| 5.3 | CREATE | `tests/test_progress.py` | 3 tests | Proves 5.1 and 5.2 | new |

**Source baseline:** Chapters 1–4.

---

### IMPLEMENTATION STEP 5.1 — Create `core/progress.py`

**Operation:** CREATE
**File:** `core/progress.py`
**Where:** New file in `core/`.
**Why:** `main.py` loads it once (Chapter 7). The lesson screen records every answer and saves after each question and at the end of the lesson (Chapter 9).

**Directory placement:**

```text
CodeQuest/
└── core/
    └── progress.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Everything in the table of section 1. `shutil.copyfile(src, dst)` copies only the contents, which is all a backup needs.

**Original method and explanation:**

```text
shutil.copyfile(src, dst, *, follow_symlinks=True)
dict.setdefault(key, default=None, /)
Path.mkdir(mode=0o777, parents=False, exist_ok=False)
```

`copyfile` returns `dst`, and `dst` must be a complete file name, not a folder. `setdefault` returns the stored dict for `question_id`, inserting `{"seen": 0, "correct": 0}` first if there is none, so the next two lines can always increment. `mkdir(parents=True, exist_ok=True)` creates `%APPDATA%\CodeQuest` on the first save and does nothing afterwards.

**Writing walkthrough:** Docstring, then the imports `json`, `os`, `shutil` and `Path`.

Start the class with `__init__(self, path, data=None)`. Store the path; `save()` needs it. Replace `None` with `{}`. Then read the three values with `.get` defaults, converting each to the type the rest of the program expects. The annotations on the attributes document those types.

Write `load(cls, path)` as a `@classmethod`. It returns `cls(...)`, so a subclass would get an instance of itself. Inside one `try`, read and parse the file. `except OSError` returns a fresh instance. `except ValueError` attempts the backup in a nested `try` that ignores its own `OSError`, then returns a fresh instance. On success, pass the data on, but only if it is a dict. A file containing `[]` is valid JSON but not ours.

`record()` uses `setdefault` and adds `int(correct)`, which is 1 or 0.

`complete_lesson()` adds the topic to the set and the points to the XP. Replaying a lesson adds XP again but not a second entry. `is_complete()` is the question the track list asks.

`save()` builds the dict with the set sorted into a list. All file work happens in one `try`: make the folder, write the tmp file, replace. `OSError` returns `False`, and the lesson summary then shows "could not be saved" instead of crashing.

**CODE TO ADD (complete new file):**

```python
"""What the player has done, saved as JSON in the user folder."""
import json
import os
import shutil
from pathlib import Path


class Progress:
    def __init__(self, path: Path, data: dict | None = None):
        self.path = path
        data = data or {}
        self.xp: int = int(data.get("xp", 0))
        self.lessons: set[str] = set(data.get("lessons", []))
        self.questions: dict[str, dict[str, int]] = dict(data.get("questions", {}))

    @classmethod
    def load(cls, path: Path) -> "Progress":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError:  # missing (first start) or unreadable: start fresh
            return cls(path)
        except ValueError:
            # Not valid JSON. Keep a copy for inspection; the next save overwrites the original.
            try:
                shutil.copyfile(path, path.with_suffix(".broken.json"))
            except OSError:
                pass
            return cls(path)
        return cls(path, data if isinstance(data, dict) else None)

    def record(self, question_id: str, correct: bool) -> None:
        entry = self.questions.setdefault(question_id, {"seen": 0, "correct": 0})
        entry["seen"] += 1
        entry["correct"] += int(correct)

    def complete_lesson(self, topic_id: str, points: int) -> None:
        self.lessons.add(topic_id)
        self.xp += points

    def is_complete(self, topic_id: str) -> bool:
        return topic_id in self.lessons

    def save(self) -> bool:
        """Write atomically: a crash while saving cannot destroy the old file. False on failure."""
        data = {"xp": self.xp, "lessons": sorted(self.lessons), "questions": self.questions}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError:
            return False
        return True
```

**AFTER:** `core/progress.py` contains exactly the block above.

**Explanation:** `path.with_suffix(".broken.json")` on `progress.json` gives `progress.broken.json`. `with_suffix` replaces only the last suffix (`.json`) with the new text, which may itself contain a dot. The return annotation `"Progress"` is a string because the class name is not defined yet while its body is executed.

**Verify:** `.\.venv\Scripts\python.exe -c "from pathlib import Path; from core.progress import Progress; p = Progress.load(Path('playground/p.json')); p.complete_lesson('demo', 5); print(p.save(), Progress.load(Path('playground/p.json')).xp)"`
**Expected:** `True 5` on the first run. Each further run adds 5.
**Actual:** Not run on your machine. The reference file is identical, and the round-trip test of Step 5.3 passed there.
**Common failure:** `PermissionError` on `os.replace` while another program has `progress.json` open with an exclusive lock. `save()` returns `False`; close the other program.

---

### IMPLEMENTATION STEP 5.2 — Create `core/score.py`

**Operation:** CREATE
**File:** `core/score.py`
**Where:** New file in `core/`.
**Why:** The lesson summary shows points and three counts. Arcade (M4) will extend this class with combos, so it gets its own module now.

**Directory placement:**

```text
CodeQuest/
└── core/
    ├── progress.py
    └── score.py   <-- CREATE
```

**BEFORE (original source):** File does not exist.

**Sources and API choice:** Plain Python. `@property` for the derived `total`.

**Original method and explanation:** No library API. The rules are a design decision from [CodeQuest_Design.md](../CodeQuest_Design.md) section 7: reward the first try double, and give nothing for a revealed answer.

**Writing walkthrough:** Import `Question` for the annotation; the score reads `question.difficulty`.

In `__init__`, set four counters to zero and comment each one. `add(question, mistakes, revealed)` handles the three cases in order of priority. *Revealed* wins even if there were mistakes, so check it first and return 0. Otherwise branch on `mistakes == 0`. Add the earned points to the total and **return** them, so the lesson screen can show "+20 XP" for this question. `total` is the number of finished questions, as the sum of the three counters.

**CODE TO ADD (complete new file):**

```python
"""Points for one run (a lesson now; Arcade adds combos in M4)."""
from core.question import Question


class Score:
    def __init__(self):
        self.points = 0
        self.first_try = 0     # questions solved without a mistake
        self.solved = 0        # solved after one or more mistakes
        self.revealed = 0      # the player pressed "Show answer"

    def add(self, question: Question, mistakes: int, revealed: bool) -> int:
        """Book one finished question and return the points it earned."""
        if revealed:
            self.revealed += 1
            return 0
        if mistakes == 0:
            self.first_try += 1
            earned = 10 * question.difficulty
        else:
            self.solved += 1
            earned = 5 * question.difficulty
        self.points += earned
        return earned

    @property
    def total(self) -> int:
        return self.first_try + self.solved + self.revealed
```

**AFTER:** `core/score.py` contains exactly the block above.

**Explanation:** `Score` does not save anything. At the end of a lesson, the screen hands `score.points` to `Progress.complete_lesson`.

**Verify:** Run Step 5.3.
**Expected:** `test_score_points` passes.
**Actual:** Not run on your machine. It passed in the reference build.
**Common failure:** A revealed question counts points. The `revealed` check must come first.

---

### IMPLEMENTATION STEP 5.3 — Create `tests/test_progress.py`

**Operation:** CREATE
**File:** `tests/test_progress.py`
**Where:** New file in `tests/`.
**Why:** It proves the round trip, the broken-file backup and the score rules.

**BEFORE (original source):** File does not exist.

**Sources and API choice:** `tmp_path` from Chapter 4. Saving to `tmp_path / "user" / "progress.json"` also proves that `save()` creates the missing `user` folder.

**Original method and explanation:** No new API.

**Writing walkthrough:** The round-trip test loads from a path that does not exist yet (the first start). It records one right and one wrong answer for the same question, completes a lesson, asserts that `save()` returned `True`, and loads a **new** instance from disk. Then it checks XP, the lesson and the counters.

The broken-file test writes invalid JSON, loads it (XP must be 0), and reads the backup file, whose content must equal the broken text.

The score test uses difficulty 2, so the numbers show the multiplier: 20 for a first try, 10 after mistakes, 0 when revealed, for a total of 30 points over 3 questions.

**CODE TO ADD (complete new file):**

```python
from core.progress import Progress
from core.question import Kind, Question
from core.score import Score


def test_progress_round_trip(tmp_path):
    path = tmp_path / "user" / "progress.json"
    progress = Progress.load(path)
    progress.record("python.strings.slice", True)
    progress.record("python.strings.slice", False)
    progress.complete_lesson("python.strings", 40)
    assert progress.save()
    again = Progress.load(path)
    assert again.xp == 40 and again.is_complete("python.strings")
    assert again.questions["python.strings.slice"] == {"seen": 2, "correct": 1}


def test_broken_progress_file_is_kept(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text("{not json", encoding="utf-8")
    assert Progress.load(path).xp == 0
    assert (tmp_path / "progress.broken.json").read_text(encoding="utf-8") == "{not json"


def test_score_points():
    question = Question(id="t.q", kind=Kind.TYPED, topic="t", track="python", difficulty=2)
    score = Score()
    assert score.add(question, mistakes=0, revealed=False) == 20
    assert score.add(question, mistakes=2, revealed=False) == 10
    assert score.add(question, mistakes=1, revealed=True) == 0
    assert (score.points, score.total) == (30, 3)
```

**AFTER:** `tests/test_progress.py` contains exactly the block above.

**Explanation:** The tests never touch your real `%APPDATA%` folder, because every path is below `tmp_path`.

**Verify:** `.\.venv\Scripts\python.exe -m pytest tests -q`
**Expected:** `22 passed` (19 + 3).
**Actual:** Not run on your machine. In the reference build these 3 passed.
**Common failure:** `test_broken_progress_file_is_kept` fails with `FileNotFoundError`. The backup name was computed with `path.with_name(...)` or with a different suffix. Print `path.with_suffix(".broken.json")`.

### 6. Expected behavior and debugging

- After playing a lesson (Chapter 9), open `%APPDATA%\CodeQuest\progress.json` in MyCodeEditor. You see `xp`, a sorted `lessons` list and one entry per answered question.
- To reset your progress, delete that file. The next start begins at 0 XP.

### 7. Checkpoint

- **Taught:** JSON round trips, atomic writes with a temporary file and `os.replace`, separating "missing" from "broken" files, `setdefault`, and classmethod constructors.
- **Implemented:** Not yet: Steps 5.1–5.3 are ready to apply.
- **Verified:** The small example ran with the shown output on 2026-12-09. The project files passed in the reference build only.
- **Pending:** Chapter 6 loads whole packs and adds the 40 questions.
