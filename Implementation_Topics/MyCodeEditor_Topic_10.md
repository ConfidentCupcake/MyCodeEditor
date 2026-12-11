# CHAPTER 10: Document Overview Minimap

Implementation guide for **Markdown-PythonEditor / MyCodeEditor** · Expanded teaching edition · 19 November 2026.

**Revision scope:** More detailed teaching and docstrings; executable behavior and source baseline remain those of the attached guide. If you already installed the original implementation, these changes are documentation-only: do not repeat its imports, constructors, signal connections, or installer calls. Update the docstrings in the existing minimap class/methods and three MainWindow helpers using the complete documented definitions below. If you have not installed it, follow all numbered steps once.

## Source baseline and prerequisites

Inspected repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor). Exact baseline: [`main` at `19c86d5b15e2`](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332). Your local working copy may contain newer changes. Compare the quoted BEFORE blocks before editing; if they differ, stop that replacement and reconcile the source. Do not replace entire old constructors from the uploaded 63-topic guide.

This guide is **proposed, not applied to your repository**. It adapts the requested section of `MyCodeEditor_63_Topic.md` to inspected source. Recommended order for the three delivered guides: **10 → 19 → 20**. The edits use separate anchors and also apply independently to this baseline. Topic 20 can follow Topic 19 as in your original curriculum; no other unfinished topics are required.

Your reported progress is Topics 18 through 09 in the original contents order. The inspected source contains document/view tracking, snippets, folding, file watching, settings, menus and the command palette. No `AGENTS.md` or README exists in the inspected repository tree. The new module for this topic does not exist there.

Prerequisites: Python 3.11+, the project's existing PyQt5/QScintilla environment, basic classes, methods and signal connections. Run commands from your repository root with your existing virtual environment activated. No new dependency is required; `pyproject.toml` already discovers `side_bar_widgets*` and `code_settings*`.

## Feature, objectives and acceptance milestone

Build a per-editor document overview that follows edits and scrolling, supports click/drag navigation, and remembers its global visibility preference. It is a line-density overview, not a second editable source document or a syntax-colored thumbnail.

**Milestone:** Show Minimap works for Python and Markdown, a split view owns its own marker and scroll position, theme changes recolor the overview, and closing tabs stops its callbacks.

After the lesson you should be able to explain the ownership of the new UI, trace its signals to the existing application, and verify that closing or switching documents preserves the existing lifecycle.

## Differences from the uploaded guide

| Area | Uploaded guide | Adaptation to current source |
| --- | --- | --- |
| Cache | Reads text for every line | Samples at most 2,048 native line lengths, also bounded by viewport height. |
| Geometry | Overlay uses full editor bounds | Overlay uses the viewport so native scrollbars remain usable. |
| Lifecycle | Stops a private timer | Public idempotent shutdown disconnects owned signals and restores the margin. |
| Large files | Mentions a later large-file mode | No such switch exists in this baseline; bounded sampling avoids inventing one. |
| Package spelling | Older cumulative blocks use `code_inteligence` | The inspected project uses `code_intelligence`; retain it. |
| Integration style | Large cumulative replacement methods | Small exact edits preserve your newer folding and settings fixes. |

## LESSON 10.01: Understand the design

A document line is a source-code line. A display row is a row actually drawn by Scintilla. Folding removes display rows; wrapping adds them. The minimap's vertical scale uses document lines, so the viewport marker and navigation must convert between these coordinate systems.

Each editor owns one small QWidget. A single-shot timer coalesces edits, and a cache stores sampled line lengths. Painting uses that cache; scrolling only moves the viewport marker. Qt parenting handles widget deletion, while explicit shutdown stops callbacks before Python worker retirement finishes.

An alternative is a second QScintilla view sharing the document. That can show colored miniature text, but requires managing lexer, zoom, focus, scrolling and document ownership. This lesson keeps the uploaded topic's lightweight overview design.

### Small example — theory only

Do not paste this example into the project. It is a standalone Python concept demonstration:

```python
total_lines = 1000
height = 200
pointer_y = 50
line = min(total_lines - 1, max(0, pointer_y * total_lines // height))
print(line)  # 250
```

### Code walkthrough

`total_lines` and `height` define the scale. Multiplication converts pixels into a fraction of the document; `//` rounds down. `max` prevents negative lines; `min` prevents selecting beyond the last line. The production `_navigate` method also unfolds the target and converts it into a display row.

In the implementation, `super().__init__(editor.viewport())` establishes ownership and keeps the overlay inside the text viewport, clear of scrollbars. `*args` accepts extra Qt signal arguments. `QTimer.setSingleShot(True)` makes each edit burst cause one rebuild. `SCI_LINELENGTH` reads a byte count without copying text; it includes newline bytes, so strokes are approximate density. `QRectF` preserves fractional marker positions. `event.buttons() & Qt.LeftButton` tests whether the left button is held while dragging.

## LESSON 10.02: Ownership, state and event flow

The following walkthrough is preparation for the numbered implementation steps. Read the methods in small groups; the complete new-file block in Step 10.01 remains the authoritative copyable installation. The executable logic is unchanged from the attached guide. This revision adds documentation and explanation, not a new feature design.

### Objects and responsibilities

| Object | Owns / manages | Must not do |
| --- | --- | --- |
| `MainWindow` | Global preference, action, theme integration, editor enumeration | Share one minimap widget between tabs |
| `PythonEditor` / `MarkdownEditor` | One view, its viewport and minimap lifetime | Let retired views keep refreshing |
| `EditorMinimap` | Cached density samples and navigation for one view | Create an independent editable document |
| `QTimer` | A pending single-shot refresh timeout | Run a second event loop or worker thread |
| Scintilla | Text, fold state, native line/display coordinates | Be bypassed with guessed scroll offsets |

Qt signal delivery and this timer run on the GUI thread. Debouncing reduces how often work occurs; it does not make that work asynchronous. Bounded sampling limits the number of native length queries per refresh.

### State variables — why they are separate

| Field | Meaning | Example transition |
| --- | --- | --- |
| `_enabled` | User preference for this view | Menu toggle updates it |
| `_closed` | Callback lifetime has ended | Shutdown sets it permanently |
| `_dirty` | Cached lengths need rebuilding | Editing sets it; rebuilding clears it |
| `_samples` | List of `(document_line, byte_length)` tuples | Replaced after the timeout |
| `_original_margin` | Padding before installing the feature | Restored when hiding or closing |
| `_width` | Preferred map width after clamping | Default 96 logical pixels |
| `_connections` | Exact signal/slot pairs to disconnect | Cleared during shutdown |

