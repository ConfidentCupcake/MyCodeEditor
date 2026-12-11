# Bug Sweeper — Learning, Coding & Implementing

A complete, source-anchored course for adding a small Minesweeper-style game to **MyCodeEditor**.

**Language:** English. **Target:** Windows, including the packaged editor executable. **Repository baseline:** `main`, commit `c181743e43194ef50e43ede352e25a6ae818653c`, inspected on 3 December 2026. [Open that exact commit](https://github.com/ConfidentCupcake/MyCodeEditor/commit/c181743e43194ef50e43ede352e25a6ae818653c).

**Implementation status:** the reference files were built and tested in an isolated workspace. They have **not** been applied to your repository or your Windows installation. The existing-file edits below refer to the inspected commit, not an assumed local version. Section 6 separates actual test results from checks still required on Windows.

This is one self-contained Markdown document. It includes the generated bug/flag graphics as PNG data in a Python module, all new source files, tests, small examples, and exact integration edits. No separate image download or ZIP is required. The long encoded image string is data to copy, not code to learn by memorizing.

## Contents

1. [Understanding the problem](#1-understanding-the-problem)
2. [Learn the concepts](#2-learn-the-concepts)
3. [Explore documentation](#3-explore-documentation)
4. [Plan your implementation](#4-plan-your-implementation)
5. [Write it yourself](#5-write-it-yourself)
6. [Exercises and verification](#6-exercises-and-verification)
7. [Complete reference implementation](#7-complete-reference-implementation-at-the-end)

## How to use this guide

Read Sections 1–4 before changing the editor. Section 5 walks through constructing the implementation and provides every complete file at its creation step. Section 6 contains the requested graded exercises, separate expandable hints and solutions, tests and manual scenarios. Section 7 repeats the complete reference files and editor edits together for comparison. **Do not install both copies.**

Your Python basics, classes and inheritance are assumed. The explanations concentrate on finding framework APIs, reading their signatures, deciding which object should call them, and constructing the connections. A method introduced as “our method” is part of this implementation. A method introduced as “original declaration” comes from the linked library documentation or the inspected binding; a declaration is not that library's internal implementation.

The numbered sections follow your requested structure. Code illustrations in Section 2 are explicitly small examples. Production files in Section 5 are complete, copyable implementations.

# 1. Understanding the problem

## 1.1 The actual feature contract

| Decision | Required behavior |
|---|---|
| Entry point | Top menu **MiniGames → BugSweeper → Show Bug Sweeper**. The checkable command opens/hides one retained dock. |
| Beginner | 9 rows × 9 columns, 10 bugs. |
| Intermediate | 16 rows × 16 columns, 40 bugs. |
| Expert | 16 rows × 30 columns, 99 bugs. |
| First reveal | The chosen cell and every existing surrounding cell contain no bug. Corners have fewer neighbors. |
| Reveal | Left mouse button, Space or Enter. Revealing an empty region also reveals its bordering numbered cells. |
| Flags | Right mouse button or F. Only covered cells. Never more flags than bugs. Removing a flag is always allowed while playing. |
| Repeated reveal | Clicking an already revealed number does nothing. No neighbor-reveal shortcut is implemented. |
| Winning | Reveal every non-bug cell. Correct flags are useful but not required to win. |
| Losing | Reveal a bug. Show bugs and mark incorrect flags with X. |
| Pausing | Pause when the dock is hidden/not exposed, or when accepted editor shutdown begins. |
| No focus-based pause | Clicking in an editor, switching document tabs or changing application focus does not pause a still-visible dock. |
| Resuming | Showing the dock resumes its retained board automatically. Resume does not restore record eligibility. |
| Records | Three fastest uninterrupted wins per difficulty. A run that was paused or restored cannot qualify. |
| Record menu | **MiniGames → BugSweeper → Highscore: Beginner / Intermediate / Expert**. |
| Restart preservation | Preserve board, flags, revealed cells, difficulty and elapsed duration. Restore a started board paused until the dock is shown. |
| Graphics | New bug and flag graphics, recolored to fit the active theme; no cat sprites. |
| Editing isolation | Game keys act only inside the board. No game worker thread, animation loop, or running display timer while inactive. |

“Uninterrupted” has a precise implementation meaning here: the game began through a fresh first reveal, reached WON, and never entered PAUSED or was loaded from saved state. Losing focus is not a pause under your chosen rule. The highscore dialog also does not pause a visible game, so time continues while that dialog is open. If you want to compete for a new record after restoring an unfinished game, choose **New game**.

The first-reveal guarantee does not guarantee that the entire board can be solved without guessing. Those are different requirements. This implementation deliberately provides only the agreed opening protection.

## 1.2 What was inspected, and why it matters

All repository links in this guide are pinned to the same commit.

| Actual source | Finding | Consequence for our design |
|---|---|---|
| [main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py), `get_sidebar_label`, `set_up_body`, `show_hide_tab` | Real QToolButtons and a QStackedWidget for Folder/Search/Outline. The left panel is limited to 280–450 pixels. | Do not pretend there is an arcade page. Your selected menu opens a dedicated dock; no sidebar edit is required. |
| `main.py`, `set_up_console_dock`, `_install_references`, `_install_problems` | Existing QDockWidgets are attached with `addDockWidget`. Visibility signals already synchronize other controls. | Use the same docking infrastructure. A large board can scroll and its dock can be resized or floated. |
| `main.py`, `__init__`, `_save_settings`, `save_session` | The shared native store is `QSettings("CodeEditor", "CodeEditor")`; JSON is already used for complex session data. | Pass `window.settings` to a game-specific storage adapter. Do not invent a separate preferences directory. |
| [code_settings/design_settings.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/code_settings/design_settings.py) | `DesignTokens` and `theme_qss` provide interface colors/density. | Reuse semantic fallback colors. Scope game QSS to its dock/panel. |
| `main.py`, `_apply_settings`, `_active_theme_path`, and [git_ui/commit_graph.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/git_ui/commit_graph.py), `apply_theme` | Git History is explicitly updated when the JSON editor theme changes. | Add an explicit game theme call in the same settings path. Do not assume a global theme-changed signal exists. |
| [markdowneditor_assets/icon_provider.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/markdowneditor_assets/icon_provider.py) and [icons/README.md](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/markdowneditor_assets/icons/README.md) | Existing simple normal/active icons; provider accepts a restricted set of names. | Do not call `themed_icon("bug")`: that name is not allowed. The game has its own small icon loader and generated art. |
| [markdowneditor_assets/paths.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/markdowneditor_assets/paths.py) | Runtime asset resolution accounts for source/wheel/frozen layouts. | We inspected this rather than assuming paths. Embedded PNG bytes need no new filesystem resolution or external image packaging. |
| `main.py`, `closeEvent`, `_dispose_editor`, `_finish_pending_close` | Unsaved-file prompts may cancel shutdown; accepted shutdown stops services and may wait for workers. | Stop the game only after the cancelable prompts succeed. Make its shutdown safe to call again. |
| [code_intelligence/performance_ui.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/code_intelligence/performance_ui.py), `shutdown` | An owned timer is explicitly stopped, with an `aboutToQuit` fallback. | Apply that lifecycle pattern to the game's display timer. |
| [ruff_implementation/service_health.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/ruff_implementation/service_health.py), `shutdown` | Latest main owns an Analysis Services timer and stops it during accepted shutdown. | Retain that existing cleanup; the game adds its own earlier stop/save call and does not interfere with service monitoring. |
| [cozy/cat_controller.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/cozy/cat_controller.py) | Cat behavior and sprites exist, including a continuously running animation clock. | This is not an arcade host, and its continuous animation behavior does not satisfy this game's inactivity requirement. |
| [pyproject.toml](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/pyproject.toml) | Python ≥3.11, PyQt5 5.15, pytest/pytest-qt test extras; `cozy*` is already included in package discovery. | Add `cozy/bug_sweeper/` without inventing a dependency or changing package discovery. |

The full repository tree was inspected for candidate files. The relevant runtime infrastructure does not establish an arcade host or Cat's Secret Room. Implementation guide files are not proof that their proposed features exist in running code.

## 1.3 Split the problem into responsibilities

A bug placement rule should be testable without opening a window. A keyboard event should not need to understand how empty regions expand. A display refresh should not be allowed to improve a player's record. These constraints suggest separate components:

```mermaid
flowchart TD
    W["MainWindow: install, theme, shutdown"] --> C["Controller: coordinate actions"]
    V["Board view: mouse and keyboard"] --> C
    C --> G["Game: rules and board state"]
    C --> T["GameClock: active duration"]
    C --> S["GameStore: saves and records"]
    G --> A["Qt table adapter: visible cell data"]
    A --> V
```

This is not a demand to learn a large architecture framework. It is a dependency rule: the game model knows nothing about Qt. Qt code can ask the model to reveal a cell, and can read the resulting state. The model never calls a label, menu, settings object or repaint method.

There are two different meanings of “model” here. `Game` is the domain model: the actual rules. `BoardTableModel` is the Qt adapter: the interface through which a table view asks what to display. The adapter does not generate bugs or determine victory. Calling both things models does not make them interchangeable.

# 2. Learn the concepts

## 2.1 State machines: decide which actions are legal

Start with a behavior question: **What should a reveal do after the player has already lost?** If every click handler independently checks several Boolean variables, contradictions become easy: `running=True` and `lost=True`, for example. Instead, choose one current state from a small set.

Our states are READY, RUNNING, PAUSED, WON and LOST. READY means no first reveal has happened and no bugs have been generated. RUNNING means actions may change the board. PAUSED means the board is retained but input must not advance it. WON and LOST are finished states. Restart does not repair the old object; it creates a fresh `Game`.

| Current state | Event | Next state | Other effect |
|---|---|---|---|
| READY | Flag | READY | Modify only the flag set; do not generate or time a board. |
| READY | Reveal an unflagged cell | RUNNING, or immediately WON | Generate outside the protected region; start timing. |
| RUNNING | Reveal safe cell | RUNNING or WON | Reveal region and check safe-cell total. |
| RUNNING | Reveal bug | LOST | Record exploded cell; stop timing. |
| RUNNING | Dock becomes hidden | PAUSED | Freeze elapsed duration and set eligibility false. |
| PAUSED | Dock is shown | RUNNING | Start a new timing interval; eligibility remains false. |
| WON / LOST | Reveal or flag | Same state | Ignore the action. |
| Any state | Confirm New game | READY in a new object | Clear progress, clock and eligibility history. |

Eligibility is deliberately separate from state. A running game can be eligible or ineligible. Resuming changes PAUSED to RUNNING, but must never reverse the historical fact that a pause occurred. That is why `resume()` does not set `eligible=True`.

To find the Python tool for a named set of states, search the official Python documentation for **enum named values**. `Enum` supplies named members; our transition rules are still code we must design. An enum does not automatically implement a state machine. See [Python 3.11 enum](https://docs.python.org/3.11/library/enum.html).

**Write the small example in this order.** Import `Enum`, define the three states this miniature needs, and initialize the state as READY. Write the first-reveal transition next. Then write the hide transition and assign `eligible=False` there. Finally write resume without touching eligibility. The final assertion is the key claim: running again does not mean uninterrupted.

**Run it:** save the file at the path shown below, then run `python lessons/bug_sweeper_state.py` from the repository root. This small example needs only Python, with no Qt dependency.

**File: `lessons/bug_sweeper_state.py`**

<!-- source-file:lessons/bug_sweeper_state.py -->
```python
"""A tiny state transition example; this is not the full game."""
from enum import Enum


class State(Enum):
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"


state = State.READY
eligible = True
# First successful reveal: time may now start.
if state == State.READY:
    state = State.RUNNING
# Dock became hidden: preserve progress but disqualify this run.
if state == State.RUNNING:
    state = State.PAUSED
    eligible = False
# Dock becomes visible: continue; do not make eligible True again.
if state == State.PAUSED:
    state = State.RUNNING
assert state == State.RUNNING and not eligible
print(state.value, eligible)
```

Expected output: `running False`. This example was executed successfully. It illustrates the rule; the production model below additionally handles victory, defeat, legal cell actions, snapshots and restoration.

## 2.2 Grid coordinates: name a cell before writing rules about it

A visual board has rows and columns. We use zero-based internal coordinates: the top-left cell is row 0, column 0. User-facing accessible descriptions add one so they say “Row 1, column 1.” Never mix those two conventions inside the model.

For a board with `columns` columns, a row-major cell ID is `row * columns + column`. This makes each cell a small integer usable as a set member or list index. For a nine-column board, row 2 column 3 is `2 * 9 + 3 = 21`. To reverse it, `divmod(21, 9)` returns `(2, 3)`. The quotient is the row and the remainder is the column.

It is tempting to find a cell's left neighbor by subtracting one. At cell 9, that produces cell 8, which is on the previous row. Both integers are within the board, but they are not horizontal neighbors. An integer-bounds test alone cannot catch this wraparound. Convert to row/column first, change the coordinates, test both coordinate ranges, and only then convert back to an ID.

For surrounding neighbors, combine row offsets -1, 0, 1 with column offsets -1, 0, 1. There are nine pairs. Skip `(0, 0)` because it points to the original cell. The remaining candidates include diagonals. At an edge, reject those outside the row or column range. A corner has three neighbors; an interior cell has eight.

Our `neighbors()` method is a generator: it yields valid IDs as needed. Its responsibility is only geometry. It must not know whether a neighbor contains a bug, a flag, or an already revealed number. We reuse this one geometric definition for first-click protection, counts and expansion, which keeps those operations consistent.

The original built-in signature is `divmod(a, b)`. Here `a` is the row-major ID and `b` is the positive column count. The result is a two-item tuple. This API belongs to Python itself, so no import is needed. [Official `divmod` documentation](https://docs.python.org/3.11/library/functions.html#divmod).

## 2.3 Randomness: delay the irreversible choice

To protect the first reveal, we must know where it happens before deciding where bugs are. Constructing a `Game` therefore creates an empty layout and its state, not the bug positions. `_generate(first)` runs only after a valid first reveal of an unflagged cell.

Construct `protected` from the first cell and its neighbors. Build `candidates` from every board ID not in that set. Finally sample exactly the preset's bug count from those candidates. Selecting from eligible cells directly is easier to explain and test than generating a board and repeatedly moving bugs away from the first cell.

We need sampling **without replacement**: one cell cannot contain two bugs. The documentation search is therefore “Python random sample without replacement,” not merely “random number.” The [official `random.sample` documentation](https://docs.python.org/3.11/library/random.html#random.sample) identifies the appropriate operation. Section 3 reproduces its signature and maps the parameters to our code.

The source of randomness is passed into `Game`. Ordinary play gets a private `Random()` instance. Tests can pass `Random(42)` or an object whose `sample()` returns a prescribed legal layout. This is dependency injection in a concrete form: provide the one outside behavior that prevents a test from being repeatable. It does not require a dependency-injection library.

Use a seed to repeat a sequence within the tested environment. Use a prescribed sampler when the test depends on exact cell positions and should not rely on implementation details of a pseudorandom algorithm. For restoring a game, store the actual bug positions, not just a seed: the player must get the same board regardless of later Python updates.

## 2.4 Adjacent counts: derive information instead of storing competing truths

A safe cell's number is the count of bug-containing cells among its neighbors. For each cell, iterate over `neighbors(cell)` and count those in `bugs`. Membership in a set is a natural operation for the question “is this ID present?”

The expression `sum(n in self.bugs for n in self.neighbors(cell))` adds one for each true membership test and zero for each false one. It describes the intended rule directly. A concrete example: if the neighbor IDs are `0, 1, 2, 9, 11, 18, 19, 20` and bugs are at `2` and `19`, the result is 2. Other bugs elsewhere do not affect that number.

Counts are calculated after generation and reconstructed after load. The snapshot does not contain a second saved count array. Otherwise a file could claim a bug at one position while its saved numbers describe a different board. There should be one authoritative layout; counts are derived from it.

## 2.5 Expanding empty regions: use a queue of unfinished work

A zero means none of that cell's immediate neighbors contains a bug. Revealing it should expose its neighbors. If one of those is also zero, its neighbors need processing too. Numbered cells at the boundary are revealed but do not cause further expansion.

We need to remember work that remains. The [collections documentation](https://docs.python.org/3.11/library/collections.html#collections.deque) provides `deque`, a queue that supports adding on the right and removing on the left. The algorithm itself is ours; the deque only supplies the container.

Write the expansion by separating three ideas:

- `pending` contains cells still waiting to be processed.
- `queued` remembers cells already scheduled, so overlapping neighborhoods do not repeatedly add them.
- `revealed` is the game's visible progress.

Start by putting the chosen cell in both `pending` and `queued`. While pending is nonempty, remove one cell. Skip a flagged cell, a bug or an already revealed cell. Otherwise add it to revealed. If its count is zero, examine its neighbors and append each previously unscheduled neighbor. If its count is positive, stop expanding from that cell.

Why check flags inside the loop? The expansion reaches cells indirectly. A check only on the originally clicked cell would allow the flood to reveal a flagged neighbor. A player may place an incorrect flag on a safe cell. It must remain covered until the player removes the flag and reveals it. Consequently, a safe flagged cell can prevent victory even though all other safe cells are visible.

Why avoid recursion here? A recursive implementation can express the same rule, but the beginner must then track nested function calls and may encounter recursion-depth limits on larger regions. A queue gives us explicit, inspectable work. Each cell is scheduled at most once in this implementation, so the loop finishes. Neighbor order can affect visitation order; it should not affect the final set of revealed cells.

**Build the combined grid example now.** First write the geometry generator. Next write `expand()` with a deque and the queued set. Then create a small 5×5 board, protect its center neighborhood and choose three bugs from the remaining IDs. Finally call expand and assert that it reveals the first cell without revealing bugs. This miniature intentionally leaves flags, timing and persistence to the production code.

**Run it:** save the file at the path shown below, then run `python lessons/bug_sweeper_grid.py` from the repository root. This small example needs only Python, with no Qt dependency.

**File: `lessons/bug_sweeper_grid.py`**

<!-- source-file:lessons/bug_sweeper_grid.py -->
```python
"""Small executable grid/randomness/flood-fill demonstration, independent of Qt."""
from collections import deque
from random import Random


def neighbors(cell, rows, columns):
    row, column = divmod(cell, columns)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            nr, nc = row + dr, column + dc
            if (dr or dc) and 0 <= nr < rows and 0 <= nc < columns:
                yield nr * columns + nc


def expand(first, bugs, rows, columns):
    pending, queued, revealed = deque([first]), {first}, set()
    while pending:
        cell = pending.popleft()
        if cell in bugs:
            continue
        revealed.add(cell)
        surrounding = tuple(neighbors(cell, rows, columns))
        count = sum(item in bugs for item in surrounding)
        if count == 0:
            for item in surrounding:
                if item not in queued:
                    queued.add(item)
                    pending.append(item)
    return revealed


rows, columns, first = 5, 5, 12
protected = {first, *neighbors(first, rows, columns)}
candidates = [cell for cell in range(rows * columns) if cell not in protected]
bugs = set(Random(7).sample(candidates, 3))
revealed = expand(first, bugs, rows, columns)
assert not bugs & protected
assert first in revealed and not bugs & revealed
print("Protected:", sorted(protected))
print("Bug count:", len(bugs))
print("First cell revealed:", first in revealed)
```

Expected output:

```text
Protected: [6, 7, 8, 11, 12, 13, 16, 17, 18]
Bug count: 3
First cell revealed: True
```

The example was executed and those assertions passed. The important test is the invariant, not memorizing a particular list of random bug positions.

## 2.6 Win, loss and restart: state transitions with one owner

When `reveal()` reaches a bug, add that cell to revealed, save it as `exploded` and enter LOST. Return a Boolean saying that the action changed state. The view can then show every bug without inserting every bug into revealed. The revealed set continues to represent actions performed during the run, which makes saved-state validation clearer.

For a safe reveal, finish the region expansion and compare `len(revealed)` with `size - bug_count`. When they match, enter WON. A separate count of correctly flagged bugs is unnecessary because the agreed victory condition is uncovering all safe cells. Flags are assistance, not proof of victory.

The controller stops the clock when it observes WON or LOST. On the transition into WON, it asks the store to consider the time for a record. The store independently checks eligibility. This makes record insertion a specific event, rather than something repeated on every repaint of a winning board.

Restart constructs a new Game and GameClock. Do not clear individual fields piecemeal in a click handler; forgetting `eligible`, `exploded`, `first`, or `run_id` would create a half-reset game. The replacement also gets a new identity so an old completion cannot be inserted twice under the same run ID.

## 2.7 Accurate elapsed time: a timer callback is a request to refresh

Imagine a display callback nominally scheduled every 100 milliseconds. Ten callbacks do not prove exactly one second elapsed. The operating system or Qt event loop can delay delivery while other work runs. Counting callbacks would make a busy editor grant a lower apparent finishing time.

Instead, take a monotonic timestamp when active play starts, and read another when you need the duration. Subtract the start from the current timestamp. When pausing, add that difference to accumulated active time and clear the active origin. When resuming, keep the accumulated duration but take a new origin. Time spent hidden lies between those intervals and is not added.

The API search is “Python elapsed monotonic time nanoseconds.” [The Python time reference](https://docs.python.org/3.11/library/time.html#time.monotonic_ns) documents the clock we use. Nanoseconds are its integer unit; this does not promise nanosecond measurement accuracy. A monotonic timestamp is not a calendar date, and its absolute value is not a portable save value. Persist the duration, not a prior process's clock origin.

The game's `QTimer` has a much narrower job: every 100 ms while playing visibly, sample the clock and update the elapsed label if its text changed. It never advances game time, saves preferences, scans the board or emits table data updates. Hiding stops the timer and the active clock interval. Finished states also stop the timer. The [Qt timer reference](https://doc.qt.io/qt-5/qtimer.html) explains why timer delivery is not an accuracy guarantee.

**Write the clock miniature.** Start at zero, simulate a delayed observation at 2.5 seconds, then stop accumulating. Advance the fake wall of time to 90 seconds while paused, without modifying accumulated duration. Resume with a new start, add half a second and check that active time is three seconds. No real sleeping is necessary.

**Run it:** save the file at the path shown below, then run `python lessons/bug_sweeper_clock.py` from the repository root. This small example needs only Python, with no Qt dependency.

**File: `lessons/bug_sweeper_clock.py`**

<!-- source-file:lessons/bug_sweeper_clock.py -->
```python
"""A fake clock shows why missed display ticks must not change elapsed time."""
now_ns = 0
started_ns = now_ns
now_ns = 2_500_000_000  # GUI could have been busy for the entire interval.
accumulated_ns = now_ns - started_ns
# Stop/pause: no new interval is active.
now_ns = 90_000_000_000
assert accumulated_ns == 2_500_000_000
# Resume by taking a NEW origin, not by adding the long hidden interval.
started_ns = now_ns
now_ns += 500_000_000
elapsed_ns = accumulated_ns + now_ns - started_ns
assert elapsed_ns == 3_000_000_000
print("Active seconds:", elapsed_ns / 1_000_000_000)
```

Expected and observed output: `Active seconds: 3.0`. In production, `GameClock` turns these operations into reusable `start`, `stop` and `elapsed_ns` methods with an injectable clock callable.

A timer is not a background thread. Our timer callbacks execute through the GUI event loop. This game does not need workers: the largest board has only 480 cells, and rule changes happen on deliberate input. Do not add a thread merely because time is displayed.

## 2.8 Persistence: a save is input that must be checked

A useful save has two parts: the current session and records. We put both in one versioned JSON envelope stored under `minigames/bug_sweeper/v1` in the existing editor settings. One envelope lets a completed board and its updated record list travel through the same settings write. It is not a distributed database or a multi-process scoreboard.

A session contains the difficulty, state, bugs, revealed cells, flags, first reveal, exploded cell, identity and elapsed duration. Sets become sorted lists for JSON. Counts are reconstructed. An active snapshot is restored as PAUSED and always ineligible, regardless of its stored eligibility field. This prevents a restarted application from treating an interrupted run as a fresh uninterrupted record attempt.

Validation is about consistency, not merely catching JSON syntax errors. Are the coordinates real integers inside the board? Are there duplicate cell IDs? Do flags overlap revealed cells? Is the bug count correct? Is the saved first neighborhood safe? Does a claimed WON state actually have every safe cell revealed? Is an exploded cell present only in a lost game? The model checks these before adopting the loaded state.

Best-time rows contain a run identity and elapsed nanoseconds. The store accepts only nonnegative bounded integers, removes duplicate identities, sorts ascending and keeps three. Equal durations retain earlier order. Records are local to the editor's existing user settings, shared by source/frozen launches that use that same application identity.

We write after user actions and visibility/shutdown transitions, not every timer tick. Clean shutdown preserves the current duration. After an abrupt crash, restoration can only recover the most recent saved action's duration; it cannot recover time that was never written. Such a restored game is ineligible anyway. Persistence failure is shown as a nonmodal notice, rather than an error dialog interrupting editing on every tick.

The storage class accepts a QSettings object instead of constructing a global one internally. Production passes `window.settings`. Tests pass an INI file in a temporary directory. This is another instance of injecting an outside dependency so tests do not alter your real settings.

## 2.9 Qt model/view separation: answer questions instead of drawing rules

The table view is responsible for selection, scrolling, focus and presenting cells. It asks a `QAbstractTableModel` adapter for row count, column count and data. A data request includes a **role**: for example, DisplayRole requests visible text, DecorationRole requests an icon, and AccessibleTextRole requests a useful description.

Our adapter computes a cell ID from the QModelIndex row/column, then reads Game state. It returns a number only for a revealed safe cell, a generated flag icon for a flag, or a bug icon after loss. A covered cell's accessible description says “covered”; it must not reveal hidden counts or bugs. Accessibility data is part of the information boundary too.

The view handles input by emitting intent signals such as `revealRequested(cell_id)`. It does not mutate `game.bugs` or evaluate victory. The controller receives that integer, calls Game.reveal, updates timing/records, refreshes the adapter and saves. This gives one predictable action path for mouse and keyboard input.

```mermaid
sequenceDiagram
    participant V as Board view
    participant C as Controller
    participant G as Game
    participant A as Table adapter
    V->>C: revealRequested(cell ID)
    C->>G: reveal(cell ID)
    G-->>C: changed; new state
    C->>C: stop clock / consider record if finished
    C->>A: refresh()
    A-->>V: dataChanged
```

`dataChanged` means the same table shape now has new displayed data. Changing difficulty changes dimensions, so we use `beginResetModel` and `endResetModel` around replacing the adapter's Game object. These notifications serve different purposes. Resetting the table on every timer tick would throw away useful selection state and create unnecessary work.

## 2.10 Signals: connect a future action rather than execute it immediately

A signal announces something that happened. A handler is a function that responds. Our own signal can carry a cell ID. Qt's button `clicked` signal tells us a button was activated. Connecting a handler is setup work; running the handler is later event work.

To construct the connection, first define what the handler should do. Next pass that function object to `connect`. `button.clicked.connect(toggle_label)` registers it. Writing `toggle_label()` there would invoke it immediately and pass its return value instead. That mistake often looks like a widget unexpectedly changing during startup.

The tiny example below deliberately uses a normal QWidget, a button and a label. Start by constructing QApplication before the widgets. Create the label and button, give them a parent, and put them in a layout. Define our `toggle_label` handler next. Inside it, ask the label for current visibility and pass the opposite Boolean to its inherited `setVisible` method. Then connect the click and show the window.

**File: `lessons/bug_sweeper_signal.py`**

<!-- source-file:lessons/bug_sweeper_signal.py -->
```python
"""Small signal/handler/visibility example; run with --smoke for a short check."""
import sys
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

app = QApplication(sys.argv)
window = QWidget()
label = QLabel("The small example is visible.", window)
button = QPushButton("Hide or show the label", window)
layout = QVBoxLayout(window)
layout.addWidget(button)
layout.addWidget(label)


def toggle_label():
    """Our handler: translate a click into the widget's visibility setter."""
    label.setVisible(not label.isVisible())


button.clicked.connect(toggle_label)
window.show()
if "--smoke" in sys.argv:
    button.click()
    assert label.isHidden()
    QTimer.singleShot(0, app.quit)
raise SystemExit(app.exec_())
```

Run `python lessons/bug_sweeper_signal.py` for the interactive example. Its `--smoke` option programmatically clicks the button, checks that the label is hidden, and exits. That smoke check was executed in the offscreen Qt environment. This example does not implement pausing; it isolates how a documented widget method is reached through a signal.

## 2.11 Focus, visibility and shutdown are different events

Focus answers “where does typing go?” Visibility answers “is this dock exposed?” Lifetime answers “does this object still exist?” Confusing them produces a game that pauses when you type, steals your editor cursor, or is deleted every time you hide it.

Opening the game remembers the previously focused widget using a weak reference, shows and raises the existing dock, and focuses the board. Explicitly hiding it returns focus to that widget if it still exists and is usable. If an editor was closed in the meantime, the code checks whether its Qt object was deleted and falls back to `window.current_editor()`. Merely holding a Python wrapper does not prove its underlying Qt widget is alive.

A dock can be covered by another tabified dock even though its object exists. Its visibility signal is the useful input here. Minimize/restore also prompts a visibility recheck. Ordinary editor focus changes do not. The game has no global F or Space shortcut, so typing those characters in an editor cannot reveal or flag cells.

The game's own close button hides the dock and preserves its board. Closing the whole editor is different. The inspected MainWindow first prompts about unsaved files and may cancel. Our shutdown call belongs after those prompts succeed, before editor widgets are removed. A second `aboutToQuit` connection is a fallback. The method is idempotent: a second call returns without double-counting time or writing another result.

## 2.12 Theme-aware art and packaging

The requested new bug and flag images were generated as a transparent two-icon atlas. The left half is the bug, the right half the flag. The production copy is reduced to 192×96 pixels, enough for two 96×96 source icons rendered at 24 logical pixels. Both are embedded as PNG bytes in `graphics_data.py` so the Markdown document contains every required asset.

A theme change loads the active JSON paper color, derives a contrasting foreground/surface, and uses existing DesignTokens for fallbacks. The icon loader colors the generated alpha mask using that foreground. A dark-theme flag becomes light; a light-theme flag becomes dark. It caches the small set of icon/name/color combinations, avoiding repeated decoding while the board paints.

This is why the runtime source has both `graphics_data.py` and `graphics.py`. The first is generated content. The second explains how to use it. Keeping encoded data separate makes the implementation readable. The Python import chain brings both into the frozen application; no external file paths or new `--add-data` image arguments are needed for these particular graphics.

The existing project package pattern includes `cozy*`, so our subpackage fits it. This does not prove your separate Windows build recipe is correct. The inspected tree does not contain your earlier release kit's spec file. The guide therefore gives a concrete Windows packaging verification checklist without inventing a spec filename or claiming an executable was built here.

# 3. Explore documentation

## 3.1 A repeatable method for finding the right method

Begin with the next behavior in ordinary language. Extract its technical responsibility. For “save the best time,” that responsibility is persistent settings; for “react to a click,” it is event delivery; for “show a number in a grid,” it is table-model data. Search for that responsibility within the documentation of the framework already used by the project.

Read the class overview before scanning method names. Check the class's base classes and “all members” list: an inherited method may belong to QWidget or QObject rather than the concrete class you are using. Find the exact overload you intend to call. Write down its receiver, parameters, defaults, result and side effects. Then connect those to actual variables in your design.

The cards below show original declarations/signatures, not reconstructed library implementation bodies. Python signatures are from Python 3.11 documentation or introspection of the installed PyQt5 5.15.11 binding. Qt links are the matching Qt 5 documentation, often shown in C++. The Riverbank signals page could not be retrieved during authoring; the bound signal's signature was instead inspected locally, and its behavior was exercised by the small signal example and Qt tests. That limitation is recorded rather than presenting an unavailable page as inspected.

## 3.2 Choose distinct bug cells: `Random.sample`

**Search/navigation:** search “Python random sample without replacement”; open the `random` reference and find `sample`.

**Original documented signature:**

```text
random.sample(population, k, *, counts=None)
```

**Source:** [Python random.sample](https://docs.python.org/3.11/library/random.html#random.sample). We call the corresponding method on our own `Random` instance.

| Part | Meaning | Our value |
|---|---|---|
| Receiver | Random generator whose sequence is used | `self.rng` |
| `population` | Sequence of eligible choices | `candidates`, excluding the first neighborhood |
| `k` | Number of distinct positions to select | `self.difficulty.bugs` |
| `counts` | Optional multiplicities | Omitted; every cell appears once |
| Result | A new list of sampled entries | Converted to `set` for membership checks |

**Write our call:** first build the candidate list; then write `sampled = self.rng.sample(candidates, self.difficulty.bugs)`. The sampling call cannot enforce our first-click rule unless its population already excludes protected cells. We validate the result to catch a faulty injected test sampler, then assign it to `self.bugs` and calculate counts. `sample` is a library method; `_generate` and `_recount` are our own methods.

## 3.3 Process the next empty-region cell: `deque.popleft`

**Original documented method name/signature:**

```text
popleft()
```

**Source:** [collections.deque.popleft](https://docs.python.org/3.11/library/collections.html#collections.deque.popleft). Import `deque` from `collections`.

The receiver is our `pending` queue. This method has no explicit arguments. It removes and returns the leftmost item and raises IndexError if the queue is empty. Our surrounding `while pending:` condition is therefore part of the call's precondition. Append new work on the right, and use the returned cell ID as `current`. The queue does not track duplicates for us; the separate `queued` set does that.

Write `current = pending.popleft()` only after creating the queue and inside its nonempty loop. Next test whether the cell must be skipped, then reveal it, then schedule its neighbors if its count is zero. This ordering prevents a flagged cell from causing an unintended expansion.

## 3.4 Measure a duration: `time.monotonic_ns`

**Original documented signature:**

```text
 time.monotonic_ns()
```

**Source:** [Python time.monotonic_ns](https://docs.python.org/3.11/library/time.html#time.monotonic_ns). Import the function from `time`.

It takes no arguments and returns a monotonic integer timestamp in nanoseconds. We use differences, not its absolute value. `GameClock` accepts a callable named `now`, defaulting to this function. Passing the callable rather than immediately calling it allows later reads and lets tests supply a fake clock.

First write `self.now = now`. In `start()`, assign `self.started_ns = self.now()` only if no interval is already active. In `elapsed_ns()`, subtract that origin from the current `self.now()` and add the saved accumulated duration. In `stop()`, commit that difference once and clear the origin. No part of this needs QApplication or QTimer.

## 3.5 Schedule label refreshes: `QTimer`

**Original signatures inspected in the PyQt5 binding:**

```text
start(self, msec: int)
start(self)
```

**Source:** [QTimer](https://doc.qt.io/qt-5/qtimer.html), especially [start](https://doc.qt.io/qt-5/qtimer.html#start) and [stop](https://doc.qt.io/qt-5/qtimer.html#stop). Import QTimer from `PyQt5.QtCore`.

Our receiver is `self.timer`, parented to the controller. We set its interval to 100 ms once, then use the parameterless `start()` overload and `stop()`. A timeout calls `_display_time`, which reads the clock. It does not imply that exactly 100 ms elapsed. Ownership controls lifetime; explicitly stopping controls activity while the object remains alive but hidden.

First create the timer, set its interval, and define the handler. Next connect `timeout` to the handler. Finally let `_refresh()` start it only when the dock is visible and Game is RUNNING. Do not start it unconditionally in the constructor: the dock initially exists but is hidden.

## 3.6 Register a handler: bound-signal `connect`

**Original signature inspected from `QTimer().timeout.connect.__doc__`:**

```text
connect(slot, type=Qt.AutoConnection, no_receiver_check=False)
```

**Documentation route:** [PyQt5 signals and slots](https://www.riverbankcomputing.com/static/Docs/PyQt5/signals_slots.html). Page retrieval was unavailable; local binding inspection and executed tests were used. [Qt object and signal concepts](https://doc.qt.io/qt-5/qobject.html) provide the matching underlying framework context.

The receiver is a bound signal, for example `self.panel.board.revealRequested`. `slot` is the callable to run later, here `self.reveal`. `type` selects connection behavior; this same-thread GUI design uses the default. We do not override the receiver-lifetime check.

Write `self.panel.board.revealRequested.connect(self.reveal)` after both objects and methods exist. A later board event emits an integer. That integer becomes the `cell` argument of `self.reveal`. A call to `connect` sets up this route; it does not itself reveal anything. Our own signal names are not built-in Qt APIs.

## 3.7 Answer a table's data request: `data`

**Original binding signature:**

```text
data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any
```

**Source:** [QAbstractItemModel.data](https://doc.qt.io/qt-5/qabstractitemmodel.html#data) and [QAbstractTableModel](https://doc.qt.io/qt-5/qabstracttablemodel.html). Import the table base and QModelIndex from `PyQt5.QtCore`.

| Parameter | Meaning | What our adapter does |
|---|---|---|
| `self` | The table adapter being queried | Reads its `game`, colors and icons |
| `index` | Requested row/column | Rejects an invalid index; computes row-major ID |
| `role` | Which kind of data Qt requests | Returns text, icon, color, alignment or accessible description |
| Return | A value appropriate to that role, or no value | Python `None` for unsupported roles |

Start with the validity check so a missing selection is harmless. Next calculate the cell's visible category: covered, flagged, revealed number, exposed bug or incorrect flag. Only then branch by role. This separates deciding what the player may know from deciding how Qt asks to display it.

When rules change existing cells, our `refresh()` emits `dataChanged` across the board. When dimensions change, `replace_game()` calls the inherited reset methods around the replacement. Neither notification is a reason to run game logic inside `data()`: Qt may ask for the same cell many times while painting.

## 3.8 Read and write the editor's settings

**Original binding signatures inspected locally:**

```text
value(self, key: Optional[str], defaultValue: Any = None, type: type = None) -> Any
setValue(self, key: Optional[str], value: Any)
sync(self)
status(self) -> QSettings.Status
```

**Source:** [QSettings](https://doc.qt.io/qt-5/qsettings.html), including [value](https://doc.qt.io/qt-5/qsettings.html#value), [setValue](https://doc.qt.io/qt-5/qsettings.html#setValue), [sync](https://doc.qt.io/qt-5/qsettings.html#sync) and [status](https://doc.qt.io/qt-5/qsettings.html#status). The Python `type` parameter is a binding convenience; it is not shown in the C++ value declaration.

The receiver is the existing `window.settings`. Our key is the game namespace string. Read with an empty-string default and `type=str`, then parse and validate JSON. Write the new JSON string using `setValue`, call `sync`, and check status. These operations belong to the storage adapter, not to the pure model or per-tick display handler.

`json.dumps` converts our plain Python structure to text; `json.loads` converts text back. [Python's JSON documentation](https://docs.python.org/3.11/library/json.html) explains those conversions. Parsing successfully does not validate our game schema; `Game.restore` and `GameStore.load` do that separately.

## 3.9 Place the game in a dock

**Original binding signatures:**

```text
setWidget(self, widget: Optional[QWidget])
addDockWidget(self, area: Qt.DockWidgetArea, dockwidget: Optional[QDockWidget])
```

**Sources:** [QDockWidget.setWidget](https://doc.qt.io/qt-5/qdockwidget.html#setWidget), [QMainWindow.addDockWidget](https://doc.qt.io/qt-5/qmainwindow.html#addDockWidget), and [QDockWidget.visibilityChanged](https://doc.qt.io/qt-5/qdockwidget.html#visibilityChanged). Classes come from `PyQt5.QtWidgets`; the dock-area enum comes from Qt in QtCore.

The first receiver is our dock; `widget` is the GamePanel. The second receiver is the actual MainWindow; `area` is `Qt.BottomDockWidgetArea` and `dockwidget` is that same dock. These calls connect ownership/layout, not game rules.

Create panel, create dock, put the panel inside it, attach the dock to MainWindow, then hide it initially. Connect visibility after the objects exist. The signal's Boolean tells our controller whether the dock is exposed, including when tabified docks switch. Keep a reference to the controller on MainWindow so all lifecycle connections remain reachable.

## 3.10 Build the requested menu

**Original binding overloads used:**

```text
addMenu(self, title: Optional[str]) -> Optional[QMenu]
addAction(self, text: Optional[str]) -> Optional[QAction]
```

**Source:** [QMenu.addMenu](https://doc.qt.io/qt-5/qmenu.html#addMenu) and [QMenu.addAction](https://doc.qt.io/qt-5/qmenu.html#addAction).

The title/text argument is the displayed label; the returned object is retained so it can be configured or connected. MainWindow's menu bar supplies the top-level MiniGames menu. Its BugSweeper submenu contains the show command and three highscore commands.

Inside the difficulty loop, bind the current key as a lambda default: `selected=key`. Without that binding, callbacks could all read the loop variable's final value and show Expert scores. `checked=False` accepts QAction's emitted checked argument; our highscore operation does not use it.

## 3.11 Return keyboard focus safely

**Original binding signatures:**

```text
setFocus(self, reason: Qt.FocusReason)
setVisible(self, visible: bool)
```

**Sources:** [QWidget.setFocus](https://doc.qt.io/qt-5/qwidget.html#setFocus) and [QWidget.visible](https://doc.qt.io/qt-5/qwidget.html#visible-prop). These are inherited widget operations.

Use the board as the receiver when opening, with `Qt.OtherFocusReason` for an explicit programmatic request. Use a valid prior editor widget as the receiver when hiding. Visibility and focus are separate: showing a dock is not sufficient to establish where typing goes.

Our remembered target is a weak reference; `sip.isdeleted(target)` checks the underlying Qt lifetime before calls on it. If that target has gone away, ask the inspected MainWindow's `current_editor()` method for a replacement. This is a project-specific connection, not a Qt method.

## 3.12 Observe minimize/restore without a polling loop

**Original binding signatures:**

```text
installEventFilter(self, a0: Optional[QObject])
eventFilter(self, a0: Optional[QObject], a1: Optional[QEvent]) -> bool
```

**Sources:** [QObject.installEventFilter](https://doc.qt.io/qt-5/qobject.html#installEventFilter), [eventFilter](https://doc.qt.io/qt-5/qobject.html#eventFilter) and [QEvent types](https://doc.qt.io/qt-5/qevent.html#Type-enum).

The binding uses generic argument names; our override names them `watched` and `event` to explain their roles. Install the controller as a filter on the dock and main window. On WindowStateChange, queue a one-shot visibility check so the new window state can settle. Delegate other events to the superclass. Do not consume every event, and do not install a periodic timer just to ask whether a dock is hidden.

The board also recognizes ShortcutOverride for its unmodified local game keys. That stops a matching application action from intercepting those keys while the board owns focus; it does not intercept typing elsewhere.

## 3.13 Turn generated image bytes into a themed icon

**Original binding overload used for the crop:**

```text
copy(self, ax: int, ay: int, awidth: int, aheight: int) -> QPixmap
```

**Sources:** [QPixmap.copy](https://doc.qt.io/qt-5/qpixmap.html#copy), [loadFromData](https://doc.qt.io/qt-5/qpixmap.html#loadFromData), and [QPainter composition modes](https://doc.qt.io/qt-5/qpainter.html#CompositionMode-enum).

The receiver is the decoded two-icon atlas. `ax` selects its left or right half; `ay` is zero; width is half the atlas width; height is its full height. The returned pixmap is the chosen symbol. The loader then paints a theme color in SourceIn mode, preserving that symbol's alpha shape. End the painter before returning the QIcon.

Decode only after QApplication exists. Cache by icon name and color. The paint path should request an already prepared icon rather than decode image bytes for every cell.

## 3.14 Use original project methods as integration evidence

Before adding code to an existing method, inspect that exact method at the baseline. For example, the original project method below is short enough to show in full:

```python
    def _active_theme_path(self):
        """Absolute path of the theme file the settings currently name."""
        return self._theme_path(self.settings.value("theme", "theme.json", type=str))
```

**Source:** [MainWindow._active_theme_path in main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py#L1823).

There are no explicit parameters besides the MainWindow instance. It reads the stored theme filename, defaults to `theme.json`, and delegates path resolution to the existing `_theme_path`. Its return value is the path our controller passes to `apply_theme`. It does not emit a theme change notification, so we must also add a call in `_apply_settings` for later changes. That conclusion comes from the actual call paths, not an assumed framework signal.

The full new implementations in Section 5 are our source, with their own docstrings. The original Before blocks for MainWindow edits are copied from the repository. Do not confuse those two kinds of source.

## 3.15 Supporting APIs: read their parameters before wiring them

The larger operations above depend on a few smaller methods. These declarations were inspected in the installed PyQt5 binding. The links lead to the corresponding Qt 5 documentation; parameter names such as `self` are Python binding names rather than C++ spelling.

**Table dimensions and model replacement — original binding declarations:**

```text
rowCount(self, parent: QModelIndex = QModelIndex()) -> int
columnCount(self, parent: QModelIndex = QModelIndex()) -> int
beginResetModel(self)
endResetModel(self)
setModel(self, model: Optional[QAbstractItemModel])
```

[QAbstractItemModel](https://doc.qt.io/qt-5/qabstractitemmodel.html) defines the count/reset protocol; [QTableView.setModel](https://doc.qt.io/qt-5/qtableview.html#setModel) installs the adapter. `parent` defaults to an invalid root index; our flat board returns no children for a valid parent. The two reset calls take no additional arguments and bracket replacement when dimensions can change. `setModel` receives our BoardTableModel, retained by GamePanel. Qt will query that same object later for data. Replacing the controller's Game alone does not update the adapter's reference.

**Pointer coordinates and selection — original binding declarations:**

```text
indexAt(self, p: QPoint) -> QModelIndex
setCurrentIndex(self, index: QModelIndex)
```

[QTableView.indexAt](https://doc.qt.io/qt-5/qtableview.html#indexAt) maps viewport position `p` to a table index. We pass `event.pos()` from the table's mouse event. An index can be invalid when the pointer is outside cells; check before converting. [QAbstractItemView.setCurrentIndex](https://doc.qt.io/qt-5/qabstractitemview.html#setCurrentIndex) makes that index current for keyboard navigation. It does not reveal the cell; our signal carries that separate intention to the controller.

**Combo item data and avoiding recursive changes — original binding declarations:**

```text
addItem(self, text: Optional[str], userData: Any = None)
itemData(self, index: int, role: int = Qt.UserRole) -> Any
findData(self, data: Any, role: int = Qt.UserRole, flags: Union[Qt.MatchFlags, Qt.MatchFlag] = Qt.MatchExactly|Qt.MatchCaseSensitive) -> int
blockSignals(self, b: bool) -> bool
```

[QComboBox](https://doc.qt.io/qt-5/qcombobox.html) supplies the first three. `text` is the displayed label; `userData` is our preset key. `itemData` reads that key at a selected integer index. `findData` finds the index of a known key; default user role and exact case-sensitive matching suit our fixed strings. [QObject.blockSignals](https://doc.qt.io/qt-5/qobject.html#blockSignals) receives True to suppress signals and False to restore them; its return value is the previous blocked state. Our panel owns this brief synchronization, so it blocks while setting the selected preset and immediately unblocks. This prevents a presentation refresh from being interpreted as another user difficulty change.

**Timer control — original binding declarations used:**

```text
setInterval(self, msec: int)
stop(self)
singleShot(msec: int, slot: PYQT_SLOT)
```

[QTimer](https://doc.qt.io/qt-5/qtimer.html) uses milliseconds for scheduling. Pass 100 to the owned display timer's `setInterval`; call parameterless `stop` when inactive. For minimize/restore handling, `QTimer.singleShot(0, self._sync_visibility)` schedules one callback after control returns to the event loop. `slot` is a callable, not its result. Zero does not create a repeated polling loop. The owned repeating timer and this one-shot event response serve different purposes.

**Image decoding and composition — original binding declarations used:**

```text
loadFromData(self, buf: Union[QByteArray, bytes, bytearray], format: Optional[str] = None, flags: Union[Qt.ImageConversionFlags, Qt.ImageConversionFlag] = Qt.AutoColor) -> bool
setCompositionMode(self, mode: QPainter.CompositionMode)
end(self) -> bool
```

[QPixmap.loadFromData](https://doc.qt.io/qt-5/qpixmap.html#loadFromData) receives decoded PNG `bytes` as `buf`, the explicit string `"PNG"` as `format`, and default conversion flags. Its Boolean result reports decoding success. [QPainter.setCompositionMode](https://doc.qt.io/qt-5/qpainter.html#setCompositionMode) receives `CompositionMode_SourceIn`; our subsequent color fill keeps the cropped symbol's alpha shape. [QPainter.end](https://doc.qt.io/qt-5/qpainter.html#end) takes no further arguments and ends painting before the pixmap is used as an icon.

**Python asset decoding, caching and weak references — original documented declarations:**

```text
base64.b64decode(s, altchars=None, validate=False)
functools.lru_cache(maxsize=128, typed=False)
weakref.ref(object[, callback])
```

[`b64decode`](https://docs.python.org/3.11/library/base64.html#base64.b64decode) receives our ASCII atlas constant as `s` and returns bytes. We use the standard alphabet (`altchars=None`) and default decoder validation; QPixmap then checks image decoding. The constant is supplied with this guide, not downloaded at runtime. [`lru_cache`](https://docs.python.org/3.11/library/functools.html#functools.lru_cache) receives our chosen `maxsize=24`; `typed=False` keeps its default argument-key behavior. It wraps `game_icon`, retaining results for repeated name/color pairs. [`weakref.ref`](https://docs.python.org/3.11/library/weakref.html#weakref.ref) receives the prior focus widget; no callback is needed. Calling the reference later yields the object if it remains alive, otherwise None. A separate `sip.isdeleted` check still matters for a surviving Python wrapper whose Qt object was deleted.

These smaller methods are useful because they complete a specific connection: coordinate → index, preset key → combo item, state replacement → model notification, image bytes → icon, or prior editor → safe focus return. Learn that connection alongside the method name.

# 4. Plan your implementation

## 4.1 File inventory and dependency order

Create `cozy/bug_sweeper/` inside the existing `cozy` directory. Do not rename the repository's existing packages. The following complete files are supplied below.

| Order | Operation | File | Responsibility |
|---|---|---|---|
| 1 | CREATE | `cozy/bug_sweeper/__init__.py` | Explicit package boundary. |
| 2 | CREATE | `cozy/bug_sweeper/model.py` | Presets, states, geometry, generation, reveal, flags, validation. |
| 3 | CREATE | `cozy/bug_sweeper/timing.py` | Accumulated monotonic duration and formatting. |
| 4 | CREATE | `cozy/bug_sweeper/storage.py` | Versioned QSettings envelope and top-three records. |
| 5 | CREATE | `cozy/bug_sweeper/graphics_data.py` | Embedded generated PNG atlas. |
| 6 | CREATE | `cozy/bug_sweeper/graphics.py` | Decode, select and tint cached icons. |
| 7 | CREATE | `cozy/bug_sweeper/view.py` | Qt adapter, local board input and panel composition. |
| 8 | CREATE | `cozy/bug_sweeper/controller.py` | Menu, dock, signals, clock, persistence, theme and focus. |
| 9 | INSERT | `main.py` | Import; controller construction; theme update; accepted shutdown. |
| 10 | CREATE | `tests/test_bug_sweeper_model.py` | Deterministic pure-rule and clock tests. |
| 11 | CREATE | `tests/test_bug_sweeper_ui.py` | Widget/controller/storage tests with disposable settings. |

Four optional runnable study examples are `lessons/bug_sweeper_state.py`, `lessons/bug_sweeper_grid.py`, `lessons/bug_sweeper_clock.py`, and `lessons/bug_sweeper_signal.py`. Section 6 also supplies three optional exercise solutions: `lessons/bug_sweeper_exercise_beginner.py`, `lessons/bug_sweeper_exercise_intermediate.py`, and `lessons/bug_sweeper_exercise_challenge.py`. None is imported by the editor. All seven files appear in the final reference section.

Keep `pyproject.toml`, `resources_rc.py`, the existing icon provider, existing theme JSON and the sidebar unchanged. The new package fits the verified `cozy*` discovery rule, uses installed PyQt5, and carries its art as Python module data. Existing pytest and pytest-qt extras cover the tests.

## 4.2 Installation starting point

Work from the repository root in your existing environment. First record your actual checkout with `git rev-parse HEAD`. Compare it with the baseline above. A different SHA is not automatically incompatible, but it means every Before block must be compared before replacement. Never overwrite local changes simply to match this guide.

Install the project's declared test dependencies if needed:

```powershell
python -m pip install -e ".[test]"
```

The inspected `[project.gui-scripts]` entry is `markdown-editor = "main:main"`. The source also has a `__main__` guard calling that function. After installation, run `python main.py` from the repository root, or `markdown-editor` from the activated environment. Neither full-editor launch was executed during guide preparation.

The inspected dependency range supports Python 3.11 and later, but your packaged executable must use a Python/Qt combination supported by your actual build environment. This guide does not change your interpreter configuration or recreate your virtual environment.

## 4.3 Connection map: every route that must exist

| Source | Destination | Why this connection exists |
|---|---|---|
| MainWindow constructor | `BugSweeperController(self)` | Install exactly one game after the body/dock infrastructure exists. |
| MiniGames show action | `_toggle` → `show_game` / `hide_game` | Reach the dock through the requested menu. |
| Each highscore action | `show_highscores(bound_difficulty)` | Display the correct preset's three times. |
| Board mouse/keys | `revealRequested` / `flagRequested` | Convert user input to cell IDs. |
| Those signals | controller `reveal` / `flag` | Apply one rule path for mouse and keyboard. |
| Restart button / difficulty combo | `new_game` / `_difficulty_changed` | Confirm replacing progress; reset state and clock together. |
| Dock visibility | `_dock_visibility` → `_sync_visibility` | Freeze/resume gameplay and manage record eligibility. |
| Window/dock state changes | event filter → queued visibility check | Handle minimize/restore without polling. |
| Display timer timeout | `_display_time` | Update only the elapsed label. |
| Action or state transition | `_save` | Preserve progress and records without periodic disk writes. |
| MainWindow `_apply_settings` | controller `apply_theme` | Apply later theme changes to this panel too. |
| Explicit game hide/close | `_restore_focus` | Return typing to a valid editor target. |
| Accepted MainWindow close | controller `shutdown` | Stop timing and persist before widgets are disposed. |
| QApplication `aboutToQuit` | controller `shutdown` | Idempotent fallback for application exit. |

## 4.4 What the intermediate checkpoints prove

After creating model/timing, syntax checks and pure tests can run without Qt. After creating storage/graphics/view/controller, the isolated Qt host tests exercise the game without importing your whole editor. After the four MainWindow insertions, compiling the patched source confirms syntax, but only launching the actual editor verifies complete integration with its other services.

The guide's tests were run against the exact reference modules. A successful small-host test is not a claim that the full MyCodeEditor window was launched. A Linux offscreen result is not a Windows native-window-manager result. Those distinctions are retained in Section 6 rather than hidden behind a single “tested” label.

# 5. Write it yourself

Here “write it yourself” means follow an explained construction path with complete reference code available at every step. Nothing depends on guessing a missing method. Create the files in the order below. All paths are relative to the MyCodeEditor repository root. The directory `cozy/bug_sweeper/` is new at the inspected commit; keep the existing `cozy` package.

## 5.1 Create the package boundary

**CREATE:** `cozy/bug_sweeper/__init__.py`. **BEFORE:** this file and the `bug_sweeper` subpackage do not exist in the inspected source.

**Sources and API choice.** The existing `cozy` package is already part of package discovery in the inspected `pyproject.toml`. Python's [package documentation](https://docs.python.org/3.11/tutorial/modules.html#packages) explains the role of `__init__.py`. We do not need an import that launches the game as a side effect.

**Writing walkthrough.** Start with a package docstring and nothing else. The caller will explicitly import `BugSweeperController` from `controller`. Keeping this file free of Qt imports also allows a pure-model test to import `cozy.bug_sweeper.model` without requiring a QApplication. The folder groups related files; it is not an arcade host.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/__init__.py`**

<!-- source-file:cozy/bug_sweeper/__init__.py -->
```python
"""Bug Sweeper: pure rules plus optional Qt presentation and integration."""
```

## 5.2 Write the pure rules before creating a widget

**CREATE:** `cozy/bug_sweeper/model.py`. **BEFORE:** no such file exists at the inspected commit.

**Sources and API choice.** Use the state, coordinates and queue lessons in Sections 2.1–2.6. Section 3.2 explains `Random.sample`; Section 3.3 explains `deque.popleft`. The remaining standard-library tools are [dataclasses](https://docs.python.org/3.11/library/dataclasses.html), [Enum](https://docs.python.org/3.11/library/enum.html), and [UUID](https://docs.python.org/3.11/library/uuid.html). These are Python modules, not Qt classes. `uuid4()` produces a new run identity; it is not the randomness used to place bugs.

**Writing walkthrough: define the information you need.** Start with imports for `deque`, `dataclass`, `Enum`, `Random`, `UUID` and `uuid4`. Write `Difficulty` as a frozen dataclass because a preset's dimensions must not change halfway through a game. Its `key` is the storage identifier; its `title` is the human-readable label. Keeping these separate allows a displayed label to change without silently invalidating saved records. Put the three agreed presets in one dictionary so the model, combo box and menu all read the same values.

Next write `State`. One enum value describes the lifecycle at a time. Then write `Game.__init__`. It receives a difficulty key and optionally a sampler. Translate the key to its `Difficulty`, keep the sampler on the instance, and initialize empty sets for bugs, revealed cells and flags. These sets answer membership questions directly. `counts` is derived information; `first` and `exploded` remember the opening and loss cells. `eligible` remembers whether a record is still allowed, independently of whether the game is currently running. A new `run_id` follows this board through saves and prevents the same retained win from being entered twice.

**Writing walkthrough: make coordinates safe before using them.** Add the `size` property as rows × columns. Write `_check_cell` before indexing any list: accept actual integers in `0 <= cell < size`, rejecting booleans as well as negative or oversized values. Then write `neighbors(cell)`: convert using `divmod`, try offsets −1/0/1 on both axes, skip `(0, 0)`, check both bounds, and yield a row-major ID. Every later geometric rule uses this method, so corner handling does not get reimplemented differently in generation and reveal.

**Writing walkthrough: generate only after the opening cell is known.** Write `_generate(first)` next. Build the protected set from `first` and its neighbors. Produce a list of all remaining IDs and call `self.rng.sample(candidates, self.difficulty.bugs)`. The first parameter is a sequence of legal positions; the second is the exact bug count. Check that the supplied sampler actually returned enough distinct legal positions. This extra check makes failures in test doubles clear. Only then store the bugs and first cell, derive counts through `_recount`, and transition to RUNNING. `_recount` sums membership tests over each cell's neighbors; it does not place anything.

**Writing walkthrough: reveal is a sequence of decisions.** Begin `reveal(cell)` with validation and early returns for terminal/paused state, flagged cells and already revealed cells. Returning `False` means “no change,” which lets the controller avoid unnecessary saving and refreshing. Generate the board if this is the first accepted reveal. Check for a bug before entering flood fill: a hit records the exploded cell, changes state to LOST, and returns `True`.

For a safe cell, create `pending = deque([cell])` and a `queued` set. Remove one pending cell with `popleft`; skip flags, bugs and already revealed cells; reveal the current safe cell. Only a zero count adds neighbors to the queue. A numbered cell becomes visible but does not expand beyond itself. Mark a neighbor queued when adding it, not later when processing it; otherwise several zeros can repeatedly enqueue the same neighbor. After the queue is empty, compare the revealed count with total cells minus bugs. Equality changes state to WON. This is the entire winning rule; no UI button decides that a game is won.

**Writing walkthrough: flags and lifecycle.** In `toggle_flag`, check state and covered status first. Check removal before checking the cap so a player can always remove an existing flag even when all flags are used. Only a new addition is limited by the bug count. `pause` accepts only RUNNING and changes both state and eligibility. `resume` accepts only PAUSED and changes state alone. That missing eligibility assignment is deliberate: a pause cannot be undone for records.

**Writing walkthrough: serialize truth, then validate on restore.** `snapshot` returns a new plain dictionary. Sort sets into lists so saved data and test failures are readable. Leave out `counts`; rebuilding them prevents two stored versions of board truth from disagreeing. `restore` is a class method because it creates a new Game from data, rather than mutating an existing widget's object. Validate the preset, state, run identity, list types, cell ranges, duplicates, flag cap, first-click protection and consistency of terminal states. Recount only after accepting the bug positions. A restored RUNNING state becomes PAUSED, and every restored board loses record eligibility. Loading never starts a clock. The controller does that only when the dock is exposed.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/model.py`**

<!-- source-file:cozy/bug_sweeper/model.py -->
```python
"""Deterministic Minesweeper rules with no Qt, filesystem, or clock dependency.

Cells are row-major integers. Public actions return whether anything changed.
Randomness is injected through an object exposing ``sample(population, k)``.
"""
from collections import deque
from dataclasses import dataclass
from enum import Enum
from random import Random
from uuid import UUID, uuid4


@dataclass(frozen=True)
class Difficulty:
    """Fixed board dimensions and number of hidden bugs."""

    key: str
    title: str
    rows: int
    columns: int
    bugs: int


DIFFICULTIES = {
    "beginner": Difficulty("beginner", "Beginner", 9, 9, 10),
    "intermediate": Difficulty("intermediate", "Intermediate", 16, 16, 40),
    "expert": Difficulty("expert", "Expert", 16, 30, 99),
}


class State(str, Enum):
    """Mutually exclusive lifecycle states; READY has no generated bugs."""

    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    WON = "won"
    LOST = "lost"


class Game:
    """Own board truth; the UI may request actions but must not change sets.

    Args:
        difficulty: A key from DIFFICULTIES.
        rng: Optional sampler. Tests supply a controlled sampler; ordinary
            games receive their own Random instance, independent of globals.
    """

    def __init__(self, difficulty="beginner", rng=None):
        self.difficulty = DIFFICULTIES[difficulty]
        self.rng = rng if rng is not None else Random()
        self.state = State.READY
        self.bugs = set()
        self.revealed = set()
        self.flags = set()
        self.counts = [0] * self.size
        self.first = None
        self.exploded = None
        self.eligible = True
        self.run_id = uuid4().hex

    @property
    def size(self):
        """Number of cells, including bugs and covered cells."""
        return self.difficulty.rows * self.difficulty.columns

    def _check_cell(self, cell):
        """Reject non-integer or out-of-board input before indexing."""
        if type(cell) is not int or not 0 <= cell < self.size:
            raise ValueError("Cell is outside the board")

    def neighbors(self, cell):
        """Yield the up-to-eight valid surrounding cell IDs, never self.

        Convert to row/column first so moving left cannot wrap to another row.
        """
        self._check_cell(cell)
        row, column = divmod(cell, self.difficulty.columns)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nr, nc = row + dr, column + dc
                if (dr or dc) and 0 <= nr < self.difficulty.rows and 0 <= nc < self.difficulty.columns:
                    yield nr * self.difficulty.columns + nc

    def _generate(self, first):
        """Sample distinct bugs outside the first cell's protected neighborhood."""
        protected = {first, *self.neighbors(first)}
        candidates = [cell for cell in range(self.size) if cell not in protected]
        sampled = self.rng.sample(candidates, self.difficulty.bugs)
        bugs = set(sampled)
        if len(bugs) != self.difficulty.bugs or not bugs.issubset(candidates):
            raise ValueError("Sampler returned an invalid board")
        self.bugs = bugs
        self.first = first
        self._recount()
        self.state = State.RUNNING

    def _recount(self):
        """Derive counts from bug positions; stored counts are never trusted."""
        self.counts = [sum(n in self.bugs for n in self.neighbors(cell)) for cell in range(self.size)]

    def reveal(self, cell):
        """Reveal one cell or its connected empty region and numbered border.

        Flags block reveal and expansion. Clicking an already revealed number
        does nothing: no chord revealing is implemented. A bug ends the game.
        """
        self._check_cell(cell)
        if self.state not in (State.READY, State.RUNNING) or cell in self.flags or cell in self.revealed:
            return False
        if self.state == State.READY:
            self._generate(cell)
        if cell in self.bugs:
            self.revealed.add(cell)
            self.exploded = cell
            self.state = State.LOST
            return True
        pending = deque([cell])
        queued = {cell}
        while pending:
            current = pending.popleft()
            if current in self.flags or current in self.bugs or current in self.revealed:
                continue
            self.revealed.add(current)
            if self.counts[current] == 0:
                for neighbor in self.neighbors(current):
                    if neighbor not in queued:
                        queued.add(neighbor)
                        pending.append(neighbor)
        if len(self.revealed) == self.size - self.difficulty.bugs:
            self.state = State.WON
        return True

    def toggle_flag(self, cell):
        """Toggle a covered cell's flag without exceeding the bug count."""
        self._check_cell(cell)
        if self.state not in (State.READY, State.RUNNING) or cell in self.revealed:
            return False
        if cell in self.flags:
            self.flags.remove(cell)
        elif len(self.flags) < self.difficulty.bugs:
            self.flags.add(cell)
        else:
            return False
        return True

    def pause(self):
        """Pause a started game and permanently remove record eligibility."""
        if self.state == State.RUNNING:
            self.state = State.PAUSED
            self.eligible = False
            return True
        return False

    def resume(self):
        """Continue a paused board; resuming cannot restore record eligibility."""
        if self.state == State.PAUSED:
            self.state = State.RUNNING
            return True
        return False

    def snapshot(self):
        """Return JSON-ready board state; derived counts are intentionally omitted."""
        return {
            "difficulty": self.difficulty.key, "state": self.state.value,
            "bugs": sorted(self.bugs), "revealed": sorted(self.revealed),
            "flags": sorted(self.flags), "first": self.first,
            "exploded": self.exploded, "eligible": self.eligible,
            "run_id": self.run_id,
        }

    @classmethod
    def restore(cls, data):
        """Validate persisted state, derive counts, and disqualify restored games.

        Raises ValueError for unsupported or inconsistent data. A running
        snapshot becomes PAUSED; it resumes only when the dock is visible.
        """
        if not isinstance(data, dict) or data.get("difficulty") not in DIFFICULTIES:
            raise ValueError("Unknown saved difficulty")
        game = cls(data["difficulty"])
        try:
            game.state = State(data["state"])
            run_id = data["run_id"]
            if not isinstance(run_id, str) or UUID(run_id).hex != run_id:
                raise ValueError("Invalid run ID")
            game.run_id = run_id
            for name in ("bugs", "revealed", "flags"):
                values = data[name]
                if not isinstance(values, list) or len(values) > game.size:
                    raise ValueError("Invalid cell list")
                for cell in values:
                    game._check_cell(cell)
                if len(set(values)) != len(values):
                    raise ValueError("Duplicate cell")
                setattr(game, name, set(values))
            if len(game.flags) > game.difficulty.bugs or game.flags & game.revealed:
                raise ValueError("Invalid flags")
            game.first, game.exploded = data["first"], data["exploded"]
            if game.state == State.READY:
                if game.bugs or game.revealed or game.first is not None or game.exploded is not None:
                    raise ValueError("READY must not contain a generated board")
            else:
                game._check_cell(game.first)
                if len(game.bugs) != game.difficulty.bugs or game.first not in game.revealed:
                    raise ValueError("Invalid generated board")
                if {game.first, *game.neighbors(game.first)} & game.bugs:
                    raise ValueError("First reveal was not protected")
                hit = game.revealed & game.bugs
                safe_count = len(game.revealed - game.bugs)
                if game.state == State.LOST:
                    game._check_cell(game.exploded)
                    if hit != {game.exploded} or safe_count == game.size - game.difficulty.bugs:
                        raise ValueError("Invalid loss")
                elif hit or game.exploded is not None:
                    raise ValueError("Only LOST may reveal a bug")
                if (game.state == State.WON) != (safe_count == game.size - game.difficulty.bugs):
                    raise ValueError("Inconsistent win state")
            game._recount()
        except (KeyError, TypeError, AttributeError) as error:
            raise ValueError("Incomplete saved game") from error
        game.eligible = False
        if game.state == State.RUNNING:
            game.state = State.PAUSED
        return game
```

**Trace and verify.** `Game(rng=...) → reveal(0) → _generate(0) → _recount() → queue expansion → RUNNING or WON`. The deterministic tests in Section 6 cover the exact board decisions. This module imports no Qt classes and can be tested independently of a window.

## 5.3 Measure active time independently of display callbacks

**CREATE:** `cozy/bug_sweeper/timing.py`. **BEFORE:** this file is absent.

**Sources and API choice.** Use the runnable clock example in Section 2.7 and the original `monotonic_ns()` declaration in Section 3.4. This module uses the standard library only. There is deliberately no QTimer here.

**Writing walkthrough.** Start by importing `monotonic_ns`. In `GameClock.__init__`, accept a callable named `now`, defaulting to that function, and an accumulated duration. Keep `started_ns = None` to represent a stopped clock. Do not use zero to mean stopped: zero is a valid timestamp in our fake clock.

Write `start` so that it reads the clock only when no interval is already open. Repeated visibility notifications must not reset the beginning of an interval. Write `stop` as the inverse: if an interval exists, add the difference between now and its origin to accumulated time, then clear the origin. A second stop must do nothing. `elapsed_ns` uses the same difference without committing it; merely looking at the time must not change the duration. `max(0, ...)` prevents a negative contribution from a badly behaved test clock, although the real monotonic clock is chosen to avoid backward movement.

Write `format_time` outside the class because converting a duration to text does not need clock ownership. Divide nanoseconds into milliseconds, then use `divmod` to split minutes, seconds and remaining milliseconds. The display is rounded down to milliseconds; records retain integer nanoseconds. All caller code uses the same formatter, so the dock and highscore dialog agree.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/timing.py`**

<!-- source-file:cozy/bug_sweeper/timing.py -->
```python
"""Elapsed-time accumulation, independent of Qt timer delivery."""
from time import monotonic_ns


class GameClock:
    """Accumulate active intervals using an injectable monotonic clock.

    Args:
        now: Callable returning monotonic integer nanoseconds.
        elapsed_ns: Previously accumulated duration, never an old clock origin.
    """

    def __init__(self, now=monotonic_ns, elapsed_ns=0):
        self.now = now
        self.accumulated_ns = elapsed_ns
        self.started_ns = None

    def start(self):
        """Start/resume once; repeated calls must not reset the interval."""
        if self.started_ns is None:
            self.started_ns = self.now()

    def stop(self):
        """Commit the current interval once and stop accumulating."""
        if self.started_ns is not None:
            self.accumulated_ns += max(0, self.now() - self.started_ns)
            self.started_ns = None

    def elapsed_ns(self):
        """Read elapsed duration without mutating state or counting GUI ticks."""
        extra = 0 if self.started_ns is None else max(0, self.now() - self.started_ns)
        return self.accumulated_ns + extra


def format_time(nanoseconds):
    """Render integer duration as minutes:seconds.milliseconds, rounded down."""
    milliseconds = nanoseconds // 1_000_000
    seconds, millis = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}.{millis:03d}"
```

**Trace and verify.** `start at 0 → stop at 2 seconds → wait while stopped → start again → read 1 active second later` gives 3 seconds. No `sleep` is needed to test this: inject a function returning controlled values. The pure tests include exactly this kind of interval check.

## 5.4 Store the board and top-three records through the editor's settings

**CREATE:** `cozy/bug_sweeper/storage.py`. **BEFORE:** this file is absent.

**Sources and API choice.** Section 3.8 explains the original `QSettings.value`, `setValue`, `sync` and `status` methods. Use the actual `window.settings` instance inspected in `main.py`. The [Python JSON reference](https://docs.python.org/3.11/library/json.html) documents `loads` (text to Python values) and `dumps` (Python values to text). Passing a JSON string into QSettings matches the project's existing complex-session convention.

**Writing walkthrough: choose one envelope.** Start with `json`, `UUID`, `QSettings`, and the pure model imports. Define one namespaced key, `minigames/bug_sweeper/v1`. The version in the JSON envelope is also checked; a future incompatible format should not be silently interpreted as this one. `valid_duration` accepts real nonnegative integer durations with a fixed upper bound. This is validation of loaded input, not a way to calculate time.

Create `GameStore(settings)` with the injected settings object, empty per-difficulty record lists, and a message string for recoverable problems. It must not create another production settings namespace. Tests instead pass a temporary INI store through the same interface.

**Writing walkthrough: load in recoverable stages.** `load` first reads a string with an empty default. No saved data means a fresh Beginner game and zero duration. Otherwise check the input size and envelope version, then clean each difficulty's records: accept valid durations and run IDs, ignore duplicate IDs, sort fastest first, and retain three. Validate the saved session and call `Game.restore` for board validation. A READY game cannot have elapsed time because flagging alone never starts the clock. If the board is invalid after records were cleaned, return a fresh board while retaining those valid records. Expose a short notice rather than throwing an exception through application startup.

**Writing walkthrough: insert a record only through the rule gate.** Write `record_win(game, elapsed_ns)` to return immediately unless the game is WON, eligible and the duration is valid. Look for its run ID in the retained rows before appending. Sort ascending and take the first three. Python's stable sort retains the order of equal durations, making tie handling deterministic. The method changes in-memory records; the following `save` persists them together with the terminal board. No record is inserted by loading a save.

**Writing walkthrough: persist at state boundaries.** In `save`, make one dictionary containing version, session and records, call `json.dumps`, write it under the game key, then call `sync`. Inspect `status`; if it reports an error, preserve the running in-memory game and show a notice. Returning success allows a caller or test to observe the outcome. We do not write from the 100 ms display callback. Moves, pause/resume, restart and shutdown are meaningful save boundaries. An abrupt process kill can lose active time since the last saved action; crash recovery is not the same guarantee as an orderly accepted close.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/storage.py`**

<!-- source-file:cozy/bug_sweeper/storage.py -->
```python
"""Versioned Bug Sweeper state inside the editor's existing QSettings store."""
import json
from uuid import UUID

from PyQt5.QtCore import QSettings

from .model import DIFFICULTIES, Game, State

SETTINGS_KEY = "minigames/bug_sweeper/v1"


def valid_duration(value):
    """Accept real integer nanoseconds, not booleans or unbounded numbers."""
    return type(value) is int and 0 <= value <= 2**63 - 1


class GameStore:
    """Own one JSON envelope so board and record changes share one write.

    The injected QSettings is MainWindow.settings in production. Tests use a
    temporary INI file and never touch the user's native settings store.
    ``message`` exposes recoverable read/write errors without modal dialogs.
    """

    def __init__(self, settings):
        self.settings = settings
        self.records = {key: [] for key in DIFFICULTIES}
        self.message = ""

    def load(self):
        """Return (game, elapsed_ns), preserving valid records if a board is bad."""
        raw = self.settings.value(SETTINGS_KEY, "", type=str)
        if not raw:
            return Game(), 0
        try:
            if len(raw) > 100_000:
                raise ValueError("Saved game is too large")
            data = json.loads(raw)
            if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
                raise ValueError("Unsupported save version")
            records = data.get("records", {})
            if not isinstance(records, dict):
                raise ValueError("Invalid record data")
            for key in DIFFICULTIES:
                seen, cleaned = set(), []
                rows = records.get(key, [])
                if not isinstance(rows, list):
                    rows = []
                for row in rows[:100]:
                    if not isinstance(row, dict) or not valid_duration(row.get("elapsed_ns")):
                        continue
                    run_id = row.get("run_id")
                    try:
                        if not isinstance(run_id, str) or UUID(run_id).hex != run_id or run_id in seen:
                            continue
                    except ValueError:
                        continue
                    seen.add(run_id)
                    cleaned.append({"run_id": run_id, "elapsed_ns": row["elapsed_ns"]})
                self.records[key] = sorted(cleaned, key=lambda row: row["elapsed_ns"])[:3]
            session = data["session"]
            if not isinstance(session, dict) or not valid_duration(session.get("elapsed_ns")):
                raise ValueError("Invalid saved duration")
            game = Game.restore(session["game"])
            elapsed = session["elapsed_ns"]
            if game.state == State.READY and elapsed != 0:
                raise ValueError("An unstarted game cannot have elapsed time")
            return game, elapsed
        except (ValueError, KeyError, TypeError):
            self.message = "Saved game was invalid. A fresh Beginner board was opened."
            return Game(), 0

    def record_win(self, game, elapsed_ns):
        """Insert a qualifying win once and retain the three lowest durations.

        Equal times keep their original order. Paused/restored games never
        qualify. Call save afterwards to persist the updated envelope.
        """
        if game.state != State.WON or not game.eligible or not valid_duration(elapsed_ns):
            return False
        rows = self.records[game.difficulty.key]
        if any(row["run_id"] == game.run_id for row in rows):
            return False
        row = {"run_id": game.run_id, "elapsed_ns": elapsed_ns}
        self.records[game.difficulty.key] = sorted(rows + [row], key=lambda item: item["elapsed_ns"])[:3]
        return row in self.records[game.difficulty.key]

    def save(self, game, elapsed_ns):
        """Persist current state and records; return success and expose failures."""
        data = {"version": 1, "session": {"game": game.snapshot(), "elapsed_ns": elapsed_ns}, "records": self.records}
        self.settings.setValue(SETTINGS_KEY, json.dumps(data, separators=(",", ":")))
        self.settings.sync()
        if self.settings.status() != QSettings.NoError:
            self.message = "Bug Sweeper could not save its state. Check settings write access."
            return False
        self.message = ""
        return True
```

**Trace and verify.** On a win, the controller stops its clock, calls `record_win`, then `_save`. The resulting JSON contains both the new record and the matching finished board. The temporary-INI tests verify top-three order, duplicate handling, malformed saves and restart restoration without touching your real editor settings.

## 5.5 Add the generated art as self-contained bytes

**CREATE:** `cozy/bug_sweeper/graphics_data.py`. **BEFORE:** this file is absent; the existing icon provider has no supported bug name.

**Sources and API choice.** The new bug and flag silhouettes were generated for this guide. A transparent PNG atlas holds a bug in the left half and a flag in the right half. The final embedded atlas is 192 × 96 pixels. The [base64 module](https://docs.python.org/3.11/library/base64.html#base64.b64decode) encodes binary image bytes as ordinary text and decodes them later. Encoding does not improve the image or draw it; it makes this Markdown file sufficient to recreate the assets.

**Writing walkthrough.** Create the data module and copy its one constant exactly. Adjacent quoted strings inside parentheses become one Python string. They contain data, not game logic. There is nothing to discover by manually editing the encoded characters. The next module explains how the bytes become icons. Keeping the atlas inside an importable module means the packaged application does not need a new relative image path or a guessed PyInstaller data rule.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/graphics_data.py`**

<!-- source-file:cozy/bug_sweeper/graphics_data.py -->
```python
"""Generated bug/flag atlas, resized for UI use and embedded for packaging.

Left half: bug. Right half: flag. This is data, not game logic.
"""

ATLAS_BASE64 = (
    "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"
    "QmCC"
)
```

## 5.6 Decode, tint and cache the icons

**CREATE:** `cozy/bug_sweeper/graphics.py`. **BEFORE:** this file is absent.

**Sources and API choice.** Section 3.13 explains the Qt image operations and their parameters. The cache comes from [functools.lru_cache](https://docs.python.org/3.11/library/functools.html#functools.lru_cache). `QPixmap` and `QIcon` belong to `PyQt5.QtGui`. They must be used after QApplication exists; importing the module does not call `game_icon`.

**Writing walkthrough.** Start by importing the base64 decoder, cache decorator, Qt constants, image classes and atlas constant. Define `game_icon(name, color)` and validate the two supported names and color. The two arguments also form the cache key, so reusing the same theme does not repeatedly decode the PNG. Bound the cache at 24 entries instead of retaining every color forever.

Decode the text and call `atlas.loadFromData(..., "PNG")`; check its Boolean result. Find one half's width, then `copy` either the left half for bug or the right half for flag. Start a QPainter on that cropped pixmap, select `CompositionMode_SourceIn`, and fill with the theme foreground color. SourceIn keeps the existing transparency mask while replacing visible color. Call `painter.end` before returning an icon from the scaled image. No painter stays alive between refreshes, and no animation timer is created.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/graphics.py`**

<!-- source-file:cozy/bug_sweeper/graphics.py -->
```python
"""Load generated bug/flag art from embedded PNG data and tint for the theme."""
import base64
from functools import lru_cache

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap

from .graphics_data import ATLAS_BASE64


@lru_cache(maxsize=24)
def game_icon(name, color):
    """Return a cached theme-colored icon; call only after QApplication exists.

    Args:
        name: ``bug`` or ``flag`` selects the atlas's left or right half.
        color: A Qt-compatible foreground color string from the active theme.

    SourceIn replaces color while preserving the original image's alpha mask.
    No image files need to be located beside the executable at runtime.
    """
    if name not in ("bug", "flag") or not QColor(color).isValid():
        raise ValueError("Invalid icon name or color")
    atlas = QPixmap()
    if not atlas.loadFromData(base64.b64decode(ATLAS_BASE64), "PNG"):
        raise ValueError("Embedded game graphics are invalid")
    width = atlas.width() // 2
    pixmap = atlas.copy(0 if name == "bug" else width, 0, width, atlas.height())
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return QIcon(pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
```

**Trace and verify.** `apply_theme → game_icon("bug", text_color) → decode/crop/tint/cache → Qt.DecorationRole`. The UI test checks that icons load under a light theme. Native Windows high-DPI visual quality remains a manual check.

## 5.7 Translate game state into a table and input into requests

**CREATE:** `cozy/bug_sweeper/view.py`. **BEFORE:** this file is absent.

**Sources and API choice.** Use Section 2.9's separation of the pure Game from the Qt adapter, Section 3.7's `data(index, role)` declaration, and the signal example in Section 2.10. The relevant Qt 5 references are [QAbstractTableModel](https://doc.qt.io/archives/qt-5.15/qabstracttablemodel.html), [QTableView](https://doc.qt.io/archives/qt-5.15/qtableview.html), [QAbstractItemView](https://doc.qt.io/archives/qt-5.15/qabstractitemview.html), and [QWidget events](https://doc.qt.io/archives/qt-5.15/qwidget.html#protected-functions). In PyQt5 these classes are imported from the modules shown in the complete file.

**Writing walkthrough: first the adapter.** Import the Qt types at the top and the game's difficulties/state. Define `BoardTableModel` with a reference to the current Game. Initialize fallback colors and an empty icon dictionary; the controller supplies actual themed icons later. `rowCount` and `columnCount` answer the table's dimensions. A valid parent index would mean nested children; this flat board has none, so return zero for that case.

Write `flags(index)` to return enabled/selectable for valid cells, without `ItemIsEditable`. Here Qt's word “flags” means item capabilities; it is unrelated to the player's flag markers in `game.flags`. Write `data` next. Turn row/column into the same row-major ID used by Game. Determine only what the player is allowed to see: bugs become visible on loss, wrong flags become X, covered cells never expose counts through a tooltip or accessible text. Then answer each role separately: number text, icon, colors, alignment, font and accessible description. Return `None` for unsupported roles so Qt can use its normal defaults. This method never reveals a cell or saves a board.

Write `replace_game` using `beginResetModel` before changing the game reference and `endResetModel` afterwards. This pair tells Qt that dimensions and indexes may be different. Write `refresh` to emit `dataChanged` across the small board after a logical change. Repainting up to 480 cells after a move is bounded; repainting them on every clock tick is unnecessary, so that route is kept separate.

**Writing walkthrough: then the input widget.** Define `BoardView` with our three signals: reveal requested with an integer, flag requested with an integer, and hide requested with no arguments. These are our application API, not predefined Qt signals. Set single-cell selection, disable editing, enable keyboard focus, hide headers, choose 34-pixel cell sections and 24-pixel icons, and provide accessible names/instructions. QTableView already supplies scrolling and arrow-key navigation; we keep those behaviors instead of rebuilding them.

Write `_cell(index)` to translate a Qt index into a Game ID. In `mousePressEvent`, use `indexAt(event.pos())` to find the cell actually under the pointer. Reject empty viewport space. Select and focus that cell, then emit the appropriate request for left or right click. The controller will decide whether the action changes the game. Explicitly accept double-click events without a special reveal operation.

In `keyPressEvent`, handle only unmodified game keys (and keypad variants). F emits flag; Space/Enter emits reveal; Escape emits hide. Ignore auto-repeat for cell actions so holding F does not rapidly toggle the same cell. Pass other keys to QTableView, preserving native navigation. The separate `event` override accepts `ShortcutOverride` for these local keys, preventing a menu shortcut from taking them before the focused board can handle them. This is attached to the board, not the editor or application: typing F into a code editor remains ordinary typing.

**Writing walkthrough: compose the panel last.** `GamePanel` creates the difficulty combo, buttons, labels, BoardView and BoardTableModel, and assigns the adapter with `setModel`. Store the difficulty key in combo item data; the displayed text includes size and bug count. Put controls and counters in horizontal layouts and the whole panel in a vertical layout. Make the board the focus proxy for the panel.

Write `show_game` as a presentation refresh. Temporarily block combo signals while synchronizing its selected item; a programmatic update must not accidentally request a new game. Update flag count, lifecycle text and record status, then refresh table data. Do not create a new table or timer here. A restart replaces the model's Game reference; ordinary moves keep the same objects.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/view.py`**

<!-- source-file:cozy/bug_sweeper/view.py -->
```python
"""Qt table adapter and input widgets; no bug generation or win logic lives here."""
from PyQt5.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QPushButton,
    QTableView, QVBoxLayout, QWidget,
)

from .model import DIFFICULTIES, State


class BoardTableModel(QAbstractTableModel):
    """Translate pure Game state into Qt data roles, including accessible text."""

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game = game
        self.colors = {"paper": "#1e1f22", "surface": "#262a33", "text": "#dcdfe4", "accent": "#61afef"}
        self.icons = {}

    def rowCount(self, parent=QModelIndex()):
        """A flat table has rows only at its invalid root index."""
        return 0 if parent.isValid() else self.game.difficulty.rows

    def columnCount(self, parent=QModelIndex()):
        """Expose the selected difficulty's column count."""
        return 0 if parent.isValid() else self.game.difficulty.columns

    def flags(self, index):
        """Cells can receive focus/selection but never text editing."""
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable if index.isValid() else Qt.NoItemFlags

    def data(self, index, role=Qt.DisplayRole):
        """Return visible information only; covered cells do not leak bug counts."""
        if not index.isValid():
            return None
        game = self.game
        cell = index.row() * game.difficulty.columns + index.column()
        lost = game.state == State.LOST
        bug = cell in game.bugs and lost
        wrong = lost and cell in game.flags and cell not in game.bugs
        flagged = cell in game.flags
        revealed = cell in game.revealed
        number = game.counts[cell] if revealed and not bug else 0
        label = "wrong flag" if wrong else "bug" if bug else "flagged" if flagged else f"{number} adjacent bugs" if revealed else "covered"
        if role in (Qt.AccessibleTextRole, Qt.ToolTipRole):
            return f"Row {index.row() + 1}, column {index.column() + 1}: {label}"
        if role == Qt.DisplayRole:
            if wrong:
                return "X"
            if bug or flagged:
                return ""  # Generated graphics are supplied through DecorationRole.
            return str(number) if number else ""
        if role == Qt.DecorationRole:
            return self.icons.get("bug" if bug else "flag") if (bug or flagged) and not wrong else None
        if role == Qt.BackgroundRole:
            return QColor(self.colors["paper"] if revealed else self.colors["surface"])
        if role == Qt.ForegroundRole:
            return QColor(self.colors["text"])
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignCenter)
        if role == Qt.FontRole:
            font = QFont()
            font.setBold(True)
            return font
        return None

    def replace_game(self, game):
        """Bracket dimension changes with model-reset notifications."""
        self.beginResetModel()
        self.game = game
        self.endResetModel()

    def refresh(self):
        """Invalidate cell presentation after an action or theme change, not ticks."""
        self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1), [])


class BoardView(QTableView):
    """Translate local mouse/keyboard input into intents; ignore double-clicks."""

    revealRequested = pyqtSignal(int)
    flagRequested = pyqtSignal(int)
    hideRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Bug Sweeper board")
        self.setAccessibleDescription("Arrow keys move. Space or Enter reveals. F toggles a flag. Escape hides the game.")
        self.horizontalHeader().hide()
        self.verticalHeader().hide()
        self.horizontalHeader().setDefaultSectionSize(34)
        self.verticalHeader().setDefaultSectionSize(34)
        self.setMinimumSize(250, 210)
        self.setIconSize(QSize(24, 24))

    def _cell(self, index):
        """Map a Qt model index into the pure model's row-major cell ID."""
        return index.row() * self.model().columnCount() + index.column()

    def mousePressEvent(self, event):
        """Left reveals, right flags, and unrelated mouse buttons do nothing."""
        index = self.indexAt(event.pos())
        if index.isValid() and event.button() in (Qt.LeftButton, Qt.RightButton):
            self.setCurrentIndex(index)
            self.setFocus(Qt.MouseFocusReason)
            signal = self.revealRequested if event.button() == Qt.LeftButton else self.flagRequested
            signal.emit(self._cell(index))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        """Explicitly suppress double-click behavior: this game has no chording."""
        event.accept()

    def keyPressEvent(self, event):
        """Handle only unmodified game keys while this board has focus."""
        if event.modifiers() in (Qt.NoModifier, Qt.KeypadModifier):
            key = event.key()
            if key == Qt.Key_Escape:
                self.hideRequested.emit()
                event.accept()
                return
            if key in (Qt.Key_F, Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
                index = self.currentIndex()
                if index.isValid() and not event.isAutoRepeat():
                    signal = self.flagRequested if key == Qt.Key_F else self.revealRequested
                    signal.emit(self._cell(index))
                event.accept()
                return
        super().keyPressEvent(event)

    def event(self, event):
        """Reserve unmodified game keys against application menu shortcuts."""
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.ShortcutOverride and event.modifiers() in (Qt.NoModifier, Qt.KeypadModifier):
            if event.key() in (Qt.Key_F, Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
                event.accept()
                return True
        return super().event(event)


class GamePanel(QWidget):
    """Compose controls and the board; controller owns their behavior."""

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.setObjectName("BugSweeperPanel")
        self.difficulty = QComboBox(self)
        for item in DIFFICULTIES.values():
            self.difficulty.addItem(f"{item.title} ({item.rows}×{item.columns}, {item.bugs} bugs)", item.key)
        self.difficulty.setAccessibleName("Bug Sweeper difficulty")
        self.restart = QPushButton("New game", self)
        self.hide_button = QPushButton("Hide", self)
        self.elapsed = QLabel("00:00.000", self)
        self.elapsed.setAccessibleName("Elapsed playing time")
        self.flags_left = QLabel(self)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        self.notice = QLabel(self)
        self.notice.setWordWrap(True)
        self.board = BoardView(self)
        self.table = BoardTableModel(game, self)
        self.board.setModel(self.table)
        self.board.setCurrentIndex(self.table.index(0, 0))
        controls = QHBoxLayout()
        for widget in (self.difficulty, self.restart, self.hide_button):
            controls.addWidget(widget)
        counters = QHBoxLayout()
        counters.addWidget(self.elapsed)
        counters.addStretch()
        counters.addWidget(self.flags_left)
        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(counters)
        layout.addWidget(self.status)
        layout.addWidget(self.board)
        layout.addWidget(self.notice)
        help_label = QLabel("Arrows: move · Space/Enter: reveal · Right-click/F: flag · Esc: hide", self)
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.setFocusProxy(self.board)

    def show_game(self, game):
        """Refresh controls after an action without rebuilding widgets."""
        self.difficulty.blockSignals(True)
        self.difficulty.setCurrentIndex(self.difficulty.findData(game.difficulty.key))
        self.difficulty.blockSignals(False)
        self.flags_left.setText(f"Flags remaining: {game.difficulty.bugs - len(game.flags)}")
        qualification = "Record eligible" if game.eligible else "Practice game — not record eligible"
        messages = {
            State.READY: "Reveal a cell to begin. Its surrounding cells are protected.",
            State.RUNNING: "Find every safe cell.",
            State.PAUSED: "Paused while hidden.",
            State.WON: "Board cleared!",
            State.LOST: "Bug found. Start a new game to try again.",
        }
        self.status.setText(f"{messages[game.state]}  {qualification}")
        self.table.refresh()
```

**Trace and verify.** Right click → `mousePressEvent` → integer cell ID → `flagRequested.emit` → controller `flag` → pure `toggle_flag` → panel refresh → Qt asks `data` for the icon. The view requests an action; the model remains the rule authority. Section 6 tests input locality, flags and table resizing.

## 5.8 Connect the game to menu, dock, timing and lifecycle

**CREATE:** `cozy/bug_sweeper/controller.py`. **BEFORE:** this file is absent.

**Sources and API choice.** Use Sections 3.5–3.14 for the original timer, signal, docking, menu, focus, event-filter and project-theme methods. The existing editor's `DesignTokens` and `_active_theme_path` are reused. The controller is our coordination class, not a Qt built-in. `GameDock` is a narrow QDockWidget subclass that reports an accepted title-bar close.

**Writing walkthrough: preserve ownership.** Begin with standard-library imports for JSON, weak references and paths, then Qt types and our modules. Define `GameDock.userClosed` and its `closeEvent` first: call Qt's original close handler and emit only if it accepted the event. Do not enable DeleteOnClose; closing the dock should hide and preserve the board.

Write `BugSweeperController.__init__(window, now=None)`. Pass the window to QObject as parent, retain it, create GameStore from its settings, and load Game plus duration. Create GameClock with the real or injected clock function. Initialize visibility/shutdown/focus bookkeeping before connecting events. Construct the panel and owned dock, give the dock a stable object name, set its widget, attach at `Qt.BottomDockWidgetArea`, and hide it. This is an initially hidden, movable standard dock. It can be floated using Qt's ordinary docking interaction.

Create an owned QTimer with interval 100 milliseconds and connect timeout to `_display_time` without calling that method. Connect the board requests and controls to our action handlers. Connect visibilityChanged to `_dock_visibility`, accepted dock close to focus restoration, and install filters on the main window and dock for minimize/restore events. Connect QApplication.aboutToQuit to idempotent shutdown. These connections are installed once, never again when reopening the dock.

Create MiniGames, its BugSweeper submenu and a checkable Show action. Its `triggered` signal supplies a Boolean checked state to `_toggle`. For each highscore action, bind the loop's key in `lambda checked=False, selected=key`. Without that default argument, all three callbacks would read the loop variable's final value when clicked later. The first parameter accepts QAction's checked argument; the second retains the selected preset. Apply the actual current theme and populate labels, but do not start a timer during setup.

**Writing walkthrough: opening and focus.** `_toggle` chooses `show_game` or `hide_game`. In `show_game`, keep a weak reference to the currently focused widget only when it is outside the game. Show and raise the retained dock, synchronize exposure, select the first cell if no valid selection exists, then focus the board. Showing a window and giving a particular child keyboard focus are separate operations. In `hide_game`, hide and restore focus. `_restore_focus` checks that the saved wrapper still refers to a live, enabled, visible Qt widget; if the prior editor has closed, ask MainWindow for its current editor instead. Avoid focus changes once shutdown has started.

**Writing walkthrough: pausing is about visibility.** `_dock_visibility` records QDockWidget's exposure signal; this matters when another tabified dock covers the game even though the widget itself still exists. `eventFilter` watches WindowStateChange only, queues one zero-delay visibility recheck, and passes the event back to Qt. It does not poll and does not listen for focus loss.

In `_sync_visibility`, combine exposure, actual visibility, minimize state and shutdown state. A floating dock is evaluated as its own window; a docked game is not visible while the main window is minimized. Update the checkable menu action, and return early when the effective state has not changed. On exposure, resume only a PAUSED game and start its clock. On hiding, stop the clock and pause the model. Then update presentation/timer state and save. READY and terminal games do not become running simply because a dock opened.

**Writing walkthrough: one action route.** `reveal(cell)` first rejects input when hidden or shutting down. Start the clock immediately before the first accepted reveal on an unflagged READY cell. Record the previous state, ask Game to reveal, and return if nothing changed. Stop the clock on WON or LOST. If this action first entered WON, ask GameStore to record the win; the store applies eligibility rules. Finally refresh and save. `flag(cell)` follows the same action/refresh/save structure, but never starts the clock. If a legal playing state rejects a flag request, show why in a nonmodal notice.

**Writing walkthrough: replacing a board intentionally.** `_difficulty_changed` reads the combo's stored difficulty key and delegates to `new_game`. The restart button calls that same handler with its checked Boolean; the signature accepts it without confusing it for a preset. Ask before discarding an active board or pre-start flags. On cancellation, synchronize the combo back to the current difficulty. On acceptance, stop the old clock, create a fresh clock with the same clock function, create a new Game, reset the table's model, select the first cell, refresh, save and focus the board. A new game starts READY; the timer still waits for first reveal.

**Writing walkthrough: refresh without background work.** `_refresh` runs the QTimer only when the dock is visible and the game state is RUNNING. It stops it otherwise. `_display_time` formats the clock and sets the label only when the text changed; it never redraws board cells or writes settings. `_save` is the separate state-persistence route. `show_highscores` formats three stored durations in a modal information dialog; time keeps running for a visible active board, consistent with the chosen pause rule.

**Writing walkthrough: theme and shutdown.** `apply_theme` reads the same JSON editor paper color as the project's theme system and uses DesignTokens as fallback. It chooses readable foreground/accent colors for light or dark paper, gives the adapter its colors/icons, and scopes QSS to named game objects. This implementation deliberately uses readable monochrome numbers; meaning is carried by digits and symbols, not color alone. `shutdown` checks `_closing`, sets it once, stops the display timer and active interval, pauses any running model, and saves. It does not steal focus or destroy editor widgets. MainWindow will own final widget destruction.

**CODE TO ADD / AFTER — entire new file:**

**File: `cozy/bug_sweeper/controller.py`**

<!-- source-file:cozy/bug_sweeper/controller.py -->
```python
"""MainWindow integration: menu, dock, clock, persistence, theme and lifecycle."""
import json
import weakref
from pathlib import Path

from PyQt5 import sip
from PyQt5.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication, QDockWidget, QMessageBox

from code_settings.design_settings import DesignTokens

from .graphics import game_icon
from .model import DIFFICULTIES, Game, State
from .storage import GameStore
from .timing import GameClock, format_time
from .view import GamePanel


class GameDock(QDockWidget):
    """Keep the board alive on close and report an explicit title-bar close."""

    userClosed = pyqtSignal()

    def closeEvent(self, event):
        """Qt's normal dock close hides it; no DeleteOnClose is enabled."""
        super().closeEvent(event)
        if event.isAccepted():
            self.userClosed.emit()


class BugSweeperController(QObject):
    """Connect one preserved game to one editor window.

    Args:
        window: MainWindow with settings, current_editor(), _active_theme_path(),
            addDockWidget(), and menuBar(). A small test host can supply these.
        now: Optional monotonic-nanosecond callable for deterministic tests.
    """

    def __init__(self, window, now=None):
        super().__init__(window)
        self.window = window
        self.store = GameStore(window.settings)
        self.game, elapsed = self.store.load()
        self.clock = GameClock(elapsed_ns=elapsed) if now is None else GameClock(now, elapsed)
        self._visible = False
        self._exposed = False
        self._closing = False
        self._return_focus = None
        self._last_time_text = None
        self.panel = GamePanel(self.game)
        self.dock = GameDock("Bug Sweeper", window)
        self.dock.setObjectName("BugSweeperDock")
        self.dock.setWidget(self.panel)
        window.addDockWidget(Qt.BottomDockWidgetArea, self.dock)
        self.dock.hide()
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._display_time)
        self.panel.board.revealRequested.connect(self.reveal)
        self.panel.board.flagRequested.connect(self.flag)
        self.panel.board.hideRequested.connect(self.hide_game)
        self.panel.hide_button.clicked.connect(self.hide_game)
        self.panel.restart.clicked.connect(self.new_game)
        self.panel.difficulty.currentIndexChanged.connect(self._difficulty_changed)
        self.dock.visibilityChanged.connect(self._dock_visibility)
        self.dock.userClosed.connect(self._restore_focus)
        self.dock.installEventFilter(self)
        window.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.menu = window.menuBar().addMenu("MiniGames")
        game_menu = self.menu.addMenu("BugSweeper")
        self.open_action = game_menu.addAction("Show Bug Sweeper")
        self.open_action.setObjectName("minigames.bug_sweeper.show")
        self.open_action.setCheckable(True)
        self.open_action.triggered.connect(self._toggle)
        game_menu.addSeparator()
        for key, difficulty in DIFFICULTIES.items():
            action = game_menu.addAction(f"Highscore: {difficulty.title}")
            action.setObjectName(f"minigames.bug_sweeper.highscore.{key}")
            action.triggered.connect(lambda checked=False, selected=key: self.show_highscores(selected))
        self.apply_theme(window._active_theme_path())
        self.panel.show_game(self.game)
        self.panel.notice.setText(self.store.message)
        self._display_time()

    def _toggle(self, checked):
        """Route the menu's checked state to explicit focus-aware show/hide."""
        if checked:
            self.show_game()
        else:
            self.hide_game()

    def show_game(self):
        """Open/raise the existing dock, then focus its selected board cell."""
        if self._closing:
            return
        focus = QApplication.focusWidget()
        if focus is not None and focus is not self.dock and not self.dock.isAncestorOf(focus):
            self._return_focus = weakref.ref(focus)
        self.dock.show()
        self.dock.raise_()
        self._sync_visibility()
        if not self.panel.board.currentIndex().isValid():
            self.panel.board.setCurrentIndex(self.panel.table.index(0, 0))
        self.panel.board.setFocus(Qt.OtherFocusReason)

    def hide_game(self):
        """Hide without deleting the board and return focus to the prior editor."""
        self.dock.hide()
        self._restore_focus()

    def _restore_focus(self):
        """Avoid dereferencing deleted Qt widgets or stealing focus at shutdown."""
        if self._closing:
            return
        target = self._return_focus() if self._return_focus is not None else None
        if target is None or sip.isdeleted(target) or not target.isVisible() or not target.isEnabled():
            target = self.window.current_editor()
        if target is not None and not sip.isdeleted(target) and target.isVisible() and target.isEnabled():
            target.setFocus(Qt.OtherFocusReason)

    def _dock_visibility(self, visible):
        """Track tabified-dock exposure as well as ordinary show/hide changes."""
        self._exposed = bool(visible)
        self._sync_visibility()

    def eventFilter(self, watched, event):
        """Recheck visibility on minimize/restore; do not pause on focus changes."""
        if event.type() == QEvent.WindowStateChange and watched in (self.window, self.dock):
            QTimer.singleShot(0, self._sync_visibility)
        return super().eventFilter(watched, event)

    def _sync_visibility(self):
        """Pause only when the game cannot be seen, or shutdown has begun.

        An unfocused but visible dock keeps running, including editor-tab
        switches. A dock covered by another tabified dock is not exposed.
        """
        visible = (not self._closing and self._exposed and self.dock.isVisible()
                   and not self.dock.isMinimized()
                   and (self.dock.isFloating() or not self.window.isMinimized()))
        self.open_action.setChecked(visible)
        if visible == self._visible:
            return
        self._visible = visible
        if visible:
            if self.game.resume():
                self.clock.start()
        else:
            self.clock.stop()
            self.game.pause()
        self._refresh()
        self._save()

    def reveal(self, cell):
        """Apply one intent, measure the interval and record a win exactly once."""
        if not self._visible or self._closing:
            return
        starting = self.game.state == State.READY and cell not in self.game.flags
        if starting:
            self.clock.start()
        previous = self.game.state
        if not self.game.reveal(cell):
            return
        if self.game.state in (State.WON, State.LOST):
            self.clock.stop()
        if previous != State.WON and self.game.state == State.WON:
            self.store.record_win(self.game, self.clock.elapsed_ns())
        self._refresh()
        self._save()

    def flag(self, cell):
        """Apply a flag intent without starting an unstarted game's clock."""
        if self._visible and not self._closing:
            if self.game.toggle_flag(cell):
                self._refresh()
                self._save()
            elif self.game.state in (State.READY, State.RUNNING):
                self.panel.notice.setText("Only covered cells can be flagged; flags cannot exceed the bug count.")

    def _difficulty_changed(self, index):
        """Confirm replacement rather than silently discarding an active board."""
        self.new_game(difficulty=self.panel.difficulty.itemData(index))

    def new_game(self, checked=False, difficulty=None):
        """Replace the game after confirmation when meaningful progress exists."""
        if self._closing:
            return
        key = difficulty or self.game.difficulty.key
        if self.game.state in (State.RUNNING, State.PAUSED) or (self.game.state == State.READY and self.game.flags):
            answer = QMessageBox.question(self.dock, "New Bug Sweeper game", "Discard the current board and start a new game?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                self.panel.show_game(self.game)
                return
        self.clock.stop()
        self.clock = GameClock(self.clock.now)
        self.game = Game(key)
        self.panel.table.replace_game(self.game)
        self.panel.board.setCurrentIndex(self.panel.table.index(0, 0))
        self._refresh()
        self._save()
        self.panel.board.setFocus(Qt.OtherFocusReason)

    def _refresh(self):
        """Refresh board once per state change; timer updates only the time label."""
        if self._visible and self.game.state == State.RUNNING:
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()
        self.panel.show_game(self.game)
        self._display_time()

    def _display_time(self):
        """Sample elapsed duration; never mutate it by adding a timer interval."""
        text = format_time(self.clock.elapsed_ns())
        if text != self._last_time_text:
            self.panel.elapsed.setText(text)
            self._last_time_text = text

    def _save(self):
        """Save after user/state changes, never from the periodic display callback."""
        self.store.save(self.game, self.clock.elapsed_ns())
        self.panel.notice.setText(self.store.message)

    def show_highscores(self, difficulty):
        """Show the top three for one preset without pausing a visible game."""
        rows = self.store.records[difficulty]
        text = "\n".join(f"{rank}. {format_time(row['elapsed_ns'])}" for rank, row in enumerate(rows, 1))
        QMessageBox.information(self.window, f"Highscore: {DIFFICULTIES[difficulty].title}", text or "No uninterrupted wins recorded yet.")

    def apply_theme(self, theme_path):
        """Use the editor's JSON paper color and shared interface tokens.

        Keep readable monochrome numbers; digits and graphics convey meaning
        without relying on distinct number colors. Rebuild icons only here.
        """
        tokens = DesignTokens()
        paper = QColor(tokens.paper)
        try:
            data = json.loads(Path(theme_path).read_text(encoding="utf-8"))
            candidate = QColor(data["theme"]["editor"].get("paper-color", tokens.paper))
            if candidate.isValid():
                paper = candidate
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # A malformed optional theme falls back to existing design tokens.
        dark = paper.lightness() < 128
        text = tokens.foreground if dark else "#20242b"
        accent = tokens.accent if dark else "#185abc"
        surface = paper.lighter(140).name() if dark else paper.darker(110).name()
        colors = {"paper": paper.name(), "surface": surface, "text": text, "accent": accent}
        self.panel.table.colors = colors
        self.panel.table.icons = {name: game_icon(name, text) for name in ("bug", "flag")}
        self.dock.setStyleSheet(f"""
            QDockWidget#BugSweeperDock {{ color: {text}; background: {surface}; }}
            QDockWidget#BugSweeperDock::title {{ background: {surface}; padding: 6px; }}
            QWidget#BugSweeperPanel {{ background: {paper.name()}; color: {text}; }}
            QWidget#BugSweeperPanel QLabel {{ color: {text}; }}
            QWidget#BugSweeperPanel QTableView {{ background: {paper.name()}; color: {text}; gridline-color: {tokens.border}; selection-background-color: {accent}; }}
            QWidget#BugSweeperPanel QTableView:focus {{ border: 2px solid {accent}; }}
            QWidget#BugSweeperPanel QComboBox, QWidget#BugSweeperPanel QPushButton {{ background: {surface}; color: {text}; border: 1px solid {tokens.border}; padding: 5px; }}
            QWidget#BugSweeperPanel QPushButton:focus, QWidget#BugSweeperPanel QComboBox:focus {{ border: 2px solid {accent}; }}
        """)
        self.panel.table.refresh()

    def shutdown(self):
        """Idempotently stop activity and preserve state after close is accepted.

        The MainWindow integration calls this after its unsaved-file prompts,
        before editor widgets are removed. aboutToQuit provides a final fallback.
        """
        if self._closing:
            return
        self._closing = True
        self._visible = False
        self.timer.stop()
        self.clock.stop()
        self.game.pause()
        self._save()
```

**Trace and verify.** A visible active game follows `input → model → clock/record decision → one refresh → one save`. A timer tick follows `clock read → label only`. Hiding follows `visibility change → clock stop → PAUSED and ineligible → timer stop → save`. The tests verify these routes separately so a correct counter cannot conceal a wrong pause rule.

## 5.9 Insert the four editor connections

These are **INSERT** operations in the existing `main.py`; none of its unrelated methods are replaced. Each BEFORE block below was matched exactly once against commit `c181743e43194ef50e43ede352e25a6ae818653c`. The combined patched module was compiled successfully. If your local source differs, compare the enclosing method and neighboring calls before editing; do not paste a duplicate controller or menu.

### 5.9.1 Import the controller

**Location:** main.py, module imports, immediately after CatController.

**Source:** [Original main.py context](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py#L43).

**BEFORE — original source excerpt:**

```python
from con_term.terminal_widget import TerminalWidget
from cozy.cat_controller import CatController
from git_implementation.git_service import GitService
```

**Sources and API choice / Writing walkthrough.** Start at the existing CatController import. Add the absolute import for BugSweeperController from our new package. This imports a class; it does not create a game, open a dock, or start a timer. The constructor call in the next edit creates the owned instance. Keeping import and construction separate makes the startup order explicit.

**CODE TO ADD:**

```python
from cozy.bug_sweeper.controller import BugSweeperController
```

**AFTER — literal combined result:**

```python
from con_term.terminal_widget import TerminalWidget
from cozy.cat_controller import CatController
from cozy.bug_sweeper.controller import BugSweeperController
from git_implementation.git_service import GitService
```

### 5.9.2 Create the owned controller

**Location:** main.py, MainWindow.__init__, after self._install_problems().

**Source:** [Original main.py context](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py#L261).

**BEFORE — original source excerpt:**

```python
        self._install_references()
        self._install_problems()
        self.providers = ProviderBridge(self)
```

**Sources and API choice / Writing walkthrough.** At this point the actual MainWindow already has its settings, menu bar, central editor and dock infrastructure. Write self.bug_sweeper = BugSweeperController(self). The argument self is the editor window, not the game panel. The controller passes that window to QObject as its owner, reuses window.settings, installs its dock and menu, and retains its own panel/timer references. The dock starts hidden and no game timer runs. Retaining the controller on MainWindow gives later settings and close handlers a stable object to call. This position is also before the command-palette installation later in this constructor, so the new menu actions exist when that integration discovers actions.

**CODE TO ADD:**

```python
        self.bug_sweeper = BugSweeperController(self)
```

**AFTER — literal combined result:**

```python
        self._install_references()
        self._install_problems()
        self.bug_sweeper = BugSweeperController(self)
        self.providers = ProviderBridge(self)
```

### 5.9.3 Forward later theme changes

**Location:** main.py, MainWindow._apply_settings, after the Git History theme update and before the editor loop.

**Source:** [Original main.py context](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py#L1772).

**BEFORE — original source excerpt:**

```python
        # The dock is created after startup settings; later changes retheme it.
        if hasattr(self, "git_graph"):
            self._apply_git_history_theme(self._theme_path(settings.get("theme")))

        for editor in self.tab_view.all_editors():
            self._apply_editor_settings(editor, settings)
```

**Sources and API choice / Writing walkthrough.** The constructor reads the initial theme, but that cannot handle a later Settings change. Reuse the same _theme_path(settings.get("theme")) expression already used by the Git History dock. Pass its resolved path into our apply_theme method. Keep the hasattr guard: startup settings can be applied before the game controller exists. The guard avoids a startup attribute error; it is not a replacement for constructing the controller. On later changes the call updates colors, rebuilds only the two themed icons, and notifies the table to redraw. It does not restart a game or start an inactive timer.

**CODE TO ADD:**

```python
        if hasattr(self, "bug_sweeper"):
            self.bug_sweeper.apply_theme(self._theme_path(settings.get("theme")))
```

**AFTER — literal combined result:**

```python
        # The dock is created after startup settings; later changes retheme it.
        if hasattr(self, "git_graph"):
            self._apply_git_history_theme(self._theme_path(settings.get("theme")))

        if hasattr(self, "bug_sweeper"):
            self.bug_sweeper.apply_theme(self._theme_path(settings.get("theme")))

        for editor in self.tab_view.all_editors():
            self._apply_editor_settings(editor, settings)
```

### 5.9.4 Stop the game at accepted shutdown

**Location:** main.py, MainWindow.closeEvent, after the unsaved-file prompt block and before editor disposal.

**Source:** [Original main.py context](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py#L3395).

**BEFORE — original source excerpt:**

```python
            self._close_prompts_complete = True
            self.save_session()

        for editor in list(self.tab_view.all_editors()):
            self.tab_view.remove_editor(editor)
            self._dispose_editor(editor)
```

**Sources and API choice / Writing walkthrough.** Read the surrounding closeEvent before inserting anything: an unsaved document can make it return early. Insert self.bug_sweeper.shutdown() at the same indentation as the for editor loop, after the prompt block. A canceled close therefore does not pause or disqualify the game. An accepted close stops the clock and display timer, changes a running game to PAUSED, and saves it before editors are disposed. The existing editor shutdown can revisit closeEvent while workers finish; our _closing guard makes repeated shutdown calls harmless. QApplication.aboutToQuit calls the same method as a fallback. Do not put this call at the top of closeEvent or inside the per-editor loop.

**CODE TO ADD:**

```python
        self.bug_sweeper.shutdown()
```

**AFTER — literal combined result:**

```python
            self._close_prompts_complete = True
            self.save_session()

        self.bug_sweeper.shutdown()

        for editor in list(self.tab_view.all_editors()):
            self.tab_view.remove_editor(editor)
            self._dispose_editor(editor)
```


## 5.10 Check the complete route before adding any extra feature

The new imports alone do not install the game. All four MainWindow edits are required: import, construction, later theme forwarding, accepted shutdown. The controller itself installs the menu, dock, controls, signals, visibility handling and aboutToQuit fallback. No sidebar button, arcade room, global game shortcut, background worker, external asset directory or new dependency is required.

Once the files and edits are in place, run the tests in the next section. Then launch the inspected source entry point from the repository root with `python main.py` (or use the installed `markdown-editor` command declared in `pyproject.toml`) and open **MiniGames → BugSweeper → Show Bug Sweeper**. A fresh game should show Beginner, ten available flags, a zero time and instructions to reveal a cell. Opening the panel alone must not start timing. These full-editor observations still need to be verified on your Windows setup.

# 6. Exercises and verification

The three exercises below are included because this Bug Sweeper request explicitly asks for beginner, intermediate and challenge exercises. They are optional extensions of the explanations, not missing steps in the implementation. Each has a separate hint and complete runnable solution. The production implementation in Section 5 is already complete.

## 6.1 Beginner: make corner protection concrete

**Goal.** Explain and implement the protected starting region without using randomness or Qt. Use a board with 4 rows and 5 columns. Return the selected cell and its valid neighbors. Check IDs 0 (top-left), 4 (top-right), and 7 (interior). This helps distinguish a cell ID from a horizontal coordinate.

**Starting point.** Use the conversion and bounded-offset process from Section 2.2. The API you need is Python's original `divmod(a, b)`, linked there. Create the optional new file `lessons/bug_sweeper_exercise_beginner.py`; no existing editor file changes. Run it from the repository root with `python -m lessons.bug_sweeper_exercise_beginner`.

<details>
<summary>Hint — follow the coordinates, not adjacent integers</summary>

Cell 4 is row 0, column 4. Adding 1 to its ID gives 5, which is on the next row; that is not its right-hand neighbor. Generate neighboring row/column pairs and reject an out-of-range column before converting back. Include offset `(0, 0)` here because this helper returns the entire protected area, including the selected cell. The production `neighbors` generator excludes self, then generation adds it separately.

</details>

<details>
<summary>Complete solution and why each part is needed</summary>

Start with a pure function taking board dimensions and first cell. Validate the board and ID so later indexing has a defined meaning. Use `divmod(first, columns)` to obtain the coordinate, then loop over the three offsets on each axis. Add only in-range coordinates to a set. No bug generator is involved yet; that separation makes a wrapping error easy to find. The entry point compares complete sets against hand-calculated expectations rather than merely checking their sizes.

**CODE TO ADD / AFTER — entire optional new file:**

**File: `lessons/bug_sweeper_exercise_beginner.py`**

<!-- source-file:lessons/bug_sweeper_exercise_beginner.py -->
```python
"""Runnable solution: protected cells on a small rectangular board."""


def protected_cells(rows, columns, first):
    """Return the selected cell and valid neighbors as row-major IDs."""
    if rows <= 0 or columns <= 0 or not 0 <= first < rows * columns:
        raise ValueError("Invalid board or first cell")
    row, column = divmod(first, columns)
    protected = set()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            nr, nc = row + dr, column + dc
            if 0 <= nr < rows and 0 <= nc < columns:
                protected.add(nr * columns + nc)
    return protected


def main():
    """Check corner, edge and interior protection without randomness."""
    assert protected_cells(4, 5, 0) == {0, 1, 5, 6}
    assert protected_cells(4, 5, 4) == {3, 4, 8, 9}
    assert protected_cells(4, 5, 7) == {1, 2, 3, 6, 7, 8, 11, 12, 13}
    print("Corner, edge and interior protection passed.")


if __name__ == "__main__":
    main()
```

Expected output: `Corner, edge and interior protection passed.` This solution was executed successfully during guide preparation.

</details>

## 6.2 Intermediate: prove that a flag blocks expansion

**Goal.** Demonstrate three different moments: a flag prevents the first reveal, it prevents automatic empty-region expansion through that cell, and removing it allows a later reveal. This tests behavior that would be easy to overlook if you only clicked randomly in the finished UI.

**Starting point.** Create the optional new file `lessons/bug_sweeper_exercise_intermediate.py`. Use the real Game API and a prescribed sampler with legal Beginner bugs at IDs `[20, 22, 24, 38, 40, 42, 56, 58, 60, 80]`. Flag 0, try revealing 0, then reveal 1. Do not assign `game.state` or edit its sets to make the answer pass. Run `python -m lessons.bug_sweeper_exercise_intermediate` from the repository root after creating the production model.

<details>
<summary>Hint — separate rejected input from a generated board</summary>

The rejected reveal at flagged cell 0 should return False and leave the game READY with no bugs generated. Revealing 1 is the first accepted reveal and should generate the board. Cell 0 is safe and near that opening, but its flag must keep it covered. Removing the flag does not itself reveal the cell; a separate reveal is needed. The injected sampler must expose the same `sample(population, k)` interface used by Random.

</details>

<details>
<summary>Complete solution and explanation of the action sequence</summary>

Import Game and State, then define a sampler that returns the prescribed positions only after asserting they are legal candidates and match the requested count. Those assertions catch an invalid test fixture instead of hiding it inside the model. In `main`, use public actions in the player's order. Compare state after the first rejection, check visibility after expansion, then remove the flag and reveal again. This teaches why the early flagged-cell check and the queue's flagged-cell check are both necessary.

**CODE TO ADD / AFTER — entire optional new file:**

**File: `lessons/bug_sweeper_exercise_intermediate.py`**

<!-- source-file:lessons/bug_sweeper_exercise_intermediate.py -->
```python
"""Runnable solution: prove that flags block first reveal and flood fill."""
from cozy.bug_sweeper.model import Game, State


class FixedBugs:
    """Provide a legal prescribed Beginner layout for openings 0 and 1."""

    def sample(self, population, k):
        positions = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(positions) == k and set(positions).issubset(population)
        return positions


def main():
    """Exercise public actions rather than modifying the model's sets."""
    game = Game(rng=FixedBugs())
    assert game.toggle_flag(0)
    assert not game.reveal(0)
    assert game.state == State.READY and not game.bugs
    assert game.reveal(1)
    assert 0 not in game.revealed and 1 in game.revealed
    assert game.toggle_flag(0)
    assert game.reveal(0)
    assert 0 in game.revealed
    assert game.counts[0] == 0
    print("A flag blocks reveal and expansion; removing it permits reveal.")


if __name__ == "__main__":
    main()
```

Expected output: `A flag blocks reveal and expansion; removing it permits reveal.` This solution was executed successfully.

</details>

## 6.3 Challenge: a faster paused run must not beat an uninterrupted run

**Goal.** Connect the model, clock and real storage adapter without opening a GUI. Simulate 2 active seconds, 100 hidden seconds and 1 active second. The elapsed duration must be 3 seconds, but that win must not enter records. Then save an uninterrupted 4-second win and prove that the one record survives loading.

**Starting point.** Create `lessons/bug_sweeper_exercise_challenge.py`. Use a mutable one-item list as the fake clock source, a temporary INI QSettings store, and the prescribed sampler from the intermediate solution. Use real safe-cell reveals to reach WON. Run `python -m lessons.bug_sweeper_exercise_challenge` from the repository root. This requires PyQt5 for QSettings, but no QApplication or visible window.

<details>
<summary>Hint — duration and eligibility answer different questions</summary>

Stopping the clock prevents the hidden interval from counting. Calling Game.pause removes eligibility. You need both operations, and they belong in the same controller transition in production. Resuming the clock does not grant eligibility back. Use GameStore.record_win rather than appending to its records manually; otherwise you are bypassing the rule you intend to verify. Use a temporary settings path so the experiment cannot alter your real highscores.

</details>

<details>
<summary>Complete solution, including persistence verification</summary>

Start with TemporaryDirectory, Path and QSettings, then import our three independent components. Define a controlled sampler and a helper that finishes a game through public safe reveals. Create GameStore with the temporary path. Advance the fake timestamp around matching clock/model pause and resume calls; assert the 100-second gap is absent from elapsed time. Ask the store to record the paused win and assert rejection. For a fresh uninterrupted Game, supply a known 4-second completed duration to the store, save it, load through a new GameStore, and inspect its one retained record. The restored terminal Game is ineligible for another record, while the already earned record remains valid.

**CODE TO ADD / AFTER — entire optional new file:**

**File: `lessons/bug_sweeper_exercise_challenge.py`**

<!-- source-file:lessons/bug_sweeper_exercise_challenge.py -->
```python
"""Runnable solution: active time and record eligibility are separate facts."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PyQt5.QtCore import QSettings

from cozy.bug_sweeper.model import Game, State
from cozy.bug_sweeper.storage import GameStore
from cozy.bug_sweeper.timing import GameClock


class FixedBugs:
    """Keep the board identical between the two runs being compared."""

    def sample(self, population, k):
        positions = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(positions) == k and set(positions).issubset(population)
        return positions


def finish(game):
    """Finish through public reveals, simulating a player who knows safe cells."""
    for cell in range(game.size):
        if cell not in game.bugs:
            game.reveal(cell)
    assert game.state == State.WON


def main():
    """Verify pause timing, disqualification and one persisted eligible win."""
    with TemporaryDirectory() as directory:
        settings = QSettings(str(Path(directory) / "exercise.ini"), QSettings.IniFormat)
        store = GameStore(settings)
        now = [0]
        clock = GameClock(now=lambda: now[0])
        paused = Game(rng=FixedBugs())
        clock.start()
        paused.reveal(0)
        now[0] = 2_000_000_000
        clock.stop()
        paused.pause()
        now[0] = 102_000_000_000  # 100 seconds hidden must not count.
        paused.resume()
        clock.start()
        now[0] = 103_000_000_000
        finish(paused)
        clock.stop()
        assert clock.elapsed_ns() == 3_000_000_000
        assert not store.record_win(paused, clock.elapsed_ns())
        assert store.records["beginner"] == []

        fresh = Game(rng=FixedBugs())
        fresh.reveal(0)
        finish(fresh)
        assert store.record_win(fresh, 4_000_000_000)
        assert store.save(fresh, 4_000_000_000)
        loaded = GameStore(settings)
        restored, duration = loaded.load()
        assert duration == 4_000_000_000
        assert restored.state == State.WON and not restored.eligible
        assert len(loaded.records["beginner"]) == 1
        assert loaded.records["beginner"][0]["elapsed_ns"] == 4_000_000_000
        print("3 active seconds after a pause do not beat an uninterrupted 4-second win.")


if __name__ == "__main__":
    main()
```

Expected output: `3 active seconds after a pause do not beat an uninterrupted 4-second win.` This solution was executed successfully. The 4-second value is test input for the store; production obtains it from GameClock after a real completed interval.

</details>

## 6.4 Create the deterministic model regression tests

**CREATE:** `tests/test_bug_sweeper_model.py`. **BEFORE:** this file is absent in the inspected repository. Keep the existing test directory and its other files.

**Sources and API choice.** The project already declares pytest in its test extra. See [pytest parametrization](https://docs.pytest.org/en/8.4.x/how-to/parametrize.html) for running one assertion pattern with several inputs, and [pytest assertions](https://docs.pytest.org/en/8.4.x/how-to/assert.html) for readable failure comparisons. The Game methods under test are our own methods, explained in Section 5.2.

**Writing walkthrough.** Import Random, pytest and the pure Game/clock modules. Define `FixedBugs.sample` with a known legal board. Define `won_game` by revealing safe cells through the public API rather than setting WON directly. Parametrize first-click protection across all three presets and corner/edge/interior positions. Check actual positions and counts where an exact layout matters. For the broader protection property, a seeded independent Random instance is enough.

Write separate tests for wrap prevention, expansion boundaries, flag cap and removal, terminal-state behavior, repeated reveals, irreversible pause eligibility, valid restores, corrupt snapshots and invalid coordinates. Keep invalid snapshots separate from invalid actions: they enter through different boundaries. Finally inject a controlled clock value and test accumulation across intervals and repeated stops. These tests run without importing the view/controller, so a failed game rule cannot be blamed on a Qt paint event.

**CODE TO ADD / AFTER — entire new file:**

**File: `tests/test_bug_sweeper_model.py`**

<!-- source-file:tests/test_bug_sweeper_model.py -->
```python
"""Pure rules, flood fill, first-click protection and snapshot regressions."""
from random import Random

import pytest

from cozy.bug_sweeper.model import DIFFICULTIES, Game, State
from cozy.bug_sweeper.timing import GameClock, format_time


class FixedBugs:
    """Use a specified legal layout rather than depending on a PRNG sequence."""

    def sample(self, population, k):
        cells = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(cells) == k and set(cells).issubset(population)
        return cells


def won_game():
    """Create a real win using public reveals, not by overwriting its state."""
    game = Game(rng=FixedBugs())
    game.reveal(0)
    for cell in range(game.size):
        if cell not in game.bugs:
            game.reveal(cell)
    assert game.state == State.WON
    return game


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
@pytest.mark.parametrize("position", ["corner", "edge", "middle"])
def test_first_reveal_protects_neighbors(difficulty, position):
    game = Game(difficulty, Random(42))
    first = {"corner": 0, "edge": 3, "middle": game.size // 2 + 3}[position]
    game.reveal(first)
    assert len(game.bugs) == game.difficulty.bugs
    assert not game.bugs & {first, *game.neighbors(first)}
    assert game.counts[first] == 0
    assert first in game.revealed


def test_neighbors_do_not_wrap_rows():
    game = Game()
    assert set(game.neighbors(0)) == {1, 9, 10}
    assert set(game.neighbors(8)) == {7, 16, 17}
    assert set(game.neighbors(80)) == {70, 71, 79}
    assert len(set(game.neighbors(40))) == 8


def test_counts_match_known_board_and_expansion_stops_at_numbers():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    assert game.bugs == {20, 22, 24, 38, 40, 42, 56, 58, 60, 80}
    assert game.counts[39] == 2
    assert 0 in game.revealed and 62 in game.revealed
    assert 39 not in game.revealed  # Not adjacent to a connected zero.
    assert not game.bugs & game.revealed


def test_flag_blocks_first_reveal_and_expansion():
    game = Game(rng=FixedBugs())
    game.toggle_flag(0)
    assert not game.reveal(0)
    assert game.state == State.READY and not game.bugs
    game.reveal(1)
    assert 0 not in game.revealed
    game.toggle_flag(0)
    assert game.reveal(0)


def test_flags_capped_and_can_always_be_removed():
    game = Game()
    for cell in range(10):
        assert game.toggle_flag(cell)
    assert not game.toggle_flag(10)
    assert game.toggle_flag(0)
    assert game.toggle_flag(10)
    assert len(game.flags) == 10


def test_loss_is_terminal_and_revealed_cells_cannot_be_flagged():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    assert not game.toggle_flag(0)
    game.reveal(80)
    assert game.state == State.LOST and game.exploded == 80
    assert not game.reveal(70) and not game.toggle_flag(70)


def test_win_requires_safe_cells_not_flags():
    game = won_game()
    assert not game.flags
    assert len(game.revealed) == game.size - game.difficulty.bugs
    assert not game.reveal(80) and not game.toggle_flag(80)


def test_repeated_reveal_never_chords():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    before = game.snapshot()
    assert not game.reveal(0)
    assert game.snapshot() == before


def test_pause_is_irreversible_for_eligibility():
    game = Game(rng=FixedBugs())
    assert not game.pause() and game.eligible
    game.reveal(0)
    assert game.pause() and game.state == State.PAUSED
    assert not game.reveal(70) and not game.toggle_flag(70)
    assert game.resume() and not game.eligible
    assert not game.resume()


@pytest.mark.parametrize("state", ["ready", "running", "paused", "won", "lost"])
def test_restore_valid_states_disqualifies_and_recounts(state):
    game = Game(rng=FixedBugs())
    if state != "ready":
        game.reveal(0)
    if state == "paused":
        game.pause()
    elif state == "won":
        game = won_game()
    elif state == "lost":
        game.reveal(80)
    restored = Game.restore(game.snapshot())
    assert restored.bugs == game.bugs
    assert restored.revealed == game.revealed
    assert restored.counts == game.counts
    assert not restored.eligible
    assert restored.state == (State.PAUSED if state == "running" else game.state)


@pytest.mark.parametrize("field,value", [
    ("bugs", [0] * 10), ("flags", [1000]), ("flags", [True]),
    ("revealed", [80]), ("first", 80), ("state", "won"),
    ("run_id", "bad"), ("exploded", 80),
])
def test_restore_rejects_inconsistent_snapshots(field, value):
    game = Game(rng=FixedBugs())
    game.reveal(0)
    data = game.snapshot()
    data[field] = value
    with pytest.raises(ValueError):
        Game.restore(data)


@pytest.mark.parametrize("cell", [-1, 81, True, 0.5, None])
def test_invalid_coordinates_are_rejected(cell):
    with pytest.raises(ValueError):
        Game().reveal(cell)


def test_seeded_generators_are_independent():
    first, second = Game(rng=Random(11)), Game(rng=Random(11))
    first.reveal(40)
    second.reveal(40)
    assert first.bugs == second.bugs


def test_clock_counts_intervals_not_callbacks():
    now = [0]
    clock = GameClock(lambda: now[0])
    clock.start()
    now[0] = 2_500_000_000
    assert clock.elapsed_ns() == 2_500_000_000
    clock.start()  # Repeated start cannot erase elapsed time.
    clock.stop()
    clock.stop()   # Repeated stop cannot double count.
    now[0] = 90_000_000_000
    assert clock.elapsed_ns() == 2_500_000_000
    clock.start()
    now[0] += 500_000_000
    assert clock.elapsed_ns() == 3_000_000_000
    assert format_time(clock.elapsed_ns()) == "00:03.000"
```

Run from the repository root:

```powershell
python -m pytest -q tests/test_bug_sweeper_model.py
```

Expected: **37 passing cases**, including parametrized cases. This result was obtained in the authoring environment.

## 6.5 Create Qt integration tests with a small editor host

**CREATE:** `tests/test_bug_sweeper_ui.py`. **BEFORE:** this file is absent in the inspected repository.

**Sources and API choice.** The project's test extra already includes pytest-qt. Its [tutorial](https://pytest-qt.readthedocs.io/en/latest/tutorial.html) explains `qtbot`, widget registration and input simulation. The Qt classes used by the Host match the real controller's dependency surface; the tests do not import the full MainWindow or pretend a stub proves all editor services work.

**Writing walkthrough.** Create a Host QMainWindow with an ordinary QLineEdit as its editor, temporary INI QSettings, and the two project methods the controller calls. The missing-theme path deliberately exercises safe fallback. The host fixture shows the window and gives the editor initial focus. The controller fixture supplies a mutable fake time source, opens the game, and shuts it down after each test. Register the host with qtbot so Qt objects are cleaned up after tests.

Next create action helpers: start a seeded board and assert it remains running; finish through safe controller reveals. These helpers exercise the real action path, including clock, persistence and record logic. Test menu labels, mouse/keyboard input, timer inactivity, focus return, tabified dock exposure, confirmation cancellation, reset dimensions, record rules, round-trip saves and theme graphics. Replace dialogs with controlled answers where appropriate so the suite never waits for a human click.

Pay attention to `test_timer_tick_does_not_refresh_cells_or_save`: it checks the absence of unnecessary work, not just a correct label value. `test_closed_editor_focus_falls_back_to_current_editor` checks a Qt lifetime edge case that a plain Python reference check would miss. The fixtures use disposable settings and never open the user's native settings namespace.

**CODE TO ADD / AFTER — entire new file:**

**File: `tests/test_bug_sweeper_ui.py`**

<!-- source-file:tests/test_bug_sweeper_ui.py -->
```python
"""Offscreen Qt tests with a small editor host and disposable INI settings."""
import json
from random import Random

import pytest
from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import QApplication, QDockWidget, QLabel, QLineEdit, QMainWindow, QMessageBox

from cozy.bug_sweeper.controller import BugSweeperController
from cozy.bug_sweeper.graphics import game_icon
from cozy.bug_sweeper.model import Game, State
from cozy.bug_sweeper.storage import GameStore, SETTINGS_KEY
from cozy.bug_sweeper.timing import GameClock


class Host(QMainWindow):
    """Supply only the real MainWindow methods the controller uses."""

    def __init__(self, path):
        super().__init__()
        self.settings = QSettings(str(path), QSettings.IniFormat)
        self.editor = QLineEdit(self)
        self.setCentralWidget(self.editor)
        self.resize(1100, 800)

    def current_editor(self):
        return self.editor

    def _active_theme_path(self):
        return "theme-not-present-in-test.json"


@pytest.fixture
def host(qtbot, tmp_path):
    window = Host(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    window.editor.setFocus()
    QApplication.processEvents()
    yield window


@pytest.fixture
def game_ui(host):
    now = [0]
    controller = BugSweeperController(host, now=lambda: now[0])
    controller.game.rng = Random(23)
    controller.show_game()
    QApplication.processEvents()
    yield controller, now
    controller.shutdown()


def start(controller):
    """Start a seeded board and assert the fixture did not immediately win."""
    controller.reveal(0)
    assert controller.game.state == State.RUNNING


def win_through_controller(controller):
    """Reveal only safe cells through the real action path."""
    if controller.game.state == State.READY:
        start(controller)
    for cell in range(controller.game.size):
        if cell not in controller.game.bugs and cell not in controller.game.flags:
            controller.reveal(cell)
    assert controller.game.state == State.WON


def test_menu_has_requested_highscore_entries(game_ui):
    controller, _ = game_ui
    assert controller.menu.title() == "MiniGames"
    submenu = controller.menu.actions()[0].menu()
    assert submenu.title() == "BugSweeper"
    titles = [action.text() for action in submenu.actions()]
    for title in ("Beginner", "Intermediate", "Expert"):
        assert f"Highscore: {title}" in titles


def test_first_flag_does_not_start_timer_and_f_key_is_local(game_ui, qtbot, host):
    controller, _ = game_ui
    board = controller.panel.board
    board.setCurrentIndex(controller.panel.table.index(0, 0))
    qtbot.keyClick(board, Qt.Key_F)
    assert controller.game.flags == {0}
    assert controller.game.state == State.READY and not controller.timer.isActive()
    qtbot.keyClick(board, Qt.Key_F)
    qtbot.keyClick(board, Qt.Key_Space)
    assert controller.game.state == State.RUNNING and controller.timer.isActive()
    before = controller.game.flags.copy()
    host.editor.setFocus()
    qtbot.keyClicks(host.editor, "f")
    assert host.editor.text() == "f" and controller.game.flags == before
    assert controller.game.eligible  # Typing in the editor is not a pause.


def test_mouse_flag_and_double_click_do_not_chord(game_ui, qtbot):
    controller, _ = game_ui
    board = controller.panel.board
    point = board.visualRect(controller.panel.table.index(0, 0)).center()
    qtbot.mouseClick(board.viewport(), Qt.RightButton, pos=point)
    assert controller.game.flags == {0}
    qtbot.mouseClick(board.viewport(), Qt.RightButton, pos=point)
    qtbot.mouseClick(board.viewport(), Qt.LeftButton, pos=point)
    before = controller.game.snapshot()
    qtbot.mouseDClick(board.viewport(), Qt.LeftButton, pos=point)
    assert controller.game.snapshot() == before


def test_hide_stops_clock_timer_and_disqualifies(game_ui, host):
    controller, now = game_ui
    start(controller)
    now[0] = 2_000_000_000
    controller.hide_game()
    assert controller.game.state == State.PAUSED
    assert not controller.game.eligible and not controller.timer.isActive()
    assert QApplication.focusWidget() is host.editor
    now[0] = 100_000_000_000
    assert controller.clock.elapsed_ns() == 2_000_000_000
    controller.show_game()
    assert controller.game.state == State.RUNNING and controller.timer.isActive()
    assert controller.panel.board.hasFocus()
    now[0] += 1_000_000_000
    assert controller.clock.elapsed_ns() == 3_000_000_000
    assert not controller.game.eligible


def test_timer_tick_does_not_refresh_cells_or_save(game_ui, monkeypatch):
    controller, now = game_ui
    start(controller)
    changes = []
    controller.panel.table.dataChanged.connect(lambda *args: changes.append(args))
    monkeypatch.setattr(controller.store, "save", lambda *args: pytest.fail("Display tick wrote settings"))
    now[0] = 1_234_000_000
    controller._display_time()
    assert controller.panel.elapsed.text() == "00:01.234"
    assert not changes
    monkeypatch.undo()


def test_titlebar_close_preserves_game_and_returns_focus(game_ui, host):
    controller, _ = game_ui
    start(controller)
    before = controller.game.bugs.copy()
    controller.dock.close()
    assert controller.game.bugs == before
    assert controller.game.state == State.PAUSED
    assert not controller.timer.isActive()
    assert QApplication.focusWidget() is host.editor


def test_tabified_dock_cover_pauses_game(game_ui, host, qtbot):
    controller, _ = game_ui
    start(controller)
    other = QDockWidget("Other", host)
    other.setWidget(QLabel("Other tool"))
    host.addDockWidget(Qt.BottomDockWidgetArea, other)
    host.tabifyDockWidget(controller.dock, other)
    other.show()
    other.raise_()
    qtbot.waitUntil(lambda: controller.game.state == State.PAUSED)
    assert not controller.timer.isActive()
    controller.show_game()
    qtbot.waitUntil(lambda: controller.game.state == State.RUNNING)


def test_restart_and_difficulty_change_reset_dimensions(game_ui, monkeypatch):
    controller, _ = game_ui
    start(controller)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    controller.new_game(difficulty="expert")
    assert controller.panel.table.rowCount() == 16
    assert controller.panel.table.columnCount() == 30
    assert controller.game.state == State.READY and controller.game.eligible
    assert controller.clock.elapsed_ns() == 0 and not controller.timer.isActive()
    assert controller.panel.board.currentIndex().isValid()


def test_cancelled_difficulty_change_preserves_board(game_ui, monkeypatch):
    controller, _ = game_ui
    start(controller)
    previous = controller.game
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    controller.panel.difficulty.setCurrentIndex(2)
    assert controller.game is previous
    assert controller.panel.difficulty.currentData() == "beginner"


def test_uninterrupted_win_records_once(game_ui):
    controller, now = game_ui
    start(controller)
    now[0] = 5_000_000_000
    win_through_controller(controller)
    assert controller.store.records["beginner"] == [{"run_id": controller.game.run_id, "elapsed_ns": 5_000_000_000}]
    assert not controller.timer.isActive()
    controller.reveal(0)
    assert len(controller.store.records["beginner"]) == 1


def test_paused_win_is_not_recorded(game_ui):
    controller, _ = game_ui
    start(controller)
    controller.hide_game()
    controller.show_game()
    win_through_controller(controller)
    assert not controller.store.records["beginner"]


def test_shutdown_restore_preserves_board_and_disqualifies(game_ui, host):
    controller, now = game_ui
    start(controller)
    now[0] = 9_000_000_000
    controller.shutdown()
    controller.shutdown()
    restored, elapsed = GameStore(host.settings).load()
    assert restored.bugs == controller.game.bugs and restored.revealed == controller.game.revealed
    assert restored.state == State.PAUSED and not restored.eligible
    assert elapsed == 9_000_000_000 and not controller.timer.isActive()


def test_restore_and_finish_cannot_earn_record(host):
    first = BugSweeperController(host, now=lambda: 0)
    first.show_game()
    first.game.rng = Random(23)
    start(first)
    first.shutdown()
    first.dock.hide()
    second = BugSweeperController(host, now=lambda: 3_000_000_000)
    second.show_game()
    win_through_controller(second)
    assert not second.store.records["beginner"]
    second.shutdown()


def test_top_three_order_deduplication_and_settings_roundtrip(host):
    store = GameStore(host.settings)
    last = None
    for duration in (40, 20, 30, 10):
        game = Game(rng=Random(23))
        game.reveal(0)
        for cell in range(game.size):
            if cell not in game.bugs:
                game.reveal(cell)
        assert game.state == State.WON
        store.record_win(game, duration)
        store.record_win(game, duration)
        last = game
    assert [row["elapsed_ns"] for row in store.records["beginner"]] == [10, 20, 30]
    store.save(last, 10)
    reloaded = GameStore(host.settings)
    reloaded.load()
    assert reloaded.records == store.records
    assert reloaded.records["expert"] == []


@pytest.mark.parametrize("raw", ["not-json", "[]", '{"version":99}', '{"version":1,"records":{},"session":{}}'])
def test_bad_save_recovers_without_exception(host, raw):
    host.settings.setValue(SETTINGS_KEY, raw)
    store = GameStore(host.settings)
    game, elapsed = store.load()
    assert game.state == State.READY and elapsed == 0
    assert store.message


def test_theme_updates_generated_icons(game_ui, tmp_path):
    controller, _ = game_ui
    theme = tmp_path / "light.json"
    theme.write_text(json.dumps({"theme": {"editor": {"paper-color": "#ffffff"}}}))
    controller.apply_theme(theme)
    assert controller.panel.table.colors["paper"] == "#ffffff"
    assert controller.panel.table.colors["text"] == "#20242b"
    assert not game_icon("bug", "#20242b").isNull()
    assert not game_icon("flag", "#20242b").isNull()
    assert game_icon("bug", "#20242b") is game_icon("bug", "#20242b")


def test_closed_editor_focus_falls_back_to_current_editor(game_ui, host):
    controller, _ = game_ui
    old = host.editor
    old.deleteLater()
    replacement = QLineEdit(host)
    host.editor = replacement
    host.setCentralWidget(replacement)
    QApplication.sendPostedEvents()
    controller.hide_game()
    assert QApplication.focusWidget() is replacement
```

Run on Windows from your development environment with its normal Qt platform:

```powershell
python -m pytest -q tests/test_bug_sweeper_model.py tests/test_bug_sweeper_ui.py
```

Expected from the supplied reference: **57 total passing cases** (37 model/clock and 20 Qt/storage cases). The offscreen authoring run passed all 57. Use the normal native Windows Qt platform for your own desktop validation; headless success cannot prove Windows focus or docking behavior.

A syntax check is useful after copying the files and applying the four main.py edits:

```powershell
python -m compileall -q cozy/bug_sweeper
python -m py_compile main.py tests/test_bug_sweeper_model.py tests/test_bug_sweeper_ui.py
```

Syntax success means Python can parse/compile those files. It does not import every dependency, open the editor, validate packaging or prove behavior.

## 6.6 What was actually verified

Authoring date: **3 December 2026**. The baseline was the latest main commit retrieved during inspection: `c181743e43194ef50e43ede352e25a6ae818653c`.

| Status | Evidence and scope |
|---|---|
| Taught | This document explains API discovery, four small examples, complete production files, editor connections, three optional exercise solutions and verification. Delivery is not a claim that you have learned or completed the lessons. |
| Implemented for verification | The complete reference modules and tests were created in an isolated workspace. The user's repository and Windows installation were not modified. |
| Verified: pure behavior | 37 model/clock cases passed, covering placement, first reveal, neighbors, counts, expansion, flags, terminal states, pause/restore and timing. |
| Verified: Qt/storage behavior | 20 cases passed with the real controller, panel, graphics and storage adapter inside a small QMainWindow host using temporary INI files. |
| Verified: test run | `57 passed in 1.09s` in the recorded run. Runtime was Linux, Python 3.12.16, PyQt5 5.15.11, Qt runtime 5.15.19; binding compile-time Qt version was 5.15.14. pytest 8.4.2 and pytest-qt 4.5.0. Qt used the offscreen platform. |
| Verified: teaching examples | The grid, state and clock examples ran. The signal example passed its `--smoke` path. All three complete exercise solutions ran successfully. |
| Verified: integration text | Each of the four BEFORE blocks matched exactly once in the inspected main.py. The cumulatively patched main.py compiled. This was not a full editor launch. |
| Verified: document consistency | Complete-file blocks were checked against the tested source files. Extracted runtime/test files were compiled and used for a separate Markdown-extraction verification run. See the note below for the result. |
| Visually inspected | A rendered dark-theme game panel in the small Qt host; generated icons and layout were visible. This was not a screenshot of the full editor on Windows. |
| Checked: lint | Ruff 0.17.6 with the latest project configuration reported 16 lint findings in the new runtime/test files: unused callback parameters/import, import ordering, Enum modernization, list construction, Qt model default arguments, a nested conditional and the multiplication glyph. The reference passes its behavioral tests but is not claimed to be lint-clean. These findings remain for cleanup; no behavior changes were made after the documented tests. |
| Pending | Applying changes to your checkout, the full existing repository test suite, actual MainWindow startup and theme switching, native Windows focus/docking, screen-reader behavior, high-DPI rendering and your packaged executable. |

**Markdown extraction check:** 17 distinct complete files were extracted from the finished document; both printed copies of each file matched the verified source. All extracted Python files compiled. Running the two extracted test modules against the extracted runtime code produced **57 passed in 0.60s**. The unchanged project DesignTokens module was supplied as the existing dependency. This checks delivery consistency as well as the isolated game behavior; it does not replace full-editor or Windows verification.

The authoring environment emitted ordinary offscreen-platform warnings about size-hint propagation and its runtime directory. They were not test failures. No Windows executable was built or launched. No claim is made that the rest of the editor's services were exercised by this small-host suite.

## 6.7 Manual verification on Windows and in the packaged executable

Run this matrix once in the full editor from source, then repeat applicable rows in your packaged executable. Begin with a fresh game where a row asks about record eligibility. Restoring a saved board intentionally makes it a practice game.

| Scenario | Exact action | Expected result |
|---|---|---|
| Initial opening | Open MiniGames → BugSweeper → Show Bug Sweeper. | One dock opens; board has keyboard focus. No timer runs until the first accepted reveal. Reopening does not create another game/dock/menu. |
| First reveal | Start fresh games at a corner, edge and center. | Opening cell is empty; all existing surrounding cells are safe. Empty-region expansion is visible. |
| Flagging before start | Right-click a covered cell; press F on its selected cell; use up the flag allowance. | Each action toggles a flag. Flags never exceed 10/40/99. Time stays zero before first reveal; a full allowance still permits removing a flag. |
| Keyboard scope | Navigate by arrows, reveal with Space/Enter, flag with F; then type F in a document. | Board actions work only while the board owns focus; normal document typing and editor shortcuts still work. |
| Repeated input | Click an already revealed number, double-click it, and hold F. | No automatic neighbor reveal; held-key repeat does not repeatedly toggle flags. |
| Loss and win | Reveal a bug; separately clear every safe cell. | Loss shows bugs and wrong flags as X. Win requires safe cells, not every bug flagged. Time stops in either terminal state. |
| Difficulty changes | Select Intermediate/Expert during a running game, first cancel, then accept. | Cancel preserves board and restores combo selection. Accept resets to the chosen dimensions/count and zero time, waiting for first reveal. |
| Restart | Choose New game with progress, cancel once and then accept. | Progress is not discarded on cancellation; acceptance creates a fresh eligible run. |
| Hidden dock | Start, hide using Hide, Escape, menu toggle and dock title-bar close, then reopen. | Each hide stops active time and display timer, preserves board and disqualifies that run. Reopening resumes the same board. |
| Tabified docks | Tabify with another dock and cover Bug Sweeper by choosing the other dock. | Covered game pauses; selecting it again resumes without regaining eligibility. |
| Editor tabs/focus | Keep game visible while switching documents or clicking another application. | Game keeps running. Focus loss by itself never pauses it. |
| Minimize/float | Minimize and restore the editor; float the dock, move it, minimize/restore its window, and redock. | Pause follows actual dock exposure. Floating-window behavior needs native Windows verification; a visible detached dock must not be paused solely because another window lost focus. |
| Focus return | Open from an editor, then hide/close; repeat after closing that original editor. | Focus returns to a live appropriate editor, with current-editor fallback. No deleted-widget exception. |
| Uninterrupted score | Complete a fresh game without hiding; reopen the correct Highscore menu. | Eligible elapsed time appears if it is in the fastest three. Reopening the dialog does not duplicate it. |
| Paused score | Start a fresh game, hide/reopen, then win faster than a stored record. | The paused run does not enter the top three. Existing records stay unchanged. |
| Score dialog | Open any Highscore dialog while a started game remains visible. | Correct difficulty list appears. The visible game clock continues under the chosen pause policy. |
| Top-three limit | Earn more than three uninterrupted wins for one difficulty, including slower wins. | Only three fastest durations remain; other difficulties retain their own lists. Equal durations preserve insertion order. |
| Accepted shutdown | Make moves/flags, note time and close the editor normally. Reopen and show the game. | Same board/difficulty/flags/reveals and accumulated duration are restored; no closed-time interval is counted; run is ineligible. |
| Canceled shutdown | Start a fresh eligible game, modify a document, close editor and cancel the unsaved-file prompt. | Game continues visible and eligible. The inserted shutdown call must not have run. |
| Idle activity | Observe a hidden, READY, WON or LOST game using the existing performance tools/debugger. | Its display QTimer is inactive; no periodic board dataChanged or settings writes originate from the game. Other editor services may still be active. |
| Theme update | Change between available light/dark editor themes with the game open, then hidden. | Background, foreground, focus indicators, digits and both icons stay readable. Board state and eligibility are unaffected. |
| Small windows/DPI | Use Expert at small window sizes and Windows scaling 100/125/150/200%. | Board can scroll; cells, controls and labels remain usable; icons remain recognizable. Inspect clipped controls or crowded labels. |
| Accessibility | Navigate without a mouse and inspect with your Windows screen reader. | Focus is visible; cells expose row/column and visible state without hidden bug counts. Actual screen-reader announcements require native testing. |
| Packaged application | Launch your rebuilt executable away from the source directory. Open every difficulty and exercise icons/save/restart. | New modules import; generated art is present; settings persist. No reliance on a working-directory image path. |

The repository inspection did not establish a definitive Windows executable build recipe or a checked-in freezer specification to edit. Use your actual existing packaging workflow; this guide does not invent a build command. The new package is covered by the existing `cozy*` discovery rule, and static imports connect its modules. The PNG is Python-module data, so it requires no new filesystem asset path. These design choices reduce packaging changes but still need the executable test above.

For developer inspection, useful expressions are `window.bug_sweeper.timer.isActive()`, `window.bug_sweeper.game.state`, and `window.bug_sweeper.game.eligible`. Here `window` means your actual MainWindow instance; it is not a new global variable to add to the project. Avoid printing the entire native settings store while debugging a game key.

## 6.8 Diagnose a failed check by following the connection

| Symptom | First point to inspect | Why this is the relevant boundary |
|---|---|---|
| MiniGames missing | MainWindow constructor insertion and import error output | Creating files does not instantiate the controller. |
| Duplicate menu or dock | More than one constructor call or edits pasted twice | There should be one retained controller per MainWindow. |
| Click selects but changes nothing | Board request signal, controller `_visible`, then Game action return | Selection belongs to the view; rules run only after the request reaches the controller. |
| F flags while typing code | Accidental global shortcut/event filter added outside this reference | The supplied input handler belongs to BoardView only. |
| Wrong neighbors at row edge | `divmod` and both coordinate bounds in `neighbors` | Direct ID offsets can wrap rows. |
| First click hits a bug | Generation timing and protected candidate list | Sampling must happen after the accepted first cell is known. |
| Clock drifts or includes hidden time | GameClock start/stop route, not QTimer interval | Time is measured by monotonic differences. A display interval does not define elapsed time. |
| Paused win enters records | `pause` eligibility change and `record_win` gate | Resuming must not set eligibility back to True. |
| Time stops while editing another document | Added focus/app-deactivation pause hook | Visible-editor-tab changes are explicitly not a pause trigger. |
| Game remains active behind another dock | `_exposed` from QDockWidget.visibilityChanged | QWidget.isVisible alone does not capture every tabified-dock exposure transition. |
| Theme changes editor only | `_apply_settings` forwarding insertion | Initial theme loading does not subscribe to later changes. |
| Restart shows stale board size | `replace_game` reset pair and table's Game reference | Updating only controller.game leaves the adapter reading the old board. |
| Reopen loses progress | GameStore save result/notice and the one game settings key | A timer label can work even if storage is failing. |
| Close fails with deleted QWidget | Focus target lifetime check or shutdown placement | Python wrapper lifetime and underlying Qt widget lifetime can differ. |
| Executable cannot import module | Packaging output and static controller import | File creation in source does not prove a freezer collected the new package. |

Do not start by rewriting the whole controller. Reproduce one scenario, inspect the first boundary that differs from the expected trace, and rerun the matching test after a change. A failure only on Windows should be recorded with docked/floating state, focus owner and Qt version so that it can be distinguished from a pure game-rule failure.

# 7. Complete reference implementation at the end

This section gathers the same complete, tested files from the lessons. It introduces no alternate implementation and omits no image data. Copy each file once; do not append these copies to files already created in Sections 2, 5 or 6. The four editor edits are gathered after the new files. Existing dependencies such as `code_settings/design_settings.py` remain the inspected project files.

## 7.1 Runtime files

### Reference: `cozy/bug_sweeper/__init__.py`

**File: `cozy/bug_sweeper/__init__.py`**

<!-- source-file:cozy/bug_sweeper/__init__.py -->
```python
"""Bug Sweeper: pure rules plus optional Qt presentation and integration."""
```

### Reference: `cozy/bug_sweeper/model.py`

**File: `cozy/bug_sweeper/model.py`**

<!-- source-file:cozy/bug_sweeper/model.py -->
```python
"""Deterministic Minesweeper rules with no Qt, filesystem, or clock dependency.

Cells are row-major integers. Public actions return whether anything changed.
Randomness is injected through an object exposing ``sample(population, k)``.
"""
from collections import deque
from dataclasses import dataclass
from enum import Enum
from random import Random
from uuid import UUID, uuid4


@dataclass(frozen=True)
class Difficulty:
    """Fixed board dimensions and number of hidden bugs."""

    key: str
    title: str
    rows: int
    columns: int
    bugs: int


DIFFICULTIES = {
    "beginner": Difficulty("beginner", "Beginner", 9, 9, 10),
    "intermediate": Difficulty("intermediate", "Intermediate", 16, 16, 40),
    "expert": Difficulty("expert", "Expert", 16, 30, 99),
}


class State(str, Enum):
    """Mutually exclusive lifecycle states; READY has no generated bugs."""

    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    WON = "won"
    LOST = "lost"


class Game:
    """Own board truth; the UI may request actions but must not change sets.

    Args:
        difficulty: A key from DIFFICULTIES.
        rng: Optional sampler. Tests supply a controlled sampler; ordinary
            games receive their own Random instance, independent of globals.
    """

    def __init__(self, difficulty="beginner", rng=None):
        self.difficulty = DIFFICULTIES[difficulty]
        self.rng = rng if rng is not None else Random()
        self.state = State.READY
        self.bugs = set()
        self.revealed = set()
        self.flags = set()
        self.counts = [0] * self.size
        self.first = None
        self.exploded = None
        self.eligible = True
        self.run_id = uuid4().hex

    @property
    def size(self):
        """Number of cells, including bugs and covered cells."""
        return self.difficulty.rows * self.difficulty.columns

    def _check_cell(self, cell):
        """Reject non-integer or out-of-board input before indexing."""
        if type(cell) is not int or not 0 <= cell < self.size:
            raise ValueError("Cell is outside the board")

    def neighbors(self, cell):
        """Yield the up-to-eight valid surrounding cell IDs, never self.

        Convert to row/column first so moving left cannot wrap to another row.
        """
        self._check_cell(cell)
        row, column = divmod(cell, self.difficulty.columns)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nr, nc = row + dr, column + dc
                if (dr or dc) and 0 <= nr < self.difficulty.rows and 0 <= nc < self.difficulty.columns:
                    yield nr * self.difficulty.columns + nc

    def _generate(self, first):
        """Sample distinct bugs outside the first cell's protected neighborhood."""
        protected = {first, *self.neighbors(first)}
        candidates = [cell for cell in range(self.size) if cell not in protected]
        sampled = self.rng.sample(candidates, self.difficulty.bugs)
        bugs = set(sampled)
        if len(bugs) != self.difficulty.bugs or not bugs.issubset(candidates):
            raise ValueError("Sampler returned an invalid board")
        self.bugs = bugs
        self.first = first
        self._recount()
        self.state = State.RUNNING

    def _recount(self):
        """Derive counts from bug positions; stored counts are never trusted."""
        self.counts = [sum(n in self.bugs for n in self.neighbors(cell)) for cell in range(self.size)]

    def reveal(self, cell):
        """Reveal one cell or its connected empty region and numbered border.

        Flags block reveal and expansion. Clicking an already revealed number
        does nothing: no chord revealing is implemented. A bug ends the game.
        """
        self._check_cell(cell)
        if self.state not in (State.READY, State.RUNNING) or cell in self.flags or cell in self.revealed:
            return False
        if self.state == State.READY:
            self._generate(cell)
        if cell in self.bugs:
            self.revealed.add(cell)
            self.exploded = cell
            self.state = State.LOST
            return True
        pending = deque([cell])
        queued = {cell}
        while pending:
            current = pending.popleft()
            if current in self.flags or current in self.bugs or current in self.revealed:
                continue
            self.revealed.add(current)
            if self.counts[current] == 0:
                for neighbor in self.neighbors(current):
                    if neighbor not in queued:
                        queued.add(neighbor)
                        pending.append(neighbor)
        if len(self.revealed) == self.size - self.difficulty.bugs:
            self.state = State.WON
        return True

    def toggle_flag(self, cell):
        """Toggle a covered cell's flag without exceeding the bug count."""
        self._check_cell(cell)
        if self.state not in (State.READY, State.RUNNING) or cell in self.revealed:
            return False
        if cell in self.flags:
            self.flags.remove(cell)
        elif len(self.flags) < self.difficulty.bugs:
            self.flags.add(cell)
        else:
            return False
        return True

    def pause(self):
        """Pause a started game and permanently remove record eligibility."""
        if self.state == State.RUNNING:
            self.state = State.PAUSED
            self.eligible = False
            return True
        return False

    def resume(self):
        """Continue a paused board; resuming cannot restore record eligibility."""
        if self.state == State.PAUSED:
            self.state = State.RUNNING
            return True
        return False

    def snapshot(self):
        """Return JSON-ready board state; derived counts are intentionally omitted."""
        return {
            "difficulty": self.difficulty.key, "state": self.state.value,
            "bugs": sorted(self.bugs), "revealed": sorted(self.revealed),
            "flags": sorted(self.flags), "first": self.first,
            "exploded": self.exploded, "eligible": self.eligible,
            "run_id": self.run_id,
        }

    @classmethod
    def restore(cls, data):
        """Validate persisted state, derive counts, and disqualify restored games.

        Raises ValueError for unsupported or inconsistent data. A running
        snapshot becomes PAUSED; it resumes only when the dock is visible.
        """
        if not isinstance(data, dict) or data.get("difficulty") not in DIFFICULTIES:
            raise ValueError("Unknown saved difficulty")
        game = cls(data["difficulty"])
        try:
            game.state = State(data["state"])
            run_id = data["run_id"]
            if not isinstance(run_id, str) or UUID(run_id).hex != run_id:
                raise ValueError("Invalid run ID")
            game.run_id = run_id
            for name in ("bugs", "revealed", "flags"):
                values = data[name]
                if not isinstance(values, list) or len(values) > game.size:
                    raise ValueError("Invalid cell list")
                for cell in values:
                    game._check_cell(cell)
                if len(set(values)) != len(values):
                    raise ValueError("Duplicate cell")
                setattr(game, name, set(values))
            if len(game.flags) > game.difficulty.bugs or game.flags & game.revealed:
                raise ValueError("Invalid flags")
            game.first, game.exploded = data["first"], data["exploded"]
            if game.state == State.READY:
                if game.bugs or game.revealed or game.first is not None or game.exploded is not None:
                    raise ValueError("READY must not contain a generated board")
            else:
                game._check_cell(game.first)
                if len(game.bugs) != game.difficulty.bugs or game.first not in game.revealed:
                    raise ValueError("Invalid generated board")
                if {game.first, *game.neighbors(game.first)} & game.bugs:
                    raise ValueError("First reveal was not protected")
                hit = game.revealed & game.bugs
                safe_count = len(game.revealed - game.bugs)
                if game.state == State.LOST:
                    game._check_cell(game.exploded)
                    if hit != {game.exploded} or safe_count == game.size - game.difficulty.bugs:
                        raise ValueError("Invalid loss")
                elif hit or game.exploded is not None:
                    raise ValueError("Only LOST may reveal a bug")
                if (game.state == State.WON) != (safe_count == game.size - game.difficulty.bugs):
                    raise ValueError("Inconsistent win state")
            game._recount()
        except (KeyError, TypeError, AttributeError) as error:
            raise ValueError("Incomplete saved game") from error
        game.eligible = False
        if game.state == State.RUNNING:
            game.state = State.PAUSED
        return game
```

### Reference: `cozy/bug_sweeper/timing.py`

**File: `cozy/bug_sweeper/timing.py`**

<!-- source-file:cozy/bug_sweeper/timing.py -->
```python
"""Elapsed-time accumulation, independent of Qt timer delivery."""
from time import monotonic_ns


class GameClock:
    """Accumulate active intervals using an injectable monotonic clock.

    Args:
        now: Callable returning monotonic integer nanoseconds.
        elapsed_ns: Previously accumulated duration, never an old clock origin.
    """

    def __init__(self, now=monotonic_ns, elapsed_ns=0):
        self.now = now
        self.accumulated_ns = elapsed_ns
        self.started_ns = None

    def start(self):
        """Start/resume once; repeated calls must not reset the interval."""
        if self.started_ns is None:
            self.started_ns = self.now()

    def stop(self):
        """Commit the current interval once and stop accumulating."""
        if self.started_ns is not None:
            self.accumulated_ns += max(0, self.now() - self.started_ns)
            self.started_ns = None

    def elapsed_ns(self):
        """Read elapsed duration without mutating state or counting GUI ticks."""
        extra = 0 if self.started_ns is None else max(0, self.now() - self.started_ns)
        return self.accumulated_ns + extra


def format_time(nanoseconds):
    """Render integer duration as minutes:seconds.milliseconds, rounded down."""
    milliseconds = nanoseconds // 1_000_000
    seconds, millis = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}.{millis:03d}"
```

### Reference: `cozy/bug_sweeper/storage.py`

**File: `cozy/bug_sweeper/storage.py`**

<!-- source-file:cozy/bug_sweeper/storage.py -->
```python
"""Versioned Bug Sweeper state inside the editor's existing QSettings store."""
import json
from uuid import UUID

from PyQt5.QtCore import QSettings

from .model import DIFFICULTIES, Game, State

SETTINGS_KEY = "minigames/bug_sweeper/v1"


def valid_duration(value):
    """Accept real integer nanoseconds, not booleans or unbounded numbers."""
    return type(value) is int and 0 <= value <= 2**63 - 1


class GameStore:
    """Own one JSON envelope so board and record changes share one write.

    The injected QSettings is MainWindow.settings in production. Tests use a
    temporary INI file and never touch the user's native settings store.
    ``message`` exposes recoverable read/write errors without modal dialogs.
    """

    def __init__(self, settings):
        self.settings = settings
        self.records = {key: [] for key in DIFFICULTIES}
        self.message = ""

    def load(self):
        """Return (game, elapsed_ns), preserving valid records if a board is bad."""
        raw = self.settings.value(SETTINGS_KEY, "", type=str)
        if not raw:
            return Game(), 0
        try:
            if len(raw) > 100_000:
                raise ValueError("Saved game is too large")
            data = json.loads(raw)
            if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
                raise ValueError("Unsupported save version")
            records = data.get("records", {})
            if not isinstance(records, dict):
                raise ValueError("Invalid record data")
            for key in DIFFICULTIES:
                seen, cleaned = set(), []
                rows = records.get(key, [])
                if not isinstance(rows, list):
                    rows = []
                for row in rows[:100]:
                    if not isinstance(row, dict) or not valid_duration(row.get("elapsed_ns")):
                        continue
                    run_id = row.get("run_id")
                    try:
                        if not isinstance(run_id, str) or UUID(run_id).hex != run_id or run_id in seen:
                            continue
                    except ValueError:
                        continue
                    seen.add(run_id)
                    cleaned.append({"run_id": run_id, "elapsed_ns": row["elapsed_ns"]})
                self.records[key] = sorted(cleaned, key=lambda row: row["elapsed_ns"])[:3]
            session = data["session"]
            if not isinstance(session, dict) or not valid_duration(session.get("elapsed_ns")):
                raise ValueError("Invalid saved duration")
            game = Game.restore(session["game"])
            elapsed = session["elapsed_ns"]
            if game.state == State.READY and elapsed != 0:
                raise ValueError("An unstarted game cannot have elapsed time")
            return game, elapsed
        except (ValueError, KeyError, TypeError):
            self.message = "Saved game was invalid. A fresh Beginner board was opened."
            return Game(), 0

    def record_win(self, game, elapsed_ns):
        """Insert a qualifying win once and retain the three lowest durations.

        Equal times keep their original order. Paused/restored games never
        qualify. Call save afterwards to persist the updated envelope.
        """
        if game.state != State.WON or not game.eligible or not valid_duration(elapsed_ns):
            return False
        rows = self.records[game.difficulty.key]
        if any(row["run_id"] == game.run_id for row in rows):
            return False
        row = {"run_id": game.run_id, "elapsed_ns": elapsed_ns}
        self.records[game.difficulty.key] = sorted(rows + [row], key=lambda item: item["elapsed_ns"])[:3]
        return row in self.records[game.difficulty.key]

    def save(self, game, elapsed_ns):
        """Persist current state and records; return success and expose failures."""
        data = {"version": 1, "session": {"game": game.snapshot(), "elapsed_ns": elapsed_ns}, "records": self.records}
        self.settings.setValue(SETTINGS_KEY, json.dumps(data, separators=(",", ":")))
        self.settings.sync()
        if self.settings.status() != QSettings.NoError:
            self.message = "Bug Sweeper could not save its state. Check settings write access."
            return False
        self.message = ""
        return True
```

### Reference: `cozy/bug_sweeper/graphics_data.py`

**File: `cozy/bug_sweeper/graphics_data.py`**

<!-- source-file:cozy/bug_sweeper/graphics_data.py -->
```python
"""Generated bug/flag atlas, resized for UI use and embedded for packaging.

Left half: bug. Right half: flag. This is data, not game logic.
"""

ATLAS_BASE64 = (
    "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"
    "QmCC"
)
```

### Reference: `cozy/bug_sweeper/graphics.py`

**File: `cozy/bug_sweeper/graphics.py`**

<!-- source-file:cozy/bug_sweeper/graphics.py -->
```python
"""Load generated bug/flag art from embedded PNG data and tint for the theme."""
import base64
from functools import lru_cache

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap

from .graphics_data import ATLAS_BASE64


@lru_cache(maxsize=24)
def game_icon(name, color):
    """Return a cached theme-colored icon; call only after QApplication exists.

    Args:
        name: ``bug`` or ``flag`` selects the atlas's left or right half.
        color: A Qt-compatible foreground color string from the active theme.

    SourceIn replaces color while preserving the original image's alpha mask.
    No image files need to be located beside the executable at runtime.
    """
    if name not in ("bug", "flag") or not QColor(color).isValid():
        raise ValueError("Invalid icon name or color")
    atlas = QPixmap()
    if not atlas.loadFromData(base64.b64decode(ATLAS_BASE64), "PNG"):
        raise ValueError("Embedded game graphics are invalid")
    width = atlas.width() // 2
    pixmap = atlas.copy(0 if name == "bug" else width, 0, width, atlas.height())
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return QIcon(pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
```

### Reference: `cozy/bug_sweeper/view.py`

**File: `cozy/bug_sweeper/view.py`**

<!-- source-file:cozy/bug_sweeper/view.py -->
```python
"""Qt table adapter and input widgets; no bug generation or win logic lives here."""
from PyQt5.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QPushButton,
    QTableView, QVBoxLayout, QWidget,
)

from .model import DIFFICULTIES, State


class BoardTableModel(QAbstractTableModel):
    """Translate pure Game state into Qt data roles, including accessible text."""

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game = game
        self.colors = {"paper": "#1e1f22", "surface": "#262a33", "text": "#dcdfe4", "accent": "#61afef"}
        self.icons = {}

    def rowCount(self, parent=QModelIndex()):
        """A flat table has rows only at its invalid root index."""
        return 0 if parent.isValid() else self.game.difficulty.rows

    def columnCount(self, parent=QModelIndex()):
        """Expose the selected difficulty's column count."""
        return 0 if parent.isValid() else self.game.difficulty.columns

    def flags(self, index):
        """Cells can receive focus/selection but never text editing."""
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable if index.isValid() else Qt.NoItemFlags

    def data(self, index, role=Qt.DisplayRole):
        """Return visible information only; covered cells do not leak bug counts."""
        if not index.isValid():
            return None
        game = self.game
        cell = index.row() * game.difficulty.columns + index.column()
        lost = game.state == State.LOST
        bug = cell in game.bugs and lost
        wrong = lost and cell in game.flags and cell not in game.bugs
        flagged = cell in game.flags
        revealed = cell in game.revealed
        number = game.counts[cell] if revealed and not bug else 0
        label = "wrong flag" if wrong else "bug" if bug else "flagged" if flagged else f"{number} adjacent bugs" if revealed else "covered"
        if role in (Qt.AccessibleTextRole, Qt.ToolTipRole):
            return f"Row {index.row() + 1}, column {index.column() + 1}: {label}"
        if role == Qt.DisplayRole:
            if wrong:
                return "X"
            if bug or flagged:
                return ""  # Generated graphics are supplied through DecorationRole.
            return str(number) if number else ""
        if role == Qt.DecorationRole:
            return self.icons.get("bug" if bug else "flag") if (bug or flagged) and not wrong else None
        if role == Qt.BackgroundRole:
            return QColor(self.colors["paper"] if revealed else self.colors["surface"])
        if role == Qt.ForegroundRole:
            return QColor(self.colors["text"])
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignCenter)
        if role == Qt.FontRole:
            font = QFont()
            font.setBold(True)
            return font
        return None

    def replace_game(self, game):
        """Bracket dimension changes with model-reset notifications."""
        self.beginResetModel()
        self.game = game
        self.endResetModel()

    def refresh(self):
        """Invalidate cell presentation after an action or theme change, not ticks."""
        self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1), [])


class BoardView(QTableView):
    """Translate local mouse/keyboard input into intents; ignore double-clicks."""

    revealRequested = pyqtSignal(int)
    flagRequested = pyqtSignal(int)
    hideRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Bug Sweeper board")
        self.setAccessibleDescription("Arrow keys move. Space or Enter reveals. F toggles a flag. Escape hides the game.")
        self.horizontalHeader().hide()
        self.verticalHeader().hide()
        self.horizontalHeader().setDefaultSectionSize(34)
        self.verticalHeader().setDefaultSectionSize(34)
        self.setMinimumSize(250, 210)
        self.setIconSize(QSize(24, 24))

    def _cell(self, index):
        """Map a Qt model index into the pure model's row-major cell ID."""
        return index.row() * self.model().columnCount() + index.column()

    def mousePressEvent(self, event):
        """Left reveals, right flags, and unrelated mouse buttons do nothing."""
        index = self.indexAt(event.pos())
        if index.isValid() and event.button() in (Qt.LeftButton, Qt.RightButton):
            self.setCurrentIndex(index)
            self.setFocus(Qt.MouseFocusReason)
            signal = self.revealRequested if event.button() == Qt.LeftButton else self.flagRequested
            signal.emit(self._cell(index))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        """Explicitly suppress double-click behavior: this game has no chording."""
        event.accept()

    def keyPressEvent(self, event):
        """Handle only unmodified game keys while this board has focus."""
        if event.modifiers() in (Qt.NoModifier, Qt.KeypadModifier):
            key = event.key()
            if key == Qt.Key_Escape:
                self.hideRequested.emit()
                event.accept()
                return
            if key in (Qt.Key_F, Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
                index = self.currentIndex()
                if index.isValid() and not event.isAutoRepeat():
                    signal = self.flagRequested if key == Qt.Key_F else self.revealRequested
                    signal.emit(self._cell(index))
                event.accept()
                return
        super().keyPressEvent(event)

    def event(self, event):
        """Reserve unmodified game keys against application menu shortcuts."""
        from PyQt5.QtCore import QEvent
        if event.type() == QEvent.ShortcutOverride and event.modifiers() in (Qt.NoModifier, Qt.KeypadModifier):
            if event.key() in (Qt.Key_F, Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
                event.accept()
                return True
        return super().event(event)


class GamePanel(QWidget):
    """Compose controls and the board; controller owns their behavior."""

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.setObjectName("BugSweeperPanel")
        self.difficulty = QComboBox(self)
        for item in DIFFICULTIES.values():
            self.difficulty.addItem(f"{item.title} ({item.rows}×{item.columns}, {item.bugs} bugs)", item.key)
        self.difficulty.setAccessibleName("Bug Sweeper difficulty")
        self.restart = QPushButton("New game", self)
        self.hide_button = QPushButton("Hide", self)
        self.elapsed = QLabel("00:00.000", self)
        self.elapsed.setAccessibleName("Elapsed playing time")
        self.flags_left = QLabel(self)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        self.notice = QLabel(self)
        self.notice.setWordWrap(True)
        self.board = BoardView(self)
        self.table = BoardTableModel(game, self)
        self.board.setModel(self.table)
        self.board.setCurrentIndex(self.table.index(0, 0))
        controls = QHBoxLayout()
        for widget in (self.difficulty, self.restart, self.hide_button):
            controls.addWidget(widget)
        counters = QHBoxLayout()
        counters.addWidget(self.elapsed)
        counters.addStretch()
        counters.addWidget(self.flags_left)
        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(counters)
        layout.addWidget(self.status)
        layout.addWidget(self.board)
        layout.addWidget(self.notice)
        help_label = QLabel("Arrows: move · Space/Enter: reveal · Right-click/F: flag · Esc: hide", self)
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.setFocusProxy(self.board)

    def show_game(self, game):
        """Refresh controls after an action without rebuilding widgets."""
        self.difficulty.blockSignals(True)
        self.difficulty.setCurrentIndex(self.difficulty.findData(game.difficulty.key))
        self.difficulty.blockSignals(False)
        self.flags_left.setText(f"Flags remaining: {game.difficulty.bugs - len(game.flags)}")
        qualification = "Record eligible" if game.eligible else "Practice game — not record eligible"
        messages = {
            State.READY: "Reveal a cell to begin. Its surrounding cells are protected.",
            State.RUNNING: "Find every safe cell.",
            State.PAUSED: "Paused while hidden.",
            State.WON: "Board cleared!",
            State.LOST: "Bug found. Start a new game to try again.",
        }
        self.status.setText(f"{messages[game.state]}  {qualification}")
        self.table.refresh()
```

### Reference: `cozy/bug_sweeper/controller.py`

**File: `cozy/bug_sweeper/controller.py`**

<!-- source-file:cozy/bug_sweeper/controller.py -->
```python
"""MainWindow integration: menu, dock, clock, persistence, theme and lifecycle."""
import json
import weakref
from pathlib import Path

from PyQt5 import sip
from PyQt5.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication, QDockWidget, QMessageBox

from code_settings.design_settings import DesignTokens

from .graphics import game_icon
from .model import DIFFICULTIES, Game, State
from .storage import GameStore
from .timing import GameClock, format_time
from .view import GamePanel


class GameDock(QDockWidget):
    """Keep the board alive on close and report an explicit title-bar close."""

    userClosed = pyqtSignal()

    def closeEvent(self, event):
        """Qt's normal dock close hides it; no DeleteOnClose is enabled."""
        super().closeEvent(event)
        if event.isAccepted():
            self.userClosed.emit()


class BugSweeperController(QObject):
    """Connect one preserved game to one editor window.

    Args:
        window: MainWindow with settings, current_editor(), _active_theme_path(),
            addDockWidget(), and menuBar(). A small test host can supply these.
        now: Optional monotonic-nanosecond callable for deterministic tests.
    """

    def __init__(self, window, now=None):
        super().__init__(window)
        self.window = window
        self.store = GameStore(window.settings)
        self.game, elapsed = self.store.load()
        self.clock = GameClock(elapsed_ns=elapsed) if now is None else GameClock(now, elapsed)
        self._visible = False
        self._exposed = False
        self._closing = False
        self._return_focus = None
        self._last_time_text = None
        self.panel = GamePanel(self.game)
        self.dock = GameDock("Bug Sweeper", window)
        self.dock.setObjectName("BugSweeperDock")
        self.dock.setWidget(self.panel)
        window.addDockWidget(Qt.BottomDockWidgetArea, self.dock)
        self.dock.hide()
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._display_time)
        self.panel.board.revealRequested.connect(self.reveal)
        self.panel.board.flagRequested.connect(self.flag)
        self.panel.board.hideRequested.connect(self.hide_game)
        self.panel.hide_button.clicked.connect(self.hide_game)
        self.panel.restart.clicked.connect(self.new_game)
        self.panel.difficulty.currentIndexChanged.connect(self._difficulty_changed)
        self.dock.visibilityChanged.connect(self._dock_visibility)
        self.dock.userClosed.connect(self._restore_focus)
        self.dock.installEventFilter(self)
        window.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.menu = window.menuBar().addMenu("MiniGames")
        game_menu = self.menu.addMenu("BugSweeper")
        self.open_action = game_menu.addAction("Show Bug Sweeper")
        self.open_action.setObjectName("minigames.bug_sweeper.show")
        self.open_action.setCheckable(True)
        self.open_action.triggered.connect(self._toggle)
        game_menu.addSeparator()
        for key, difficulty in DIFFICULTIES.items():
            action = game_menu.addAction(f"Highscore: {difficulty.title}")
            action.setObjectName(f"minigames.bug_sweeper.highscore.{key}")
            action.triggered.connect(lambda checked=False, selected=key: self.show_highscores(selected))
        self.apply_theme(window._active_theme_path())
        self.panel.show_game(self.game)
        self.panel.notice.setText(self.store.message)
        self._display_time()

    def _toggle(self, checked):
        """Route the menu's checked state to explicit focus-aware show/hide."""
        if checked:
            self.show_game()
        else:
            self.hide_game()

    def show_game(self):
        """Open/raise the existing dock, then focus its selected board cell."""
        if self._closing:
            return
        focus = QApplication.focusWidget()
        if focus is not None and focus is not self.dock and not self.dock.isAncestorOf(focus):
            self._return_focus = weakref.ref(focus)
        self.dock.show()
        self.dock.raise_()
        self._sync_visibility()
        if not self.panel.board.currentIndex().isValid():
            self.panel.board.setCurrentIndex(self.panel.table.index(0, 0))
        self.panel.board.setFocus(Qt.OtherFocusReason)

    def hide_game(self):
        """Hide without deleting the board and return focus to the prior editor."""
        self.dock.hide()
        self._restore_focus()

    def _restore_focus(self):
        """Avoid dereferencing deleted Qt widgets or stealing focus at shutdown."""
        if self._closing:
            return
        target = self._return_focus() if self._return_focus is not None else None
        if target is None or sip.isdeleted(target) or not target.isVisible() or not target.isEnabled():
            target = self.window.current_editor()
        if target is not None and not sip.isdeleted(target) and target.isVisible() and target.isEnabled():
            target.setFocus(Qt.OtherFocusReason)

    def _dock_visibility(self, visible):
        """Track tabified-dock exposure as well as ordinary show/hide changes."""
        self._exposed = bool(visible)
        self._sync_visibility()

    def eventFilter(self, watched, event):
        """Recheck visibility on minimize/restore; do not pause on focus changes."""
        if event.type() == QEvent.WindowStateChange and watched in (self.window, self.dock):
            QTimer.singleShot(0, self._sync_visibility)
        return super().eventFilter(watched, event)

    def _sync_visibility(self):
        """Pause only when the game cannot be seen, or shutdown has begun.

        An unfocused but visible dock keeps running, including editor-tab
        switches. A dock covered by another tabified dock is not exposed.
        """
        visible = (not self._closing and self._exposed and self.dock.isVisible()
                   and not self.dock.isMinimized()
                   and (self.dock.isFloating() or not self.window.isMinimized()))
        self.open_action.setChecked(visible)
        if visible == self._visible:
            return
        self._visible = visible
        if visible:
            if self.game.resume():
                self.clock.start()
        else:
            self.clock.stop()
            self.game.pause()
        self._refresh()
        self._save()

    def reveal(self, cell):
        """Apply one intent, measure the interval and record a win exactly once."""
        if not self._visible or self._closing:
            return
        starting = self.game.state == State.READY and cell not in self.game.flags
        if starting:
            self.clock.start()
        previous = self.game.state
        if not self.game.reveal(cell):
            return
        if self.game.state in (State.WON, State.LOST):
            self.clock.stop()
        if previous != State.WON and self.game.state == State.WON:
            self.store.record_win(self.game, self.clock.elapsed_ns())
        self._refresh()
        self._save()

    def flag(self, cell):
        """Apply a flag intent without starting an unstarted game's clock."""
        if self._visible and not self._closing:
            if self.game.toggle_flag(cell):
                self._refresh()
                self._save()
            elif self.game.state in (State.READY, State.RUNNING):
                self.panel.notice.setText("Only covered cells can be flagged; flags cannot exceed the bug count.")

    def _difficulty_changed(self, index):
        """Confirm replacement rather than silently discarding an active board."""
        self.new_game(difficulty=self.panel.difficulty.itemData(index))

    def new_game(self, checked=False, difficulty=None):
        """Replace the game after confirmation when meaningful progress exists."""
        if self._closing:
            return
        key = difficulty or self.game.difficulty.key
        if self.game.state in (State.RUNNING, State.PAUSED) or (self.game.state == State.READY and self.game.flags):
            answer = QMessageBox.question(self.dock, "New Bug Sweeper game", "Discard the current board and start a new game?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                self.panel.show_game(self.game)
                return
        self.clock.stop()
        self.clock = GameClock(self.clock.now)
        self.game = Game(key)
        self.panel.table.replace_game(self.game)
        self.panel.board.setCurrentIndex(self.panel.table.index(0, 0))
        self._refresh()
        self._save()
        self.panel.board.setFocus(Qt.OtherFocusReason)

    def _refresh(self):
        """Refresh board once per state change; timer updates only the time label."""
        if self._visible and self.game.state == State.RUNNING:
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()
        self.panel.show_game(self.game)
        self._display_time()

    def _display_time(self):
        """Sample elapsed duration; never mutate it by adding a timer interval."""
        text = format_time(self.clock.elapsed_ns())
        if text != self._last_time_text:
            self.panel.elapsed.setText(text)
            self._last_time_text = text

    def _save(self):
        """Save after user/state changes, never from the periodic display callback."""
        self.store.save(self.game, self.clock.elapsed_ns())
        self.panel.notice.setText(self.store.message)

    def show_highscores(self, difficulty):
        """Show the top three for one preset without pausing a visible game."""
        rows = self.store.records[difficulty]
        text = "\n".join(f"{rank}. {format_time(row['elapsed_ns'])}" for rank, row in enumerate(rows, 1))
        QMessageBox.information(self.window, f"Highscore: {DIFFICULTIES[difficulty].title}", text or "No uninterrupted wins recorded yet.")

    def apply_theme(self, theme_path):
        """Use the editor's JSON paper color and shared interface tokens.

        Keep readable monochrome numbers; digits and graphics convey meaning
        without relying on distinct number colors. Rebuild icons only here.
        """
        tokens = DesignTokens()
        paper = QColor(tokens.paper)
        try:
            data = json.loads(Path(theme_path).read_text(encoding="utf-8"))
            candidate = QColor(data["theme"]["editor"].get("paper-color", tokens.paper))
            if candidate.isValid():
                paper = candidate
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # A malformed optional theme falls back to existing design tokens.
        dark = paper.lightness() < 128
        text = tokens.foreground if dark else "#20242b"
        accent = tokens.accent if dark else "#185abc"
        surface = paper.lighter(140).name() if dark else paper.darker(110).name()
        colors = {"paper": paper.name(), "surface": surface, "text": text, "accent": accent}
        self.panel.table.colors = colors
        self.panel.table.icons = {name: game_icon(name, text) for name in ("bug", "flag")}
        self.dock.setStyleSheet(f"""
            QDockWidget#BugSweeperDock {{ color: {text}; background: {surface}; }}
            QDockWidget#BugSweeperDock::title {{ background: {surface}; padding: 6px; }}
            QWidget#BugSweeperPanel {{ background: {paper.name()}; color: {text}; }}
            QWidget#BugSweeperPanel QLabel {{ color: {text}; }}
            QWidget#BugSweeperPanel QTableView {{ background: {paper.name()}; color: {text}; gridline-color: {tokens.border}; selection-background-color: {accent}; }}
            QWidget#BugSweeperPanel QTableView:focus {{ border: 2px solid {accent}; }}
            QWidget#BugSweeperPanel QComboBox, QWidget#BugSweeperPanel QPushButton {{ background: {surface}; color: {text}; border: 1px solid {tokens.border}; padding: 5px; }}
            QWidget#BugSweeperPanel QPushButton:focus, QWidget#BugSweeperPanel QComboBox:focus {{ border: 2px solid {accent}; }}
        """)
        self.panel.table.refresh()

    def shutdown(self):
        """Idempotently stop activity and preserve state after close is accepted.

        The MainWindow integration calls this after its unsaved-file prompts,
        before editor widgets are removed. aboutToQuit provides a final fallback.
        """
        if self._closing:
            return
        self._closing = True
        self._visible = False
        self.timer.stop()
        self.clock.stop()
        self.game.pause()
        self._save()
```

## 7.2 Complete test files

### Reference: `tests/test_bug_sweeper_model.py`

**File: `tests/test_bug_sweeper_model.py`**

<!-- source-file:tests/test_bug_sweeper_model.py -->
```python
"""Pure rules, flood fill, first-click protection and snapshot regressions."""
from random import Random

import pytest

from cozy.bug_sweeper.model import DIFFICULTIES, Game, State
from cozy.bug_sweeper.timing import GameClock, format_time


class FixedBugs:
    """Use a specified legal layout rather than depending on a PRNG sequence."""

    def sample(self, population, k):
        cells = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(cells) == k and set(cells).issubset(population)
        return cells


def won_game():
    """Create a real win using public reveals, not by overwriting its state."""
    game = Game(rng=FixedBugs())
    game.reveal(0)
    for cell in range(game.size):
        if cell not in game.bugs:
            game.reveal(cell)
    assert game.state == State.WON
    return game


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
@pytest.mark.parametrize("position", ["corner", "edge", "middle"])
def test_first_reveal_protects_neighbors(difficulty, position):
    game = Game(difficulty, Random(42))
    first = {"corner": 0, "edge": 3, "middle": game.size // 2 + 3}[position]
    game.reveal(first)
    assert len(game.bugs) == game.difficulty.bugs
    assert not game.bugs & {first, *game.neighbors(first)}
    assert game.counts[first] == 0
    assert first in game.revealed


def test_neighbors_do_not_wrap_rows():
    game = Game()
    assert set(game.neighbors(0)) == {1, 9, 10}
    assert set(game.neighbors(8)) == {7, 16, 17}
    assert set(game.neighbors(80)) == {70, 71, 79}
    assert len(set(game.neighbors(40))) == 8


def test_counts_match_known_board_and_expansion_stops_at_numbers():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    assert game.bugs == {20, 22, 24, 38, 40, 42, 56, 58, 60, 80}
    assert game.counts[39] == 2
    assert 0 in game.revealed and 62 in game.revealed
    assert 39 not in game.revealed  # Not adjacent to a connected zero.
    assert not game.bugs & game.revealed


def test_flag_blocks_first_reveal_and_expansion():
    game = Game(rng=FixedBugs())
    game.toggle_flag(0)
    assert not game.reveal(0)
    assert game.state == State.READY and not game.bugs
    game.reveal(1)
    assert 0 not in game.revealed
    game.toggle_flag(0)
    assert game.reveal(0)


def test_flags_capped_and_can_always_be_removed():
    game = Game()
    for cell in range(10):
        assert game.toggle_flag(cell)
    assert not game.toggle_flag(10)
    assert game.toggle_flag(0)
    assert game.toggle_flag(10)
    assert len(game.flags) == 10


def test_loss_is_terminal_and_revealed_cells_cannot_be_flagged():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    assert not game.toggle_flag(0)
    game.reveal(80)
    assert game.state == State.LOST and game.exploded == 80
    assert not game.reveal(70) and not game.toggle_flag(70)


def test_win_requires_safe_cells_not_flags():
    game = won_game()
    assert not game.flags
    assert len(game.revealed) == game.size - game.difficulty.bugs
    assert not game.reveal(80) and not game.toggle_flag(80)


def test_repeated_reveal_never_chords():
    game = Game(rng=FixedBugs())
    game.reveal(0)
    before = game.snapshot()
    assert not game.reveal(0)
    assert game.snapshot() == before


def test_pause_is_irreversible_for_eligibility():
    game = Game(rng=FixedBugs())
    assert not game.pause() and game.eligible
    game.reveal(0)
    assert game.pause() and game.state == State.PAUSED
    assert not game.reveal(70) and not game.toggle_flag(70)
    assert game.resume() and not game.eligible
    assert not game.resume()


@pytest.mark.parametrize("state", ["ready", "running", "paused", "won", "lost"])
def test_restore_valid_states_disqualifies_and_recounts(state):
    game = Game(rng=FixedBugs())
    if state != "ready":
        game.reveal(0)
    if state == "paused":
        game.pause()
    elif state == "won":
        game = won_game()
    elif state == "lost":
        game.reveal(80)
    restored = Game.restore(game.snapshot())
    assert restored.bugs == game.bugs
    assert restored.revealed == game.revealed
    assert restored.counts == game.counts
    assert not restored.eligible
    assert restored.state == (State.PAUSED if state == "running" else game.state)


@pytest.mark.parametrize("field,value", [
    ("bugs", [0] * 10), ("flags", [1000]), ("flags", [True]),
    ("revealed", [80]), ("first", 80), ("state", "won"),
    ("run_id", "bad"), ("exploded", 80),
])
def test_restore_rejects_inconsistent_snapshots(field, value):
    game = Game(rng=FixedBugs())
    game.reveal(0)
    data = game.snapshot()
    data[field] = value
    with pytest.raises(ValueError):
        Game.restore(data)


@pytest.mark.parametrize("cell", [-1, 81, True, 0.5, None])
def test_invalid_coordinates_are_rejected(cell):
    with pytest.raises(ValueError):
        Game().reveal(cell)


def test_seeded_generators_are_independent():
    first, second = Game(rng=Random(11)), Game(rng=Random(11))
    first.reveal(40)
    second.reveal(40)
    assert first.bugs == second.bugs


def test_clock_counts_intervals_not_callbacks():
    now = [0]
    clock = GameClock(lambda: now[0])
    clock.start()
    now[0] = 2_500_000_000
    assert clock.elapsed_ns() == 2_500_000_000
    clock.start()  # Repeated start cannot erase elapsed time.
    clock.stop()
    clock.stop()   # Repeated stop cannot double count.
    now[0] = 90_000_000_000
    assert clock.elapsed_ns() == 2_500_000_000
    clock.start()
    now[0] += 500_000_000
    assert clock.elapsed_ns() == 3_000_000_000
    assert format_time(clock.elapsed_ns()) == "00:03.000"
```

### Reference: `tests/test_bug_sweeper_ui.py`

**File: `tests/test_bug_sweeper_ui.py`**

<!-- source-file:tests/test_bug_sweeper_ui.py -->
```python
"""Offscreen Qt tests with a small editor host and disposable INI settings."""
import json
from random import Random

import pytest
from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import QApplication, QDockWidget, QLabel, QLineEdit, QMainWindow, QMessageBox

from cozy.bug_sweeper.controller import BugSweeperController
from cozy.bug_sweeper.graphics import game_icon
from cozy.bug_sweeper.model import Game, State
from cozy.bug_sweeper.storage import GameStore, SETTINGS_KEY
from cozy.bug_sweeper.timing import GameClock


class Host(QMainWindow):
    """Supply only the real MainWindow methods the controller uses."""

    def __init__(self, path):
        super().__init__()
        self.settings = QSettings(str(path), QSettings.IniFormat)
        self.editor = QLineEdit(self)
        self.setCentralWidget(self.editor)
        self.resize(1100, 800)

    def current_editor(self):
        return self.editor

    def _active_theme_path(self):
        return "theme-not-present-in-test.json"


@pytest.fixture
def host(qtbot, tmp_path):
    window = Host(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    window.editor.setFocus()
    QApplication.processEvents()
    yield window


@pytest.fixture
def game_ui(host):
    now = [0]
    controller = BugSweeperController(host, now=lambda: now[0])
    controller.game.rng = Random(23)
    controller.show_game()
    QApplication.processEvents()
    yield controller, now
    controller.shutdown()


def start(controller):
    """Start a seeded board and assert the fixture did not immediately win."""
    controller.reveal(0)
    assert controller.game.state == State.RUNNING


def win_through_controller(controller):
    """Reveal only safe cells through the real action path."""
    if controller.game.state == State.READY:
        start(controller)
    for cell in range(controller.game.size):
        if cell not in controller.game.bugs and cell not in controller.game.flags:
            controller.reveal(cell)
    assert controller.game.state == State.WON


def test_menu_has_requested_highscore_entries(game_ui):
    controller, _ = game_ui
    assert controller.menu.title() == "MiniGames"
    submenu = controller.menu.actions()[0].menu()
    assert submenu.title() == "BugSweeper"
    titles = [action.text() for action in submenu.actions()]
    for title in ("Beginner", "Intermediate", "Expert"):
        assert f"Highscore: {title}" in titles


def test_first_flag_does_not_start_timer_and_f_key_is_local(game_ui, qtbot, host):
    controller, _ = game_ui
    board = controller.panel.board
    board.setCurrentIndex(controller.panel.table.index(0, 0))
    qtbot.keyClick(board, Qt.Key_F)
    assert controller.game.flags == {0}
    assert controller.game.state == State.READY and not controller.timer.isActive()
    qtbot.keyClick(board, Qt.Key_F)
    qtbot.keyClick(board, Qt.Key_Space)
    assert controller.game.state == State.RUNNING and controller.timer.isActive()
    before = controller.game.flags.copy()
    host.editor.setFocus()
    qtbot.keyClicks(host.editor, "f")
    assert host.editor.text() == "f" and controller.game.flags == before
    assert controller.game.eligible  # Typing in the editor is not a pause.


def test_mouse_flag_and_double_click_do_not_chord(game_ui, qtbot):
    controller, _ = game_ui
    board = controller.panel.board
    point = board.visualRect(controller.panel.table.index(0, 0)).center()
    qtbot.mouseClick(board.viewport(), Qt.RightButton, pos=point)
    assert controller.game.flags == {0}
    qtbot.mouseClick(board.viewport(), Qt.RightButton, pos=point)
    qtbot.mouseClick(board.viewport(), Qt.LeftButton, pos=point)
    before = controller.game.snapshot()
    qtbot.mouseDClick(board.viewport(), Qt.LeftButton, pos=point)
    assert controller.game.snapshot() == before


def test_hide_stops_clock_timer_and_disqualifies(game_ui, host):
    controller, now = game_ui
    start(controller)
    now[0] = 2_000_000_000
    controller.hide_game()
    assert controller.game.state == State.PAUSED
    assert not controller.game.eligible and not controller.timer.isActive()
    assert QApplication.focusWidget() is host.editor
    now[0] = 100_000_000_000
    assert controller.clock.elapsed_ns() == 2_000_000_000
    controller.show_game()
    assert controller.game.state == State.RUNNING and controller.timer.isActive()
    assert controller.panel.board.hasFocus()
    now[0] += 1_000_000_000
    assert controller.clock.elapsed_ns() == 3_000_000_000
    assert not controller.game.eligible


def test_timer_tick_does_not_refresh_cells_or_save(game_ui, monkeypatch):
    controller, now = game_ui
    start(controller)
    changes = []
    controller.panel.table.dataChanged.connect(lambda *args: changes.append(args))
    monkeypatch.setattr(controller.store, "save", lambda *args: pytest.fail("Display tick wrote settings"))
    now[0] = 1_234_000_000
    controller._display_time()
    assert controller.panel.elapsed.text() == "00:01.234"
    assert not changes
    monkeypatch.undo()


def test_titlebar_close_preserves_game_and_returns_focus(game_ui, host):
    controller, _ = game_ui
    start(controller)
    before = controller.game.bugs.copy()
    controller.dock.close()
    assert controller.game.bugs == before
    assert controller.game.state == State.PAUSED
    assert not controller.timer.isActive()
    assert QApplication.focusWidget() is host.editor


def test_tabified_dock_cover_pauses_game(game_ui, host, qtbot):
    controller, _ = game_ui
    start(controller)
    other = QDockWidget("Other", host)
    other.setWidget(QLabel("Other tool"))
    host.addDockWidget(Qt.BottomDockWidgetArea, other)
    host.tabifyDockWidget(controller.dock, other)
    other.show()
    other.raise_()
    qtbot.waitUntil(lambda: controller.game.state == State.PAUSED)
    assert not controller.timer.isActive()
    controller.show_game()
    qtbot.waitUntil(lambda: controller.game.state == State.RUNNING)


def test_restart_and_difficulty_change_reset_dimensions(game_ui, monkeypatch):
    controller, _ = game_ui
    start(controller)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    controller.new_game(difficulty="expert")
    assert controller.panel.table.rowCount() == 16
    assert controller.panel.table.columnCount() == 30
    assert controller.game.state == State.READY and controller.game.eligible
    assert controller.clock.elapsed_ns() == 0 and not controller.timer.isActive()
    assert controller.panel.board.currentIndex().isValid()


def test_cancelled_difficulty_change_preserves_board(game_ui, monkeypatch):
    controller, _ = game_ui
    start(controller)
    previous = controller.game
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    controller.panel.difficulty.setCurrentIndex(2)
    assert controller.game is previous
    assert controller.panel.difficulty.currentData() == "beginner"


def test_uninterrupted_win_records_once(game_ui):
    controller, now = game_ui
    start(controller)
    now[0] = 5_000_000_000
    win_through_controller(controller)
    assert controller.store.records["beginner"] == [{"run_id": controller.game.run_id, "elapsed_ns": 5_000_000_000}]
    assert not controller.timer.isActive()
    controller.reveal(0)
    assert len(controller.store.records["beginner"]) == 1


def test_paused_win_is_not_recorded(game_ui):
    controller, _ = game_ui
    start(controller)
    controller.hide_game()
    controller.show_game()
    win_through_controller(controller)
    assert not controller.store.records["beginner"]


def test_shutdown_restore_preserves_board_and_disqualifies(game_ui, host):
    controller, now = game_ui
    start(controller)
    now[0] = 9_000_000_000
    controller.shutdown()
    controller.shutdown()
    restored, elapsed = GameStore(host.settings).load()
    assert restored.bugs == controller.game.bugs and restored.revealed == controller.game.revealed
    assert restored.state == State.PAUSED and not restored.eligible
    assert elapsed == 9_000_000_000 and not controller.timer.isActive()


def test_restore_and_finish_cannot_earn_record(host):
    first = BugSweeperController(host, now=lambda: 0)
    first.show_game()
    first.game.rng = Random(23)
    start(first)
    first.shutdown()
    first.dock.hide()
    second = BugSweeperController(host, now=lambda: 3_000_000_000)
    second.show_game()
    win_through_controller(second)
    assert not second.store.records["beginner"]
    second.shutdown()


def test_top_three_order_deduplication_and_settings_roundtrip(host):
    store = GameStore(host.settings)
    last = None
    for duration in (40, 20, 30, 10):
        game = Game(rng=Random(23))
        game.reveal(0)
        for cell in range(game.size):
            if cell not in game.bugs:
                game.reveal(cell)
        assert game.state == State.WON
        store.record_win(game, duration)
        store.record_win(game, duration)
        last = game
    assert [row["elapsed_ns"] for row in store.records["beginner"]] == [10, 20, 30]
    store.save(last, 10)
    reloaded = GameStore(host.settings)
    reloaded.load()
    assert reloaded.records == store.records
    assert reloaded.records["expert"] == []


@pytest.mark.parametrize("raw", ["not-json", "[]", '{"version":99}', '{"version":1,"records":{},"session":{}}'])
def test_bad_save_recovers_without_exception(host, raw):
    host.settings.setValue(SETTINGS_KEY, raw)
    store = GameStore(host.settings)
    game, elapsed = store.load()
    assert game.state == State.READY and elapsed == 0
    assert store.message


def test_theme_updates_generated_icons(game_ui, tmp_path):
    controller, _ = game_ui
    theme = tmp_path / "light.json"
    theme.write_text(json.dumps({"theme": {"editor": {"paper-color": "#ffffff"}}}))
    controller.apply_theme(theme)
    assert controller.panel.table.colors["paper"] == "#ffffff"
    assert controller.panel.table.colors["text"] == "#20242b"
    assert not game_icon("bug", "#20242b").isNull()
    assert not game_icon("flag", "#20242b").isNull()
    assert game_icon("bug", "#20242b") is game_icon("bug", "#20242b")


def test_closed_editor_focus_falls_back_to_current_editor(game_ui, host):
    controller, _ = game_ui
    old = host.editor
    old.deleteLater()
    replacement = QLineEdit(host)
    host.editor = replacement
    host.setCentralWidget(replacement)
    QApplication.sendPostedEvents()
    controller.hide_game()
    assert QApplication.focusWidget() is replacement
```

## 7.3 Complete small examples and exercise solutions

These files are optional learning material; the editor does not import them. Run them from the repository root using the commands in their lessons.

### Reference: `lessons/bug_sweeper_state.py`

**File: `lessons/bug_sweeper_state.py`**

<!-- source-file:lessons/bug_sweeper_state.py -->
```python
"""A tiny state transition example; this is not the full game."""
from enum import Enum


class State(Enum):
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"


state = State.READY
eligible = True
# First successful reveal: time may now start.
if state == State.READY:
    state = State.RUNNING
# Dock became hidden: preserve progress but disqualify this run.
if state == State.RUNNING:
    state = State.PAUSED
    eligible = False
# Dock becomes visible: continue; do not make eligible True again.
if state == State.PAUSED:
    state = State.RUNNING
assert state == State.RUNNING and not eligible
print(state.value, eligible)
```

### Reference: `lessons/bug_sweeper_grid.py`

**File: `lessons/bug_sweeper_grid.py`**

<!-- source-file:lessons/bug_sweeper_grid.py -->
```python
"""Small executable grid/randomness/flood-fill demonstration, independent of Qt."""
from collections import deque
from random import Random


def neighbors(cell, rows, columns):
    row, column = divmod(cell, columns)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            nr, nc = row + dr, column + dc
            if (dr or dc) and 0 <= nr < rows and 0 <= nc < columns:
                yield nr * columns + nc


def expand(first, bugs, rows, columns):
    pending, queued, revealed = deque([first]), {first}, set()
    while pending:
        cell = pending.popleft()
        if cell in bugs:
            continue
        revealed.add(cell)
        surrounding = tuple(neighbors(cell, rows, columns))
        count = sum(item in bugs for item in surrounding)
        if count == 0:
            for item in surrounding:
                if item not in queued:
                    queued.add(item)
                    pending.append(item)
    return revealed


rows, columns, first = 5, 5, 12
protected = {first, *neighbors(first, rows, columns)}
candidates = [cell for cell in range(rows * columns) if cell not in protected]
bugs = set(Random(7).sample(candidates, 3))
revealed = expand(first, bugs, rows, columns)
assert not bugs & protected
assert first in revealed and not bugs & revealed
print("Protected:", sorted(protected))
print("Bug count:", len(bugs))
print("First cell revealed:", first in revealed)
```

### Reference: `lessons/bug_sweeper_clock.py`

**File: `lessons/bug_sweeper_clock.py`**

<!-- source-file:lessons/bug_sweeper_clock.py -->
```python
"""A fake clock shows why missed display ticks must not change elapsed time."""
now_ns = 0
started_ns = now_ns
now_ns = 2_500_000_000  # GUI could have been busy for the entire interval.
accumulated_ns = now_ns - started_ns
# Stop/pause: no new interval is active.
now_ns = 90_000_000_000
assert accumulated_ns == 2_500_000_000
# Resume by taking a NEW origin, not by adding the long hidden interval.
started_ns = now_ns
now_ns += 500_000_000
elapsed_ns = accumulated_ns + now_ns - started_ns
assert elapsed_ns == 3_000_000_000
print("Active seconds:", elapsed_ns / 1_000_000_000)
```

### Reference: `lessons/bug_sweeper_signal.py`

**File: `lessons/bug_sweeper_signal.py`**

<!-- source-file:lessons/bug_sweeper_signal.py -->
```python
"""Small signal/handler/visibility example; run with --smoke for a short check."""
import sys
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

app = QApplication(sys.argv)
window = QWidget()
label = QLabel("The small example is visible.", window)
button = QPushButton("Hide or show the label", window)
layout = QVBoxLayout(window)
layout.addWidget(button)
layout.addWidget(label)


def toggle_label():
    """Our handler: translate a click into the widget's visibility setter."""
    label.setVisible(not label.isVisible())


button.clicked.connect(toggle_label)
window.show()
if "--smoke" in sys.argv:
    button.click()
    assert label.isHidden()
    QTimer.singleShot(0, app.quit)
raise SystemExit(app.exec_())
```

### Reference: `lessons/bug_sweeper_exercise_beginner.py`

**File: `lessons/bug_sweeper_exercise_beginner.py`**

<!-- source-file:lessons/bug_sweeper_exercise_beginner.py -->
```python
"""Runnable solution: protected cells on a small rectangular board."""


def protected_cells(rows, columns, first):
    """Return the selected cell and valid neighbors as row-major IDs."""
    if rows <= 0 or columns <= 0 or not 0 <= first < rows * columns:
        raise ValueError("Invalid board or first cell")
    row, column = divmod(first, columns)
    protected = set()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            nr, nc = row + dr, column + dc
            if 0 <= nr < rows and 0 <= nc < columns:
                protected.add(nr * columns + nc)
    return protected


def main():
    """Check corner, edge and interior protection without randomness."""
    assert protected_cells(4, 5, 0) == {0, 1, 5, 6}
    assert protected_cells(4, 5, 4) == {3, 4, 8, 9}
    assert protected_cells(4, 5, 7) == {1, 2, 3, 6, 7, 8, 11, 12, 13}
    print("Corner, edge and interior protection passed.")


if __name__ == "__main__":
    main()
```

### Reference: `lessons/bug_sweeper_exercise_intermediate.py`

**File: `lessons/bug_sweeper_exercise_intermediate.py`**

<!-- source-file:lessons/bug_sweeper_exercise_intermediate.py -->
```python
"""Runnable solution: prove that flags block first reveal and flood fill."""
from cozy.bug_sweeper.model import Game, State


class FixedBugs:
    """Provide a legal prescribed Beginner layout for openings 0 and 1."""

    def sample(self, population, k):
        positions = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(positions) == k and set(positions).issubset(population)
        return positions


def main():
    """Exercise public actions rather than modifying the model's sets."""
    game = Game(rng=FixedBugs())
    assert game.toggle_flag(0)
    assert not game.reveal(0)
    assert game.state == State.READY and not game.bugs
    assert game.reveal(1)
    assert 0 not in game.revealed and 1 in game.revealed
    assert game.toggle_flag(0)
    assert game.reveal(0)
    assert 0 in game.revealed
    assert game.counts[0] == 0
    print("A flag blocks reveal and expansion; removing it permits reveal.")


if __name__ == "__main__":
    main()
```

### Reference: `lessons/bug_sweeper_exercise_challenge.py`

**File: `lessons/bug_sweeper_exercise_challenge.py`**

<!-- source-file:lessons/bug_sweeper_exercise_challenge.py -->
```python
"""Runnable solution: active time and record eligibility are separate facts."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PyQt5.QtCore import QSettings

from cozy.bug_sweeper.model import Game, State
from cozy.bug_sweeper.storage import GameStore
from cozy.bug_sweeper.timing import GameClock


class FixedBugs:
    """Keep the board identical between the two runs being compared."""

    def sample(self, population, k):
        positions = [20, 22, 24, 38, 40, 42, 56, 58, 60, 80]
        assert len(positions) == k and set(positions).issubset(population)
        return positions


def finish(game):
    """Finish through public reveals, simulating a player who knows safe cells."""
    for cell in range(game.size):
        if cell not in game.bugs:
            game.reveal(cell)
    assert game.state == State.WON


def main():
    """Verify pause timing, disqualification and one persisted eligible win."""
    with TemporaryDirectory() as directory:
        settings = QSettings(str(Path(directory) / "exercise.ini"), QSettings.IniFormat)
        store = GameStore(settings)
        now = [0]
        clock = GameClock(now=lambda: now[0])
        paused = Game(rng=FixedBugs())
        clock.start()
        paused.reveal(0)
        now[0] = 2_000_000_000
        clock.stop()
        paused.pause()
        now[0] = 102_000_000_000  # 100 seconds hidden must not count.
        paused.resume()
        clock.start()
        now[0] = 103_000_000_000
        finish(paused)
        clock.stop()
        assert clock.elapsed_ns() == 3_000_000_000
        assert not store.record_win(paused, clock.elapsed_ns())
        assert store.records["beginner"] == []

        fresh = Game(rng=FixedBugs())
        fresh.reveal(0)
        finish(fresh)
        assert store.record_win(fresh, 4_000_000_000)
        assert store.save(fresh, 4_000_000_000)
        loaded = GameStore(settings)
        restored, duration = loaded.load()
        assert duration == 4_000_000_000
        assert restored.state == State.WON and not restored.eligible
        assert len(loaded.records["beginner"]) == 1
        assert loaded.records["beginner"][0]["elapsed_ns"] == 4_000_000_000
        print("3 active seconds after a pause do not beat an uninterrupted 4-second win.")


if __name__ == "__main__":
    main()
```

## 7.4 All MainWindow integration connections

### 7.4.1 Import the controller

**main.py, module imports, immediately after CatController.** Apply this combined AFTER block only once. The original source and writing walkthrough are in Section 5.9.1.

```python
from con_term.terminal_widget import TerminalWidget
from cozy.cat_controller import CatController
from cozy.bug_sweeper.controller import BugSweeperController
from git_implementation.git_service import GitService
```

### 7.4.2 Create the owned controller

**main.py, MainWindow.__init__, after self._install_problems().** Apply this combined AFTER block only once. The original source and writing walkthrough are in Section 5.9.2.

```python
        self._install_references()
        self._install_problems()
        self.bug_sweeper = BugSweeperController(self)
        self.providers = ProviderBridge(self)
```

### 7.4.3 Forward later theme changes

**main.py, MainWindow._apply_settings, after the Git History theme update and before the editor loop.** Apply this combined AFTER block only once. The original source and writing walkthrough are in Section 5.9.3.

```python
        # The dock is created after startup settings; later changes retheme it.
        if hasattr(self, "git_graph"):
            self._apply_git_history_theme(self._theme_path(settings.get("theme")))

        if hasattr(self, "bug_sweeper"):
            self.bug_sweeper.apply_theme(self._theme_path(settings.get("theme")))

        for editor in self.tab_view.all_editors():
            self._apply_editor_settings(editor, settings)
```

### 7.4.4 Stop the game at accepted shutdown

**main.py, MainWindow.closeEvent, after the unsaved-file prompt block and before editor disposal.** Apply this combined AFTER block only once. The original source and writing walkthrough are in Section 5.9.4.

```python
            self._close_prompts_complete = True
            self.save_session()

        self.bug_sweeper.shutdown()

        for editor in list(self.tab_view.all_editors()):
            self.tab_view.remove_editor(editor)
            self._dispose_editor(editor)
```

The implementation boundary is now complete: MainWindow owns one controller; the controller connects menu, dock, inputs, model, clock, store, theme and shutdown; the table exposes only visible game information. Use the Section 6 verification matrix when applying it to your checkout and executable.
