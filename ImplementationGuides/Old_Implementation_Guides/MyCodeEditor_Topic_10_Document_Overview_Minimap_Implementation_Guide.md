# CHAPTER 10: Document Overview Minimap

Implementation guide for **Markdown-PythonEditor / MyCodeEditor** · 19 November 2026.

## Source baseline and prerequisites

Inspected repository: [ConfidentCupcake/MyCodeEditor](https://github.com/ConfidentCupcake/MyCodeEditor). Exact baseline: [`main` at `19c86d5b15e2`](https://github.com/ConfidentCupcake/MyCodeEditor/tree/19c86d5b15e2a94c46452406362f44c93e2d6332). Your local working copy may contain newer changes. Compare the quoted BEFORE blocks before editing; if they differ, stop that replacement and reconcile the source. Do not replace entire old constructors from the uploaded 63-topic guide.

This guide is **proposed, not applied to your repository**. It adapts the requested section of `MyCodeEditor_63_Topic.md` to inspected source. Recommended order for the three delivered guides: **10 → 19 → 20**. The edits use separate anchors and also apply independently to this baseline. Topic 20 can follow Topic 19 as in your original curriculum; no other unfinished topics are required.

Your reported progress is Topics 18 through 09 in the original contents order. The inspected source contains document/view tracking, snippets, folding, file watching, settings, menus and the command palette. No `AGENTS.md` or README exists in the inspected repository tree. The new module for this topic does not exist there.

Prerequisites: Python 3.11+, the project's existing PyQt5/QScintilla environment, basic classes, methods and signal connections. Run commands from your repository root with your existing virtual environment activated. No new dependency is required; `../pyproject.toml` already discovers `side_bar_widgets*` and `code_settings*`.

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

## Step-by-step implementation

Complete each numbered step once, in order. Every existing-file replacement includes real context from the pinned source or an earlier step in this guide. Replace the entire shown BEFORE fragment with CODE TO REPLACE WITH. The AFTER block is deliberately repeated so you can compare indentation and neighbors. Nothing outside those fragments needs deleting.

### File operation inventory

| Operation | Exact repository-relative path | Purpose |
| --- | --- | --- |
| CREATE | `side_bar_widgets/editor_minimap.py` | Owned overview widget and navigation. |
| MODIFY | `../markdown_editor/markdowneditor.py` | Import, construct, refresh after blocked loads, shut down. |
| MODIFY | `../python_editor/pythoneditor.py` | Same lifecycle integration, retaining existing worker retirement. |
| MODIFY | `../main.py` | Persisted menu action, settings/theme application, initial hookup. |
| KEEP | `../pyproject.toml` | Existing dependency and package discovery cover this feature. |
| KEEP | `../code_intelligence/multi_tab_view.py` | Preserve tab, split-view, and shared-document behavior. |
| KEEP | `../code_intelligence/command_registry.py` | Existing menu discovery exposes the new menu action, where present. |

Use a feature branch before editing, for example:

```powershell
git status --short
git switch -c feature-topic-10
```

If you already have a branch for these changes, keep using it. Review any existing local changes first.
### IMPLEMENTATION STEP 10.01: Create editor_minimap.py

**Operation:** CREATE  
**File:** `side_bar_widgets/editor_minimap.py`  
**Where:** New module in the existing `../side_bar_widgets` directory.  
**Why:** Provide the widget before importing it into either editor.

Directory placement:

| Existing directory | New file |
| --- | --- |
| `../side_bar_widgets` | `editor_minimap.py` |

**Existing code (BEFORE):** File does not exist at the baseline; create it. If it already exists locally, compare it before replacing anything.

**Code to ADD — complete new file:**

```python
"""A sampled, read-only overview owned by one QScintilla view."""
from __future__ import annotations

from PyQt5.QtCore import QEvent, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QWidget


class EditorMinimap(QWidget):
    """Draw document density without creating another editor or document."""

    SAMPLE_LIMIT = 2048

    def __init__(self, editor, width=96):
        # A viewport child stays clear of both native scrollbars.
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
        """Follow the active lexer, including the paper preference override."""
        self._background = QColor(background)
        self._foreground = QColor(foreground)
        self.update()

    def set_map_visible(self, visible):
        """Reserve text space while preserving the editor's original margin."""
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
        """Debounce edits; retain dirty state while this tab is hidden."""
        if self._closed:
            return
        self._dirty = True
        if self._enabled and self.isVisible():
            self._timer.start()

    def _repaint(self, *args):
        """Scrolling/folding changes the viewport marker, not the cache."""
        if not self._closed and self._enabled:
            self.update()

    def _update_geometry(self):
        viewport = self.editor.viewport()
        width = min(self._width, viewport.width())
        self.setGeometry(viewport.width() - width, 0, width, viewport.height())

    def eventFilter(self, watched, event):
        if not self._closed and event.type() == QEvent.Resize:
            self._update_geometry()
            self.schedule_refresh()
        return super().eventFilter(watched, event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._dirty:
            self.schedule_refresh()

    def _rebuild_cache(self):
        """Read at most SAMPLE_LIMIT lengths, never the complete text."""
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
        total = max(1, self.editor.lines())
        line = min(total - 1, max(0, int(y * total / max(1, self.height()))))
        self.editor.ensureLineVisible(line)
        display = self.editor.SendScintilla(self.editor.SCI_VISIBLEFROMDOCLINE, line)
        rows = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))
        self.editor.setFirstVisibleLine(max(0, display - rows // 2))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._navigate(event.pos().y())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._navigate(event.pos().y())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def shutdown(self):
        """Stop callbacks before an editor is retained for worker retirement."""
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
**File:** `../markdown_editor/markdowneditor.py`  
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
**File:** `../markdown_editor/markdowneditor.py`  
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
**File:** `../markdown_editor/markdowneditor.py`  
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
**File:** `../markdown_editor/markdowneditor.py`  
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
**File:** `../python_editor/pythoneditor.py`  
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
**File:** `../python_editor/pythoneditor.py`  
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
**File:** `../python_editor/pythoneditor.py`  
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
**File:** `../python_editor/pythoneditor.py`  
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
**File:** `../main.py`  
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
        """Apply current colors and the stored visibility preference to one view."""
        lexer = editor.lexer()
        background = lexer.paper(0) if lexer is not None else QColor("#1e1f22")
        foreground = lexer.color(0) if lexer is not None else QColor("#858585")
        editor.minimap.set_colors(background, foreground)
        editor.minimap.set_map_visible(
            self.settings.value("editor/show_minimap", False, type=bool))

    def _toggle_minimap(self, visible):
        """Persist the global choice and update all open views."""
        self.settings.setValue("editor/show_minimap", bool(visible))
        for editor in self.tab_view.all_editors():
            self._apply_minimap(editor)

    def _install_minimap(self):
        """Expose one checkable command before palette discovery runs."""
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
        """Apply current colors and the stored visibility preference to one view."""
        lexer = editor.lexer()
        background = lexer.paper(0) if lexer is not None else QColor("#1e1f22")
        foreground = lexer.color(0) if lexer is not None else QColor("#858585")
        editor.minimap.set_colors(background, foreground)
        editor.minimap.set_map_visible(
            self.settings.value("editor/show_minimap", False, type=bool))

    def _toggle_minimap(self, visible):
        """Persist the global choice and update all open views."""
        self.settings.setValue("editor/show_minimap", bool(visible))
        for editor in self.tab_view.all_editors():
            self._apply_minimap(editor)

    def _install_minimap(self):
        """Expose one checkable command before palette discovery runs."""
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
**File:** `../main.py`  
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
**File:** `../main.py`  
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
**File:** `../main.py`  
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
- All three guides were replayed in the recommended order and in every other topic order; their edits were checked for conflicts.
- PyQt5/QScintilla are unavailable in this execution environment. **GUI behavior, Windows behavior, and the full application's tests were not executed.** The checks above remain required on your machine. Syntax validation is not a claim of runtime success.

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
| Verified here | Exact-anchor replay, Python AST parsing, and cross-topic edit compatibility. |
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