An enabled hidden tab can have `_enabled=True`, `_dirty=True`, and `isVisible()==False` simultaneously. That combination is correct: remember the user's choice, defer the stale cache work, and rebuild when the tab returns.

### Connection map

| Trigger | Receiver | Result |
| --- | --- | --- |
| Menu `toggled(bool)` | `_toggle_minimap` | Save setting, update every view |
| `_connect_editor` | `_apply_minimap` | Initialize a newly connected view |
| `_apply_editor_settings` | `_apply_minimap` | Read colors from the replacement lexer |
| Editor `textChanged` | `schedule_refresh` | Mark dirty and restart the timer |
| `setTextSafely` completion | `schedule_refresh` | Cover loads where signals were blocked |
| Timer `timeout` | `_rebuild_cache` | Read bounded samples and request paint |
| Scrollbar / `SCN_UPDATEUI` | `_repaint` | Update marker without resampling |
| Viewport resize | `eventFilter` | Reposition and resample for new height |
| Hidden tab becomes visible | `showEvent` | Resume deferred refresh |
| Mouse press / drag | `_navigate` | Convert coordinates and scroll |
| Editor shutdown | `shutdown` | Stop timer, remove filter, disconnect |

### Trace one edit through the system

1. The editor changes text and emits `textChanged`.
2. `schedule_refresh` marks the cache dirty and restarts its timer if visible.
3. A second keystroke before timeout restarts the same timer; it does not create another timer.
4. After approximately 180 ms without another restart, Qt emits `timeout`.
5. `_rebuild_cache` collects bounded source-line lengths and calls `update()`.
6. Qt eventually calls `paintEvent`, which paints the cache and current viewport marker.

If the user hides the tab before timeout, `_rebuild_cache` returns with `_dirty` still true. The next show event schedules the unfinished work. Timer timing is approximate because the GUI event loop must be free to deliver it.

## LESSON 10.03: Read the widget method by method

### 1. `EditorMinimap` — Represent one editor view as a sampled document-density overview.

A class groups the state and behavior that must travel together. Here every editor view needs its own geometry, scroll marker, timer and cache, even when two views share document text. QWidget supplies geometry, painting and input dispatch. Inheriting it avoids adding another editing engine. The class does not read files, save documents or run Ruff.

### 2. `__init__` — Initialize the per-view widget, cache state, timer, and signal subscriptions.

The first super call initializes the Qt base class and assigns the viewport parent. Its coordinate system excludes the editor scrollbars. The width clamp prevents unusably thin or excessively wide requests. `_original_margin` records the pre-feature right padding so hiding can restore it. `_enabled` is the preference, `_closed` is the lifetime guard, and `_dirty` says the sample cache needs rebuilding. `_samples` starts empty. NoFocus keeps a click from taking keyboard focus away from typing. The timer is single-shot: each start restarts a 180 ms delay. The connection list stores the exact signal/slot pairs needed later for disconnection. Installing the event filter observes viewport resize; hide makes the initial state explicit.

### 3. `set_colors` — Replace the cached paint colors and request a repaint.

QColor(...) stores a color value rather than retaining a mutable caller-owned color object. `update()` requests painting later through Qt; it does not directly call paintEvent. Rebuilding samples would waste work because a theme change changes appearance, not source-line lengths. The viewport highlight remains the translucent color set in the constructor.

### 4. `set_map_visible` — Apply the visibility preference and reserve or release editor text space.

The closed guard makes late preference application harmless. Scintilla receives the original margin plus map width while enabled; it gets precisely the original margin on disable. The `0` argument occupies the unused wParam position of SCI_SETMARGINRIGHT, while the margin belongs in lParam. Geometry is updated before showing. `raise_()` places the child above the viewport painting; the underscore avoids Python’s reserved word `raise`. Enabling calls schedule_refresh rather than scanning immediately. Disabling stops the timer but keeps dirty state, so showing later can catch up.

### 5. `schedule_refresh` — Mark cached samples stale and debounce a visible refresh.

A leading underscore is a naming convention, not access control. `_dirty = True` records a content obligation even when hidden. Checking both `_enabled` and `isVisible()` avoids background work for inactive tabs. Repeated timer.start calls postpone the timeout until edits settle. This is debounce, not throttle: uninterrupted typing can postpone rebuilding indefinitely, which is acceptable for an approximate overview. `*args` collects positional arguments into a tuple; ignoring them lets this method serve signals with payloads as well as direct calls.

### 6. `_repaint` — Request an updated viewport marker without rebuilding the density cache.

Scrolling changes the visible region but usually not document density. A cheap repaint therefore suffices. SCN_UPDATEUI also catches Scintilla view updates such as folding or wrapping that alter coordinate mappings. The callback ignores specific update flags because paintEvent always computes the marker from current state. Qt can combine repeated update requests; this method is not an immediate redraw loop.

### 7. `_update_geometry` — Align the overview with the right edge of the editor viewport.

The child’s x position is viewport.width minus the actual map width. Its top is zero and its height matches the viewport. Using the viewport instead of the outer editor avoids covering native scrollbars. `min` prevents a negative x coordinate in very small panes. Qt uses logical pixels here, so a 96-pixel width participates in high-DPI scaling normally.

### 8. `eventFilter` — Observe viewport resize events while preserving normal event delivery.

Qt sends events to installed filters before normal object handling. This filter is installed only on one viewport, so a watched-object comparison is unnecessary here. On resize it updates the map bounds and invalidates the cache because a taller map can display more samples. Delegating to super instead of returning True allows normal resizing to continue. Returning True would consume the event and could interfere with the editor.

### 9. `showEvent` — Schedule deferred sample work when a hidden overview becomes visible.

Qt calls showEvent; application code normally does not call it directly. A map can become visible because its parent tab becomes current, not only because the menu was toggled. Dirty state from hidden edits survives until this point. Calling super first preserves the inherited handler, then schedule_refresh checks the lifetime and preference guards again.

### 10. `_rebuild_cache` — Sample bounded native source-line lengths after the debounce timeout.

The early return avoids executing queued work after the map became hidden or closed. `max(1, ...)` makes division safe even before layout gives a nonzero height. `count` is limited by document lines, widget height and SAMPLE_LIMIT=2048. Each loop iteration maps a sample index evenly across the source document. With more than one sample, the first is line 0 and the final sample is total-1. With one sample, the denominator guard chooses line 0. SCI_LINELENGTH returns a byte count without constructing a Python string of that line. Capping to 120 bounds stroke width information. Clearing `_dirty` only after the cache is complete prevents a hidden early return from falsely marking it fresh.

