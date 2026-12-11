# MyCodeEditor: compact, responsive rich completion

**Learning and implementation chapter — source baseline: `main`, commit `0972546b247e2a24babfa9b603050977fc11e210`.**

Repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor/tree/0972546b247e2a24babfa9b603050977fc11e210). The remote `main` ref was fetched and checked for this guide on 30 November 2026.

This chapter implements your requested behavior: suggestions after the first identifier character, compact rows, continued typing without closing a compatible list, automatic documentation after a brief selection delay, your own theme and syntax colors, and placement that reserves the entire current cursor row. It retains Jedi and your existing editor integration.

**Status:** the reference implementation was applied to an isolated checkout and tested. It has not been installed in your Windows working copy, committed, or pushed. This is one complete guide; the full source and every integration edit are in Section 7. Sections 1–6 help you write the implementation yourself first.

**Important performance boundary:** this improves triggering and the reuse of suggestions that are already available. It does not make a cold Jedi lookup instantaneous. A fresh lookup on your large `main.py` still took seconds in the test environment. The existing QThread/shared-parser-lock architecture can still stall the GUI through Python execution and related work. Do not read “responsive cached filtering” as a guarantee of PyCharm-equivalent analysis latency. Section 6 includes a reproducible timing tool and the actual results.

## 1. Understanding the problem

### Lesson 1.1 — distinguish four different delays

Consider typing `s` inside a Python method. A suggestion can appear only after all of the following have happened:

1. The trigger policy allows a request.
2. The controller's quiet-period timer fires.
3. Jedi produces suitable candidates for the actual scope and interpreter.
4. The GUI displays the result if the text, caret and environment still match.

In your baseline, step 1 rejects a one-character identifier. `code_intelligence/completion_data.py::should_complete()` requires a matched identifier of length at least two, or a final dot. That explains why `s` cannot show automatic suggestions. The code **does allow `se`**; it does not literally require a finished variable or function. If `se` still seems to do nothing, request timing, context or analysis latency is another part of the explanation.

The second issue is `CompletionController.changed()`. Both `textChanged` and `cursorPositionChanged` call it. It dismisses the popup, invalidates all requests, and restarts a 180 ms timer. A user typing continuously can keep postponing analysis. Even when a useful list was visible, it vanishes as soon as the next character arrives.

The third issue is presentation. `CompletionDelegate.ROW_HEIGHT` is 46 and each row has two lines. `CompletionPopup` combines list and documentation in one 820 × 330 window. `ParameterPopup` uses 620 × 170 even for a tiny signature. The result is much larger than the compact list in your PyCharm screenshot.

The fourth issue is placement. The controller adds an assumed 24 pixels to the caret position. `place_popup()` then clamps the window to the screen. Font size, zoom, wrapping and available screen space can invalidate those assumptions. Clamping a tall window into the screen is not the same as proving it does not cover the line you are editing.

### Lesson 1.2 — the behavior we will implement

| Situation | Intended behavior |
|---|---|
| Type `s` in Python code | Schedule completion after a short 70 ms quiet period; actual appearance also depends on analysis time. |
| Type more letters with a compatible list open | Filter cached suggestions on the next GUI event-loop turn, without another document-wide text copy. Also schedule a fresh analysis. |
| Backspace within the original cached prefix range | Restore candidates from the original result set when possible. |
| Backspace beyond the prefix for which Jedi searched | Discard the cache and request a broader result. |
| Type `.` after a name | Discard the old name cache and request members for the new expression. |
| Highlight a suggestion | After 220 ms of stable selection, show its cached or newly fetched documentation when safe space exists. |
| Move rapidly through suggestions | Do not open documentation for every intermediate selection. |
| Accept a cached suggestion | Validate the current prefix/environment, capture current text, and replace the correct UTF-8 span in one undo action. |
| No room beside the list | Keep optional documentation hidden. |
| Screen edge, large font, editor resize, zoom | Shrink/scroll or hide, rather than covering the current row; resize and zoom dismiss old geometry. |
| Theme change | Restyle all windows, use lexer colors for signature tokens, and dismiss geometry calculated with the old font. |

These are implementation choices for this chapter, not claims about undisclosed PyCharm internals. The delay values are named in the controller and explained below so you can tune them after measurement.

“Available functions” means candidates Jedi can infer at that location, including locals, members, imports and builtins as appropriate. It does not mean every function in every file. Dynamic runtime members, unresolved imports or a wrong interpreter can still limit the result set.

This chapter does not change your editor's source syntax palette, add fuzzy matching, insert parentheses automatically, auto-import symbols, or replace Jedi with Basedpyright. Accepting a suggestion preserves the existing insertion behavior.

### Lesson 1.3 — one integration issue found during verification

A later focused test run exposed `RuntimeError: wrapped C/C++ object of type DocumentationPopup has been deleted` inside the **existing right-click documentation popup's** event filter. That popup installs an application-wide event filter; `PythonEditor.shutdown()` only dismissed it. The guide adds a small `shutdown()` boundary that removes that filter before dismissal and calls it from editor shutdown. The full suite passed after this change, and a dedicated regression verifies that shutdown stops those callbacks.

This is separate from the new completion documentation pane. Keeping their responsibilities distinct prevents you from accidentally replacing the right-click documentation feature while updating completion.

## 2. Learn the concepts

### Lesson 2.1 — debounce, cancellation and visibility are different decisions

A **debounce timer** waits for a quiet interval. If another event occurs first, the interval starts again. This is useful for expensive analysis but should not control everything a user sees.

Illustrative example — not repository installation code:

```python
from PyQt5.QtCore import QTimer

analysis_timer = QTimer()
analysis_timer.setSingleShot(True)
analysis_timer.setInterval(70)
```

`QTimer()` creates a Qt timer. `setSingleShot(True)` means one timeout per start. `setInterval(70)` expresses milliseconds. Calling `start()` again restarts its deadline. In production the timer has a QObject parent so ownership follows the editor/controller.

A second timer with interval zero does something different: it asks Qt to run a callback on a later event-loop turn. It is not a busy loop and does not mean zero elapsed time. Here it lets Scintilla finish changing the text and caret before we inspect both. Two related signals can therefore lead to one UI refresh.

Do not put `sleep()` into either callback. Qt must continue processing paint, keyboard and timer events. Do not remove stale-result checking merely because a timer is shorter.

We keep three timers:

| Timer | Role | What it deliberately does not do |
|---|---|---|
| `refresh_timer`, 0 ms | Coalesce notifications and filter cached rows using only the current line | Run Jedi or copy the entire file |
| `timer`, 70 ms | Capture one source snapshot and request fresh analysis | Promise an answer within 70 ms |
| `detail_timer`, 220 ms | Wait for stable selection and request a bounded detail batch | Resolve documentation for every candidate |

An alternative is rerunning Jedi for every key. That is simpler to reason about superficially, but recreates the original waiting and flicker. Another alternative is showing old rows without validation. That is fast but can insert a candidate into the wrong expression. We need both responsiveness and a validity rule.

### Lesson 2.2 — request validity versus cache validity

A request snapshot represents **exact** text and caret state. Its token, path, workspace root, interpreter and caret must match before fresh results are applied.

A prefix cache represents a more limited promise: “These candidates were valid for this scope, and the only actual edits since then stayed inside this identifier prefix.” It can help the UI immediately, even though the original request snapshot is no longer current.

Illustrative transformation:

```python
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Candidate:
    name: str
    prefix_length: int

old = Candidate("print", 1)
new = replace(old, prefix_length=3)
assert old.prefix_length == 1
assert new.prefix_length == 3
```

`frozen=True` makes accidental field mutation an error. `replace()` constructs a new record with specified fields changed. The original record is still available for backspacing. In your repository we reuse the existing frozen `Suggestion`; we do not introduce a second candidate type.

Why update `prefix_length`? If the candidate was found for `p`, it originally replaces one character. After the user types `ri`, acceptance must replace three characters. Using the old length could produce `prprint`. Keeping the visible text correct is insufficient; insertion coordinates must be rebased too.

The new `PrefixSession` retains original rows and filters them for each compatible prefix. It never filters the already-filtered subset permanently. Otherwise, once `property` disappeared after `pri`, backspacing to `p` could not restore it.

A cache obtained for `pri` cannot safely serve `p`: it never contained all names starting with `p`. The cache is therefore invalidated when deletion goes below its original prefix length. This is conservative and intentional.

### Lesson 2.3 — observe edits rather than guessing from the final text length

Two documents can have equal lengths and completely different contents. Checking only `len(text)` cannot prove cache safety.

Scintilla's `SCN_MODIFIED` notification tells us the **byte position**, byte length and type of an actual edit. We track an interval `[start, end]` for the currently typed prefix.

| Modification | Cache decision |
|---|---|
| Insert at a position inside the tracked prefix, including its end | Extend `end`; validate the resulting prefix after the caret settles. |
| Delete a span wholly within the tracked prefix | Shrink `end`; reject if it passes the original prefix boundary. |
| Insert/delete anywhere else | Permanently invalidate this session. |
| Styling or “before modification” notification | Ignore; no text has changed yet. |

The notification's modification type is a bit mask. `modification & e.SC_MOD_INSERTTEXT` tests whether its insert-text flag is present. `&` is bitwise AND, not the Boolean operator `and`. Scintilla may combine multiple flags in one notification.

The controller's `_modified()` receives more arguments than it needs. `*unused` collects the remaining positional arguments without inventing meanings for them. This is a deliberate use of Python's variadic argument syntax.

After actual editing finishes, `PrefixSession.filtered()` reads just the caret's line, slices the tracked byte interval, decodes it and validates it as an identifier. A dot, space, newline or invalid prefix ends the session. The environment tuple must also match. We do not assume that the same text implies the same interpreter.

### Lesson 2.4 — Unicode coordinates are part of correctness

Your editor's Scintilla positions count UTF-8 **bytes**. Python string slices count Unicode code points. Jedi's line is one-based and its column is zero-based in characters.

Illustrative example:

```python
prefix = "öff"
assert len(prefix) == 3
assert len(prefix.encode("utf-8")) == 4
```

The first letter occupies two UTF-8 bytes. Replacing “three characters” by subtracting three bytes would start at the wrong position.

`PrefixSession.start` and `end` therefore remain byte coordinates. `Suggestion.prefix_length` remains a character count. The existing `replacement_range()` converts deliberately between them and also removes any identifier tail to the right of the caret. We keep it unchanged.

For example, `obj.setVi|sible` should become `obj.setVisible`, not `obj.setVisiblesible`. Acceptance still uses Scintilla's target-replacement messages inside `beginUndoAction()` / `endUndoAction()` so a single Undo reverses the accepted completion.

For a cached preview, `accept()` captures a fresh immutable snapshot only after confirming that the session still fits. This full text copy happens once at acceptance, not on every preview keystroke.

### Lesson 2.5 — selection identity is not a row number

A row number describes a position in one list. It does not identify a symbol across refreshed lists.

Suppose row 0 is `print` and row 1 is `property`. A refreshed list may put `property` first. Keeping row 1 selected would silently select a different symbol. The popup remembers `(name, insertion, kind)` and searches for that identity in the new rows. If it no longer exists, it selects the first result.

There is a second identity: `Suggestion.ordinal`. The worker uses that number to find an item in the result of the same Jedi completion request. It is not globally stable. Details indexed by ordinal can be retained while filtering the **same** original result. A new Jedi result clears them, even when the visible names look similar.

This avoids displaying one function's docstring next to another function with the same row number. The existing worker's plain-record boundary remains intact: Jedi objects never cross to GUI widgets.

`QAbstractListModel.beginResetModel()` / `endResetModel()` announce a coherent replacement to Qt. The popup briefly blocks selection-model signals during that replacement, restores the symbol selection, then restores scroll position and ensures the selection is visible. Do not block the editor's document signals for this UI operation.

### Lesson 2.6 — fast list first, selected documentation later

The list only needs cheap data: name, insertion text, symbol kind and replacement prefix. Signatures and docstrings require additional work. Your worker already separates these jobs, and we retain it.

The new interaction is:

1. Current results arrive; show compact names immediately.
2. Start the selection-delay timer.
3. When selection stays stable, show cached documentation if available.
4. Ask the worker for selected documentation and a bounded batch of visible-row signatures.
5. Apply details only if their snapshot still matches.

The worker's maximum batch remains eight. `wanted_rows()` now inspects the visible row interval instead of walking every candidate just to discover which rows are onscreen.

`_docs_ready` records whether the selection delay has elapsed. A detail response already in flight must not bypass that delay after the user selects something else. A later response can fill the model cache while the documentation window stays hidden.

The reference keeps the existing conservative signature-help display: a colored complete signature and a bold “Current argument” line. It does **not** claim exact inline semantic coloring or active-parameter highlighting identical to PyCharm. It preserves overloads, defaults, annotations and `*args` / `**kwargs` without trying to split signature strings at commas, which can occur inside defaults and annotations.

### Lesson 2.7 — geometry is a constraint, not an offset

Define a rectangle representing the current physical cursor row in global Qt coordinates. The controller uses:

- `SCI_GETCURRENTPOS` for the byte caret.
- `SCI_LINEFROMPOSITION` for the logical line.
- `SCI_POINTXFROMPOSITION` / `SCI_POINTYFROMPOSITION` for the caret's viewport position.
- `SCI_TEXTHEIGHT` for its current row height.
- `editor.viewport().mapToGlobal()` to translate viewport coordinates to the screen.

Using the outer editor frame as the coordinate origin can introduce an offset. Using a hard-coded line height breaks with font/zoom changes.

Illustrative geometry rule:

```python
from PyQt5.QtCore import QRect

cursor_row = QRect(0, 300, 1200, 24)
popup = QRect(400, 328, 500, 200)
assert not popup.intersects(cursor_row)
```

The rectangle covers the full visible line width. Our layout helper additionally treats its vertical span as reserved across the screen. A pane to the side is not allowed to use that row either.

`safe_popup_rect()` builds two allowed bands: above and below the row, separated by four pixels. It prefers below if the requested height fits; otherwise it chooses the larger band and shrinks. If neither band is usable, it returns `None`. `None` explicitly means hide, not “use an arbitrary default position.”

`QRect.right()` and `bottom()` are inclusive. A width of 100 beginning at x=0 ends at x=99. That is why the calculations contain `+1` and `-1`. Do not remove them as cosmetic cleanup.

The documentation helper tries right, then left of the list. It needs at least 220 pixels in width and does not intersect the list or cursor row. When it cannot fit, completion remains usable without optional docs. Large content scrolls inside a bounded browser.

Negative monitor coordinates are valid. A monitor to the left of the primary screen might start at x=-1920. Never clamp all x values to zero. Work with `QScreen.availableGeometry()`.

### Lesson 2.8 — theme integration and safe signature rendering

Your lexer already owns default paper/text and style colors such as `KEYWORD`, `STRING`, `NUMBERS`, `FUNCTION_DEF`, `CLASSES` and `PARAMETERS`. The presentation reads those values. It does not introduce a second hard-coded editor palette.

The popup's selection colors come from the editor's Qt palette. Signature token colors come from the lexer. The small symbol badges use the current foreground. These choices keep the editor's visual identity; they do not copy PyCharm's exact colors or assets.

A palette alone may lose to application style-sheet rules. The old parameter popup also failed to theme the outer frame. The new code applies matching styles to the frame, list and browser surfaces, including parameter hints. That prevents an inherited generic white `QTextBrowser` background from dominating the result.

Rendering a signature into rich text requires escaping source:

```python
from html import escape

example = 'send(message="<hello>")'
assert '&lt;hello&gt;' in escape(example)
```

Without escaping, source text can become markup. `signature_markup()` tokenizes only the short signature, escapes every token/gap, and wraps tokens in colored spans. It never executes the signature. It is lexical presentation, not another semantic engine. Some parameter names, annotations and aliases cannot be distinguished perfectly from syntax alone; the guide does not claim that they can.

Truncated or incomplete signatures can make `tokenize` reject the input. The fallback is escaped plain text. Losing optional color is preferable to losing the completion list. Documentation prose is also escaped and wrapped; long text is scrollable.

### Lesson 2.9 — ownership and shutdown are part of UI design

The editor owns its completion controller and top-level popup widgets. The controller retains the existing worker. `PythonEditor._analysis_workers()` already includes that worker and waits asynchronously for it to finish during shutdown.

Do not call `QThread.terminate()` to make tab closure seem faster. Jedi may be inside parser state protected by the shared lock. Existing cooperative invalidation prevents obsolete results from being applied; the worker is allowed to finish safely.

The new docs pane is a separate window but follows the list's lifecycle. Hiding the list hides docs too. Event filtering recognizes mouse interaction inside either pane, so scrolling documentation does not look like an outside click. All completion surfaces use `WA_ShowWithoutActivating` and `NoFocus`; typing should keep reaching the editor.

`dismiss()` is the strong boundary: it stops timers, invalidates requests, clears the session, and hides all surfaces. Ordinary compatible typing uses the lighter `changed()` path. That distinction is the central architectural change.

The legacy `DocumentationPopup.shutdown()` removes its application filter before tab teardown. Qt object destruction and Python wrapper collection can happen on different paths; explicit shutdown makes the lifetime clear instead of relying only on eventual automatic removal.

## 3. Explore documentation

Use the references actively. Read the named API, identify its coordinate/lifetime contract, then find the corresponding call in your project. Qt documentation uses C++ signatures, but these classes and concepts are exposed by PyQt5.