**Worked sample calculation:** with 1,000 source lines and 200 map pixels, `count = 200`. Sample row 0 reads line 0; row 100 reads `100 * 999 // 199 = 502`; row 199 reads line 999. Integer division creates evenly spaced representatives. There is no loop over every source line, but a short feature between samples can be missed.

### 11. `paintEvent` — Draw cached density strokes and the current document-space viewport marker.

QPainter(self) opens a painter on this widget during the paint event. Filling the whole rectangle clears the old marker. A stroke’s y coordinate is its source-line fraction of the map height; its x length is a capped byte-density approximation. Four pixels of padding separate strokes from the left edge. The marker must not treat firstVisibleLine as a source-line number: it is a display-row index. SCI_DOCLINEFROMVISIBLE translates the top and bottom display positions. An invalid bottom mapping is treated as document end; clamping handles edge cases. QRectF preserves fractional placement, and the highlight alpha lets density strokes remain visible underneath. The marker is approximate for wrapped portions of a single document line.

**Worked marker calculation:** if the visible source range begins at line 250 of 1,000 and the map is 200 pixels tall, its top is `250 * 200 / 1000 = 50`. If the visible document span is 100 lines, its height is about 20 pixels. Folding can make a small number of display rows cover a much larger source-line span; conversion is therefore necessary before scaling.

### 12. `_navigate` — Scroll the observed editor toward a source line selected by map position.

Multiplying y by total/height maps map-space into document-space. Negative and out-of-range coordinates are clamped. Revealing the line must come before converting it to display space, because expanding a fold changes display row numbers. SCI_VISIBLEFROMDOCLINE performs the reverse conversion of painting. Subtracting half the visible row count attempts to center the target, while max(0, ...) prevents scrolling above the first row. This navigation changes the view and possibly fold state, not the editor’s text or explicit caret position.

### 13. `mousePressEvent` — Begin pointer navigation for a left-button press.

`event.button()` identifies the button that caused this press. A left click is an intentional navigation operation, so the handler uses the pointer’s local y coordinate and accepts it. Other buttons are passed to the base class. There is no separate dragging flag: the move handler reads the actual held-button state, avoiding stale drag state if a release occurs outside the widget.

### 14. `mouseMoveEvent` — Continue navigation while the left mouse button is held.

`event.buttons()` is a bitmask of all currently held buttons. The bitwise `&` checks whether LeftButton is among them, whereas equality would reject simultaneous button combinations. While dragging, each motion reuses the same coordinate conversion as a click. QWidget receives drag moves without enabling hover mouse tracking, so hovering alone does not cause scrolling.

### 15. `shutdown` — Release subscriptions and stop minimap work before editor retirement.

The first guard prevents duplicate disconnection. set_map_visible(False) runs before `_closed` is set because that method itself ignores closed maps; reversing those lines would leave margin restoration skipped. The extra timer.stop makes the shutdown contract explicit. Removing the filter prevents future geometry callbacks. Disconnecting the exact recorded pairs preserves other editor subscribers. Python editor workers may keep their editor alive after the tab closes, so relying solely on eventual QObject destruction would allow unnecessary callbacks during retirement.

## LESSON 10.04: Connect the widget to the application

### `_apply_minimap(editor)` — one-view configuration

This helper reads the view's current lexer. `lexer.paper(0)` and `lexer.color(0)` provide the background and foreground of style 0; fallback QColor values cover a missing lexer. The helper then reads `editor/show_minimap` with `type=bool`. Explicit conversion avoids treating a nonempty string such as `"false"` as true. It configures the existing widget; it never constructs a second one.

There are two callers for a reason: `_connect_editor` covers new views even when no settings application happened, while `_apply_editor_settings` covers later lexer/theme changes. Both are safe because setting appearance and visibility does not create duplicate signal subscriptions. Applying the helper can mark the cache dirty even when the preference stays enabled; that modest extra refresh keeps integration simple.

### `_toggle_minimap(visible)` — global intent

QAction.toggled supplies a boolean. Store it before iterating all editors so `_apply_minimap` reads the new value for every view. Use `all_editors()` instead of only `current_editor()` because split panes and background tabs need the same preference. A future tab will read that same saved setting when connected. The loop does not create documents or modify their content.

### `_install_minimap()` — command creation

Create the menu once during startup. The action is checkable and has stable identifier `view.minimap`, which the existing command registry can discover. SetChecked runs before connecting toggled, so loading the saved state does not act like a new user action. Do not call the installer per tab: that would create duplicate menus and actions. Its placement after init_ui ensures a menu bar exists and its placement before command-palette discovery includes the new action.

### Editor constructors — one map per view

Construct after lexer and basic viewport setup, immediately before the existing folding/snippet controller creation. Calling `EditorMinimap(self)` gives it the editor it observes; the minimap constructor chooses the viewport as its actual Qt parent. A duplicated document view runs this constructor independently, so sharing source text does not imply sharing scroll markers or QWidget parents.

### `setTextSafely` — the missing signal path

The existing method blocks editor signals during a load and restores signal delivery in a finally block. Since textChanged was suppressed, a signal-only minimap would miss that load. Add schedule_refresh after the existing folding refresh. It marks the cache dirty even if this new tab is not visible yet. Preserve the Python editor's Ruff synchronization that follows; the minimap is not a replacement for that pipeline.

### Shutdown integration — preserve worker retirement

The Markdown shutdown method can stop its minimap immediately. The Python method first checks whether shutdown is already underway, then marks itself shutting down and stops the minimap before continuing its existing worker cleanup. Keep those workers and signals unchanged. Stopping UI callbacks now and deleting widgets later are separate responsibilities.

### What to implement and when to run

Follow the complete numbered steps below once. After the new-file step, run its syntax check; the feature will not appear until the import, constructor, lifecycle, menu and MainWindow wiring steps are complete. Learning the code in smaller groups does not require launching an intentionally half-wired application.

## Step-by-step implementation

Complete each numbered step once, in order. Every existing-file replacement includes real context from the pinned source or an earlier step in this guide. Replace the entire shown BEFORE fragment with CODE TO REPLACE WITH. The AFTER block is deliberately repeated so you can compare indentation and neighbors. Nothing outside those fragments needs deleting.

### File operation inventory

| Operation | Exact repository-relative path | Purpose |
| --- | --- | --- |
| CREATE | `side_bar_widgets/editor_minimap.py` | Owned overview widget and navigation. |
| MODIFY | `markdown_editor/markdowneditor.py` | Import, construct, refresh after blocked loads, shut down. |
| MODIFY | `python_editor/pythoneditor.py` | Same lifecycle integration, retaining existing worker retirement. |
| MODIFY | `main.py` | Persisted menu action, settings/theme application, initial hookup. |
| KEEP | `pyproject.toml` | Existing dependency and package discovery cover this feature. |
| KEEP | `code_intelligence/multi_tab_view.py` | Preserve tab, split-view, and shared-document behavior. |
| KEEP | `code_intelligence/command_registry.py` | Existing menu discovery exposes the new menu action, where present. |

Use a feature branch before editing, for example:

```powershell
git status --short
git switch -c feature-topic-10
```

If you already have a branch for these changes, keep using it. Review any existing local changes first.
### IMPLEMENTATION STEP 10.01: Create editor_minimap.py

**Operation:** CREATE  
**File:** `side_bar_widgets/editor_minimap.py`  
**Where:** New module in the existing `side_bar_widgets/` directory.  
**Why:** Provide the widget before importing it into either editor.

Directory placement:

| Existing directory | New file |
| --- | --- |
| `side_bar_widgets/` | `editor_minimap.py` |

**Existing code (BEFORE):** File does not exist at the baseline; create it. If it already exists locally, compare it before replacing anything.

**Code to ADD — complete new file:**