| Reference | What to read | How to apply it here |
|---|---|---|
| [Jedi Script API](https://jedi.readthedocs.io/en/latest/docs/api.html#jedi.Script.complete) | `complete()`, `get_signatures()`, line/column conventions and the fast-parser thread-safety warning | Keep existing worker serialization and plain output records; do not run a second unguarded Script from the popup. |
| [Jedi return objects](https://jedi.readthedocs.io/en/latest/docs/api-classes.html) | `Completion.name_with_symbols`, prefix length, `get_signatures()`, `docstring(raw=True, fast=True)` | Preserve insertion text and lazy details; a name alone is not the full insertion contract. |
| [Qt model/view overview](https://doc.qt.io/qt-5/model-view-programming.html) | Models, views, delegates and selection models | Keep data in `CompletionModel`, painting in the delegate and interaction in the controller. |
| [QAbstractItemModel](https://doc.qt.io/qt-5/qabstractitemmodel.html) | `beginResetModel()`, `endResetModel()`, `dataChanged` | Reset a result set atomically; update one row when its details arrive. |
| [QTimer](https://doc.qt.io/qt-5/qtimer.html) | Single-shot and zero-interval timers | Separate quiet-period analysis from deferred local filtering. |
| [QFontMetrics](https://doc.qt.io/archives/qt-5.15/qfontmetrics.html) | `height()`, `horizontalAdvance()`, `elidedText()` | Make compact rows follow the font and prevent signature/owner collisions. |
| [QRect](https://doc.qt.io/qt-5/qrect.html) and [QScreen](https://doc.qt.io/qt-5/qscreen.html) | Inclusive edges, intersection, available geometry | Test non-overlap and support screen edges/negative coordinates. |
| [Scintilla reference](https://www.scintilla.org/ScintillaDoc.html) | Search for `SCN_MODIFIED`, `SC_MOD_INSERTTEXT`, `SC_MOD_DELETETEXT`, `SCI_TEXTHEIGHT`, `SCI_POINTYFROMPOSITION` | Track actual edits and measure the real cursor row. |
| [Python dataclasses](https://docs.python.org/3/library/dataclasses.html#dataclasses.replace) | `replace()` with frozen records | Rebase a suggestion without mutating the original cache. |
| [Python tokenize](https://docs.python.org/3/library/tokenize.html) and [HTML escaping](https://docs.python.org/3/library/html.html#html.escape) | Token positions, `TokenError`, `escape()` | Render source safely and fall back when a shortened signature is incomplete. |

The Jedi, return-object, QFontMetrics and Scintilla pages were opened while preparing this chapter. The other links are API reading references; do not assume a successful web lookup or a passing integration test solely from a link's presence. Your repository's installed PyQt5/QScintilla versions remain the runtime authority.

**Documentation exercise:** find the unit of Scintilla's modification `length`, then find Jedi's column convention. Explain why `prefix_length` and `byte_caret` have different units even though both are integers.

### Existing reference code worth tracing

All links below are pinned to the source baseline so they remain meaningful if `main` changes later.

- [completion_data.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/code_intelligence/completion_data.py): immutable records, coordinate conversion and target replacement.
- [completion_controller.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/code_intelligence/completion_controller.py): request lifecycle, keyboard handling and stale checks.
- [completion_worker.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/code_intelligence/completion_worker.py): latest-job mailbox, selected documentation and parser lock.
- [pythoneditor.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/python_editor/pythoneditor.py): creation, key dispatch, blocked loads, theme application and worker shutdown.
- [custompythonlexer.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/0972546b247e2a24babfa9b603050977fc11e210/python_editor/custompythonlexer.py): `_init_theme_vars()`, `_init_theme()` and `editor_font()`.

## 4. Plan your implementation

### Lesson 4.1 — inventory and dependency order

| Operation | Exact project-relative file | Responsibility |
|---|---|---|
| CREATE | `code_intelligence/completion_session.py` | Safe reuse of plain candidate records within one identifier prefix |
| CREATE | `code_intelligence/completion_presentation.py` | Pure geometry and escaped signature markup |
| MODIFY | `code_intelligence/completion_data.py` | First-character trigger policy |
| REPLACE module | `code_intelligence/completion_popup.py` | Compact list, separate docs and content-sized themed hints |
| MODIFY | `code_intelligence/completion_controller.py` | Coalesced filtering, delayed docs, actual row geometry, cached acceptance |
| MODIFY | `code_intelligence/documentation_popup.py` | Explicit cleanup for the legacy documentation event filter |
| MODIFY | `python_editor/pythoneditor.py` | Call that cleanup from existing shutdown |
| MODIFY | `tests/test_rich_completion.py` | Change the old one-character trigger expectation |
| CREATE | `tests/test_rich_completion_experience.py` | New behavioral, geometry, theme and lifetime regressions |
| CREATE | `tools/benchmark_completion_experience.py` | Repeatable actual-buffer timing probe |

`code_intelligence/` and `tests/` already exist. Create `tools/` if it is absent. No new third-party dependency is required. The existing `pyproject.toml` declares Jedi, Qt/QScintilla and the `test` extra.

Keep these files and connections unchanged:

- `completion_worker.py`: retains serialized Jedi calls, lazy details and cooperative cancellation.
- `jedi_guard.py`: retains the shared parser lock.
- `PythonEditor.__init__()`: already constructs `CompletionController` and assigns its worker to `auto_completer`.
- `PythonEditor.keyPressEvent()`: already routes completion keys before normal indentation/snippet behavior.
- `PythonEditor.setTextSafely()`: already dismisses completion before blocked source replacement.
- `PythonEditor._apply_theme_editor_style()`: already calls `completion.apply_theme()`.
- `PythonEditor._analysis_workers()`: already retains the completion worker during asynchronous shutdown.
- `main.py`, Ruff, Basedpyright and diagnostics: no feature wiring changes needed.

Do not add second signal connections in `main.py`. This chapter modifies the existing completion path, rather than installing a parallel one.

### Lesson 4.2 — method responsibilities and connections

Read this table before implementing; use it as a checklist when explaining your solution aloud.

| Component | Method(s) | Inputs, behavior and reason |
|---|---|---|
| `PrefixSession` | `__init__` | Accepts one snapshot and candidate tuple; derives a common original prefix and byte interval. Mixed prefix lengths disable reuse conservatively. |
| | `observe` | Receives actual edit position/length and insertion/deletion kind; moves the interval or invalidates the session. |
| | `filtered` | Reads the current editor line/context; returns rebased rows, an empty tuple, or `None` for an unsafe cache. |
| Presentation helpers | `safe_popup_rect` | Returns a bounded rectangle outside the cursor row or `None`; does not show widgets. |
| | `beside_rect` | Finds a safe side region for optional documentation without intersecting list/current row. |
| | `signature_markup` | Tokenizes a short signature and returns escaped color spans; handles incomplete text safely. |
| `CompletionModel` | `rowCount`, `data`, `reset_items`, `put_details` | Existing data contract: flat rows, accessible text, atomic result replacement and per-row detail update. Retained in the replacement module. |
| `CompletionDelegate` | `sizeHint`, `paint` | Derives row height from font metrics; draws a badge, elided signature and subdued owner column without overlap. |
| Window helpers | `configure_window`, `show_rect`, `browser_height` | Centralize no-focus behavior, hide-on-no-space and bounded content sizing. |
| `CompletionPopup` | `__init__`, `hide` | Owns list and separate docs pane; hides both together. |
| | `show_items` | Installs rows, restores symbol selection/scroll, optionally retains same-origin details and places safely. |
| | `current_item`, `move_selection` | Returns the selected record and provides keyboard navigation without moving editor focus. |
| | `wanted_rows` | Requests selected docs first and only a bounded visible range afterward. |
| | `show_details` | Escapes prose, colors signature and places docs beside the list if space permits. |
| | `apply_editor_theme` | Reads lexer and palette, styles every surface, and recalculates row layout. |
| `ParameterPopup` | `__init__`, `apply_editor_theme`, `show_signatures` | Reuses lifecycle/theme/geometry rules; shows overloads with explicit active-argument text. |
| `CompletionController` | `__init__`, `apply_theme` | Owns timers, connects the existing signals plus modification/zoom signals, themes all surfaces. |
| | `_modified`, `changed`, `_refresh_view` | Track edits, invalidate obsolete requests immediately, then filter locally after the caret settles. |
| | `_available`, `_context`, `_current` | Existing checks for focus/editability, environment and exact request identity remain authoritative. |
| | `_request` | Cancels pending duplicate timer work, copies source once and submits an immutable snapshot. |
| | `_anchor` | Measures a screen-space cursor row from actual Scintilla coordinates and height. Replaces `_point`. |
| | `_completed` | Starts a cache only from a current result; displays compact rows or clears the old cache. |
| | `_selection_changed`, `_request_details`, `_detailed` | Gate docs on stable selection and reject late results; update rows separately from panel visibility. |
| | `_signatures`, `_show_parameters` | Retain call hints and display them only when the completion list is absent. |
| | `accept` | Flushes queued local filtering, validates/rebases cached acceptance, performs one undoable replacement. |
| | `handle_key` | Retains Enter/Tab/arrows/Escape/manual shortcuts and snippet precedence; flushes pending filtering first. |
| | `eventFilter`, `dismiss`, `shutdown`, `_failed` | Handle outside interaction, lifecycle and current errors; clear every new timer/cache/window. |
| Legacy `DocumentationPopup` | `shutdown` | Removes its application-wide event filter before dismissal. |
| `PythonEditor` | `shutdown` | Calls the new legacy-popup cleanup at the existing shutdown location. |

### Lesson 4.3 — invariants to keep while coding

An invariant is a statement that must remain true across every callback:

1. Only the GUI thread modifies widgets/models.
2. A Jedi parser object never becomes a list model entry.
3. A reply from another token/path/interpreter/caret cannot update the current UI.
4. A cached candidate is accepted only after validating its current prefix and context.
5. Ordinal-based details are never carried across independent result sets.
6. Every visible completion surface is outside the protected cursor row.
7. Dismissal stops the zero-delay timer as well as analysis/details timers.
8. A closed editor cannot regain a popup from a late callback.

You can now predict the tests before reading them.

## 5. Write it yourself

The snippets in this section are **illustrative exercises**. Do not paste them into production files as incomplete substitutes for Section 7.

### Task 5.1 — relax the trigger without broadening punctuation triggers

Find `should_complete()` and explain what its regex matches. It already rejects an empty prefix and a digit-only prefix. Write a return condition that allows any valid match or a final dot. Test `s`, `_`, `ö`, `self.`, `(` and a space.

Do not remove the regex entirely. “Any key opens a completion list” would include punctuation and whitespace where this trigger does not intend to offer names.

### Task 5.2 — implement the cache before touching the controller

Write `PrefixSession` with `items`, `context`, `original`, `start`, `end` and `valid`. Derive the prefix from the snapshot's byte caret and the candidates' common character prefix length. Implement interval observation, then local filtering.

Use two distinct outcomes:

```python
unsafe_cache = None
valid_but_no_matches = ()
```

Explain why they differ. `None` ends the session; `()` allows a later backspace to recover candidates from the retained original rows.

Try tracing `p → pr → pri → pr → p`. Then start a different session at `pri` and trace `pri → pr`. The second case must invalidate, because the original Jedi search was narrower.

### Task 5.3 — solve geometry with no widgets first

Implement `safe_popup_rect(area, line, anchor_x, wanted)`. Return geometry rather than showing a widget inside this function. This makes it testable with synthetic screen rectangles.

Start with the simple below case. Add above fallback, shrinking, negative coordinates and “no room” behavior. Only then implement `beside_rect()`. Test `intersects()` for both the row and the suggestion list.

Do not clamp a finished rectangle after the overlap decision. That can move it back over the reserved row. Choose a safe band first and fit within it.

### Task 5.4 — separate data, painting and window management

Retain the model contract. Rewrite the delegate for one row. Calculate row height as the larger of a small minimum and font height plus padding. Reserve owner-column space before eliding the signature.

Create a separate documentation frame and keep `self.docs` pointing at its browser so existing checks still work. Override the list's `hide()` to hide the docs window as well. Write a shared helper that hides a window when geometry is `None`.

Write theme application before connecting it to callbacks. Set both frame and browser background/foreground. Read syntax colors through actual lexer constants, with a fallback for minimal test editors that have no custom lexer.

### Task 5.5 — integrate the controller as two coordinated paths

For the fresh-analysis path, keep existing snapshot/token checks and the worker. For the cached path, connect `SCN_MODIFIED`, invalidate obsolete replies immediately, and schedule a zero-delay UI refresh.

Your zero-delay callback should answer these questions in order:

1. Is this still an available focused editable Python view?
2. Does the session still match the current interpreter/path/root and caret?
3. Which cached rows match the current prefix?
4. Can the list fit without crossing the current row?
5. When should fresh analysis run?

Before handling Enter/Tab, flush pending local filtering. Otherwise fast typing followed immediately by acceptance can use the previous displayed prefix.

Preserve snippet precedence: when a snippet is active, Tab belongs to snippet navigation. Preserve Escape, Ctrl+Space, Ctrl+Shift+Space and the existing single-undo insertion behavior.

### Task 5.6 — add documentation delay without creating a race

Selection changes hide the docs pane, clear `_docs_ready`, and restart the delay. When the delay fires, mark docs ready and show/request the selected details.

A response may arrive after the user has selected another row. Always store it only under its matching ordinal/current snapshot, and only show it if it is selected **and** the delay has elapsed.

Do not display “Loading…” in a giant panel on every arrow key. The list is already useful while optional details are pending.

### Task 5.7 — finish lifecycle wiring before calling the feature complete

Make `dismiss()` stop the new refresh timer and clear the session. Recognize the docs frame in the application's outside-click filter. Dismiss on editor resize and Scintilla zoom so stale geometry does not linger. Preserve existing scrolling and window-deactivation behavior.

Add the small legacy documentation shutdown method and its exact PythonEditor call. Then run tests that close the editor, change themes, replace text with signals blocked and send late results.

## 6. Exercises and verification

### Exercise A — Beginner: trigger policy and coordinate units

**Objective:** explain why `s` was rejected, enable it, and demonstrate Unicode-safe replacement.

**Constraints:** do not change Jedi, do not remove the identifier gate, and do not change `prefix_length` to a byte count.

**Expected result:** `s`, `_`, `ö` and `obj.` trigger; a space, comma and `(` do not. You can explain why `len("ö".encode("utf-8"))` is not one.

<details>
<summary>Hint</summary>

The regex already requires at least one valid identifier-start character. The additional length comparison is the policy preventing first-character completion.

</details>

<details>
<summary>Solution and explanation</summary>

Use `line_prefix.endswith('.') or bool(match)`. The change affects eligibility, not the cost of inference. `prefix_length` stays in characters because Jedi reports it that way; convert to UTF-8 bytes only when calculating Scintilla replacement boundaries.

</details>

### Exercise B — Intermediate: restore results after backspace

**Objective:** make `p → pri → p` restore both `print` and `property` when the original request was for `p`.

**Constraints:** preserve the original candidate tuple, update insertion prefix lengths, and never reuse a cache after an unrelated edit.

**Expected result:** `pri` shows only `print`; returning to `p` restores `property`; accepting inserts exactly one name and Undo restores the typed prefix.

<details>
<summary>Hint</summary>

Always derive the view from the original result set. Record actual byte modifications; do not infer safety from the total document length.

</details>

<details>
<summary>Solution and explanation</summary>

`PrefixSession.items` is the original tuple. `filtered()` builds a fresh tuple with `dataclasses.replace(item, prefix_length=len(prefix))`. Each accepted edit updates `end`; edits outside the tracked interval invalidate the cache. Backspacing below the original request prefix discards it because a narrow search cannot supply all broader matches.

</details>

### Exercise C — Challenge: never cross the cursor row

**Objective:** place list and docs safely on a negative-coordinate monitor, near every edge, with a 60-pixel row.

**Constraints:** support a screen too small for both panes, do not assume 24-pixel lines, and do not move the editor caret to make room.

**Expected result:** each returned rectangle is within the available screen and does not intersect the cursor row; docs also do not intersect the list. `None` is an acceptable result when there is no safe room.

<details>
<summary>Hint</summary>

Compute allowed vertical bands first. For documentation, restrict horizontal choices to the space right or left of the completion list.

</details>

<details>
<summary>Solution and explanation</summary>

Build the above/below bands from the row's inclusive top/bottom edges. Select a band, clamp width and height within it, and choose x relative to the screen's actual left/right. Try docs on the right, then left, with a minimum useful width. Refuse the pane rather than clamping it across the row. The geometry tests in Section 7 cover these cases independently of your real monitor setup.

</details>

### Knowledge check

1. Why can a request snapshot be obsolete while its candidate cache is still useful?
2. Why is an ordinal unsafe as a permanent symbol identity?
3. Why does changing 180 ms to 70 ms fail to solve a three-second Jedi lookup?
4. Why do we need both `SCN_MODIFIED` and a later zero-delay callback?
5. Why does hiding a widget not replace explicit removal of an application event filter?

<details>
<summary>Answers</summary>

1. Exact text changed, but only within the tracked prefix; cached candidates can be narrowed conservatively while fresh analysis runs.
2. It is an index into one request's result; the next request can assign the same number to another symbol.
3. The timer only controls when work starts. Inference and event-loop delays happen afterward.
4. The notification proves where edits occurred; the deferred callback sees the final caret/text pair and coalesces related signals.
5. A hidden widget can still receive events through an application filter. Explicit removal makes the shutdown boundary deterministic.

</details>

### Install and run checks

Work in your existing Python virtual environment, from the repository root. No dependency changes are introduced. If the test tools are missing, the repository already provides this optional extra:

```powershell
python -m pip install -e ".[test]"
```

After applying Section 7:

```powershell
python -m compileall -q code_intelligence python_editor tests tools
python -m pytest tests/test_rich_completion.py tests/test_rich_completion_regression.py tests/test_rich_completion_experience.py -q
python -m pytest tests -q
python main.py
```

For a headless environment only, set `QT_QPA_PLATFORM=offscreen`. Use normal desktop Qt on Windows for real appearance/focus validation. If using PowerShell for headless tests:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest tests -q
Remove-Item Env:QT_QPA_PLATFORM
```

Do not launch the normal editor while that variable is still set.

### Manual acceptance scenarios on Windows

| Action | Pass condition |
|---|---|
| Define `sample()` and type `s` below it | A context-relevant list appears without needing `self.`. |
| Type `self.` in a class method | Inferred members appear; parameters/signatures fill lazily. |
| Continue typing a prefix with the list open | Compatible rows narrow without dismiss/reopen flicker. |
| Backspace and accept with Enter/Tab | Correct identifier is inserted once; one Undo restores the typed prefix. |
| Use arrows/PageUp/PageDown | Selection remains visible and editing focus stays in the source view. |
| Pause on a suggestion | Documentation appears after a brief delay if side space permits. |
| Navigate quickly between suggestions | Documentation does not flash through every intermediate item. |
| Type `(` and keyword arguments | A small themed parameter hint appears; active argument text changes when inference supports it. |
| Test bottom/top/right edges and a second monitor | No completion surface covers the current row; docs may be hidden. |
| Increase font/zoom, resize split/editor, change theme | Old geometry disappears; next popup uses safe geometry and current styling. |
| Use light and dark themes | No white-on-white or dark-on-dark parameter pane; signatures use current lexer colors. |
| Activate a snippet, then press Tab | Snippet navigation still wins. |
| Reload different text, rename/save as, change interpreter | Old completions cannot insert into the new context. |
| Close a tab during analysis, then exit | No late popup, destroyed-object exception or running-thread destruction warning. |

### Timing rather than impressions

The complete timing tool in Section 7 loads the actual `main.py` into `PythonEditor`, requests completion for `MainWindow._di`, then types `s`. It measures initial list appearance, narrowing of the list and a 10 ms event-loop heartbeat. It uses the real editor/lexer integration but does not construct the full `MainWindow` or its other services.

```powershell
python tools/benchmark_completion_experience.py .
```

For a before/after comparison, save the supplied timing tool first and run it against an unchanged checkout before applying production edits. Run the same interpreter, source, compiled-lexer state and process conditions afterward. Do not run both comparisons simultaneously. The labels `cold` and `warm` mean first and repeated lookup **within that process**, not a guarantee of an empty OS/Jedi disk cache.

The code prints JSON; retain it with the commit and Python/Jedi/Qt versions. A single sample is exploratory evidence, not a benchmark distribution. The first request includes inference/import initialization; typing/filter timing measures an already-populated cache. Heartbeat gaps include GUI, lexer and Python-thread effects, not just the completion controller.

### Recorded validation for this reference implementation

- Full repository suite: **117 passed in 5.15 seconds**, using the repository test files plus 19 new experience regressions.
- New coverage includes first-character triggering, compatible typing/backspacing, Unicode acceptance, changed environments, selection preservation, stale docs, light-theme surfaces, zoom/resize, popup geometry and legacy event-filter shutdown.
- All logged source edits replayed exactly from the pinned baseline to the tested reference files. All ten touched/new Python modules parsed successfully; `git diff --check` passed.
- Runtime: Linux, Python 3.12.14, PyQt5 5.15.11, Qt 5.15.19, QScintilla 2.14.1, Jedi 0.20.1, pytest 8.4.2. Focused compatibility suite with Jedi 0.19.2: **56 passed in 2.22 seconds** (the two existing rich-completion suites plus the new experience suite).
- Qt tests used the offscreen platform. This is not a claim of Windows native popup/DPI validation or a packaged EXE test.

Actual-buffer timing samples, run sequentially in separate processes on the same 4,126-line / 180,727-byte main.py source:

| Implementation / request | Initial manual list | Type one more character and display matching rows | Largest 10 ms heartbeat gap across the sample |
|---|---:|---:|---:|
| Baseline, cold | 3400.11 ms | 380.86 ms | 629.20 ms |
| Baseline, warm | 356.08 ms | 468.18 ms | 68.42 ms |
| Reference implementation, cold | 3519.85 ms | 6.03 ms | 582.47 ms |
| Reference implementation, warm | 229.26 ms | 7.24 ms | 31.60 ms |

The lexer used its Python fallback (`compiled_lexer=false`). The updated cache narrowed the list in roughly 6–7 ms in these samples; the initial cold lookup still took about 3.5 seconds, and a roughly 582 ms event-loop gap remained. The guide therefore does **not** claim to eliminate every typing stall. A faster result in a single warm sample is not proof of a general inference speedup: the worker/inference algorithm is unchanged.

The remaining cold-start behavior needs a separate measured design change if it is unacceptable on your Windows setup—for example, isolating language analysis in a process with an explicit protocol, lifecycle and environment contract. That is not silently introduced in this chapter.


### Troubleshooting by symptom

| Symptom | First checks |
|---|---|
| No suggestions after `s` | Verify the trigger edit, Python mode, focus, writable state and that the file imports the updated controller. Then check whether a manual Ctrl+Space request returns a current result or reports a Jedi error. |
| Popup disappears on each key | Verify `changed()` no longer calls full `dismiss()` for compatible typing, `SCN_MODIFIED` is connected once, and `_refresh_view()` retains a valid session. |
| `prprint` or duplicated text | Check rebased `prefix_length` and fresh snapshot creation in cached acceptance. Do not change `replacement_range()` to guessed byte arithmetic. |
| Wrong documentation | Ensure fresh result sets clear ordinal caches and `_current()` still guards every worker response. |
| Docs never appear | On a narrow screen there may be no safe side space. Check selected details and timer state separately from placement. |
| White parameter box | Verify styling reaches both `ParameterPopup` and its browser; check for later application style-sheet overrides. |
| Cursor line covered | Verify `_anchor()` uses viewport mapping and `SCI_TEXTHEIGHT`; remove any old `_point()` call sites and old `place_popup()` usage. |
| First completion still slow | Measure inference and event-loop gaps. This chapter does not replace the in-process Jedi architecture. A separate process/service design is the next investigation if cold stalls remain unacceptable. |
| Anchor does not match your file | Stop that replacement and reconcile your commit. Never force old code over a newer implementation. |

**Checkpoint:** concepts taught; reference code implemented and verified in the isolated checkout; your Windows integration, multi-monitor behavior, compiled lexer timing and exercises remain pending until you perform them.

## 7. Complete reference implementation at the end

Apply these steps in order. The baseline is pinned at the top. Later BEFORE blocks incorporate earlier steps in this section. For an existing-file edit, BEFORE is copied from the actual inspected source, the replacement is complete, and AFTER shows the literal combined context. For the cohesive popup redesign, the whole module is replaced and its complete replacement is also the AFTER state. No other source files need to be assembled from illustrative snippets.

The small cleanup edits to the legacy documentation popup are included because the verification exposed its lifetime issue. No Git commit or push is part of these instructions.

### Implementation step 7.01 — CREATE `code_intelligence/completion_session.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_session.py`.

**Where:** Create this exact project-relative path; create its parent directory only if absent.

**Why:** Implement the conservative prefix reuse boundary before calling it from the controller.

**BEFORE:** This file does not exist in the inspected baseline.

**Complete code to ADD / literal AFTER:** The following block is the entire new file.

```python
"""Reuse a result only while edits stay inside its original identifier prefix."""
from dataclasses import replace


class PrefixSession:
    """GUI-owned cache of plain suggestions, never Jedi parser objects.

    ``start`` and ``end`` are UTF-8 byte positions. A Scintilla modification
    outside that interval permanently invalidates this session. Backspacing
    below the original prefix also invalidates it: results for 'pri' cannot
    supply every result for 'p'. A later Jedi response starts a fresh session.
    """

    def __init__(self, snapshot, items):
        """Capture a common replacement prefix and the request's environment."""
        self.items = tuple(items)
        self.context = (snapshot.path, snapshot.root, snapshot.interpreter)
        lengths = {item.prefix_length for item in items}
        self.valid = len(lengths) == 1
        count = next(iter(lengths), 0)
        left = snapshot.code.encode('utf-8')[:snapshot.byte_caret].decode('utf-8')
        self.original = left[-count:] if count else ''
        self.valid = self.valid and (not self.original or self.original.isidentifier())
        self.start = snapshot.byte_caret - len(self.original.encode('utf-8'))
        self.end = snapshot.byte_caret

    def observe(self, position, length, inserted):
        """Accept only insertions/deletions inside the tracked prefix interval.

        Called for actual SC_MOD_INSERTTEXT/SC_MOD_DELETETEXT notifications,
        not BEFOREINSERT/BEFOREDELETE or styling notifications. Character
        validity is checked after Qt finishes updating the caret.
        """
        if not self.valid:
            return
        limit = position if inserted else position + length
        if position < self.start or limit > self.end:
            self.valid = False
            return
        self.end += length if inserted else -length
        if self.end < self.start + len(self.original.encode('utf-8')):
            self.valid = False

    def filtered(self, editor, context):
        """Return rebased suggestions, or None when this cache is unsafe.

        Read only the current line. ``None`` means discard this session; an
        empty tuple means the session is valid but no cached name matches.
        Insertion must use these new prefix lengths, never the old lengths.
        """
        caret = editor.SendScintilla(editor.SCI_GETCURRENTPOS)
        if not self.valid or context != self.context or caret != self.end:
            return None
        line = editor.SendScintilla(editor.SCI_LINEFROMPOSITION, caret)
        line_start = editor.SendScintilla(editor.SCI_POSITIONFROMLINE, line)
        if self.start < line_start:
            return None
        raw = editor.text(line).encode('utf-8')
        prefix = raw[self.start - line_start:caret - line_start].decode('utf-8')
        if not prefix.startswith(self.original) or (prefix and not prefix.isidentifier()):
            return None
        return tuple(replace(item, prefix_length=len(prefix)) for item in self.items
                     if item.name.casefold().startswith(prefix.casefold()))
```

**Explain and verify:** `observe()` proves edit locality; `filtered()` validates final text/context and rebases character prefix lengths. Its None/empty-tuple distinction is explained in Lesson 2.2. The new experience tests exercise real Scintilla edits, Unicode, outside edits and backspacing.


### Implementation step 7.02 — CREATE `code_intelligence/completion_presentation.py`

**Operation:** CREATE. **File:** `code_intelligence/completion_presentation.py`.

**Where:** Create this exact project-relative path; create its parent directory only if absent.

**Why:** Define pure placement and escaped signature rendering before the popup imports them.

**BEFORE:** This file does not exist in the inspected baseline.

**Complete code to ADD / literal AFTER:** The following block is the entire new file.

```python
"""Pure popup geometry and safe, theme-colored Python signature rendering."""
import io
import keyword
import tokenize
from html import escape

from PyQt5.QtCore import QRect, QSize


def safe_popup_rect(area, line, anchor_x, wanted, minimum=40):
    """Fit a popup wholly above/below the cursor's complete screen row.

    ``area`` is a screen's available rectangle; ``line`` is the actual caret
    row in global Qt coordinates. Both can have negative coordinates. Return
    None if neither side has ``minimum`` pixels. Never clamp across the row.
    Qt rectangles include their bottom/right pixels, hence the +1 arithmetic.
    """
    gap = 4
    below = QRect(area.left(), max(area.top(), line.bottom() + 1 + gap),
                  area.width(), max(0, area.bottom() - max(area.top(), line.bottom() + 1 + gap) + 1))
    above_bottom = min(area.bottom(), line.top() - gap - 1)
    above = QRect(area.left(), area.top(), area.width(), max(0, above_bottom - area.top() + 1))
    band = below if below.height() >= wanted.height() else max((below, above), key=lambda r: r.height())
    if band.height() < minimum or band.width() < minimum:
        return None
    width = min(wanted.width(), band.width())
    height = min(wanted.height(), band.height())
    x = max(band.left(), min(anchor_x, band.right() - width + 1))
    y = band.top() if band == below else band.bottom() - height + 1
    return QRect(x, y, width, height)


def beside_rect(area, line, occupied, wanted):
    """Place documentation beside the list in its safe vertical band.

    Try right, then left. Hide documentation (None) if neither side leaves
    at least 220 pixels. Its height is bounded so it cannot cross the caret
    row even when the completion list is above that row.
    """
    for left, right in ((occupied.right() + 9, area.right()),
                        (area.left(), occupied.left() - 9)):
        width = min(wanted.width(), right - left + 1)
        if width < 220:
            continue
        x = left if left > occupied.right() else right - width + 1
        rect = safe_popup_rect(area, line, x, QSize(width, wanted.height()), 60)
        if rect is not None and not rect.intersects(occupied):
            return rect
    return None


def signature_markup(text, colors):
    """Escape source and color lexical tokens using the current lexer palette.

    This is presentation of a short signature, not semantic analysis. NAME
    tokens following def/class use their respective colors; other names use
    the parameter/default color. Incomplete signatures fall back safely.
    No signature text is ever accepted as HTML or executed.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return escape(text)
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for part in lines:
        offsets.append(offsets[-1] + len(part))
    result, cursor, previous = [], 0, ''
    for token in tokens:
        if token.type in (tokenize.ENDMARKER, tokenize.ENCODING, tokenize.NEWLINE, tokenize.NL,
                          tokenize.INDENT, tokenize.DEDENT):
            continue
        start = offsets[min(token.start[0] - 1, len(offsets) - 1)] + token.start[1]
        end = offsets[min(token.end[0] - 1, len(offsets) - 1)] + token.end[1]
        result.append(escape(text[cursor:start]))
        style = 'default'
        if token.type == tokenize.STRING:
            style = 'string'
        elif token.type == tokenize.NUMBER:
            style = 'numbers'
        elif token.type == tokenize.OP:
            style = 'operators'
        elif token.type == tokenize.NAME:
            style = ('keyword' if keyword.iskeyword(token.string) else
                     'function_def' if previous == 'def' or text[end:].lstrip().startswith('(') else
                     'classes' if previous == 'class' else 'parameters')
        color = colors.get(style, colors.get('default', '#808080'))
        result.append(f'<span style="color:{color}">{escape(token.string)}</span>')
        cursor, previous = end, token.string
    result.append(escape(text[cursor:]))
    return ''.join(result)
```

**Explain and verify:** Geometry functions return rectangles or None and have no widget side effects. `signature_markup()` keeps source text separate from HTML. GeometryTests covers edges, negative coordinates, large rows, no-space hiding and escaping.


### Implementation step 7.03 — REPLACE `code_intelligence/completion_data.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_data.py`.

**Where:** should_complete. Replace only the exact OLD block below, retaining its indentation.

**Why:** Allow the first character to trigger analysis.

**BEFORE — original neighboring context:**

```python


def should_complete(line_prefix: str) -> bool:
    """Automatically offer members after '.' or names with at last 2 characters.
    
    Jedi decides whether the surrounding Python context has valid candidates; 
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
```

**Exact OLD block to replace:**

```python
    """Automatically offer members after '.' or names with at last 2 characters.
```

**Complete replacement code:**

```python
    """Automatically offer members after '.' or the first identifier character.
```

**AFTER — literal combined context:**

```python


def should_complete(line_prefix: str) -> bool:
    """Automatically offer members after '.' or the first identifier character.
    
    Jedi decides whether the surrounding Python context has valid candidates; 
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
```

**Explain and verify:** Allow the first character to trigger analysis. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.04 — REPLACE `code_intelligence/completion_data.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_data.py`.

**Where:** should_complete. Replace only the exact OLD block below, retaining its indentation.

**Why:** The regular expression already requires a valid identifier start.

**BEFORE — original neighboring context:**

```python
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
    match = re.search(r'[^\W\d]\w*$', line_prefix, re.UNICODE)
    return line_prefix.endswith('.') or bool(match and len(match.group()) >= 2)


def replacement_range(snapshot: Snapshot, item: Suggestion) -> tuple[int, int]:
    """Return UTF-8 bounds replacing a prefix AND any identifier tail to its right.
```

**Exact OLD block to replace:**

```python
    return line_prefix.endswith('.') or bool(match and len(match.group()) >= 2)
```

**Complete replacement code:**

```python
    return line_prefix.endswith('.') or bool(match)
```

**AFTER — literal combined context:**

```python
    this inexpensive gate merely avoids requests for whitespace and punctuation.
    """
    match = re.search(r'[^\W\d]\w*$', line_prefix, re.UNICODE)
    return line_prefix.endswith('.') or bool(match)


def replacement_range(snapshot: Snapshot, item: Suggestion) -> tuple[int, int]:
    """Return UTF-8 bounds replacing a prefix AND any identifier tail to its right.
```

**Explain and verify:** The regular expression already requires a valid identifier start. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.05 — REPLACE MODULE `code_intelligence/completion_popup.py`

**Operation:** REPLACE MODULE. **File:** `code_intelligence/completion_popup.py`.

**Where:** Replace the entire module, from its first comment through ParameterPopup.show_signatures().

**Why:** This cohesive UI redesign separates documentation from the list and replaces fixed sizing/offsets. CompletionModel is retained, while all helpers/classes needed by the module are included.

**BEFORE — complete exact original module:** This is the OLD block. The file has no enclosing source lines outside this module.

```python
# Non-activating, scrollable completion and signature widgets for Python.
from html import escape

from PyQt5.QtCore import QAbstractListModel, QModelIndex, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPalette
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QTextBrowser,
    QVBoxLayout,
)

from code_intelligence.completion_data import signature_html


class CompletionModel(QAbstractListModel):
    """Store immutable suggestions plus a per-result cache of lazy details."""
    def __init__(self, parent=None):
        """Start empty; all mutations happen on the GUI thread."""
        super().__init__(parent)
        self.items = ()
        self.details = {}
        
    
    def rowCount(self, parent=QModelIndex()):
        """Flat list models have rows only at the root, never under an item."""
        return 0 if parent.isValid() else len(self.items)
    
    
    def data(self, index, role=Qt.DisplayRole):
        """Supply accessible text to Qt and structured records to our delegate."""
        if not index.isValid() or not 0 <= index.row() < len(self.items):
            return None
        item = self.items[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            detail = self.details.get(item.ordinal)
            return detail.signatures[0] if detail and detail.signatures else item.name
        
        if role == Qt.UserRole:
            return item, self.details.get(item.ordinal)
        return None
    
    
    def reset_items(self, items):
        """Replace one result set atomically and discard its old detail cache."""
        self.beginResetModel()
        self.items = items
        self.details = {}
        self.endResetModel()
        
        
    def put_details(self, detail):
        """Update one matching row without resetting selection or scroll position."""
        for row, item in enumerate(self.items):
            if item.ordinal == detail.ordinal:
                old = self.details.get(item.ordinal)
                if old and old.documented and not detail.documented:
                    return # A row preview must not erase an already resolved docstring.
                self.details[item.ordinal] = detail
                index = self.index(row)
                self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.UserRole])
                return
    
    
class CompletionDelegate(QStyledItemDelegate):
    """Paint a type badge, name/signature and owner using the widgets palette."""
    ROW_HEIGHT = 46
    
    def sizeHint(self, option, index):
        """Keep uniform rows so keyboard paging and lazy visible-row bounds agree."""
        return QSize(390, self.ROW_HEIGHT)
    
    
    def paint(self, painter, option, index):
        """Draw only plain text; source text is never interpreted as rich markup."""
        item, detail = index.data(Qt.UserRole)
        selected = bool(option.state & QStyle.State_Selected)
        painter.save()
        
        background = QPalette.Highlight if selected else QPalette.Base
        foreground = QPalette.HighlightedText if selected else QPalette.Text
        
        painter.fillRect(option.rect, option.palette.brush(background))
        painter.setPen(option.palette.color(foreground))
        
        badge = option.rect.adjusted(6, 11, 0, -11)
        badge.setWidth(24)
        painter.drawRoundedRect(badge, 5, 5)
        painter.drawText(badge, Qt.AlignCenter, item.kind[:1].upper())
        
        rect = option.rect.adjusted(38, 3, -8, -3)
        first = detail.signatures[0] if detail and detail.signatures else item.name
        metrics = option.fontMetrics
        painter.drawText(rect.left(), rect.top() + metrics.ascent(),
                         metrics.elidedText(first, Qt.ElideRight, rect.width()))
        second = detail.owner if detail and detail.owner else item.kind
        painter.drawText(rect.left(), rect.bottom() - 2,
                         metrics.elidedText(second, Qt.ElideLeft, rect.width()))
        painter.restore()


def place_popup(widget, point, width, height):
    """Fit a top-level popup to the available screen near the caret.

    Prefer below the caret; use above it when the screen bottom would clip.
    The desktop coordinates may be negative on a monitor left of the primary.
    """
    screen = QApplication.screenAt(point) or QApplication.primaryScreen()
    area = screen.availableGeometry()
    width, height = min(width, area.width()), min(height, area.height())
    x = max(area.left(), min(point.x(), area.right() - width + 1))
    y = point.y()
    if y + height > area.bottom() + 1:
        y = point.y() - height - 24
    y = max(area.top(), min(y, area.bottom() - height + 1))
    widget.setGeometry(x, y, width, height)
    widget.show()
    widget.raise_()


class CompletionPopup(QFrame):
    """One window contains the list and its documentation; typing stays in editor."""
    selected = pyqtSignal()
    accepted = pyqtSignal()
    visible_rows_changed = pyqtSignal()

    def __init__(self, editor):
        """Build both panes and relay user actions, without calling Jedi."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.model = CompletionModel(self)
        self.list = QListView(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(CompletionDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.docs = QTextBrowser(self)
        self.docs.setFocusPolicy(Qt.NoFocus)
        self.docs.setOpenLinks(False)
        self.docs.setOpenExternalLinks(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.docs, 1)
        self.list.selectionModel().currentChanged.connect(lambda *_: self.selected.emit())
        self.list.clicked.connect(lambda _: self.accepted.emit())
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.visible_rows_changed.emit())

    def show_items(self, items, point):
        """Install the current result and select its first entry for documentation."""
        self.model.reset_items(items)
        self.docs.setPlainText('Select a suggestion to load its documentation.')
        place_popup(self, point, 820, 330)
        self.list.setCurrentIndex(self.model.index(0))

    def current_item(self):
        """Return the selected record, or None while the model is empty/resetting."""
        row = self.list.currentIndex().row()
        return self.model.items[row] if 0 <= row < len(self.model.items) else None

    def move_selection(self, offset):
        """Move/clamp keyboard selection and scroll it into view."""
        if not self.model.items:
            return
        row = max(0, min(len(self.model.items) - 1, self.list.currentIndex().row() + offset))
        index = self.model.index(row)
        self.list.setCurrentIndex(index)
        self.list.scrollTo(index)

    def wanted_rows(self):
        """Return selected row first, then uncached visible rows, capped at eight."""
        current = self.current_item()
        wanted = []
        if current:
            detail = self.model.details.get(current.ordinal)
            if detail is None or not detail.documented:
                wanted.append(current.ordinal)
        for row, item in enumerate(self.model.items):
            rect = self.list.visualRect(self.model.index(row))
            if rect.intersects(self.list.viewport().rect()) and item.ordinal not in self.model.details:
                if item.ordinal not in wanted:
                    wanted.append(item.ordinal)
            if len(wanted) >= 8:
                break
        return tuple(wanted)

    def show_details(self):
        """Render cached selected documentation safely; preserve its original spacing."""
        item = self.current_item()
        detail = self.model.details.get(item.ordinal) if item else None
        if not detail or not detail.documented:
            self.docs.setPlainText('Loading documentation…')
            return
        heading = '\n'.join(detail.signatures) or item.name
        self.docs.setHtml('<pre>' + escape(heading) + '</pre><p>' + escape(detail.owner)
                          + '</p><pre>' + escape(detail.documentation or 'No documentation available.') + '</pre>')

    def apply_editor_theme(self, editor):
        """Use the existing lexer font/paper/text; do not modify source styling."""
        font = QFont(editor.font())
        font.setPointSize(max(9, font.pointSize() - 1))
        self.setFont(font)
        palette = QPalette(editor.palette())
        lexer = getattr(editor, 'py_lexer', None)
        if lexer:
            palette.setColor(QPalette.Base, lexer.defaultPaper())
            palette.setColor(QPalette.Window, lexer.defaultPaper())
            palette.setColor(QPalette.Text, lexer.defaultColor())
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.list.setPalette(palette)
        self.docs.setPalette(palette)


class ParameterPopup(QFrame):
    """Scroll through all inferred call signatures and their active arguments."""
    def __init__(self, editor):
        """Create a persistent non-activating window; ownership belongs to editor."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.Box)
        self.browser = QTextBrowser(self)
        self.browser.setFocusPolicy(Qt.NoFocus)
        self.browser.setOpenLinks(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.browser)

    def show_signatures(self, signatures, point, completion_popup):
        """Show safe HTML; the bold active parameter updates on the next analysis."""
        self.setFont(completion_popup.font())
        self.browser.setPalette(completion_popup.docs.palette())
        self.browser.setHtml(signature_html(signatures))
        place_popup(self, point, 620, 170)
```

**Complete replacement code / literal AFTER:** Replace the whole file with this block. It contains the retained model as well as every new import/helper/class, so there is no extra assembly step.

```python
"""Compact non-activating completion, documentation and parameter windows."""
from html import escape

from PyQt5.QtCore import QAbstractListModel, QModelIndex, QPoint, QRect, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPalette, QTextDocument
from PyQt5.QtWidgets import (
    QApplication, QFrame, QListView, QStyle, QStyledItemDelegate,
    QTextBrowser, QVBoxLayout,
)

from code_intelligence.completion_presentation import (
    beside_rect, safe_popup_rect, signature_markup,
)


class CompletionModel(QAbstractListModel):
    """Store immutable suggestions plus a per-result cache of lazy details."""
    def __init__(self, parent=None):
        """Start empty; all mutations happen on the GUI thread."""
        super().__init__(parent)
        self.items = ()
        self.details = {}
        
    
    def rowCount(self, parent=QModelIndex()):
        """Flat list models have rows only at the root, never under an item."""
        return 0 if parent.isValid() else len(self.items)
    
    
    def data(self, index, role=Qt.DisplayRole):
        """Supply accessible text to Qt and structured records to our delegate."""
        if not index.isValid() or not 0 <= index.row() < len(self.items):
            return None
        item = self.items[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            detail = self.details.get(item.ordinal)
            return detail.signatures[0] if detail and detail.signatures else item.name
        
        if role == Qt.UserRole:
            return item, self.details.get(item.ordinal)
        return None
    
    
    def reset_items(self, items):
        """Replace one result set atomically and discard its old detail cache."""
        self.beginResetModel()
        self.items = items
        self.details = {}
        self.endResetModel()
        
        
    def put_details(self, detail):
        """Update one matching row without resetting selection or scroll position."""
        for row, item in enumerate(self.items):
            if item.ordinal == detail.ordinal:
                old = self.details.get(item.ordinal)
                if old and old.documented and not detail.documented:
                    return # A row preview must not erase an already resolved docstring.
                self.details[item.ordinal] = detail
                index = self.index(row)
                self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.UserRole])
                return
    
    
class CompletionDelegate(QStyledItemDelegate):
    """Paint one compact row with a kind badge, signature and right-aligned owner."""
    ROW_HEIGHT = 24  # Minimum only: actual row height follows the current font.

    def sizeHint(self, option, index):
        """Keep rows uniform while respecting large fonts and display scaling."""
        return QSize(480, max(self.ROW_HEIGHT, option.fontMetrics.height() + 6))

    def paint(self, painter, option, index):
        """Elide long text instead of allowing owner/signature columns to overlap."""
        item, detail = index.data(Qt.UserRole)
        selected = bool(option.state & QStyle.State_Selected)
        painter.save()
        painter.setClipRect(option.rect)
        painter.fillRect(option.rect, option.palette.brush(QPalette.Highlight if selected else QPalette.Base))
        painter.setPen(option.palette.color(QPalette.HighlightedText if selected else QPalette.Text))
        size = min(18, option.rect.height() - 4)
        badge = QRect(option.rect.left() + 5, option.rect.center().y() - size // 2, size, size)
        painter.drawEllipse(badge)
        painter.drawText(badge, Qt.AlignCenter, item.kind[:1].upper())
        text_rect = option.rect.adjusted(size + 13, 0, -8, 0)
        owner = detail.owner.rsplit('.', 1)[0] if detail and '.' in detail.owner else ''
        metrics = option.fontMetrics
        owner_width = min(text_rect.width() // 3, metrics.horizontalAdvance(owner)) if owner else 0
        first = detail.signatures[0] if detail and detail.signatures else item.name
        main_rect = text_rect.adjusted(0, 0, -(owner_width + 12 if owner else 0), 0)
        visible = metrics.elidedText(first, Qt.ElideRight, max(0, main_rect.width()))
        popup = self.parent().parent() if self.parent() else None
        colors = getattr(popup, 'colors', {'default': option.palette.color(QPalette.Text).name()})
        document = QTextDocument()
        document.setDocumentMargin(0)
        document.setDefaultFont(option.font)
        document.setHtml('<span style="white-space:pre">' + signature_markup(visible, colors) + '</span>')
        painter.save()
        painter.translate(main_rect.left(), main_rect.center().y() - metrics.height() / 2)
        document.drawContents(painter)
        painter.restore()
        if owner:
            painter.setOpacity(0.65)
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignRight,
                             metrics.elidedText(owner, Qt.ElideLeft, owner_width))
        painter.restore()


def configure_window(widget):
    """Keep keyboard focus in the editor even when a popup becomes visible."""
    widget.setAttribute(Qt.WA_ShowWithoutActivating)
    widget.setFocusPolicy(Qt.NoFocus)
    widget.setFrameShape(QFrame.Box)


def show_rect(widget, rect):
    """Apply safe geometry, or hide if no usable non-overlapping space exists."""
    if rect is None:
        widget.hide()
        return False
    widget.setGeometry(rect)
    widget.show()
    widget.raise_()
    return True


def browser_height(browser, width, maximum):
    """Measure wrapped content; cap long documents and let the browser scroll."""
    browser.document().setTextWidth(max(40, width - 26))
    return min(maximum, max(45, int(browser.document().size().height()) + 16))


class CompletionPopup(QFrame):
    """List window owns a separate delayed documentation window.

    ``docs`` remains the QTextBrowser exposed by the previous implementation.
    Existing controller/tests can still inspect its text. Closing the list
    also hides documentation; neither window ever owns keyboard focus.
    """
    selected = pyqtSignal()
    accepted = pyqtSignal()
    visible_rows_changed = pyqtSignal()

    def __init__(self, editor):
        """Create the model/view and independent documentation pane once."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self)
        self.model = CompletionModel(self)
        self.list = QListView(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(CompletionDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.list)
        self.docs_window = QFrame(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self.docs_window)
        self.docs = QTextBrowser(self.docs_window)
        self.docs.setFocusPolicy(Qt.NoFocus)
        self.docs.setOpenLinks(False)
        self.docs.setOpenExternalLinks(False)
        self.docs.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        docs_layout = QVBoxLayout(self.docs_window)
        docs_layout.setContentsMargins(3, 3, 3, 3)
        docs_layout.addWidget(self.docs)
        self.colors = {}
        self._line = QRect()
        self._anchor_x = 0
        self._area = QRect()
        self.list.selectionModel().currentChanged.connect(lambda *_: self.selected.emit())
        self.list.clicked.connect(lambda _: self.accepted.emit())
        self.list.verticalScrollBar().valueChanged.connect(lambda _: self.visible_rows_changed.emit())

    def hide(self):
        """Hide both surfaces, including when editing invalidates the session."""
        self.docs_window.hide()
        super().hide()

    def show_items(self, items, line, anchor_x=None, preserve=False):
        """Refresh rows while retaining the selected symbol and scroll position.

        ``preserve`` is true only for filtering the SAME result origin, where
        ordinals still refer to the same candidates. Fresh Jedi results must
        clear details because ordinal zero may now identify another symbol.
        """
        current = self.current_item()
        identity = (current.name, current.insertion, current.kind) if current else None
        scroll = self.list.verticalScrollBar().value()
        details = self.model.details.copy() if preserve else {}
        self.list.selectionModel().blockSignals(True)
        try:
            self.model.reset_items(items)
            self.model.details = details
            row = next((i for i, item in enumerate(items)
                        if (item.name, item.insertion, item.kind) == identity), 0)
            self.list.setCurrentIndex(self.model.index(row))
        finally:
            self.list.selectionModel().blockSignals(False)
        self._line = QRect(line)
        self._anchor_x = line.left() if anchor_x is None else anchor_x
        screen = QApplication.screenAt(QPoint(self._anchor_x, line.center().y())) or QApplication.primaryScreen()
        self._area = screen.availableGeometry()
        row_height = max(CompletionDelegate.ROW_HEIGHT, self.list.fontMetrics().height() + 6)
        wanted = QSize(560, min(10, len(items)) * row_height + 10)
        shown = show_rect(self, safe_popup_rect(self._area, line, self._anchor_x, wanted))
        self.list.verticalScrollBar().setValue(scroll)
        self.list.scrollTo(self.list.currentIndex(), QListView.EnsureVisible)
        self.docs_window.hide()
        if not preserve:
            self.docs.clear()
        return shown

    def current_item(self):
        """Return the selected plain record, or None for an empty/invalid index."""
        row = self.list.currentIndex().row()
        return self.model.items[row] if 0 <= row < len(self.model.items) else None

    def move_selection(self, offset):
        """Move selection without wrapping; keyboard focus remains in the editor."""
        if self.model.items:
            row = max(0, min(len(self.model.items) - 1, self.list.currentIndex().row() + offset))
            index = self.model.index(row)
            self.list.setCurrentIndex(index)
            self.list.scrollTo(index)

    def wanted_rows(self):
        """Resolve selected docs plus only visible uncached rows, at most eight."""
        current = self.current_item()
        wanted = []
        if current:
            detail = self.model.details.get(current.ordinal)
            if detail is None or not detail.documented:
                wanted.append(current.ordinal)
        top = self.list.indexAt(QPoint(1, 1)).row()
        bottom = self.list.indexAt(QPoint(1, self.list.viewport().height() - 1)).row()
        top = max(0, top)
        bottom = bottom if bottom >= top else min(len(self.model.items) - 1, top + 12)
        for item in self.model.items[top:bottom + 1]:
            if item.ordinal not in self.model.details and item.ordinal not in wanted:
                wanted.append(item.ordinal)
            if len(wanted) >= 8:
                break
        return tuple(wanted)

    def show_details(self):
        """Show selected cached docs beside the list only when geometry permits."""
        item = self.current_item()
        detail = self.model.details.get(item.ordinal) if item else None
        if not self.isVisible() or not detail or not detail.documented:
            self.docs_window.hide()
            return
        heading = '\n'.join(detail.signatures) or item.name
        markup = signature_markup(heading, self.colors)
        prose = escape(detail.documentation or 'No documentation available.')
        self.docs.setHtml(f'<pre style="white-space:pre-wrap">{markup}</pre>'
                          f'<p>{escape(detail.owner)}</p><hr>'
                          f'<pre style="white-space:pre-wrap">{prose}</pre>')
        width = 420
        wanted = QSize(width, browser_height(self.docs, width, 300))
        rect = beside_rect(self._area, self._line, self.geometry(), wanted)
        if rect is not None:
            # Re-measure at actual width when the side pane had to shrink.
            wanted.setHeight(browser_height(self.docs, rect.width(), 300))
            rect = beside_rect(self._area, self._line, self.geometry(), wanted)
        show_rect(self.docs_window, rect)

    def apply_editor_theme(self, editor):
        """Use current lexer style colors and editor palette, including light themes.

        Scoped style sheets override the application's generic QTextBrowser
        rules, preventing the white parameter window seen in the old version.
        Palette selection colors retain the application's existing theme.
        """
        lexer = getattr(editor, 'py_lexer', None)
        font = QFont(lexer.editor_font() if lexer and hasattr(lexer, 'editor_font') else editor.font())
        palette = QPalette(editor.palette())
        if lexer:
            palette.setColor(QPalette.Base, lexer.defaultPaper())
            palette.setColor(QPalette.Window, lexer.defaultPaper())
            palette.setColor(QPalette.Text, lexer.defaultColor())
            palette.setColor(QPalette.WindowText, lexer.defaultColor())
        self.colors = {'default': palette.color(QPalette.Text).name()}
        for name in ('keyword', 'string', 'numbers', 'operators', 'function_def', 'classes', 'parameters'):
            style = getattr(lexer, name.upper(), None)
            self.colors[name] = lexer.color(style).name() if style is not None else self.colors['default']
        background = palette.color(QPalette.Base).name()
        foreground = palette.color(QPalette.Text).name()
        selection = palette.color(QPalette.Highlight).name()
        selected_text = palette.color(QPalette.HighlightedText).name()
        for widget in (self, self.list, self.docs_window, self.docs):
            widget.setFont(font)
            widget.setPalette(palette)
            widget.setAutoFillBackground(True)
            widget.setStyleSheet(f'background-color:{background}; color:{foreground};'
                                f'selection-background-color:{selection}; selection-color:{selected_text};')
        self.list.doItemsLayout()


class ParameterPopup(QFrame):
    """Small content-sized call hints, using the same theme and placement rules."""
    def __init__(self, editor):
        """Create a persistent non-activating browser owned by the editor."""
        super().__init__(editor, Qt.ToolTip | Qt.FramelessWindowHint)
        configure_window(self)
        self.browser = QTextBrowser(self)
        self.browser.setFocusPolicy(Qt.NoFocus)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.browser)

    def apply_editor_theme(self, completion_popup):
        """Style both frame and viewport, not only the browser's palette."""
        for widget in (self, self.browser):
            widget.setFont(completion_popup.font())
            widget.setPalette(completion_popup.palette())
            widget.setAutoFillBackground(True)
            widget.setStyleSheet(completion_popup.docs.styleSheet())

    def show_signatures(self, signatures, line, completion_popup, anchor_x=None):
        """Display overloads and emphasize the inferred argument without guessing.

        Full signatures retain defaults, annotations, positional-only markers
        and *args/**kwargs. The active argument is bold on a separate line;
        unknown indices are reported explicitly rather than guessed.
        """
        self.apply_editor_theme(completion_popup)
        blocks = []
        for number, signature in enumerate(signatures, 1):
            active = signature.active
            parameter = (signature.parameters[active] if active is not None and
                         0 <= active < len(signature.parameters) else 'No active parameter inferred')
            label = f'<b>Overload {number}/{len(signatures)}</b><br>' if len(signatures) > 1 else ''
            blocks.append(label + '<pre style="white-space:pre-wrap">' +
                          signature_markup(signature.text, completion_popup.colors) +
                          '</pre>Current argument: <b>' + escape(parameter) + '</b>')
        self.browser.setHtml('<hr>'.join(blocks))
        x = line.left() if anchor_x is None else anchor_x
        screen = QApplication.screenAt(QPoint(x, line.center().y())) or QApplication.primaryScreen()
        width = min(560, screen.availableGeometry().width())
        height = browser_height(self.browser, width, 220)
        show_rect(self, safe_popup_rect(screen.availableGeometry(), line, x, QSize(width, height)))
```

**Explain and verify:** Follow the class/method inventory in Section 4. The controller edits that follow supply cursor-row rectangles instead of the old point offsets. Do not run the half-updated pair. Existing delegate/model tests, new geometry/theme tests and the manual Windows checklist validate different parts of this change.


### Implementation step 7.06 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** module imports / top-level code. Replace only the exact OLD block below, retaining its indentation.

**Why:** Use actual cursor-line geometry.

**BEFORE — original neighboring context:**

```python
# Wire the completion UI, editor signals and asynchronous Jedi worker together.
from PyQt5.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt5.QtWidgets import QApplication, QWidget

from code_intelligence.completion_data import (
    Snapshot,
```

**Exact OLD block to replace:**

```python
from PyQt5.QtCore import QEvent, QObject, QPoint, Qt, QTimer
```

**Complete replacement code:**

```python
from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
```

**AFTER — literal combined context:**

```python
# Wire the completion UI, editor signals and asynchronous Jedi worker together.
from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PyQt5.QtWidgets import QApplication, QWidget

from code_intelligence.completion_data import (
    Snapshot,
```

**Explain and verify:** Use actual cursor-line geometry. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.07 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** module imports / top-level code. Replace only the exact OLD block below, retaining its indentation.

**Why:** Import the plain-result prefix cache.

**BEFORE — original neighboring context:**

```python
    should_complete,
)
from code_intelligence.completion_popup import CompletionPopup, ParameterPopup
from code_intelligence.completion_worker import CompletionWorker


class CompletionController(QObject):
    """Own one editor view's requests and popup's; never analyze code on GUI thread.
```

**Exact OLD block to replace:**

```python
from code_intelligence.completion_worker import CompletionWorker
```

**Complete replacement code:**

```python
from code_intelligence.completion_worker import CompletionWorker
from code_intelligence.completion_session import PrefixSession
```

**AFTER — literal combined context:**

```python
    should_complete,
)
from code_intelligence.completion_popup import CompletionPopup, ParameterPopup
from code_intelligence.completion_worker import CompletionWorker
from code_intelligence.completion_session import PrefixSession


class CompletionController(QObject):
    """Own one editor view's requests and popup's; never analyze code on GUI thread.
```

**Explain and verify:** Import the plain-result prefix cache. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.08 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → __init__. Replace only the exact OLD block below, retaining its indentation.

**Why:** Coalesce text/caret signals after Scintilla updates both text and position.

**BEFORE — original neighboring context:**

```python
        self._snapshot = None
        self._calls = ()
        self._inserting = False
        self._closing = False
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
```

**Exact OLD block to replace:**

```python
        self._closing = False
```

**Complete replacement code:**

```python
        self._closing = False
        self._session = None
        self._preview = False
        self._docs_ready = False
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(0)
        self.refresh_timer.timeout.connect(self._refresh_view)
```

**AFTER — literal combined context:**

```python
        self._snapshot = None
        self._calls = ()
        self._inserting = False
        self._closing = False
        self._session = None
        self._preview = False
        self._docs_ready = False
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(0)
        self.refresh_timer.timeout.connect(self._refresh_view)
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
```

**Explain and verify:** Coalesce text/caret signals after Scintilla updates both text and position. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.09 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → __init__. Replace only the exact OLD block below, retaining its indentation.

**Why:** Use a short configurable quiet period for fresh analysis; cached filtering has no such delay.

**BEFORE — original neighboring context:**

```python
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
        self.timer.timeout.connect(self._request)
        
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
```

**Exact OLD block to replace:**

```python
        self.timer.setInterval(180)
```

**Complete replacement code:**

```python
        self.timer.setInterval(70)
```

**AFTER — literal combined context:**

```python
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(70)
        self.timer.timeout.connect(self._request)
        
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
```

**Explain and verify:** Use a short configurable quiet period for fresh analysis; cached filtering has no such delay. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.10 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → __init__. Replace only the exact OLD block below, retaining its indentation.

**Why:** Wait briefly after selection before resolving/showing documentation.

**BEFORE — original neighboring context:**

```python
        
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
        self.detail_timer.setInterval(90)
        self.detail_timer.timeout.connect(self._request_details)
        
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
```

**Exact OLD block to replace:**

```python
        self.detail_timer.setInterval(90)
```

**Complete replacement code:**

```python
        self.detail_timer.setInterval(220)
```

**AFTER — literal combined context:**

```python
        
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
        self.detail_timer.setInterval(220)
        self.detail_timer.timeout.connect(self._request_details)
        
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
```

**Explain and verify:** Wait briefly after selection before resolving/showing documentation. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.11 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → __init__. Replace only the exact OLD block below, retaining its indentation.

**Why:** Track actual insertion/deletion boundaries before reusing cached rows.

**BEFORE — original neighboring context:**

```python
        self.detail_timer.setInterval(220)
        self.detail_timer.timeout.connect(self._request_details)
        
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        
```

**Exact OLD block to replace:**

```python
        editor.textChanged.connect(self.changed)
```

**Complete replacement code:**

```python
        editor.SCN_MODIFIED.connect(self._modified)
        editor.textChanged.connect(self.changed)
```

**AFTER — literal combined context:**

```python
        self.detail_timer.setInterval(220)
        self.detail_timer.timeout.connect(self._request_details)
        
        editor.SCN_MODIFIED.connect(self._modified)
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        
```

**Explain and verify:** Track actual insertion/deletion boundaries before reusing cached rows. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.12 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → apply_theme. Replace only the exact OLD block below, retaining its indentation.

**Why:** Apply theme to every surface and dismiss geometry based on the old font.

**BEFORE — original neighboring context:**

```python
        
    def apply_theme(self):
        """Refresh popup appearance after the existing editor theme is applied."""
        self.popup.apply_editor_theme(self.editor)
        
    
    def dismiss(self, *unused):
        """Hide UI and invalidate queued/in-flight work, including before it appears."""
```

**Exact OLD block to replace:**

```python
        self.popup.apply_editor_theme(self.editor)
```

**Complete replacement code:**

```python
        self.popup.apply_editor_theme(self.editor)
        self.parameters.apply_editor_theme(self.popup)
        self.dismiss()
```

**AFTER — literal combined context:**

```python
        
    def apply_theme(self):
        """Refresh popup appearance after the existing editor theme is applied."""
        self.popup.apply_editor_theme(self.editor)
        self.parameters.apply_editor_theme(self.popup)
        self.dismiss()
        
    
    def dismiss(self, *unused):
        """Hide UI and invalidate queued/in-flight work, including before it appears."""
```

**Explain and verify:** Apply theme to every surface and dismiss geometry based on the old font. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.13 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → dismiss. Replace only the exact OLD block below, retaining its indentation.

**Why:** Full dismissal remains the lifecycle boundary; it clears the cache and queued UI work.

**BEFORE — original neighboring context:**

```python
        self.popup.hide()
        self.parameters.hide()
        self._calls = ()
        self._snapshot = None
        
        
    def changed(self, *unused):
        """Restart the quiet-period timer; do not copy the full source per keystroke."""
        if self._inserting:
            return
        self.dismiss()
```

**Exact OLD block to replace:**

```python
        self._snapshot = None
        
        
    def changed(self, *unused):
```

**Complete replacement code:**

```python
        self._snapshot = None
        self._session = None
        self._preview = False
        self._docs_ready = False
        self.refresh_timer.stop()

    def changed(self, *unused):
```

**AFTER — literal combined context:**

```python
        self.popup.hide()
        self.parameters.hide()
        self._calls = ()
        self._snapshot = None
        self._session = None
        self._preview = False
        self._docs_ready = False
        self.refresh_timer.stop()

    def changed(self, *unused):
        """Restart the quiet-period timer; do not copy the full source per keystroke."""
        if self._inserting:
            return
        self.dismiss()
```

**Explain and verify:** Full dismissal remains the lifecycle boundary; it clears the cache and queued UI work. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.14 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → changed. Replace only the exact OLD block below, retaining its indentation.

**Why:** Separate invalidation of old requests from dismissal of compatible presentation.

**BEFORE — original neighboring context:**

```python
        self._docs_ready = False
        self.refresh_timer.stop()

    def changed(self, *unused):
        """Restart the quiet-period timer; do not copy the full source per keystroke."""
        if self._inserting:
            return
        self.dismiss()
        if self._available():
            self.timer.start()
            
    
    
    def _available(self):
        """Require a live focused Python vire with no selected replacement region."""
        e = self.editor
        return (not self._closing and not e._shutting_down and not e._loading_text and e.is_python_file and e.hasFocus() and not e.isReadOnly() and not e.hasSelectedText())
```

**Exact OLD block to replace:**

```python
    def changed(self, *unused):
        """Restart the quiet-period timer; do not copy the full source per keystroke."""
        if self._inserting:
            return
        self.dismiss()
        if self._available():
            self.timer.start()
            
    
    
```

**Complete replacement code:**

```python
    def _modified(self, position, modification, text, length, *unused):
        """Invalidate a prefix cache when actual edits touch another location.

        Scintilla also emits styling and BEFORE notifications. Only actual
        insertion/deletion changes move the tracked byte interval.
        """
        if self._session is not None:
            e = self.editor
            if modification & e.SC_MOD_INSERTTEXT:
                self._session.observe(position, length, True)
            elif modification & e.SC_MOD_DELETETEXT:
                self._session.observe(position, length, False)

    def changed(self, *unused):
        """Reject old replies immediately, but keep compatible cached rows visible.

        No whole-document copy happens here. The zero-delay timer combines
        textChanged and cursorPositionChanged into one local-line refresh.
        Full source capture occurs only for analysis or accepting a preview.
        """
        if self._inserting:
            return
        self._token += 1
        self.worker.invalidate()
        self._snapshot = None
        self._calls = ()
        self._docs_ready = False
        self.detail_timer.stop()
        self.popup.docs_window.hide()
        self.parameters.hide()
        self.timer.stop()
        if self._session is None or not self._session.valid:
            self.popup.hide()
        if self._available():
            self.refresh_timer.start()
        else:
            self.dismiss()

    def _refresh_view(self):
        """Filter locally after the caret settles, then schedule fresh inference."""
        if not self._available():
            self.dismiss()
            return
        rows = self._session.filtered(self.editor, self._context()) if self._session else None
        self._preview = rows is not None
        if rows:
            line, x = self._anchor()
            self.popup.show_items(rows, line, x, preserve=True)
        else:
            self.popup.hide()
        if rows is None:
            self._session = None
        self.timer.start()
```

**AFTER — literal combined context:**

```python
        self._docs_ready = False
        self.refresh_timer.stop()

    def _modified(self, position, modification, text, length, *unused):
        """Invalidate a prefix cache when actual edits touch another location.

        Scintilla also emits styling and BEFORE notifications. Only actual
        insertion/deletion changes move the tracked byte interval.
        """
        if self._session is not None:
            e = self.editor
            if modification & e.SC_MOD_INSERTTEXT:
                self._session.observe(position, length, True)
            elif modification & e.SC_MOD_DELETETEXT:
                self._session.observe(position, length, False)

    def changed(self, *unused):
        """Reject old replies immediately, but keep compatible cached rows visible.

        No whole-document copy happens here. The zero-delay timer combines
        textChanged and cursorPositionChanged into one local-line refresh.
        Full source capture occurs only for analysis or accepting a preview.
        """
        if self._inserting:
            return
        self._token += 1
        self.worker.invalidate()
        self._snapshot = None
        self._calls = ()
        self._docs_ready = False
        self.detail_timer.stop()
        self.popup.docs_window.hide()
        self.parameters.hide()
        self.timer.stop()
        if self._session is None or not self._session.valid:
            self.popup.hide()
        if self._available():
            self.refresh_timer.start()
        else:
            self.dismiss()

    def _refresh_view(self):
        """Filter locally after the caret settles, then schedule fresh inference."""
        if not self._available():
            self.dismiss()
            return
        rows = self._session.filtered(self.editor, self._context()) if self._session else None
        self._preview = rows is not None
        if rows:
            line, x = self._anchor()
            self.popup.show_items(rows, line, x, preserve=True)
        else:
            self.popup.hide()
        if rows is None:
            self._session = None
        self.timer.start()

    def _available(self):
        """Require a live focused Python vire with no selected replacement region."""
        e = self.editor
        return (not self._closing and not e._shutting_down and not e._loading_text and e.is_python_file and e.hasFocus() and not e.isReadOnly() and not e.hasSelectedText())
```

**Explain and verify:** Separate invalidation of old requests from dismissal of compatible presentation. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.15 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _request. Replace only the exact OLD block below, retaining its indentation.

**Why:** Manual requests must cancel a pending automatic request to avoid duplicate work.

**BEFORE — original neighboring context:**

```python
        """
        if not self._available():
            return
        e = self.editor
        code = e.text()
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line, column = cursor_coordinates(code, caret)
        prefix = code.encode('utf-8')[:caret].decode('utf-8').rsplit('\n', 1)[-1]
        path, root, interpreter = self._context()
```

**Exact OLD block to replace:**

```python
        e = self.editor
        code = e.text()
```

**Complete replacement code:**

```python
        self.refresh_timer.stop()
        self.timer.stop()
        e = self.editor
        code = e.text()
```

**AFTER — literal combined context:**

```python
        """
        if not self._available():
            return
        self.refresh_timer.stop()
        self.timer.stop()
        e = self.editor
        code = e.text()
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line, column = cursor_coordinates(code, caret)
        prefix = code.encode('utf-8')[:caret].decode('utf-8').rsplit('\n', 1)[-1]
        path, root, interpreter = self._context()
```

**Explain and verify:** Manual requests must cancel a pending automatic request to avoid duplicate work. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.16 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _point. Replace only the exact OLD block below, retaining its indentation.

**Why:** Remove guessed 24-pixel caret offsets.

**BEFORE — original neighboring context:**

```python
        return (self._available() and self._snapshot is snapshot and snapshot.token == self._token and self._context() == (snapshot.path, snapshot.root, snapshot.interpreter) and self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS) == snapshot.byte_caret)
    
    
    def _point(self):
        """Locate the caret in global screen coordinates using Scintilla messages."""
        e = self.editor
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        return e.mapToGlobal(QPoint(e.SendScintilla(e.SCI_POINTXFROMPOSITION, 0, caret), e.SendScintilla(e.SCI_POINTYFROMPOSITION, 0, caret) + 24))
    
    
    def _completed(self, snapshot, items):
        """Display names immediately; requests expensive metadata only after selection."""
        if not self._current(snapshot):
            return
```

**Exact OLD block to replace:**

```python
    def _point(self):
        """Locate the caret in global screen coordinates using Scintilla messages."""
        e = self.editor
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        return e.mapToGlobal(QPoint(e.SendScintilla(e.SCI_POINTXFROMPOSITION, 0, caret), e.SendScintilla(e.SCI_POINTYFROMPOSITION, 0, caret) + 24))
    
    
```

**Complete replacement code:**

```python
    def _anchor(self):
        """Return the full cursor-row rectangle and caret x in screen coordinates.

        SCI_TEXTHEIGHT follows zoom/font changes. Scintilla positions are
        relative to the viewport, so mapping from the outer frame is wrong.
        Reserving the complete horizontal row protects the whole current line.
        """
        e = self.editor
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line = e.SendScintilla(e.SCI_LINEFROMPOSITION, caret)
        x = e.SendScintilla(e.SCI_POINTXFROMPOSITION, 0, caret)
        y = e.SendScintilla(e.SCI_POINTYFROMPOSITION, 0, caret)
        height = e.SendScintilla(e.SCI_TEXTHEIGHT, line)
        origin = e.viewport().mapToGlobal(QPoint(0, y))
        return QRect(origin.x(), origin.y(), e.viewport().width(), max(1, height)), origin.x() + x
```

**AFTER — literal combined context:**

```python
        return (self._available() and self._snapshot is snapshot and snapshot.token == self._token and self._context() == (snapshot.path, snapshot.root, snapshot.interpreter) and self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS) == snapshot.byte_caret)
    
    
    def _anchor(self):
        """Return the full cursor-row rectangle and caret x in screen coordinates.

        SCI_TEXTHEIGHT follows zoom/font changes. Scintilla positions are
        relative to the viewport, so mapping from the outer frame is wrong.
        Reserving the complete horizontal row protects the whole current line.
        """
        e = self.editor
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line = e.SendScintilla(e.SCI_LINEFROMPOSITION, caret)
        x = e.SendScintilla(e.SCI_POINTXFROMPOSITION, 0, caret)
        y = e.SendScintilla(e.SCI_POINTYFROMPOSITION, 0, caret)
        height = e.SendScintilla(e.SCI_TEXTHEIGHT, line)
        origin = e.viewport().mapToGlobal(QPoint(0, y))
        return QRect(origin.x(), origin.y(), e.viewport().width(), max(1, height)), origin.x() + x

    def _completed(self, snapshot, items):
        """Display names immediately; requests expensive metadata only after selection."""
        if not self._current(snapshot):
            return
```

**Explain and verify:** Remove guessed 24-pixel caret offsets. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.17 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _completed. Replace only the exact OLD block below, retaining its indentation.

**Why:** Create a new cache only from accepted current results; keep ordinal ownership explicit.

**BEFORE — original neighboring context:**

```python
        if not self._current(snapshot):
            return
        if items:
            self.parameters.hide()
            self.popup.show_items(items, self._point())
            self.detail_timer.start()
        else:
            self.popup.hide()
            
            
```

**Exact OLD block to replace:**

```python
            self.parameters.hide()
            self.popup.show_items(items, self._point())
            self.detail_timer.start()
```

**Complete replacement code:**

```python
            self.parameters.hide()
            self._session = PrefixSession(snapshot, items)
            self._preview = False
            line, x = self._anchor()
            self.popup.show_items(items, line, x)
            self._docs_ready = False
            self.detail_timer.start()
```

**AFTER — literal combined context:**

```python
        if not self._current(snapshot):
            return
        if items:
            self.parameters.hide()
            self._session = PrefixSession(snapshot, items)
            self._preview = False
            line, x = self._anchor()
            self.popup.show_items(items, line, x)
            self._docs_ready = False
            self.detail_timer.start()
        else:
            self.popup.hide()
            
            
```

**Explain and verify:** Create a new cache only from accepted current results; keep ordinal ownership explicit. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.18 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _completed. Replace only the exact OLD block below, retaining its indentation.

**Why:** Empty current results must discard the previous candidates.

**BEFORE — original neighboring context:**

```python
            self.popup.show_items(items, line, x)
            self._docs_ready = False
            self.detail_timer.start()
        else:
            self.popup.hide()
            
            
    def _selection_changed(self):
        """Shows cached docs immediately; otherwise debounce rapid arrow navigation."""
        self.popup.show_details()
        self.detail_timer.start()
        
```

**Exact OLD block to replace:**

```python
        else:
            self.popup.hide()
            
            
    def _selection_changed(self):
```

**Complete replacement code:**

```python
        else:
            self._session = None
            self._preview = False
            self.popup.hide()

    def _selection_changed(self):
```

**AFTER — literal combined context:**

```python
            self.popup.show_items(items, line, x)
            self._docs_ready = False
            self.detail_timer.start()
        else:
            self._session = None
            self._preview = False
            self.popup.hide()

    def _selection_changed(self):
        """Shows cached docs immediately; otherwise debounce rapid arrow navigation."""
        self.popup.show_details()
        self.detail_timer.start()
        
```

**Explain and verify:** Empty current results must discard the previous candidates. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.19 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _selection_changed. Replace only the exact OLD block below, retaining its indentation.

**Why:** Even cached docs wait for a stable selection; fast arrow navigation stays quiet.

**BEFORE — original neighboring context:**

```python

    def _selection_changed(self):
        """Shows cached docs immediately; otherwise debounce rapid arrow navigation."""
        self.popup.show_details()
        self.detail_timer.start()
        
        
    def _request_details(self):
        """Resolve at most eight uncached visible rows, selected candidate first."""
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
```

**Exact OLD block to replace:**

```python
        self.popup.show_details()
        self.detail_timer.start()
        
        
    def _request_details(self):
```

**Complete replacement code:**

```python
        self._docs_ready = False
        self.popup.docs_window.hide()
        self.detail_timer.start()

    def _request_details(self):
```

**AFTER — literal combined context:**

```python

    def _selection_changed(self):
        """Shows cached docs immediately; otherwise debounce rapid arrow navigation."""
        self._docs_ready = False
        self.popup.docs_window.hide()
        self.detail_timer.start()

    def _request_details(self):
        """Resolve at most eight uncached visible rows, selected candidate first."""
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
```

**Explain and verify:** Even cached docs wait for a stable selection; fast arrow navigation stays quiet. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.20 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _request_details. Replace only the exact OLD block below, retaining its indentation.

**Why:** Show cached documentation only after the selection delay has elapsed.

**BEFORE — original neighboring context:**

```python
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
        wanted = self.popup.wanted_rows()
        item = self.popup.current_item()
        if wanted and item:
            self.worker.submit('details', snapshot, wanted, item.ordinal)
    
```

**Exact OLD block to replace:**

```python
        wanted = self.popup.wanted_rows()
```

**Complete replacement code:**

```python
        self._docs_ready = True
        self.popup.show_details()
        wanted = self.popup.wanted_rows()
```

**AFTER — literal combined context:**

```python
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
        self._docs_ready = True
        self.popup.show_details()
        wanted = self.popup.wanted_rows()
        item = self.popup.current_item()
        if wanted and item:
            self.worker.submit('details', snapshot, wanted, item.ordinal)
    
```

**Explain and verify:** Show cached documentation only after the selection delay has elapsed. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.21 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _detailed. Replace only the exact OLD block below, retaining its indentation.

**Why:** Prevent a late response from bypassing the new selection delay.

**BEFORE — original neighboring context:**

```python
            return
        self.popup.model.put_details(detail)
        current = self.popup.current_item()
        if current and current.ordinal == detail.ordinal:
            self.popup.show_details()
        self.detail_timer.start()
        
        
```

**Exact OLD block to replace:**

```python
        if current and current.ordinal == detail.ordinal:
```

**Complete replacement code:**

```python
        if self._docs_ready and current and current.ordinal == detail.ordinal:
```

**AFTER — literal combined context:**

```python
            return
        self.popup.model.put_details(detail)
        current = self.popup.current_item()
        if self._docs_ready and current and current.ordinal == detail.ordinal:
            self.popup.show_details()
        self.detail_timer.start()
        
        
```

**Explain and verify:** Prevent a late response from bypassing the new selection delay. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.22 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → _show_parameters. Replace only the exact OLD block below, retaining its indentation.

**Why:** Use the same protected row for parameter hints.

**BEFORE — original neighboring context:**

```python
    def _show_parameters(self):
        """Show current signatures only when no completion list is occupying the caret."""
        if self._calls and not self.popup.isVisible():
            self.parameters.show_signatures(self._calls, self._point(), self.popup)
        else:
            self.parameters.hide()
            
    
```

**Exact OLD block to replace:**

```python
            self.parameters.show_signatures(self._calls, self._point(), self.popup)
```

**Complete replacement code:**

```python
            line, x = self._anchor()
            self.parameters.show_signatures(self._calls, line, self.popup, x)
```

**AFTER — literal combined context:**

```python
    def _show_parameters(self):
        """Show current signatures only when no completion list is occupying the caret."""
        if self._calls and not self.popup.isVisible():
            line, x = self._anchor()
            self.parameters.show_signatures(self._calls, line, self.popup, x)
        else:
            self.parameters.hide()
            
    
```

**Explain and verify:** Use the same protected row for parameter hints. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.23 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → accept. Replace only the exact OLD block below, retaining its indentation.

**Why:** Accept a safe cached suggestion against a fresh source snapshot and updated prefix length.

**BEFORE — original neighboring context:**

```python
        Does not append parentheses or overwriting selected snippet placeholders.
        Uses UTF-8 target offset, so replacing a non-ASCII prefix stays correct.
        """
        snapshot = self._snapshot
        item = self.popup.current_item()
        if snapshot is None or item is None or not self._current(snapshot):
            self.dismiss()
            return
        start, end = replacement_range(snapshot, item)
        raw = item.insertion.encode('utf-8')
```

**Exact OLD block to replace:**

```python
        snapshot = self._snapshot
        item = self.popup.current_item()
        if snapshot is None or item is None or not self._current(snapshot):
```

**Complete replacement code:**

```python
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self._refresh_view()
        snapshot = self._snapshot
        item = self.popup.current_item()
        if self._preview and self._session is not None and self._available():
            rows = self._session.filtered(self.editor, self._context())
            if rows is None or item not in rows:
                self.dismiss()
                return
            code = self.editor.text()
            caret = self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS)
            line, column = cursor_coordinates(code, caret)
            path, root, interpreter = self._context()
            snapshot = Snapshot(self._token, code, path, root, interpreter, caret, line, column, True)
            self._snapshot = snapshot
        if snapshot is None or item is None or not self._current(snapshot):
```

**AFTER — literal combined context:**

```python
        Does not append parentheses or overwriting selected snippet placeholders.
        Uses UTF-8 target offset, so replacing a non-ASCII prefix stays correct.
        """
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self._refresh_view()
        snapshot = self._snapshot
        item = self.popup.current_item()
        if self._preview and self._session is not None and self._available():
            rows = self._session.filtered(self.editor, self._context())
            if rows is None or item not in rows:
                self.dismiss()
                return
            code = self.editor.text()
            caret = self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS)
            line, column = cursor_coordinates(code, caret)
            path, root, interpreter = self._context()
            snapshot = Snapshot(self._token, code, path, root, interpreter, caret, line, column, True)
            self._snapshot = snapshot
        if snapshot is None or item is None or not self._current(snapshot):
            self.dismiss()
            return
        start, end = replacement_range(snapshot, item)
        raw = item.insertion.encode('utf-8')
```

**Explain and verify:** Accept a safe cached suggestion against a fresh source snapshot and updated prefix length. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.24 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → handle_key. Replace only the exact OLD block below, retaining its indentation.

**Why:** Flush any queued filtering before Enter/Tab/navigation, including very fast key sequences.

**BEFORE — original neighboring context:**

```python
        otherwise the existing editor newline logic runs. Escape cancel even a 
        still-pending result. Ctrl+Shift+Space explicitly requests parameter help.
        """
        key, modifiers = event.key(), event.modifiers()
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) and self.editor.snippets.active:
            self.dismiss()
            return False
        if key == Qt.Key.Key_Space and modifiers == Qt.ControlModifier:
```

**Exact OLD block to replace:**

```python
        key, modifiers = event.key(), event.modifiers()
```

**Complete replacement code:**

```python
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self._refresh_view()
        key, modifiers = event.key(), event.modifiers()
```

**AFTER — literal combined context:**

```python
        otherwise the existing editor newline logic runs. Escape cancel even a 
        still-pending result. Ctrl+Shift+Space explicitly requests parameter help.
        """
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self._refresh_view()
        key, modifiers = event.key(), event.modifiers()
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) and self.editor.snippets.active:
            self.dismiss()
            return False
        if key == Qt.Key.Key_Space and modifiers == Qt.ControlModifier:
```

**Explain and verify:** Flush any queued filtering before Enter/Tab/navigation, including very fast key sequences. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.25 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → handle_key. Replace only the exact OLD block below, retaining its indentation.

**Why:** Escape also consumes a visible cached session.

**BEFORE — original neighboring context:**

```python
            self._request(offer=False)
            return True
        if key == Qt.Key.Key_Escape:
            active = self._snapshot is not None or self.timer.isActive()
            self.dismiss()
            return active
        if self.popup.isVisible() and modifiers == Qt.NoModifier:
            offsets = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1, Qt.Key.Key_PageUp: -6, Qt.Key.Key_PageDown: 6}
```

**Exact OLD block to replace:**

```python
            active = self._snapshot is not None or self.timer.isActive()
```

**Complete replacement code:**

```python
            active = self._snapshot is not None or self.timer.isActive() or self.popup.isVisible()
```

**AFTER — literal combined context:**

```python
            self._request(offer=False)
            return True
        if key == Qt.Key.Key_Escape:
            active = self._snapshot is not None or self.timer.isActive() or self.popup.isVisible()
            self.dismiss()
            return active
        if self.popup.isVisible() and modifiers == Qt.NoModifier:
            offsets = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1, Qt.Key.Key_PageUp: -6, Qt.Key.Key_PageDown: 6}
```

**Explain and verify:** Escape also consumes a visible cached session. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.26 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → eventFilter. Replace only the exact OLD block below, retaining its indentation.

**Why:** Clicks and scrolling in the detached docs pane must not dismiss the session.

**BEFORE — original neighboring context:**

```python
        """
        kind = event.type()
        if kind == QEvent.MouseButtonPress:
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
```

**Exact OLD block to replace:**

```python
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.parameters))
```

**Complete replacement code:**

```python
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.popup.docs_window, self.parameters))
```

**AFTER — literal combined context:**

```python
        """
        kind = event.type()
        if kind == QEvent.MouseButtonPress:
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.popup.docs_window, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
```

**Explain and verify:** Clicks and scrolling in the detached docs pane must not dismiss the session. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.27 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → __init__. Replace only the exact OLD block below, retaining its indentation.

**Why:** Dismiss geometry when Scintilla zoom changes the cursor-row height.

**BEFORE — original neighboring context:**

```python
        editor.SCN_MODIFIED.connect(self._modified)
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        
        self.worker.completed.connect(self._completed)
        self.worker.signatures.connect(self._signatures)
```

**Exact OLD block to replace:**

```python
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
```

**Complete replacement code:**

```python
        editor.SCN_ZOOM.connect(self.dismiss)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
```

**AFTER — literal combined context:**

```python
        editor.SCN_MODIFIED.connect(self._modified)
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.SCN_ZOOM.connect(self.dismiss)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        
        self.worker.completed.connect(self._completed)
        self.worker.signatures.connect(self._signatures)
```

**Explain and verify:** Dismiss geometry when Scintilla zoom changes the cursor-row height. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.28 — REPLACE `code_intelligence/completion_controller.py`

**Operation:** REPLACE. **File:** `code_intelligence/completion_controller.py`.

**Where:** CompletionController → eventFilter. Replace only the exact OLD block below, retaining its indentation.

**Why:** A splitter can resize the editor without resizing the main window; discard the old popup geometry.

**BEFORE — original neighboring context:**

```python
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.popup.docs_window, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
        return False
    
    
```

**Exact OLD block to replace:**

```python
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
```

**Complete replacement code:**

```python
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut, QEvent.Resize, QEvent.Move)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
```

**AFTER — literal combined context:**

```python
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.popup.docs_window, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut, QEvent.Resize, QEvent.Move)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
        return False
    
    
```

**Explain and verify:** A splitter can resize the editor without resizing the main window; discard the old popup geometry. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.29 — REPLACE `code_intelligence/documentation_popup.py`

**Operation:** REPLACE. **File:** `code_intelligence/documentation_popup.py`.

**Where:** DocumentationPopup → eventFilter. Replace only the exact OLD block below, retaining its indentation.

**Why:** Retire the legacy right-click documentation event filter before tab destruction, as required by the observed Qt cleanup failure.

**BEFORE — original neighboring context:**

```python
        self.hide()
        self.dismissed.emit()
        
    def eventFilter(self, watched, event):
        """
        Dismiss on left-click; reserve a heading drag for moving the window.
        
        A heading press is resolved on release: a click dismisses, a drag mooves.
```

**Exact OLD block to replace:**

```python
    def eventFilter(self, watched, event):
```

**Complete replacement code:**

```python
    def shutdown(self):
        """Detach the application-wide filter before editor/Qt object teardown.

        Hiding a widget does not remove an application event filter. Explicit
        removal stops callbacks during asynchronous editor shutdown and Python
        wrapper collection. Repeated removal is harmless.
        """
        QApplication.instance().removeEventFilter(self)
        self.dismiss()

    def eventFilter(self, watched, event):
```

**AFTER — literal combined context:**

```python
        self.hide()
        self.dismissed.emit()
        
    def shutdown(self):
        """Detach the application-wide filter before editor/Qt object teardown.

        Hiding a widget does not remove an application event filter. Explicit
        removal stops callbacks during asynchronous editor shutdown and Python
        wrapper collection. Repeated removal is harmless.
        """
        QApplication.instance().removeEventFilter(self)
        self.dismiss()

    def eventFilter(self, watched, event):
        """
        Dismiss on left-click; reserve a heading drag for moving the window.
        
        A heading press is resolved on release: a click dismisses, a drag mooves.
```

**Explain and verify:** Retire the legacy right-click documentation event filter before tab destruction, as required by the observed Qt cleanup failure. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.30 — REPLACE `python_editor/pythoneditor.py`

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`.

**Where:** PythonEditor → shutdown. Replace only the exact OLD block below, retaining its indentation.

**Why:** Call the new cleanup boundary from the existing asynchronous editor shutdown path.

**BEFORE — original neighboring context:**

```python
            if hasattr(self, 'completion'):
                self.completion.shutdown()
            self.folding_controller._timer.stop()
            if self.is_python_file:
                self.documentation_popup.dismiss()
                self._dismiss_signature()
            for timer_name in ("_ruff_hover_timer",):
                timer = getattr(self, timer_name, None)
                if timer is not None:
                    timer.stop()
```

**Exact OLD block to replace:**

```python
            if self.is_python_file:
                self.documentation_popup.dismiss()
                self._dismiss_signature()
```

**Complete replacement code:**

```python
            if self.is_python_file:
                self.documentation_popup.shutdown()
                self._dismiss_signature()
```

**AFTER — literal combined context:**

```python
            if hasattr(self, 'completion'):
                self.completion.shutdown()
            self.folding_controller._timer.stop()
            if self.is_python_file:
                self.documentation_popup.shutdown()
                self._dismiss_signature()
            for timer_name in ("_ruff_hover_timer",):
                timer = getattr(self, timer_name, None)
                if timer is not None:
                    timer.stop()
```

**Explain and verify:** Call the new cleanup boundary from the existing asynchronous editor shutdown path. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.31 — REPLACE `tests/test_rich_completion.py`

**Operation:** REPLACE. **File:** `tests/test_rich_completion.py`.

**Where:** DataTests → test_trigger. Replace only the exact OLD block below, retaining its indentation.

**Why:** Update the old test expectation because first-character triggering is an intentional policy change.

**BEFORE — original neighboring context:**

```python
        self.assertTrue(should_complete('self.'))
        self.assertTrue(should_complete('    grö'))
        self.assertFalse(should_complete('f('))
        self.assertFalse(should_complete('a'))

    def test_replace_unicode_middle(self):
        code = 'ä = "😀"; größe'
        caret = len('ä = "😀"; grö'.encode())
```

**Exact OLD block to replace:**

```python
        self.assertFalse(should_complete('a'))
```

**Complete replacement code:**

```python
        self.assertTrue(should_complete('a'))
```

**AFTER — literal combined context:**

```python
        self.assertTrue(should_complete('self.'))
        self.assertTrue(should_complete('    grö'))
        self.assertFalse(should_complete('f('))
        self.assertTrue(should_complete('a'))

    def test_replace_unicode_middle(self):
        code = 'ä = "😀"; größe'
        caret = len('ä = "😀"; grö'.encode())
```

**Explain and verify:** Update the old test expectation because first-character triggering is an intentional policy change. Read the corresponding method explanation in Sections 2 and 4. Complete the remaining connected edits before launching the app, then run the focused suite from Section 6. The complete final state was tested; a half-applied controller is not a runnable milestone.


### Implementation step 7.32 — CREATE `tests/test_rich_completion_experience.py`

**Operation:** CREATE. **File:** `tests/test_rich_completion_experience.py`.

**Where:** Create this exact project-relative path; create its parent directory only if absent.

**Why:** Protect the new behavior while retaining the baseline completion regressions.

**BEFORE:** This file does not exist in the inspected baseline.

**Complete code to ADD / literal AFTER:** The following block is the entire new file.

```python
"""Behavioral regressions for compact completion and protected cursor rows.

Run: python -m pytest tests/test_rich_completion.py
     tests/test_rich_completion_regression.py tests/test_rich_completion_experience.py -q
"""
import unittest
from types import SimpleNamespace

from PyQt5.QtCore import QPoint, QRect, QSize, Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest

from code_intelligence.completion_data import Details, Suggestion, should_complete
from code_intelligence.completion_presentation import safe_popup_rect, beside_rect, signature_markup
from code_intelligence.completion_session import PrefixSession
import test_rich_completion as harness

APP = harness.APP
snapshot = harness.snapshot
pump_until = harness.pump_until


class GeometryTests(unittest.TestCase):
    """Test geometry without depending on the test machine's monitor layout."""
    def test_all_edges_negative_monitor_and_large_font_rows(self):
        for area in (QRect(0, 0, 1920, 1080), QRect(-1280, -100, 1280, 1024), QRect(0, 0, 320, 180)):
            for height in (18, 36, 60):
                for y in (area.top(), area.center().y(), area.bottom() - height + 1):
                    line = QRect(area.left(), y, area.width(), height)
                    for x in (area.left(), area.right()):
                        result = safe_popup_rect(area, line, x, QSize(560, 300))
                        if result is not None:
                            self.assertTrue(area.contains(result))
                            self.assertFalse(line.intersects(result))
                            docs = beside_rect(area, line, result, QSize(420, 260))
                            if docs is not None:
                                self.assertTrue(area.contains(docs))
                                self.assertFalse(docs.intersects(line))
                                self.assertFalse(docs.intersects(result))

    def test_impossible_space_hides_instead_of_covering_line(self):
        area = QRect(0, 0, 300, 50)
        self.assertIsNone(safe_popup_rect(area, QRect(0, 10, 300, 30), 100, QSize(200, 100)))

    def test_long_signature_escapes_html_and_uses_current_colors(self):
        html = signature_markup('def f(name="<tag>", count=42):',
                                {'default': '#cccccc', 'keyword': '#112233', 'string': '#445566'})
        self.assertIn('#112233', html)
        self.assertIn('#445566', html)
        self.assertNotIn('<tag>', html)
        self.assertIn('&lt;tag&gt;', html)

    def test_single_unicode_letter_and_underscore_trigger(self):
        for prefix in ('s', '_', 'ö', '  a', 'obj.'):
            self.assertTrue(should_complete(prefix))
        for prefix in (' ', '(', ',', '1'):
            self.assertFalse(should_complete(prefix))


class ExperienceTests(unittest.TestCase):
    """Actual Scintilla notifications, keyboard handling and asynchronous Jedi."""
    setUp = harness.ControllerTests.setUp
    close_editor = harness.ControllerTests.close_editor
    install_result = harness.ControllerTests.install_result

    def cached(self):
        s = self.install_result('p', item=Suggestion(0, 'print', 'print', 'function', 1))
        rows = (Suggestion(0, 'print', 'print', 'function', 1),
                Suggestion(1, 'property', 'property', 'class', 1))
        self.c._completed(s, rows)
        self.c.detail_timer.stop()
        return s

    def test_typing_filters_without_waiting_for_jedi_and_accepts_new_prefix(self):
        self.cached()
        self.c.worker.submit = lambda *args: None
        QTest.keyClicks(self.editor, 'ri')
        APP.processEvents()
        self.assertTrue(self.c.popup.isVisible())
        self.assertEqual([row.name for row in self.c.popup.model.items], ['print'])
        self.assertEqual(self.c.popup.current_item().prefix_length, 3)
        self.c.accept()
        self.assertEqual(self.editor.text(), 'print')
        self.editor.undo()
        self.assertEqual(self.editor.text(), 'pri')

    def test_backspace_restores_candidates_from_original_session(self):
        self.cached()
        QTest.keyClicks(self.editor, 'ri')
        APP.processEvents()
        QTest.keyClick(self.editor, Qt.Key_Backspace)
        QTest.keyClick(self.editor, Qt.Key_Backspace)
        APP.processEvents()
        self.assertEqual([row.name for row in self.c.popup.model.items], ['print', 'property'])
        QTest.keyClick(self.editor, Qt.Key_Backspace)
        APP.processEvents()
        self.assertFalse(self.c.popup.isVisible())

    def test_dot_discards_name_cache_and_requests_new_member_context(self):
        self.cached()
        QTest.keyClicks(self.editor, '.')
        APP.processEvents()
        self.assertIsNone(self.c._session)
        self.assertFalse(self.c.popup.isVisible())

    def test_edit_outside_prefix_cannot_reuse_cache(self):
        self.install_result('value = 1\np', item=Suggestion(0, 'print', 'print', 'function', 1))
        self.editor.insertAt('x', 0, 0)
        APP.processEvents()
        self.assertIsNone(self.c._session)
        self.assertFalse(self.c.popup.isVisible())

    def test_cached_accept_after_environment_change_is_rejected(self):
        self.cached()
        QTest.keyClicks(self.editor, 'r')
        APP.processEvents()
        self.editor.python_runner = SimpleNamespace(interpreter='different')
        self.c.accept()
        self.assertEqual(self.editor.text(), 'pr')

    def test_first_character_gets_real_local_function(self):
        self.editor.setText('def sample():\n    pass\n')
        self.editor.setCursorPosition(2, 0)
        QTest.keyClicks(self.editor, 's')
        pump_until(lambda: self.c.popup.isVisible())
        self.assertIn('sample', [r.name for r in self.c.popup.model.items])

    def test_cursor_row_and_focus_are_protected(self):
        self.cached()
        line, x = self.c._anchor()
        self.assertFalse(self.c.popup.geometry().intersects(line))
        self.assertTrue(self.editor.hasFocus())

    def test_cached_docs_wait_for_stable_selection(self):
        self.cached()
        self.c.popup.model.put_details(Details(0, ('print(value)',), 'builtins.print', 'Docs', True))
        self.c._selection_changed()
        self.assertFalse(self.c.popup.docs_window.isVisible())
        self.assertFalse(self.c._docs_ready)
        self.c._request_details()
        self.assertTrue(self.c._docs_ready)
        self.assertIn('Docs', self.c.popup.docs.toPlainText())
        if self.c.popup.docs_window.isVisible():
            line, x = self.c._anchor()
            self.assertFalse(self.c.popup.docs_window.geometry().intersects(line))

    def test_late_details_do_not_break_new_selection_delay(self):
        s = self.cached()
        self.c._selection_changed()
        self.c._detailed(s, Details(0, ('print(value)',), 'builtins.print', 'Docs', True))
        self.assertFalse(self.c.popup.docs_window.isVisible())

    def test_light_theme_applies_to_parameter_frame_and_browser(self):
        lexer = SimpleNamespace(defaultPaper=lambda: QColor('#fafafa'),
                                defaultColor=lambda: QColor('#112233'))
        self.editor.py_lexer = lexer
        self.c.apply_theme()
        self.assertIn('#fafafa', self.c.parameters.styleSheet())
        self.assertIn('#112233', self.c.parameters.browser.styleSheet())

    def test_cached_unicode_acceptance_uses_updated_byte_range(self):
        self.install_result('ö', item=Suggestion(0, 'öffnen', 'öffnen', 'function', 1))
        self.editor.insert('f')
        self.editor.setCursorPosition(0, 2)
        APP.processEvents()
        self.c.accept()
        self.assertEqual(self.editor.text(), 'öffnen')

    def test_new_result_preserves_selection_by_symbol_not_ordinal(self):
        s = self.cached()
        self.c.popup.move_selection(1)
        self.c._completed(s, (Suggestion(0, 'property', 'property', 'class', 1),
                              Suggestion(1, 'print', 'print', 'function', 1)))
        self.assertEqual(self.c.popup.current_item().name, 'property')
        self.assertEqual(self.c.popup.model.details, {})

    def test_zoom_and_editor_resize_dismiss_old_geometry(self):
        self.cached()
        self.editor.zoomIn()
        self.assertFalse(self.c.popup.isVisible())
        self.cached()
        self.editor.resize(650, 450)
        APP.processEvents()
        self.assertFalse(self.c.popup.isVisible())

    def test_shutdown_stops_queued_refresh_and_detached_docs(self):
        self.cached()
        self.c.refresh_timer.start()
        self.c.shutdown()
        self.assertFalse(self.c.refresh_timer.isActive())
        self.assertFalse(self.c.popup.docs_window.isVisible())


class LegacyPopupLifetimeTests(unittest.TestCase):
    setUp = harness.RealEditorTests.setUp
    close_editor = harness.RealEditorTests.close_editor

    def test_shutdown_removes_legacy_documentation_filter(self):
        dismissed = []
        self.editor.documentation_popup.dismissed.connect(lambda: dismissed.append(True))
        self.editor.shutdown()
        dismissed.clear()
        QTest.mouseClick(self.editor.viewport(), Qt.LeftButton, pos=QPoint(20, 20))
        APP.processEvents()
        self.assertEqual(dismissed, [])


if __name__ == '__main__':
    unittest.main()
```

**Explain and verify:** Run the focused pytest command in Section 6. The module reuses fixture methods from the existing test_rich_completion module; it does not copy or silently replace the existing tests. Geometry tests do not need a real monitor, while interaction tests use actual Scintilla notifications. The filename keeps the repository's existing QtWebEngine-before-QApplication test collection order intact.


### Implementation step 7.33 — CREATE `tools/benchmark_completion_experience.py`

**Operation:** CREATE. **File:** `tools/benchmark_completion_experience.py`.

**Where:** Create this exact project-relative path; create its parent directory only if absent.

**Why:** Record actual-buffer timings separately from correctness tests.

**BEFORE:** This file does not exist in the inspected baseline.

**Complete code to ADD / literal AFTER:** The following block is the entire new file.

```python
"""Measure one actual main.py buffer; run each implementation in a fresh process."""
import json
import sys
import time
from pathlib import Path
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(root))

from python_editor.pythoneditor import PythonEditor
from python_editor.custompythonlexer import _HAS_CYTHON

app = QApplication([])
editor = PythonEditor(path=root / 'main.py')
editor.resize(1000, 700)
editor.show(); editor.activateWindow(); editor.setFocus()
def until(predicate):
    stop = time.perf_counter() + 35
    while time.perf_counter() < stop:
        app.processEvents()
        if predicate():
            return
        QTest.qWait(2)
    raise RuntimeError('Timed out')
until(editor.hasFocus)
source = (root / 'main.py').read_text()
results = []
try:
    for sample in ('cold', 'warm'):
        editor.setTextSafely(source + '\nMainWindow._di')
        end = len(editor.text().encode())
        editor.SendScintilla(editor.SCI_SETSEL, end, end)
        editor.completion.dismiss()
        ticks = [time.perf_counter()]
        heartbeat = QTimer(); heartbeat.setInterval(10)
        heartbeat.timeout.connect(lambda: ticks.append(time.perf_counter()))
        heartbeat.start()
        start = time.perf_counter()
        editor.completion._request(manual=True)
        until(lambda: editor.completion.popup.isVisible())
        initial = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        QTest.keyClicks(editor, 's')
        until(lambda: editor.completion.popup.isVisible() and
              any(i.name == '_discover_workspace_root' and i.prefix_length == 4
                  for i in editor.completion.popup.model.items))
        filtered = (time.perf_counter() - start) * 1000
        ticks.append(time.perf_counter()); heartbeat.stop()
        results.append(dict(sample=sample, manual_initial_ms=round(initial, 2),
                            type_and_filter_ms=round(filtered, 2),
                            max_heartbeat_gap_ms=round(max(b-a for a,b in zip(ticks,ticks[1:]))*1000, 2)))
        editor.completion.dismiss()
        until(lambda: not any(w.isRunning() for w in editor._analysis_workers()))
    print(json.dumps(dict(lines=len(source.splitlines()),bytes=len(source.encode()),
                          compiled_lexer=_HAS_CYTHON, results=results),indent=2))
finally:
    editor.shutdown()
    until(lambda: not any(w.isRunning() for w in editor._analysis_workers()))
    editor.close(); app.processEvents()
```

**Explain and verify:** From the repository root run `python tools/benchmark_completion_experience.py .`. The argument selects the checkout being measured and is inserted into sys.path before PythonEditor is imported. Run each checkout in a separate process, sequentially. A 35-second deadline reports an explicit failure rather than waiting indefinitely. The finally block shuts workers down before closing the editor.



### Final installation checkpoint

Run the commands in Section 6 after all steps. Verify your own Windows screen edges, theme changes and monitor scaling before considering the UX finished. Keep the timing JSON so you can distinguish cache improvements from analysis latency.

**Implemented here:** first-character triggers; safe cached filtering and acceptance; compact rows; delayed separate documentation; theme-colored signatures; content-sized hints; current-row exclusion; lifecycle cleanup; regressions and a timing tool.

**Still to verify on your machine:** Windows focus/window behavior, multiple monitors/DPI, compiled-lexer performance and your personal theme readability. The learning exercises remain yours to complete.