```python
"""A sampled, read-only overview owned by one QScintilla view."""
from __future__ import annotations

from PyQt5.QtCore import QEvent, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QWidget


class EditorMinimap(QWidget):
    """Represent one editor view as a sampled document-density overview.
    
    Responsibilities:
        Own the overview cache, refresh timer, painting, and pointer navigation.
        Observe the supplied editor without creating another Scintilla document,
        lexer, undo history, or diagnostics pipeline.

        Lifetime:
        Qt parents this widget to the editor viewport. Call shutdown() before
        retiring the editor so callbacks stop even if worker cleanup delays deletion.

        Notes:
        Source-line lengths are UTF-8 byte counts, including line endings. The
        strokes approximate density; they are not miniature syntax-highlighted text.
    """

    SAMPLE_LIMIT = 2048

    def __init__(self, editor, width=96):
        # A viewport child stays clear of both native scrollbars.
        """Initialize the per-view widget, cache state, timer, and signal subscriptions.
        
        Args:
                editor: A live QScintilla view with a viewport and vertical scrollbar.
                width: Requested width in logical pixels, clamped to 48 through 220.

            Side effects:
                Parents the widget to editor.viewport(), installs a resize event filter,
                and connects edit/scroll/update notifications. Starts explicitly hidden.
                No document text is copied and no refresh timer is started here.

            Ownership:
                The QTimer is a child of this widget. The editor is observed, not owned
                by this widget; never delete the editor from a minimap callback.
        """
        super().__init__(editor.viewport())
        self.editor = editor
        self._width = max(48, min(int(width), 220))
        self._original_margin = editor.SendScintilla(editor.SCI_GETMARGINRIGHT)
        self._enabled = False
        self._closed = False
        self._dirty = True
        self._samples = []
        self._background = QColor("#1e1f22")
        self._foreground = QColor("#858585")
        self._highlight = QColor(120, 150, 190, 75)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Document overview minimap")
        self.setToolTip("Click or drag to scroll through this document")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self._rebuild_cache)
        self._connections = [
            (editor.textChanged, self.schedule_refresh),
            (editor.verticalScrollBar().valueChanged, self._repaint),
            (editor.SCN_UPDATEUI, self._repaint),
        ]
        for signal, slot in self._connections:
            signal.connect(slot)
        editor.viewport().installEventFilter(self)
        self.hide()

    def set_colors(self, background, foreground):
        """Replace the cached paint colors and request a repaint.
        
        Args:
                background: QColor-compatible value for the overview background.
                foreground: QColor-compatible value for the density strokes.

            Side effects:
                Copies both values into QColor objects and schedules a paint event.
                Does not rebuild line samples or change any editor style.

            Called by:
                MainWindow._apply_minimap after the active lexer supplies its colors.
        """
        self._background = QColor(background)
        self._foreground = QColor(foreground)
        self.update()

    def set_map_visible(self, visible):
        """Apply the visibility preference and reserve or release editor text space.
        
        Args:
                visible: Truth-like value indicating whether the overview is enabled.

            Side effects:
                Updates the right text margin, geometry, visibility and stacking order.
                Enabling marks samples dirty; disabling stops pending refresh work.
                Calls after shutdown return without touching the editor.

            Notes:
                The stored preference is separate from effective QWidget visibility:
                an enabled map can still be invisible because its tab is hidden.
        """
        if self._closed:
            return
        self._enabled = bool(visible)
        margin = self._original_margin + self._width if visible else self._original_margin
        self.editor.SendScintilla(self.editor.SCI_SETMARGINRIGHT, 0, margin)
        self._update_geometry()
        self.setVisible(self._enabled)
        if self._enabled:
            self.raise_()
            self.schedule_refresh()
        else:
            self._timer.stop()

    def schedule_refresh(self, *args):
        """Mark cached samples stale and debounce a visible refresh.
        
        Args:
                *args: Optional signal payloads; accepted for Qt connections and ignored.

            Side effects:
                Sets the dirty flag. Restarts the single-shot timer only when this map
                is enabled and effectively visible. Closed maps ignore the request.

            Called by:
                textChanged, explicit signal-blocked load integration, resize handling,
                showEvent, and visibility preference application.
        """
        if self._closed:
            return
        self._dirty = True
        if self._enabled and self.isVisible():
            self._timer.start()

    def _repaint(self, *args):
        """Request an updated viewport marker without rebuilding the density cache.
        
        Args:
                *args: Scrollbar values or Scintilla update flags, intentionally ignored.

            Side effects:
                Schedules painting while enabled and live. Does not read source text.

            Called by:
                The vertical scrollbar valueChanged signal and SCN_UPDATEUI.
        """
        if not self._closed and self._enabled:
            self.update()

    def _update_geometry(self):
        """Align the overview with the right edge of the editor viewport.
        
        Side effects:
                Sets child geometry in viewport-local logical pixels. The actual child
                width is capped by available viewport width; height follows the viewport.

            Notes:
                This does not alter the reserved Scintilla margin. An exceptionally narrow
                editor may reserve more space than the drawable overview can occupy.
        """
        viewport = self.editor.viewport()
        width = min(self._width, viewport.width())
        self.setGeometry(viewport.width() - width, 0, width, viewport.height())

    def eventFilter(self, watched, event):
        """Observe viewport resize events while preserving normal event delivery.
        
        Args:
                watched: QObject on which the filter was installed: the editor viewport.
                event: Qt event inspected for QEvent.Resize.

            Returns:
                The base event-filter result; normal viewport handling is not consumed.

            Side effects:
                A live resize repositions the widget and schedules fresh sampling because
                sample count depends on available height.
        """
        if not self._closed and event.type() == QEvent.Resize:
            self._update_geometry()
            self.schedule_refresh()
        return super().eventFilter(watched, event)

    def showEvent(self, event):
        """Schedule deferred sample work when a hidden overview becomes visible.
        
        Args:
                event: QShowEvent supplied by Qt for the visibility transition.

            Side effects:
                Preserves QWidget show handling and requests a refresh if dirty. Does
                not change the global minimap preference or rebuild synchronously.
        """
        super().showEvent(event)
        if self._dirty:
            self.schedule_refresh()

    def _rebuild_cache(self):
        """Sample bounded native source-line lengths after the debounce timeout.
        
        Side effects:
                Replaces the cache with (document_line, capped_byte_length) pairs, clears
                the dirty flag after sampling, and schedules painting.

            Bounds:
                Reads at most min(document lines, viewport height, SAMPLE_LIMIT) lengths.
                Each length is capped at 120. Does not copy the editor's complete text.

            Notes:
                An early return for a hidden, disabled or closed map leaves dirty state
                intact. Sparse features between sampled lines may not be represented.
        """
        if self._closed or not self._enabled or not self.isVisible():
            return
        total = max(1, self.editor.lines())
        count = min(total, max(1, self.height()), self.SAMPLE_LIMIT)
        self._samples = []
        for row in range(count):
            line = row * (total - 1) // max(1, count - 1)
            length = self.editor.SendScintilla(self.editor.SCI_LINELENGTH, line)
            self._samples.append((line, min(120, max(0, length))))
        self._dirty = False
        self.update()

    def paintEvent(self, event):
        """Draw cached density strokes and the current document-space viewport marker.
        
        Args:
                event: QPaintEvent supplied by Qt; this small widget repaints its full area.

            Side effects:
                Draws onto this widget only. Reads current editor line/scroll metrics but
                does not change text, caret position, or the cache.

            Coordinates:
                Strokes use document lines. The viewport marker converts Scintilla display
                rows back to document lines so folding and wrapping are accounted for.
        """
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._background)
        painter.setPen(self._foreground)
        total = max(1, self.editor.lines())
        height = max(1, self.height())
        for line, length in self._samples:
            y = min(height - 1, line * height // total)
            stroke = min(max(0, self.width() - 8), int(length * 0.7))
            if stroke:
                painter.drawLine(4, y, 4 + stroke, y)

        # firstVisibleLine counts display rows; folds/wraps change that mapping.
        display_first = self.editor.firstVisibleLine()
        rows = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))
        first = self.editor.SendScintilla(self.editor.SCI_DOCLINEFROMVISIBLE, display_first)
        last = self.editor.SendScintilla(
            self.editor.SCI_DOCLINEFROMVISIBLE, display_first + rows)
        first = min(total - 1, max(0, first))
        last = total if last < 0 else min(total, max(first + 1, last))
        top = first * height / total
        size = min(height - top, max(2.0, (last - first) * height / total))
        painter.fillRect(QRectF(0, top, self.width(), size), self._highlight)

    def _navigate(self, y):
        """Scroll the observed editor toward a source line selected by map position.
        
        Args:
                y: Pointer coordinate in this widget's local logical pixels.

            Side effects:
                Reveals the target source line (which may expand folded parents), maps it
                to a display row, and centers the scroll position where possible.
                Does not change document text or deliberately move the caret.

            Notes:
                Pointer positions are clamped to valid lines; Scintilla handles remaining
                scroll limits near the beginning or end of a document.
        """
        total = max(1, self.editor.lines())
        line = min(total - 1, max(0, int(y * total / max(1, self.height()))))
        self.editor.ensureLineVisible(line)
        display = self.editor.SendScintilla(self.editor.SCI_VISIBLEFROMDOCLINE, line)
        rows = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))
        self.editor.setFirstVisibleLine(max(0, display - rows // 2))
        self.update()

    def mousePressEvent(self, event):
        """Begin pointer navigation for a left-button press.
        
        Args:
                event: QMouseEvent supplied by Qt.

            Side effects:
                A left press scrolls to the clicked map position and accepts the event.
                Other mouse buttons retain QWidget handling.
        """
        if event.button() == Qt.LeftButton:
            self._navigate(event.pos().y())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Continue navigation while the left mouse button is held.
        
        Args:
                event: QMouseEvent containing current pointer position and button state.

            Side effects:
                Scrolls for left-button drags and accepts handled events. Other motion
                uses QWidget's base implementation; hover movement does not navigate.
        """
        if event.buttons() & Qt.LeftButton:
            self._navigate(event.pos().y())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def shutdown(self):
        """Release subscriptions and stop minimap work before editor retirement.
        
        Side effects:
                Hides the map, restores the original right margin, stops the timer, removes
                the viewport event filter, and disconnects this widget's registered slots.
                Clears stored connection pairs after successful disconnection.

            Contract:
                Idempotent: repeated calls return immediately. Call while the editor and
                viewport still exist; this method does not delete either object.

            Notes:
                Disconnection assumes subscriptions are still owned by this component.
                Qt parent ownership performs eventual widget deletion.
        """
        if self._closed:
            return
        self.set_map_visible(False)
        self._closed = True
        self._timer.stop()
        self.editor.viewport().removeEventFilter(self)
        for signal, slot in self._connections:
            signal.disconnect(slot)
        self._connections.clear()
```

**Result (AFTER):** The complete code block above is the entire new file, including all imports and method bodies.

**Explain:** The constructor records the pre-existing right margin before reserving extra space. `_enabled` stores the preference independently of `isVisible()`, which also depends on hidden tabs. Hidden edits retain `_dirty`; `showEvent` schedules the deferred rebuild. Sampling uses evenly spaced source lines, including first and last, and never instantiates another lexer or Ruff controller. `shutdown` may be called more than once and disconnects only this widget’s own slots.

**Verify:** Run `python -m py_compile side_bar_widgets/editor_minimap.py`. Expected: no syntax error. This command does not test Qt rendering or imports. Full integration verification follows after the wiring steps.

### IMPLEMENTATION STEP 10.02: Import the new overview widget.

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** Module import section.  
**Why:** Import the new overview widget.

**Existing code (BEFORE) — replace this exact fragment:**

```python
from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
```

**Code to REPLACE WITH:**

```python
from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
from side_bar_widgets.editor_minimap import EditorMinimap
```

**Result (AFTER) — literal combined source:**

```python
from markdown_editor.markdowncustomlexer import MarkdownCustomLexer
from side_bar_widgets.editor_minimap import EditorMinimap
```

**Explain:** This is the complete new import; retain the existing `code_intelligence` spelling elsewhere.

**Verify:** Run `python -m py_compile markdown_editor/markdowneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.03: Construct one minimap per editor view.

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** `MarkdownEditor.__init__`, immediately BEFORE creation of `folding_controller`.  
**Why:** Construct one minimap per editor view.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.folding_controller = FoldingController(self, "markdown")
        self.snippets = SnippetController(self)
```

**Code to REPLACE WITH:**

```python
        self.minimap = EditorMinimap(self)
        self.folding_controller = FoldingController(self, "markdown")
        self.snippets = SnippetController(self)
```

**Result (AFTER) — literal combined source:**

```python
        self.minimap = EditorMinimap(self)
        self.folding_controller = FoldingController(self, "markdown")
        self.snippets = SnippetController(self)
```

**Explain:** The lexer, margins, and viewport already exist. Construction starts hidden; MainWindow applies the persisted preference later. Split-view duplication calls the same editor constructor, so it gets its own map.

**Verify:** Run `python -m py_compile markdown_editor/markdowneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.04: Refresh after signal-blocked document loads.

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** `MarkdownEditor.setTextSafely`, immediately AFTER `self.folding_controller.schedule()`.  
**Why:** Refresh after signal-blocked document loads.

**Existing code (BEFORE) — replace this exact fragment:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
            
    def focusInEvent(self, event):
```

**Code to REPLACE WITH:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
    def focusInEvent(self, event):
```

**Result (AFTER) — literal combined source:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
    def focusInEvent(self, event):
```

**Explain:** `setTextSafely` blocks textChanged while loading. This explicit refresh prevents stale overview data when a document is loaded or replaced without that signal.

**Verify:** Run `python -m py_compile markdown_editor/markdowneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.05: Stop overview callbacks before editor disposal.

**Operation:** REPLACE  
**File:** `markdown_editor/markdowneditor.py`  
**Where:** `MarkdownEditor.shutdown`.  
**Why:** Stop overview callbacks before editor disposal.

**Existing code (BEFORE) — replace this exact fragment:**

```python
    def shutdown(self):
        self.folding_controller._timer.stop()
        self.snippets.cancel()
```

**Code to REPLACE WITH:**

```python
    def shutdown(self):
        self.minimap.shutdown()
        self.folding_controller._timer.stop()
        self.snippets.cancel()
```

**Result (AFTER) — literal combined source:**

```python
    def shutdown(self):
        self.minimap.shutdown()
        self.folding_controller._timer.stop()
        self.snippets.cancel()
```

**Explain:** Retain the existing folding, snippet and worker shutdown code. The minimap is a child of the viewport and is deleted with it, but must stop receiving updates immediately when a Python editor is retired.

**Verify:** Run `python -m py_compile markdown_editor/markdowneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.06: Import the new overview widget.

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** Module import section.  
**Why:** Import the new overview widget.

**Existing code (BEFORE) — replace this exact fragment:**

```python
from ruff_implementation.ruff_lsp_controller import RuffLspController

SCI_AUTOCACTIVE = 2102
```

**Code to REPLACE WITH:**

```python
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.editor_minimap import EditorMinimap

SCI_AUTOCACTIVE = 2102
```

**Result (AFTER) — literal combined source:**

```python
from ruff_implementation.ruff_lsp_controller import RuffLspController
from side_bar_widgets.editor_minimap import EditorMinimap

SCI_AUTOCACTIVE = 2102
```

**Explain:** This is the complete new import; retain the existing `code_intelligence` spelling elsewhere.

**Verify:** Run `python -m py_compile python_editor/pythoneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.07: Construct one minimap per editor view.

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** `PythonEditor.__init__`, immediately BEFORE creation of `folding_controller`.  
**Why:** Construct one minimap per editor view.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.folding_controller = FoldingController(self, "python")
        self.snippets = SnippetController(self)
```

**Code to REPLACE WITH:**

```python
        self.minimap = EditorMinimap(self)
        self.folding_controller = FoldingController(self, "python")
        self.snippets = SnippetController(self)
```

**Result (AFTER) — literal combined source:**

```python
        self.minimap = EditorMinimap(self)
        self.folding_controller = FoldingController(self, "python")
        self.snippets = SnippetController(self)
```

**Explain:** The lexer, margins, and viewport already exist. Construction starts hidden; MainWindow applies the persisted preference later. Split-view duplication calls the same editor constructor, so it gets its own map.

**Verify:** Run `python -m py_compile python_editor/pythoneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.08: Refresh after signal-blocked document loads.

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** `PythonEditor.setTextSafely`, immediately AFTER `self.folding_controller.schedule()`.  
**Why:** Refresh after signal-blocked document loads.

**Existing code (BEFORE) — replace this exact fragment:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
            
        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
```

**Code to REPLACE WITH:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
```

**Result (AFTER) — literal combined source:**

```python
            self._loading_text = False
            
        self.folding_controller.schedule()
        self.minimap.schedule_refresh()
            
        # Because textChanged was blocked, manually synchronize the real loaded file text with Ruff.
```

**Explain:** `setTextSafely` blocks textChanged while loading. This explicit refresh prevents stale overview data when a document is loaded or replaced without that signal.

**Verify:** Run `python -m py_compile python_editor/pythoneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.09: Stop overview callbacks before editor disposal.

**Operation:** REPLACE  
**File:** `python_editor/pythoneditor.py`  
**Where:** `PythonEditor.shutdown`.  
**Why:** Stop overview callbacks before editor disposal.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self._shutting_down = True
        self._loading_text = True
        self._autocomplete_timer.stop()
```

**Code to REPLACE WITH:**

```python
        self._shutting_down = True
        self.minimap.shutdown()
        self._loading_text = True
        self._autocomplete_timer.stop()
```

**Result (AFTER) — literal combined source:**

```python
        self._shutting_down = True
        self.minimap.shutdown()
        self._loading_text = True
        self._autocomplete_timer.stop()
```

**Explain:** Retain the existing folding, snippet and worker shutdown code. The minimap is a child of the viewport and is deleted with it, but must stop receiving updates immediately when a Python editor is retired.

**Verify:** Run `python -m py_compile python_editor/pythoneditor.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.10: Define the visibility, theme and menu helpers.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow`: insert the new methods immediately BEFORE `is_binary`; keep four spaces before each `def`.  
**Why:** Define the visibility, theme and menu helpers.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()

    def is_binary(self, path):
```

**Code to REPLACE WITH:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()

    def _apply_minimap(self, editor):
        """Apply the active lexer colors and saved visibility preference to one view.

        Args:
            editor: A connected PythonEditor or MarkdownEditor with its own minimap.

        Side effects:
            Updates overview colors and right-margin reservation. Enabling the map
            schedules a sample refresh; no global preference is written here.

        Called after editor creation/connection and after settings replace a lexer."""
        lexer = editor.lexer()
        background = lexer.paper(0) if lexer is not None else QColor("#1e1f22")
        foreground = lexer.color(0) if lexer is not None else QColor("#858585")
        editor.minimap.set_colors(background, foreground)
        editor.minimap.set_map_visible(
            self.settings.value("editor/show_minimap", False, type=bool))

    def _toggle_minimap(self, visible):
        """Persist the menu choice and apply it to every currently open editor view.

        Args:
            visible: Boolean supplied by the checkable QAction.toggled signal.

        Side effects:
            Writes editor/show_minimap to QSettings and updates all split groups.
            Future views read this preference when _connect_editor runs."""
        self.settings.setValue("editor/show_minimap", bool(visible))
        for editor in self.tab_view.all_editors():
            self._apply_minimap(editor)

    def _install_minimap(self):
        """Create the minimap menu action once during MainWindow initialization.

        Side effects:
            Creates the menu/action, gives it a stable command identifier, initializes
            its checked state, and connects toggled(bool) to _toggle_minimap.

        Ordering:
            Run after init_ui creates widgets and before palette discovery and
            session restoration. Set the initial check state before connecting the
            signal to avoid treating initialization as a user preference change."""
        menu = self.menuBar().addMenu("Minimap")
        self.minimap_action = menu.addAction("Show Minimap")
        self.minimap_action.setObjectName("view.minimap")
        self.minimap_action.setCheckable(True)
        self.minimap_action.setChecked(
            self.settings.value("editor/show_minimap", False, type=bool))
        self.minimap_action.toggled.connect(self._toggle_minimap)

    def is_binary(self, path):
```

**Result (AFTER) — literal combined source:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()

    def _apply_minimap(self, editor):
        """Apply the active lexer colors and saved visibility preference to one view.

        Args:
            editor: A connected PythonEditor or MarkdownEditor with its own minimap.

        Side effects:
            Updates overview colors and right-margin reservation. Enabling the map
            schedules a sample refresh; no global preference is written here.

        Called after editor creation/connection and after settings replace a lexer."""
        lexer = editor.lexer()
        background = lexer.paper(0) if lexer is not None else QColor("#1e1f22")
        foreground = lexer.color(0) if lexer is not None else QColor("#858585")
        editor.minimap.set_colors(background, foreground)
        editor.minimap.set_map_visible(
            self.settings.value("editor/show_minimap", False, type=bool))

    def _toggle_minimap(self, visible):
        """Persist the menu choice and apply it to every currently open editor view.

        Args:
            visible: Boolean supplied by the checkable QAction.toggled signal.

        Side effects:
            Writes editor/show_minimap to QSettings and updates all split groups.
            Future views read this preference when _connect_editor runs."""
        self.settings.setValue("editor/show_minimap", bool(visible))
        for editor in self.tab_view.all_editors():
            self._apply_minimap(editor)

    def _install_minimap(self):
        """Create the minimap menu action once during MainWindow initialization.

        Side effects:
            Creates the menu/action, gives it a stable command identifier, initializes
            its checked state, and connects toggled(bool) to _toggle_minimap.

        Ordering:
            Run after init_ui creates widgets and before palette discovery and
            session restoration. Set the initial check state before connecting the
            signal to avoid treating initialization as a user preference change."""
        menu = self.menuBar().addMenu("Minimap")
        self.minimap_action = menu.addAction("Show Minimap")
        self.minimap_action.setObjectName("view.minimap")
        self.minimap_action.setCheckable(True)
        self.minimap_action.setChecked(
            self.settings.value("editor/show_minimap", False, type=bool))
        self.minimap_action.toggled.connect(self._toggle_minimap)

    def is_binary(self, path):
```

**Explain:** `QColor` is already available through this module’s existing QtGui import. The setting is read with `type=bool`, avoiding string truthiness. The action is checked before connecting `toggled`, so initial setup does not rewrite the preference. The registry already discovers menu actions by objectName.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.11: Install the minimap menu before restoring documents.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow.__init__`, after `init_ui()` and before `_install_folding()`.  
**Why:** Install the minimap menu before restoring documents.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self.init_ui()
        self._install_folding()
```

**Code to REPLACE WITH:**

```python
        self.init_ui()
        self._install_minimap()
        self._install_folding()
```

**Result (AFTER) — literal combined source:**

```python
        self.init_ui()
        self._install_minimap()
        self._install_folding()
```

**Explain:** The tab view and menu bar exist after init_ui. Session restoration runs later, and the command palette is installed after this new menu.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.12: Apply the preference to every newly connected editor.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow._connect_editor`, after `_attach_document_view(editor)`.  
**Why:** Apply the preference to every newly connected editor.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        self._attach_document_view(editor)
        editor.textChanged.connect(lambda ed=editor: self._on_editor_text_changed(ed))
```

**Code to REPLACE WITH:**

```python
        self._attach_document_view(editor)
        self._apply_minimap(editor)
        editor.textChanged.connect(lambda ed=editor: self._on_editor_text_changed(ed))
```

**Result (AFTER) — literal combined source:**

```python
        self._attach_document_view(editor)
        self._apply_minimap(editor)
        editor.textChanged.connect(lambda ed=editor: self._on_editor_text_changed(ed))
```

**Explain:** The widget already exists from the editor constructor. This covers new documents, files, restored tabs, converted editors and duplicated document views.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.

### IMPLEMENTATION STEP 10.13: Reapply minimap colors after a lexer/theme change.

**Operation:** REPLACE  
**File:** `main.py`  
**Where:** `MainWindow._apply_editor_settings`, at the method end after folding is rescheduled.  
**Why:** Reapply minimap colors after a lexer/theme change.

**Existing code (BEFORE) — replace this exact fragment:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()
```

**Code to REPLACE WITH:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()
        self._apply_minimap(editor)
```

**Result (AFTER) — literal combined source:**

```python
        editor.folding_controller._last_digest = b""
        editor.folding_controller.schedule()
        self._apply_minimap(editor)
```

**Explain:** The lexer and preference overrides have already been applied. Reading `lexer.paper(0)` and `lexer.color(0)` here reflects the active style rather than a stale lexer instance.

**Verify:** Run `python -m py_compile main.py` after this edit. Expected: no syntax error. Finish this topic's wiring before launching `python main.py`; the functional checks are below.
## Expected behavior and debugging

### Verification commands

```powershell
python -m compileall -q main.py markdown_editor/markdowneditor.py python_editor/pythoneditor.py side_bar_widgets/editor_minimap.py
python main.py
```

The first command checks syntax. The second starts your existing application and services. Use disposable documents for the checks below; do not overwrite project source to test dirty-document behavior.

| Check | Action | Expected result |
| --- | --- | --- |
| Default and persistence | Toggle Minimap → Show Minimap; restart | Check state and visibility persist. |
| Initial load | Open an existing long `.py`, then `.md` | Overview represents loaded content although loading blocked textChanged. |
| Live edits | Paste/delete lines, wait roughly 180 ms | Overview updates and typing remains usable. |
| Hidden tab | Change a shared document through another view, then return | Deferred cache refresh occurs when shown. |
| Split views | Duplicate a document with the existing tab menu and scroll only one view | Maps share content but their viewport markers track their own views. |
| Navigation | Click/drag top, middle and bottom | Correct region appears; caret and document text are unchanged. |
| Fold/wrap | Fold a nested block, enable wrapping, navigate into the folded area | Target is revealed and the marker uses document/display conversion. |
| Geometry | Resize; show horizontal and vertical scrollbars | Map remains inside the viewport; scrollbars are reachable. |
| Theme | Change theme and paper preference | Overview colors follow the active lexer. |
| Large document | Open a disposable document with many short lines | Refresh samples no more than 2,048 lines; sparse details may be skipped. |
| Cleanup | Close tabs repeatedly, including a busy Python tab | No minimap callbacks continue after shutdown. |

A blank first map usually means the `_connect_editor` call is missing or the tab has not become visible yet. A stale map after file reload usually means the `setTextSafely` edit was missed. If scrollbars are covered, confirm the parent is `editor.viewport()`, not `editor`. If you see duplicate menus, the installation call was pasted twice.

### Verification actually performed while preparing this guide

- Every BEFORE block was matched exactly once against the inspected source, applying earlier steps first.
- The proposed complete Python modules and patched existing files were parsed successfully with Python's AST parser.
- This revision was checked against the attached Topic 10 guide: after stripping docstrings, the new widget and MainWindow helper implementations have identical Python ASTs. Topics 19 and 20 were not changed.
- PyQt5/QScintilla are unavailable in this execution environment. **GUI behavior, Windows behavior, and the full application's tests were not executed.** The checks above remain required on your machine. Syntax validation is not a claim of runtime success.

## LESSON 10.05: Practice and verification

## Practice exercises

Try these before opening the solutions. They are optional learning tasks, not missing installation steps.

### Beginner

**Objective and constraints:** Predict the theory example for pointer_y = -10 and 250. Do not run it until you have predicted both values.

**Expected result / success criterion:** Both answers stay within the valid document range.

<details>
<summary>Hint</summary>

Apply max before min.

</details>

<details>
<summary>Solution — reveal after trying</summary>

The results are `0` and `999`: both extremes are clamped.

</details>
### Intermediate

**Objective and constraints:** Change the default width to 120 in the new module only. Verify that hiding the map restores the old right margin.

**Expected result / success criterion:** A wider map appears; hiding it leaves no extra text padding.

<details>
<summary>Hint</summary>

The constructor parameter is clamped and `_original_margin` is stored separately.

</details>

<details>
<summary>Solution — reveal after trying</summary>

Change `def __init__(self, editor, width=96):` to `def __init__(self, editor, width=120):`. All geometry and reservation code uses `self._width`; no other edit is required.

</details>
### Challenge

**Objective and constraints:** Explain why a cached document line cannot be passed directly to setFirstVisibleLine after folding. Then trace navigation into a collapsed block.

**Expected result / success criterion:** Your explanation accounts for both folds and wrapping without changing the document.

<details>
<summary>Hint</summary>

Compare SCI_VISIBLEFROMDOCLINE and SCI_DOCLINEFROMVISIBLE.

</details>

<details>
<summary>Solution — reveal after trying</summary>

`setFirstVisibleLine` uses display rows. `_navigate` first calls `ensureLineVisible(line)` to reveal folded parents, then converts the document line with `SCI_VISIBLEFROMDOCLINE`, then scrolls to the centered display position.

</details>


## Knowledge check

1. Why is `_enabled` separate from `isVisible()`? A hidden tab is not a disabled preference.
2. Why explicitly refresh after `setTextSafely`? Its textChanged signal was blocked.
3. Why disconnect during shutdown instead of waiting for deletion? Python worker retirement can keep the editor alive.
4. Does bounded sampling preserve every narrow feature in a huge file? No; it is an approximate overview.

## Lesson checkpoint

| Status | Evidence |
| --- | --- |
| Taught | Concepts, full source-anchored implementation, practice and checks supplied. |
| Implemented in your repository | Not applied; you perform the numbered edits. |
| Verified here | Exact-anchor replay, Python AST parsing, and documentation-only AST comparison. |
| Learner practiced | Not yet confirmed. |
| Still pending | Local GUI acceptance checks, existing regression suite, and your review. |

### Limitations and next step

The map shows sampled byte-length density, not syntax colors or exact glyph lengths. Newline bytes can produce tiny strokes on otherwise empty lines. Very large documents can omit narrow details between sampled lines. Navigating into a fold reveals that line and may expand its parents. There is no new large-file setting or background parser. Continue with Topic 19 after checking ordinary typing, folding, split views and session restoration.

After the acceptance checks pass, review `git diff --check` and `git diff`, then commit on your feature branch when you are satisfied. No commit, push, or repository change was performed for you.

## Source references

- [Pinned main.py](https://github.com/ConfidentCupcake/MyCodeEditor/blob/19c86d5b15e2a94c46452406362f44c93e2d6332/main.py)
- [Pinned editor/tab sources](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332/code_intelligence)
- User attachment: `MyCodeEditor_63_Topic.md`, Topic 10.
- [Scintilla messages: scrolling, margins and line coordinates](https://www.scintilla.org/ScintillaDoc.html)
- [Qt 5 QWidget visibility and event handling](https://doc.qt.io/archives/qt-5.15/qwidget.html)
- [Qt 5 QStackedWidget](https://doc.qt.io/archives/qt-5.15/qstackedwidget.html)

Qt reference pages use C++ signatures; the implementation above uses the project's existing PyQt5 bindings. No upgrade to Scintilla 5 or Qt 6 is required.
