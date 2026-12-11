# MyCodeEditor: detachable tabs and per-tab Markdown previews

**Learning–Coding–Implementing guide · English · 4 December 2026**

**Source baseline:** `main`, commit `c181743e43194ef50e43ede352e25a6ae818653c`. [Inspect this exact commit](https://github.com/ConfidentCupcake/MyCodeEditor/commit/c181743e43194ef50e43ede352e25a6ae818653c). The code below is a reference implementation built separately from your repository. It has not been applied to your checkout. Compare your local source before replacing anything.

This guide concentrates on finding the right APIs, understanding ownership and events, and connecting the new code to the actual editor. You already know Python basics, classes and inheritance. There are no exercises or hidden implementation steps. The complete files appear where they are introduced and again in the final reference section.

## Contents

1. Understanding the problem
2. Learn the concepts with a runnable example
3. Explore the original APIs and project methods
4. Plan the integration
5. Write the implementation, including exact existing-file edits
6. Verification and debugging
7. Complete reference implementation

# 1. Understanding the problem

## 1.1 Your confirmed behavior

| Action | Result |
|---|---|
| Reorder inside a tab bar | Move the tab within that group. |
| Drag outside the tab bar and release away from a target bar | Create a movable detached window containing that tab. |
| Drop on another window's tab bar | Move into that group; multiple tabs can share a detached window. |
| Drop back onto a main-window tab bar | Reattach the same page. |
| Context menu: Detach Tab / Attach to Main Window | Perform the corresponding move without requiring a drag. |
| Markdown button 1 | Show source only. |
| Markdown button 2 | Show source and rendered preview together. |
| Markdown button 3 | Show preview only. |
| Move a Markdown tab | Move source, preview, controls and selected mode together. |
| Close a detached window | Request closure of its documents through existing close/save/discard/cancel behavior. |
| Restart the application | Restore eligible saved file tabs in the main window, retaining each view's Markdown mode. Do not restore detached window geometry. |

A Markdown document is **one tab**. Its source and preview are two child widgets inside that tab's page. They are not independent tabs or independent floating windows.

Existing pin protection is retained: a pinned tab is not closed by the existing `close_editor`. Consequently it keeps a detached window open until unpinned. Closing several tabs is sequential, matching the existing close-all behavior: if you cancel a later prompt, earlier successfully closed tabs stay closed. This guide does not introduce an all-or-nothing close transaction.

The existing session system saves disk-backed files, not a new snapshot of every unsaved buffer. That existing limitation remains. This feature adds per-view mode persistence and maps detached groups back into the main window; it does not replace recovery or file-saving infrastructure.

## 1.2 What the current repository actually does

[MultiTabView](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/code_intelligence/multi_tab_view.py) is a QSplitter containing QTabWidgets. It already tracks active groups, supports split-right, moves editors between groups, enumerates all editors, and emits close requests. It has no floating-window registry or cross-window drag transport.

[MainWindow](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py) creates one QWebEngineView beside the entire editor stack. Its rendering, scroll synchronization, Ctrl+J action and welcome-screen logic refer to that shared object. Simply making a tab float would leave the browser behind and would allow different Markdown documents to compete for the same preview.

MainWindow's save, close, search, conversion, duplicate-view and session paths expect `group.widget(index)` to return an editor. The existing document store is keyed by editor views. Replacing those returned objects with arbitrary wrapper widgets would break those callers even if dragging looked correct.

[PythonEditor](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/python_editor/pythoneditor.py) also uses `self.window()` to reach document state and interpreter/workspace services. Once floating, its top-level window is a lightweight tab host, not MainWindow. Two exact edits below retain an explicit application-window reference for those operations.

The [project manifest](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/pyproject.toml) already includes PyQt5, PyQtWebEngine, QScintilla, pytest/pytest-qt test extras, and `code_intelligence*` in package discovery. No additional application dependency or graphics asset is required.

# 2. Learn the concepts with a runnable example

## 2.1 A document, an editor, a page and a window are different objects

A document contains text and shared document state. An editor is a view onto that text, with cursor and scroll state. A page is the widget placed in a tab slot. A window is a host that can contain a group of tab pages. Detaching changes the host relationship. It should not create a replacement document or copy text into a new editor.

Copying `editor.text()` into a newly constructed editor might preserve visible characters while losing undo history, selections, analysis connections and document identity. Moving the existing page preserves the objects carrying that state. That is why this implementation does not call `setText` during a move.

```mermaid
flowchart TD
    W["MainWindow: documents and services"] --> M["Workspace: group and page registry"]
    M --> G["Attached or detached tab group"]
    G --> P["DocumentPage: view mode"]
    P --> E["Existing source editor"]
    P --> B["This view's Markdown browser"]
```

Qt parenting controls widget lifetime as well as layout. Removing a tab slot and deleting a widget are different operations. We remove the slot, retain the page through the workspace registry, and add that same page to the destination. Closing a document instead releases its presentation and then lets the existing editor shutdown path dispose of the editor and workers.

## 2.2 Derive the three modes from visibility

The documentation question is: **How does Qt change whether a child widget is displayed?** The relevant method is inherited from QWidget: `setVisible(bool)`.

| Mode | Source visible | Preview visible |
|---|---:|---:|
| source | True | False |
| split | True | True |
| preview | False | True |

This table is the rule. Write it before writing button handlers. A handler chooses a mode, then applies these two Boolean values. It does not create another editor and does not reload the source document. The mode belongs to the individual page so two views of the same file can use different presentations.

Focus is separate from visibility. In preview-only mode, sending focus to the hidden source is wrong. The page's `focus_content` chooses the visible content widget. The workspace also observes focus entering preview descendants so Save and other existing commands still identify the right document.

## 2.3 Setup time versus event time

During construction, create the button and connect its `clicked` signal to a callable. When clicked later, Qt calls that callable. `button.clicked.connect(handler)` stores a connection; `button.clicked.connect(handler())` would immediately run the handler and try to connect its return value.

Loop callbacks need to retain the selected mode. `lambda checked=False, value=mode: self.set_mode(value)` accepts Qt's checked-state payload in the first argument and binds the current loop value in the second. Without `value=mode`, the callback can read the final loop value later, causing all three buttons to select the same mode.

## 2.4 Write the small example in order

Start with QApplication, QMainWindow and QTabWidget: these give you two windows and a place for a page in each. Create one QWidget page and put a horizontal QSplitter inside it. Add a QTextEdit source and a read-only QTextEdit preview. This miniature uses plain text in the preview so that ownership and movement remain visible without introducing Markdown conversion yet.

Create the three mode buttons next. Connect each to `mode`, which applies the visibility table. Then create Detach and Attach buttons. Their callbacks capture a destination QTabWidget. `move_page` asks which group currently contains the page, removes its tab slot, and adds that identical page object to the destination. The source text is never copied.

Finally create QApplication and show the Demo. The production version will replace these two fixed groups with a registry, the plain-text preview with a sanitized WebEngine preview, and the demonstration movement buttons with drag/drop and context commands. Its close behavior also needs real unsaved-change decisions; this miniature intentionally does not implement document closing.

**CREATE:** `lessons/moving_page.py`, an optional new study file. **BEFORE:** absent. **CODE TO ADD / AFTER:** the entire next block. Run `python lessons/moving_page.py` from the repository root in an environment with PyQt5. Edit text, switch modes, detach and attach. Programmatic movement and mode checks were executed; native desktop interaction still requires your verification.

**File: `lessons/moving_page.py`**

<!-- source-file:lessons/moving_page.py -->
```python
"""Run: python lessons/moving_page.py. Requires only PyQt5.

Small ownership example: move ONE source/preview container between windows.
The preview is plain text here, not the production Markdown renderer.
"""
import sys
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QSplitter,QTextEdit,QTabWidget

class Demo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('One page, two possible hosts')
        self.tabs=QTabWidget(self)
        self.setCentralWidget(self.tabs)
        self.floating=QMainWindow(self,Qt.Window)
        self.floating.setWindowTitle('Detached example — use Attach to move back')
        self.other_tabs=QTabWidget(self.floating)
        self.floating.setCentralWidget(self.other_tabs)
        self.page=QWidget()
        layout=QVBoxLayout(self.page)
        controls=QHBoxLayout()
        self.splitter=QSplitter(Qt.Horizontal)
        self.source=QTextEdit('Edit this text. Moving the page keeps its undo history.')
        self.preview=QTextEdit()
        self.preview.setReadOnly(True)
        self.source.textChanged.connect(self.update_preview)
        self.splitter.addWidget(self.source)
        self.splitter.addWidget(self.preview)
        for title,mode in [('Source','source'),('Both','split'),('Preview','preview')]:
            button=QPushButton(title)
            button.clicked.connect(lambda checked=False,value=mode:self.mode(value))
            controls.addWidget(button)
        for title,destination in [('Detach',self.other_tabs),('Attach',self.tabs)]:
            button=QPushButton(title)
            button.clicked.connect(lambda checked=False,target=destination:self.move_page(target))
            controls.addWidget(button)
        layout.addLayout(controls)
        layout.addWidget(self.splitter)
        self.tabs.addTab(self.page,'Example')
        self.update_preview()
        self.resize(900,400)
        self.floating.resize(900,400)

    def update_preview(self):
        self.preview.setPlainText(self.source.toPlainText())

    def mode(self,value):
        self.source.setVisible(value!='preview')
        self.preview.setVisible(value!='source')

    def move_page(self,target):
        source=self.tabs if self.tabs.indexOf(self.page)>=0 else self.other_tabs
        if source is target:
            return
        source.removeTab(source.indexOf(self.page))
        target.addTab(self.page,'Example')
        target.window().show()
        target.window().raise_()
        if target is self.tabs:
            self.floating.hide()

if __name__=='__main__':
    app=QApplication(sys.argv)
    window=Demo()
    window.show()
    raise SystemExit(app.exec_())
```


# 3. Explore the original APIs and project methods

The declarations below are original Qt 5 C++ declarations for the documented overloads. They are declarations, not invented library implementation bodies. The code we write uses PyQt5: an implicit Python receiver replaces the C++ receiver, and `exec_` is the PyQt5 spelling used for the drag's event loop. Direct links identify the defining class, including inherited operations.

## 3.1 Move a tab slot without destroying its page

```cpp
void removeTab(int index)
int addTab(QWidget *page, const QString &label)
int indexOf(QWidget *w) const
```

[QTabWidget.removeTab](https://doc.qt.io/qt-5/qtabwidget.html#removeTab), [addTab](https://doc.qt.io/qt-5/qtabwidget.html#addTab), [indexOf](https://doc.qt.io/qt-5/qtabwidget.html#indexOf).

Search vocabulary: “Qt QTabWidget remove tab keep widget.” The important distinction is that removing the slot does not delete the page. `index` is the source slot number; `page` is the existing widget; `label` is the displayed title; `w` is the widget to locate. `addTab` returns the new slot number, which is needed when restoring the tooltip and selecting the moved tab. `indexOf` returns −1 when absent.

Our EditorGroup translates the editor-oriented project interface into Qt's page-oriented interface. Its `page(index)` explicitly returns the container; its `widget(index)` deliberately returns the editor for existing project callers. That is a compatibility boundary specific to this repository, not a standard Qt convention.

## 3.2 Visibility and ownership

```cpp
void setVisible(bool visible)
void setParent(QWidget *parent)
QWidget *window() const
```

[QWidget visibility](https://doc.qt.io/qt-5/qwidget.html#visible-prop), [setParent](https://doc.qt.io/qt-5/qwidget.html#setParent), [window](https://doc.qt.io/qt-5/qwidget.html#window).

`visible` is the Boolean from our mode table. `parent` is the new owning widget, or None in Python to remove parenting. `window()` takes no explicit parameter and returns the current top-level widget; it does not promise that this is your application's MainWindow. That last distinction explains the PythonEditor edits.

Use the container APIs to reparent pages while moving. Use explicit `editor.setParent(None)` only when releasing a closed page, before deleting its wrapper. This leaves MainWindow in control of the editor's existing asynchronous shutdown.

## 3.3 A splitter is a layout, not a document registry

```cpp
void addWidget(QWidget *widget)
void setSizes(const QList<int> &list)
```

[QSplitter.addWidget](https://doc.qt.io/qt-5/qsplitter.html#addWidget), [setSizes](https://doc.qt.io/qt-5/qsplitter.html#setSizes).

The receiver is either the page's source/preview splitter or the workspace's group splitter. `widget` is the child to place. `list` supplies relative child sizes in order, passed as a Python list of integers. Once the global browser is removed, MainWindow's outer splitter has two children, so its sizing calls must also change. The workspace registry includes floating groups, but the main splitter contains only attached groups: `_resize_groups` must count the latter.

## 3.4 Drag/drop is a transport protocol

```cpp
void setMimeData(QMimeData *data)
Qt::DropAction exec(Qt::DropActions supportedActions = Qt::MoveAction)
```

[QDrag.setMimeData](https://doc.qt.io/qt-5/qdrag.html#setMimeData), [QDrag.exec](https://doc.qt.io/qt-5/qdrag.html#exec).

Search vocabulary: “Qt drag drop custom MIME move action.” `data` contains the transfer payload; `supportedActions` permits a move. Our MIME payload is an opaque random token for the current internal drag. The actual editor reference stays inside the workspace. A filename or arbitrary external payload cannot be interpreted as a widget reference.

The target validates the token, calls `drop_editor`, then accepts MoveAction. A successful internal move and a rejected drag are different outcomes. An ignored drag outside tab bars becomes detachment only if Escape did not cancel it. `exec_` runs a nested drag event loop: deleting the source tab bar during that loop can invalidate the drag object. We postpone empty-group destruction until it returns, then clear the token and clean up empty hosts.

## 3.5 Close requests may be refused

```cpp
void accept()
void ignore()
```

[QCloseEvent behavior](https://doc.qt.io/qt-5/qcloseevent.html). These parameterless inherited event operations let the handler allow or veto closure. Our detached host does not implement another save dialog. It emits the existing close request and checks whether a tab remains. Cancellation, save failure, or existing pin protection retains a tab and therefore retains the window.

The result of emitting a Qt signal is not a collected return value from its slots. That is why the host observes whether the tab was actually removed instead of relying on the return value of `emit`.

## 3.6 Load a browser shell, then update sanitized content

```cpp
void setHtml(const QString &html, const QUrl &baseUrl = QUrl())
void loadFinished(bool ok)
```

[QWebEngineView.setHtml](https://doc.qt.io/qt-5/qwebengineview.html#setHtml), [loadFinished](https://doc.qt.io/qt-5/qwebengineview.html#loadFinished).

`html` is the fixed shell containing a `content` element. The default empty base URL preserves the existing preview behavior; this change does not add a new local-image resolver. `loadFinished` is a signal carrying a success Boolean. Connect it before loading, then render only after success.

The existing `_render_markdown_safely` remains the sanitizer. Each page requests sanitized content for its own editor, JSON-encodes that HTML into a JavaScript string literal, and updates only its browser. The per-page single-shot timer coalesces rapid edits. Hidden or source-only pages retain a dirty flag and defer rendering until visible again. No continuous polling loop is added.

## 3.7 Read the existing move method before extending it

The next block is the **complete original `MultiTabView.move_editor` method**, copied from the pinned repository. Its arguments are the existing editor and destination group. It saves title, tooltip and icon before removing the old slot, then selects the new slot and emits the same editor identity. Our subclass reuses this sequence through EditorGroup's compatibility methods.

```python
    def move_editor(self, editor, destination):
        source = self.group_for_editor(editor)
        
        if source is None or destination not in self._groups:
            return False
            
        if source is destination:
            return True
            
        source_index = source.indexOf(editor)
        title = source.tabText(source_index)
        tooltip = source.tabToolTip(source_index)
        icon = source.tabIcon(source_index)
        
        source.removeTab(source_index)
        
        destination_index = destination.addTab(editor, icon, title)
        destination.setTabToolTip(destination_index, tooltip)
        destination.setCurrentIndex(destination_index)
        
        self._set_active_group(destination)
        editor.setFocus()
        
        self.editorMoved.emit(editor)
        self._remove_empty_group(source)
        self._resize_groups()
        
        return True
```


The old method assumes all groups occupy one splitter and directly focuses the editor. Our overrides change resizing/empty-host cleanup and finish by focusing the page's visible content. The original implementation remains in `multi_tab_view.py`; do not replace it with a second copy.

## 3.8 Debounce edits and update this browser's document

**Original PyQt5 binding overloads inspected in the authoring environment:**

```text
start(self, msec: int)
start(self)
runJavaScript(self, scriptSource: Optional[str])
```

[QTimer.start](https://doc.qt.io/qt-5/qtimer.html#start) belongs to `PyQt5.QtCore.QTimer`. Our receiver is the timer owned by one DocumentPage. Set its interval to 100 milliseconds and single-shot mode during construction, then call parameterless `start()`. Restarting an active timer postpones its timeout: several rapid edits produce one render after typing settles. `stop()` takes no additional parameter and cancels pending work when the page hides or its mode changes. The timer never owns document text.

[QWebEnginePage.runJavaScript](https://doc.qt.io/qt-5/qwebenginepage.html#runJavaScript) belongs to the browser's page object. The receiver is `self.web.page()`, not the tab workspace. `scriptSource` is the complete JavaScript statement. We use the overload without a result callback because this operation updates content rather than returning data. Submission is asynchronous; calling it does not mean painting has finished.

Write the pipeline in that order: obtain sanitized HTML from the existing renderer, encode it with `json.dumps`, build a statement assigning the string to the shell's content element, and submit it to this page. JSON encoding protects the JavaScript string boundary; it is not an HTML sanitizer. Both the existing sanitization step and the encoding step are necessary for their separate roles. A browser readiness signal gates this operation; a successful Python unit test using a Web substitute cannot prove the browser loaded or rendered the result.

# 4. Plan the integration

| Operation | Exact project-relative file | Responsibility |
|---|---|---|
| CREATE | `code_intelligence/document_page.py` | One editor container, mode controls, its browser and debounce lifecycle. |
| CREATE | `code_intelligence/detachable_tabs.py` | Compatible groups, detached hosts, moves, focus, drag transport and cleanup. |
| MODIFY | `main.py` | Construction, preview routes, menus, two-child splitter sizes, mode persistence and conversion. |
| MODIFY | `python_editor/pythoneditor.py` | Two service lookups use the retained application window. |
| CREATE | `tests/test_detachable_tabs.py` | Focused Qt behavior tests with a deterministic browser substitute. |
| OPTIONAL CREATE | `lessons/moving_page.py` | Runnable ownership/visibility example. |
| KEEP | `code_intelligence/multi_tab_view.py` | Existing editor-oriented interface and base move logic. |
| KEEP | `code_intelligence/document_state.py` | Shared documents, dirty state, pinned views and analysis ownership. |
| KEEP | `pyproject.toml`, assets and theme files | Existing dependencies/package discovery cover this feature. |

Install the existing development dependencies from the repository root with `python -m pip install -e ".[test]"`. The inspected source entry point is `python main.py`; the installed GUI entry is `markdown-editor`. Neither command implies a particular executable-freezing recipe. Test the final packaged application using your existing Windows build process.

# 5. Write the implementation

## 5.1 Create DocumentPage

**Operation:** CREATE `code_intelligence/document_page.py`. **BEFORE:** file absent in the inspected tree. **Sources:** Sections 3.2, 3.3 and 3.6. **CODE TO ADD / AFTER:** the entire block following this walkthrough.

Start with JSON, Qt's timer and widget/layout classes, and QWebEngineView. Store the existing editor and optional renderer. A missing renderer means a source-only language, so Python tabs do not receive misleading Markdown controls.

Create the single-shot timer before connecting text changes. Create the page layout and splitter, then put the editor inside. For Markdown, add the exclusive button group, browser and shell-load connection. `web_factory` is an explicit test dependency: production creates QWebEngineView; tests can inspect the transport without launching Chromium.

Write `set_mode` from the visibility table. Stop any pending timer before applying a new mode, update button checks, then set the focus proxy. `focus=False` is used during restoration and conversion so restoring another tab's mode does not steal focus. `request_render` marks content dirty even while hidden. `render` checks readiness, visibility, mode and dirty state before calling the supplied sanitizer. Clearing dirty happens after submitting the update, not merely when a user types.

Finally write show/hide event handlers and `release`. Hiding stops pending work; showing retries dirty content. Releasing disconnects source changes, detaches the existing editor and schedules deletion of the page and browser. It does not call editor.shutdown: MainWindow already owns that responsibility, including waiting for Python workers.

**File: `code_intelligence/document_page.py`**

<!-- source-file:code_intelligence/document_page.py -->
```python
"""One movable page per editor view; Markdown mode belongs to this page."""
import json
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QToolButton, QButtonGroup, QSplitter
from PyQt5.QtWebEngineWidgets import QWebEngineView


class DocumentPage(QWidget):
    """Retain the original editor while switching its presentation.

    renderer is None for source-only languages, otherwise a callable accepting
    Markdown text and returning sanitized HTML. web_factory is injectable for
    tests; production uses the project's existing Qt WebEngine dependency.
    """
    MODES = ('source', 'split', 'preview')

    def __init__(self, editor, renderer=None, css='', web_factory=QWebEngineView):
        super().__init__()
        self.editor = editor
        self.renderer = renderer
        self.mode = 'split' if renderer else 'source'
        self.ready = False
        self.dirty = True
        self.stopped = False
        self.web = None
        self.buttons = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.render)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.addWidget(editor)
        self.splitter.setChildrenCollapsible(False)
        if renderer:
            controls = QHBoxLayout()
            self.button_group = QButtonGroup(self)
            self.button_group.setExclusive(True)
            for mode, title in zip(self.MODES, ('Source', 'Source + Preview', 'Preview')):
                button = QToolButton(self)
                button.setText(title)
                button.setAccessibleName(title)
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, value=mode: self.set_mode(value))
                self.button_group.addButton(button)
                controls.addWidget(button)
                self.buttons.append(button)
            controls.addStretch()
            layout.addLayout(controls)
            self.web = web_factory()
            self.web.setAccessibleName('Markdown preview')
            self.splitter.addWidget(self.web)
            self.web.loadFinished.connect(self.loaded)
            self.web.setHtml('<!doctype html><html><head><meta charset="utf-8">'
                             f'<style>{css}</style></head><body><div id="content"></div></body></html>')
            editor.textChanged.connect(self.request_render)
        layout.addWidget(self.splitter)
        self.set_mode(self.mode, focus=False)

    def set_mode(self, mode, focus=True):
        """Change visibility only: never replace editor text or its document."""
        if mode not in self.MODES or not self.web:
            mode = 'source'
        self.mode = mode
        self.timer.stop()
        self.editor.setVisible(mode != 'preview')
        if self.web:
            self.web.setVisible(mode != 'source')
            for value, button in zip(self.MODES, self.buttons):
                button.setChecked(value == mode)
        self.setFocusProxy(self.web if mode == 'preview' else self.editor)
        if focus:
            self.focus_content()
        self.request_render()

    def focus_content(self):
        """Focus the visible content instead of the hidden source editor."""
        (self.web if self.mode == 'preview' else self.editor).setFocus(Qt.OtherFocusReason)

    def loaded(self, ok):
        """Render only after this page's HTML shell has loaded."""
        self.ready = bool(ok)
        self.request_render()

    def request_render(self):
        """Mark stale content; debounce only visible preview work."""
        self.dirty = True
        if not self.stopped and self.web and self.isVisible() and self.mode != 'source':
            self.timer.start()

    def render(self):
        """Use the editor's sanitizer, then JSON-encode the JavaScript payload."""
        if self.stopped or not self.ready or not self.isVisible() or self.mode == 'source' or not self.dirty:
            return
        payload = json.dumps(self.renderer(self.editor.text()))
        self.web.page().runJavaScript(f'document.getElementById("content").innerHTML = {payload};')
        self.dirty = False

    def sync_scroll(self):
        """Preserve the existing source-to-preview proportional scrolling."""
        if not self.web or not self.ready or self.mode == 'source' or not self.isVisible():
            return
        denominator = max(self.editor.lines() - self.editor.SendScintilla(2370), 1)
        ratio = min(max(self.editor.firstVisibleLine() / denominator, 0.0), 1.0)
        self.web.page().runJavaScript('window.scrollTo(0, (document.documentElement.scrollHeight'
                                     f' - window.innerHeight) * {ratio});')

    def showEvent(self, event):
        super().showEvent(event)
        if self.dirty:
            self.request_render()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def release(self):
        """Dispose presentation; editor shutdown remains MainWindow's job."""
        self.stopped = True
        self.timer.stop()
        if self.renderer:
            self.editor.textChanged.disconnect(self.request_render)
        self.editor.setParent(None)
        self.deleteLater()
```


## 5.2 Create the detachable workspace extension

**Operation:** CREATE `code_intelligence/detachable_tabs.py`. **BEFORE:** file absent. **Sources:** Sections 3.1–3.5 and the original MultiTabView method above. **CODE TO ADD / AFTER:** the entire next block.

Start with the internal MIME type and TabBar. Record the pressed editor rather than just its numeric index: the index can change while tabs reorder. Keep native reordering while the pointer remains inside the bar. After the drag-distance threshold and leaving its bounds, start an internal drag. On the target, validate the token before accepting or moving anything. A drop uses the destination slot under the pointer; empty bar space appends.

Write EditorGroup next. It is the bridge between Qt pages and the repository's existing editor API. `addTab` obtains or creates one DocumentPage for an editor. `widget`, `currentWidget`, and `indexOf` continue to speak in editor identities. That lets existing close-right, duplicate, sort, title and session code keep working. `page` is the intentionally explicit escape hatch for the actual container.

Write DetachedWindow as a lightweight QMainWindow with an existing group as its central widget. Do not instantiate the application's MainWindow: that would start another collection of services. Associate existing QAction objects with this host so shortcuts use the existing handlers. The close loop emits closeEditorRequested one tab at a time; it refuses closure when the same tab remains. Save As may replace an editor, so the loop continues with the replacement rather than treating an old object reference as the whole document.

Initialize the page registry before calling the base constructor, because its constructor calls our overridden `_create_group`. Each group registers its usual current/close/context signals. `groups()` inherited from the base includes floating groups for global document operations. `attached_groups()` is the narrower list used for splitter sizing and session positions.

Focus changes inside either source or browser select the corresponding active group. `focus_editor` raises the correct host and then focuses visible page content. Moves call the original transfer logic; the same page stays in the registry. A detached empty group can be destroyed, but the last attached group is retained as a return target. During a drag or a close loop, cleanup is deferred until that operation is finished.

Finally write `start_drag` with a try/finally boundary. Install the temporary Escape observer, create the token and QDrag, then execute it. If the drag is ignored outside a bar and was not canceled, detach. Regardless of outcome, remove the observer, clear transport state, release the drag and clean empty groups. This cleanup is part of the feature, not optional polish.

**File: `code_intelligence/detachable_tabs.py`**

<!-- source-file:code_intelligence/detachable_tabs.py -->
```python
"""Extend the existing editor-oriented tab API with movable document pages."""
from uuid import uuid4
from PyQt5.QtCore import Qt, QEvent, QMimeData, QPoint
from PyQt5.QtGui import QDrag, QCursor
from PyQt5.QtWidgets import QApplication, QTabWidget, QTabBar, QMainWindow, QAction
from .multi_tab_view import MultiTabView

MIME = 'application/x-mycodeeditor-tab'


class TabBar(QTabBar):
    """Use native reorder inside the bar, MIME moves after leaving its bounds."""
    def __init__(self, group):
        super().__init__(group)
        self.group = group
        self.origin = QPoint()
        self.pressed_editor = None
        self.setAcceptDrops(True)

    def mousePressEvent(self, event):
        self.origin = event.pos()
        index = self.tabAt(event.pos())
        self.pressed_editor = self.group.widget(index) if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.pressed_editor is not None and event.buttons() & Qt.LeftButton
                and (event.pos() - self.origin).manhattanLength() >= QApplication.startDragDistance()
                and not self.rect().contains(event.pos())):
            editor, self.pressed_editor = self.pressed_editor, None
            self.group.manager.start_drag(editor, self)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.pressed_editor = None
        super().mouseReleaseEvent(event)

    def valid(self, event):
        manager = self.group.manager
        return (manager.drag_editor is not None and event.mimeData().hasFormat(MIME)
                and bytes(event.mimeData().data(MIME)) == manager.drag_token)

    def dragEnterEvent(self, event):
        if self.valid(event):
            event.setDropAction(Qt.MoveAction)
            event.accept()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        if not self.valid(event):
            event.ignore()
            return
        index = self.tabAt(event.pos())
        self.group.manager.drop_editor(self.group.manager.drag_editor, self.group, index)
        event.setDropAction(Qt.MoveAction)
        event.accept()


class EditorGroup(QTabWidget):
    """Expose editors to existing callers while Qt internally owns full pages.

    widget/currentWidget/indexOf intentionally preserve MultiTabView's old
    editor contract. page() explicitly retrieves the underlying Qt page.
    """
    def __init__(self, manager):
        super().__init__(manager)
        self.manager = manager
        self.host = None
        self.setTabBar(TabBar(self))

    def page(self, index):
        return super().widget(index)

    def widget(self, index):
        page = self.page(index)
        return page.editor if page else None

    def currentWidget(self):
        return self.widget(self.currentIndex())

    def indexOf(self, editor):
        return super().indexOf(self.manager.pages.get(editor)) if editor in self.manager.pages else -1

    def addTab(self, editor, *args):
        page = self.manager.pages.get(editor)
        if page is None:
            page = self.manager.page_factory(editor)
            self.manager.pages[editor] = page
        return super().addTab(page, *args)


class DetachedWindow(QMainWindow):
    """A tab-group host, not another MainWindow or another analysis service."""
    def __init__(self, manager, group):
        super().__init__(manager.window(), Qt.Window)
        self.manager, self.group = manager, group
        self.closing_tabs = False
        self.setWindowTitle('MyCodeEditor — Detached tabs')
        self.setWindowIcon(manager.window().windowIcon())
        self.setCentralWidget(group)
        self.resize(1000, 700)
        # Associate the same actions; do not duplicate handlers or shortcuts.
        self.addActions(manager.window().findChildren(QAction))

    def closeEvent(self, event):
        """Use the existing close path; a retained tab vetoes window closure.

        Already closed earlier tabs stay closed if a later prompt is canceled,
        matching the existing sequential close-all behavior. Pinned tabs also
        veto closure until explicitly unpinned; no data is silently discarded.
        """
        self.closing_tabs = True
        try:
            while self.group.count():
                editor = self.group.widget(0)
                self.manager.closeEditorRequested.emit(editor)
                if self.group.count() and self.group.widget(0) is editor:
                    event.ignore()
                    return
                # Save As can replace the editor. Retry the replacement via
                # the same close path on the next loop iteration.
            event.accept()
        finally:
            self.closing_tabs = False
        self.manager._remove_empty_group(self.group)


class DetachableTabView(MultiTabView):
    """Keep the existing editor registry and add window/page ownership.

    page_factory(editor) returns one DocumentPage. Groups includes attached
    and detached groups so Save All, close, search and session traversal keep
    seeing all editor views. At least one attached group always remains.
    """
    def __init__(self, parent=None, page_factory=None):
        self.pages = {}
        self.page_factory = page_factory
        self.drag_editor = None
        self.drag_token = b''
        self.drag_cancelled = False
        self.dragging = False
        super().__init__(parent)
        QApplication.instance().focusChanged.connect(self._focus_changed)

    def _create_group(self, after=None):
        group = EditorGroup(self)
        group.setTabsClosable(True)
        group.setMovable(True)
        group.setDocumentMode(True)
        group.setElideMode(Qt.ElideMiddle)
        group.currentChanged.connect(lambda index, target=group: self._on_group_current_changed(target, index))
        group.tabCloseRequested.connect(lambda index, target=group: self._on_group_close_requested(target, index))
        group.setContextMenuPolicy(Qt.CustomContextMenu)
        group.customContextMenuRequested.connect(lambda pos, target=group: self.tabContextMenuRequested.emit(target, pos))
        group.tabBar().installEventFilter(self)
        position = self._groups.index(after) + 1 if after in self._groups else len(self._groups)
        self._groups.insert(position, group)
        self.insertWidget(len(self.attached_groups()) - 1, group)
        self._set_active_group(group)
        self._resize_groups()
        return group

    def attached_groups(self):
        return [group for group in self._groups if group.host is None]

    def _resize_groups(self):
        count = len(self.attached_groups())
        if count:
            self.setSizes([max(self.width() // count, 1)] * count)

    def _focus_changed(self, old, current):
        if current:
            for editor, page in self.pages.items():
                if current is page or page.isAncestorOf(current):
                    group = self.group_for_editor(editor)
                    if group:
                        self._set_active_group(group)
                    break

    def focus_editor(self, editor):
        group = self.group_for_editor(editor)
        if not group:
            return False
        group.setCurrentIndex(group.indexOf(editor))
        self._set_active_group(group)
        host = group.window()
        host.show()
        host.raise_()
        host.activateWindow()
        self.pages[editor].focus_content()
        return True

    def add_editor(self, editor, title, group=None):
        result = super().add_editor(editor, title, group)
        self.pages[editor].focus_content()
        return result

    def move_editor(self, editor, destination):
        result = super().move_editor(editor, destination)
        if result:
            self.focus_editor(editor)
        return result

    def detach_editor(self, editor, position=None):
        if self.group_for_editor(editor) is None:
            return None
        group = self._create_group()
        host = DetachedWindow(self, group)
        group.host = host
        if position is not None:
            host.move(position)
        host.show()
        self.move_editor(editor, group)
        self._resize_groups()
        return host

    def attach_editor(self, editor):
        return self.move_editor(editor, self.attached_groups()[0])

    def drop_editor(self, editor, destination, index=-1):
        if self.move_editor(editor, destination) and index >= 0:
            destination.tabBar().moveTab(destination.indexOf(editor), min(index, destination.count() - 1))

    def _remove_empty_group(self, group):
        if group not in self._groups or group.count() or self.dragging:
            return
        if group.host and group.host.closing_tabs:
            return
        if group.host is None and len(self.attached_groups()) == 1:
            return
        self._groups.remove(group)
        host = group.host
        if host:
            host.hide()
            host.deleteLater()
        else:
            group.setParent(None)
            group.deleteLater()
        self._set_active_group(self.attached_groups()[0])
        self._resize_groups()

    def remove_editor(self, editor):
        if editor not in self.pages:
            return False
        result = super().remove_editor(editor)
        if result:
            self.pages.pop(editor).release()
        return result

    def mode_for(self, editor):
        page = self.pages.get(editor)
        return page.mode if page else 'source'

    def set_mode(self, editor, mode):
        if editor in self.pages:
            self.pages[editor].set_mode(mode, focus=False)

    def eventFilter(self, watched, event):
        if self.dragging and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.drag_cancelled = True
        return super().eventFilter(watched, event)

    def start_drag(self, editor, bar):
        """Keep the source alive until QDrag's nested event loop has ended."""
        self.drag_editor = editor
        self.drag_token = uuid4().hex.encode('ascii')
        self.drag_cancelled = False
        self.dragging = True
        app = QApplication.instance()
        app.installEventFilter(self)
        drag = QDrag(bar)
        mime = QMimeData()
        mime.setData(MIME, self.drag_token)
        drag.setMimeData(mime)
        try:
            action = drag.exec_(Qt.MoveAction)
            point = QCursor.pos()
            over_bar = any(group.tabBar().rect().contains(group.tabBar().mapFromGlobal(point))
                           for group in self._groups if group.isVisible())
            if action == Qt.IgnoreAction and not self.drag_cancelled and not over_bar:
                self.detach_editor(editor, point)
        finally:
            app.removeEventFilter(self)
            self.dragging = False
            self.drag_editor = None
            self.drag_token = b''
            drag.deleteLater()
            for group in list(self._groups):
                self._remove_empty_group(group)
```


## 5.3 Modify the existing integration points

Each step below gives the enclosing method, copied BEFORE context, the exact change, and the resulting AFTER context. These edits are cumulative: apply them in order. Entire replaced methods are included where needed. For removals, remove the stated old block; the AFTER context shows what joins together. Do not replace the entire MainWindow or overwrite your local edits.

### Step main.py: 1 — module imports

**Operation:** REPLACE. **File:** `main.py`. **Where:** `module imports`, matching the context below.

**Why / Writing walkthrough:** Import the new page and workspace classes; keep the original MultiTabView module as the base. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
from code_intelligence.find_replace import FindReplaceBar
from code_intelligence.locations_panel import LocationsPanel
from code_intelligence.multi_tab_view import MultiTabView
from code_intelligence.performance import timed
```

**Exact old block to replace/remove:**

```python
from code_intelligence.multi_tab_view import MultiTabView
```

**CODE TO REPLACE WITH:**

```python
from code_intelligence.detachable_tabs import DetachableTabView
from code_intelligence.document_page import DocumentPage
```

**AFTER — combined result:**

```python
from code_intelligence.find_replace import FindReplaceBar
from code_intelligence.locations_panel import LocationsPanel
from code_intelligence.detachable_tabs import DetachableTabView
from code_intelligence.document_page import DocumentPage
from code_intelligence.performance import timed
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 2 — set_up_body

**Operation:** REPLACE. **File:** `main.py`. **Where:** `set_up_body`, matching the context below.

**Why / Writing walkthrough:** Construct the workspace with the explicit page factory. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        body_frame.setLayout(body)

        self.tab_view = MultiTabView(self)
        self.tab_view.setContentsMargins(0, 0, 0, 0)
```

**Exact old block to replace/remove:**

```python
        self.tab_view = MultiTabView(self)
```

**CODE TO REPLACE WITH:**

```python
        self.tab_view = DetachableTabView(self, page_factory=self._make_document_page)
```

**AFTER — combined result:**

```python
        body_frame.setLayout(body)

        self.tab_view = DetachableTabView(self, page_factory=self._make_document_page)
        self.tab_view.setContentsMargins(0, 0, 0, 0)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 3 — set_up_body

**Operation:** REMOVE. **File:** `main.py`. **Where:** `set_up_body`, matching the context below.

**Why / Writing walkthrough:** Remove the global preview construction; each Markdown page owns its preview. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        # editor_layout = QStackedWidget(editor_container)

        self.preview = QWebEngineView()

        # --- Setup for the Sidebar
```

**Exact old block to replace/remove:**

```python
        self.preview = QWebEngineView()
```

**Code operation:** remove that exact old block; add no substitute.

**AFTER — combined result:**

```python
        # editor_layout = QStackedWidget(editor_container)


        # --- Setup for the Sidebar
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 4 — init_ui

**Operation:** REMOVE. **File:** `main.py`. **Where:** `init_ui`, matching the context below.

**Why / Writing walkthrough:** Remove global browser setup; DocumentPage connects loadFinished before loading its shell. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        self.set_up_console_dock()

        self._preview_ready = False
        self.preview.loadFinished.connect(self._on_preview_loaded)
        base = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{self._preview_css}</style></head><body><div id="content"></div></body></html>"""
        self.preview.setHtml(base)
        self.statusBar().setFont(self.window_font)
        self.statusBar().setStyleSheet("""
```

**Exact old block to replace/remove:**

```python
        self._preview_ready = False
        self.preview.loadFinished.connect(self._on_preview_loaded)
        base = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{self._preview_css}</style></head><body><div id="content"></div></body></html>"""
        self.preview.setHtml(base)
```

**Code operation:** remove that exact old block; add no substitute.

**AFTER — combined result:**

```python
        self.set_up_console_dock()

        self.statusBar().setFont(self.window_font)
        self.statusBar().setStyleSheet("""
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 5 — set_up_body

**Operation:** REPLACE. **File:** `main.py`. **Where:** `set_up_body`, matching the context below.

**Why / Writing walkthrough:** Keep only the side panel and editor workspace in the outer splitter. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        self.editor_stack.setCurrentWidget(self.welcome_page)
        
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.addWidget(self.preview)
        self.hs_split.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.hs_split.setSizes([300, 550, 550])
```

**Exact old block to replace/remove:**

```python
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.addWidget(self.preview)
```

**CODE TO REPLACE WITH:**

```python
        self.hs_split.addWidget(self.editor_stack)
```

**AFTER — combined result:**

```python
        self.editor_stack.setCurrentWidget(self.welcome_page)
        
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.hs_split.setSizes([300, 550, 550])
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 6 — set_up_body

**Operation:** REPLACE. **File:** `main.py`. **Where:** `set_up_body`, matching the context below.

**Why / Writing walkthrough:** Resize the two remaining outer-splitter children. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.hs_split.setSizes([300, 550, 550])
        body.addWidget(self.hs_split)
```

**Exact old block to replace/remove:**

```python

        self.hs_split.setSizes([300, 550, 550])
```

**CODE TO REPLACE WITH:**

```python

        self.hs_split.setSizes([300, 1100])
```

**AFTER — combined result:**

```python
        
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.hs_split.setSizes([300, 1100])
        body.addWidget(self.hs_split)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 7 — toggle_sidebar

**Operation:** REPLACE. **File:** `main.py`. **Where:** `toggle_sidebar`, matching the context below.

**Why / Writing walkthrough:** Update sidebar show sizing for two children. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        # If showing, restore the splitter sizes so the panel has width
        if not currently_visible:
            # Give the sidebar 250px, let the editor and preview share the rest
            self.hs_split.setSizes([250, 575, 575])
        else:
```

**Exact old block to replace/remove:**

```python
            # Give the sidebar 250px, let the editor and preview share the rest
            self.hs_split.setSizes([250, 575, 575])
```

**CODE TO REPLACE WITH:**

```python
            # Give the sidebar 250px and the workspace the remaining width.
            self.hs_split.setSizes([250, 1150])
```

**AFTER — combined result:**

```python
        # If showing, restore the splitter sizes so the panel has width
        if not currently_visible:
            # Give the sidebar 250px and the workspace the remaining width.
            self.hs_split.setSizes([250, 1150])
        else:
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 8 — toggle_sidebar

**Operation:** REPLACE. **File:** `main.py`. **Where:** `toggle_sidebar`, matching the context below.

**Why / Writing walkthrough:** Update sidebar hide sizing for two children. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        else:
            # Collapsing: set sidebar with to 0
            self.hs_split.setSizes([0, 575, 575])
```

**Exact old block to replace/remove:**

```python
            self.hs_split.setSizes([0, 575, 575])
```

**CODE TO REPLACE WITH:**

```python
            self.hs_split.setSizes([0, 1400])
```

**AFTER — combined result:**

```python
        else:
            # Collapsing: set sidebar with to 0
            self.hs_split.setSizes([0, 1400])
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 9 — toggle_preview

**Operation:** REPLACE. **File:** `main.py`. **Where:** `toggle_preview`, matching the context below.

**Why / Writing walkthrough:** Keep Ctrl+J, but make it operate on the active tab rather than a global browser. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            self.hs_split.setSizes([0, 1400])

    def toggle_preview(self):
        """Hide/Show the Markdown preview panel."""
        currently_visible = self.preview.isVisible()
        self.preview.setVisible(not currently_visible)

        if currently_visible:
            # Hiding preview: give all space to sidebar + editor
            self.hs_split.setSizes([250, 850, 0])
        else:
            # Showing preview: restore even split
            self.hs_split.setSizes([250, 575, 575])

    def toggle_console(self):
```

**Exact old block to replace/remove:**

```python
    def toggle_preview(self):
        """Hide/Show the Markdown preview panel."""
        currently_visible = self.preview.isVisible()
        self.preview.setVisible(not currently_visible)

        if currently_visible:
            # Hiding preview: give all space to sidebar + editor
            self.hs_split.setSizes([250, 850, 0])
        else:
            # Showing preview: restore even split
            self.hs_split.setSizes([250, 575, 575])
```

**CODE TO REPLACE WITH:**

```python
    def toggle_preview(self):
        """Cycle only the active Markdown tab's source/split/preview mode."""
        page = self.tab_view.pages.get(self.current_editor())
        if page and page.web:
            index = page.MODES.index(page.mode)
            page.set_mode(page.MODES[(index + 1) % len(page.MODES)])
```

**AFTER — combined result:**

```python
            self.hs_split.setSizes([0, 1400])

    def toggle_preview(self):
        """Cycle only the active Markdown tab's source/split/preview mode."""
        page = self.tab_view.pages.get(self.current_editor())
        if page and page.web:
            index = page.MODES.index(page.mode)
            page.set_mode(page.MODES[(index + 1) % len(page.MODES)])

    def toggle_console(self):
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 10 — _on_current_editor_changed

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_on_current_editor_changed`, matching the context below.

**Why / Writing walkthrough:** Changing active tabs must not overwrite their selected view mode. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            self.outline_tree.clear()

        if isinstance(editor, MarkdownEditor):
            self.preview.show()
            self.render_preview()
        else:
            self.preview.hide()

    def change_editor_python(self):
```

**Exact old block to replace/remove:**

```python
        if isinstance(editor, MarkdownEditor):
            self.preview.show()
            self.render_preview()
        else:
            self.preview.hide()
```

**CODE TO REPLACE WITH:**

```python
        if isinstance(editor, MarkdownEditor):
            self.render_preview()
```

**AFTER — combined result:**

```python
            self.outline_tree.clear()

        if isinstance(editor, MarkdownEditor):
            self.render_preview()

    def change_editor_python(self):
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 11 — change_editor_python

**Operation:** REPLACE. **File:** `main.py`. **Where:** `change_editor_python`, matching the context below.

**Why / Writing walkthrough:** Python pages naturally have no preview. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
    def change_editor_python(self):
        self.python_editor_active = True
        self._swap_editor(PythonEditor)
        self.preview.hide()
        self.statusBar().showMessage("Python-Editor applied", 2000)
```

**Exact old block to replace/remove:**

```python
        self._swap_editor(PythonEditor)
        self.preview.hide()
```

**CODE TO REPLACE WITH:**

```python
        self._swap_editor(PythonEditor)
```

**AFTER — combined result:**

```python
    def change_editor_python(self):
        self.python_editor_active = True
        self._swap_editor(PythonEditor)
        self.statusBar().showMessage("Python-Editor applied", 2000)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 12 — change_editor_markdown

**Operation:** REPLACE. **File:** `main.py`. **Where:** `change_editor_markdown`, matching the context below.

**Why / Writing walkthrough:** Markdown conversion creates a page with its own view controls. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
    def change_editor_markdown(self):
        self.python_editor_active = False
        self._swap_editor(MarkdownEditor)
        self.preview.show()
        QTimer.singleShot(0, self.render_preview)
```

**Exact old block to replace/remove:**

```python
        self._swap_editor(MarkdownEditor)
        self.preview.show()
```

**CODE TO REPLACE WITH:**

```python
        self._swap_editor(MarkdownEditor)
```

**AFTER — combined result:**

```python
    def change_editor_markdown(self):
        self.python_editor_active = False
        self._swap_editor(MarkdownEditor)
        QTimer.singleShot(0, self.render_preview)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 13 — MainWindow

**Operation:** REPLACE. **File:** `main.py`. **Where:** `MainWindow`, matching the context below.

**Why / Writing walkthrough:** Route the existing render/debounce call sites to the active page. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        )
    
    @timed("gui.markdown_render")
    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
        editor = self.current_editor()

        if not isinstance(editor, MarkdownEditor) or not self._preview_ready:
            return

        safe_body = self._render_markdown_safely(editor.text())
        # json.dumps creats a valid JavaScript string literal. Never interpolate
        # document text directly into JavaScript source.
        payload = json.dumps(safe_body)
        script = f'document.getElementById("content").innerHTML = {payload};'
        self.preview.page().runJavaScript(script)

    def _on_preview_loaded(self, ok):
```

**Exact old block to replace/remove:**

```python
    @timed("gui.markdown_render")
    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
        editor = self.current_editor()

        if not isinstance(editor, MarkdownEditor) or not self._preview_ready:
            return

        safe_body = self._render_markdown_safely(editor.text())
        # json.dumps creats a valid JavaScript string literal. Never interpolate
        # document text directly into JavaScript source.
        payload = json.dumps(safe_body)
        script = f'document.getElementById("content").innerHTML = {payload};'
        self.preview.page().runJavaScript(script)
```

**CODE TO REPLACE WITH:**

```python
    @timed("gui.markdown_render")
    def render_preview(self):
        """Request a render on the active document page only."""
        page = self.tab_view.pages.get(self.current_editor())
        if page:
            page.request_render()
```

**AFTER — combined result:**

```python
        )
    
    @timed("gui.markdown_render")
    def render_preview(self):
        """Request a render on the active document page only."""
        page = self.tab_view.pages.get(self.current_editor())
        if page:
            page.request_render()

    def _on_preview_loaded(self, ok):
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 14 — _on_preview_loaded

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_on_preview_loaded`, matching the context below.

**Why / Writing walkthrough:** Replace the obsolete global load callback with the page factory used during add_editor. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            page.request_render()

    def _on_preview_loaded(self, ok):
        """Enable rendering only when the fixed preview shell loads."""
        self._preview_ready = bool(ok)
        if self._preview_ready:
            self.render_preview()
        else:
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)
    
    @timed("gui.preview_scroll")
```

**Exact old block to replace/remove:**

```python
    def _on_preview_loaded(self, ok):
        """Enable rendering only when the fixed preview shell loads."""
        self._preview_ready = bool(ok)
        if self._preview_ready:
            self.render_preview()
        else:
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)
```

**CODE TO REPLACE WITH:**

```python
    def _make_document_page(self, editor):
        """Keep the existing sanitizer and CSS, with one browser per Markdown view."""
        editor._workspace_window = self
        renderer = self._render_markdown_safely if isinstance(editor, MarkdownEditor) else None
        return DocumentPage(editor, renderer, self._preview_css)
```

**AFTER — combined result:**

```python
            page.request_render()

    def _make_document_page(self, editor):
        """Keep the existing sanitizer and CSS, with one browser per Markdown view."""
        editor._workspace_window = self
        renderer = self._render_markdown_safely if isinstance(editor, MarkdownEditor) else None
        return DocumentPage(editor, renderer, self._preview_css)
    
    @timed("gui.preview_scroll")
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 15 — MainWindow

**Operation:** REPLACE. **File:** `main.py`. **Where:** `MainWindow`, matching the context below.

**Why / Writing walkthrough:** Keep the existing scrolling signal connections and route by editor identity. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        return DocumentPage(editor, renderer, self._preview_css)
    
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
            return
        total = editor.lines()
        visible = editor.SendScintilla(2370)
        first = editor.firstVisibleLine()
        denom = max(total - visible, 1)
        ratio = min(max(first / denom, 0.0), 1.0)
        js = f"""
        var h = document.documentElement.scrollHeight - window.innerHeight;
        window.scrollTo(0, h * {ratio});
        """
        self.preview.page().runJavaScript(js)

    def _convert_current_tab(self, EditorClass):
```

**Exact old block to replace/remove:**

```python
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
            return
        total = editor.lines()
        visible = editor.SendScintilla(2370)
        first = editor.firstVisibleLine()
        denom = max(total - visible, 1)
        ratio = min(max(first / denom, 0.0), 1.0)
        js = f"""
        var h = document.documentElement.scrollHeight - window.innerHeight;
        window.scrollTo(0, h * {ratio});
        """
        self.preview.page().runJavaScript(js)
```

**CODE TO REPLACE WITH:**

```python
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        """Scroll the preview belonging to this editor, including detached views."""
        page = self.tab_view.pages.get(editor)
        if page:
            page.sync_scroll()
```

**AFTER — combined result:**

```python
        return DocumentPage(editor, renderer, self._preview_css)
    
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        """Scroll the preview belonging to this editor, including detached views."""
        page = self.tab_view.pages.get(editor)
        if page:
            page.sync_scroll()

    def _convert_current_tab(self, EditorClass):
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 16 — _refresh_welcome

**Operation:** REMOVE. **File:** `main.py`. **Where:** `_refresh_welcome`, matching the context below.

**Why / Writing walkthrough:** Remove the welcome screen global-preview hide operation. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        if empty:
            self.welcome_page.refresh(self.recent_files, self.settings.value("recent_projects", [], type=list))
            self.preview.hide()
```

**Exact old block to replace/remove:**

```python
            self.preview.hide()
```

**Code operation:** remove that exact old block; add no substitute.

**AFTER — combined result:**

```python
        if empty:
            self.welcome_page.refresh(self.recent_files, self.settings.value("recent_projects", [], type=list))
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 17 — save_session

**Operation:** REPLACE. **File:** `main.py`. **Where:** `save_session`, matching the context below.

**Why / Writing walkthrough:** Session saving still enumerates floating views, but only attached groups get saved positions. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        if not self.settings.value("restore_tabs", True, type=bool):
            return
        groups = list(self.tab_view.groups())
        views = self.tab_view.all_editors()
        records = []
```

**Exact old block to replace/remove:**

```python
        groups = list(self.tab_view.groups())
        views = self.tab_view.all_editors()
```

**CODE TO REPLACE WITH:**

```python
        groups = self.tab_view.attached_groups()
        views = self.tab_view.all_editors()
```

**AFTER — combined result:**

```python
        if not self.settings.value("restore_tabs", True, type=bool):
            return
        groups = self.tab_view.attached_groups()
        views = self.tab_view.all_editors()
        records = []
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 18 — save_session

**Operation:** REPLACE. **File:** `main.py`. **Where:** `save_session`, matching the context below.

**Why / Writing walkthrough:** Persist mode per view; flatten detached tabs into the first main group on restart. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            line, column = view.getCursorPosition()
            records.append({"path": str(document.path.absolute()), "python": isinstance(view, PythonEditor),
                           "group": groups.index(self.tab_view.group_for_editor(view)),
                           "line": line, "column": column, "scroll": view.firstVisibleLine(),
```

**Exact old block to replace/remove:**

```python
"group": groups.index(self.tab_view.group_for_editor(view)),
```

**CODE TO REPLACE WITH:**

```python
"group": groups.index(self.tab_view.group_for_editor(view)) if self.tab_view.group_for_editor(view) in groups else 0,
                           "markdown_mode": self.tab_view.mode_for(view),
```

**AFTER — combined result:**

```python
            line, column = view.getCursorPosition()
            records.append({"path": str(document.path.absolute()), "python": isinstance(view, PythonEditor),
                           "group": groups.index(self.tab_view.group_for_editor(view)) if self.tab_view.group_for_editor(view) in groups else 0,
                           "markdown_mode": self.tab_view.mode_for(view),
                           "line": line, "column": column, "scroll": view.firstVisibleLine(),
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 19 — _restore_session

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_restore_session`, matching the context below.

**Why / Writing walkthrough:** Restore valid mode with old-session fallback; DocumentPage validates values. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            if view is None:
                continue
            self.documents.tab(view).pinned = item.get("pinned") is True
            line, column, scroll = (item.get(name, 0) for name in ("line", "column", "scroll"))
```

**Exact old block to replace/remove:**

```python
            self.documents.tab(view).pinned = item.get("pinned") is True
```

**CODE TO REPLACE WITH:**

```python
            self.documents.tab(view).pinned = item.get("pinned") is True
            self.tab_view.set_mode(view, item.get("markdown_mode", "split"))
```

**AFTER — combined result:**

```python
            if view is None:
                continue
            self.documents.tab(view).pinned = item.get("pinned") is True
            self.tab_view.set_mode(view, item.get("markdown_mode", "split"))
            line, column, scroll = (item.get(name, 0) for name in ("line", "column", "scroll"))
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 20 — _convert_editor

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_convert_editor`, matching the context below.

**Why / Writing walkthrough:** Preserve view mode when Save As converts the editor class. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
                self._apply_editor_settings(new, self._current_settings)
                self._connect_editor(new)
                self.tab_view.add_editor(new, "", group)
                group.tabBar().moveTab(group.indexOf(new), position)
                new.setCursorPosition(*view.getCursorPosition())
```

**Exact old block to replace/remove:**

```python
                self.tab_view.add_editor(new, "", group)
                group.tabBar().moveTab
```

**CODE TO REPLACE WITH:**

```python
                self.tab_view.add_editor(new, "", group)
                self.tab_view.set_mode(new, self.tab_view.mode_for(view))
                group.tabBar().moveTab
```

**AFTER — combined result:**

```python
                self._apply_editor_settings(new, self._current_settings)
                self._connect_editor(new)
                self.tab_view.add_editor(new, "", group)
                self.tab_view.set_mode(new, self.tab_view.mode_for(view))
                group.tabBar().moveTab(group.indexOf(new), position)
                new.setCursorPosition(*view.getCursorPosition())
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 21 — _duplicate_view

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_duplicate_view`, matching the context below.

**Why / Writing walkthrough:** Duplicate views start with the source view mode, then can change independently. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        if group is None:
            group = self.tab_view._create_group(after=self.tab_view.group_for_editor(source))
        self.tab_view.add_editor(view, "", group)
        view.setCursorPosition(*source.getCursorPosition())
        self._refresh_document_titles(document)
```

**Exact old block to replace/remove:**

```python
        self.tab_view.add_editor(view, "", group)
        view.setCursorPosition
```

**CODE TO REPLACE WITH:**

```python
        self.tab_view.add_editor(view, "", group)
        self.tab_view.set_mode(view, self.tab_view.mode_for(source))
        view.setCursorPosition
```

**AFTER — combined result:**

```python
        if group is None:
            group = self.tab_view._create_group(after=self.tab_view.group_for_editor(source))
        self.tab_view.add_editor(view, "", group)
        self.tab_view.set_mode(view, self.tab_view.mode_for(source))
        view.setCursorPosition(*source.getCursorPosition())
        self._refresh_document_titles(document)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 22 — _show_tab_context_menu

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_show_tab_context_menu`, matching the context below.

**Why / Writing walkthrough:** Add keyboard-accessible context commands alongside drag gestures. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
        others = menu.addAction("Close Others")
        right = menu.addAction("Close to the Right")
        duplicate = menu.addAction("Duplicate View Right")
        copy = menu.addAction("Copy Path")
        reveal = menu.addAction("Reveal in File Manager")
```

**Exact old block to replace/remove:**

```python
        duplicate = menu.addAction("Duplicate View Right")
        copy = menu.addAction("Copy Path")
```

**CODE TO REPLACE WITH:**

```python
        duplicate = menu.addAction("Duplicate View Right")
        detach = menu.addAction("Detach Tab")
        attach = menu.addAction("Attach to Main Window")
        attach.setEnabled(group.host is not None)
        copy = menu.addAction("Copy Path")
```

**AFTER — combined result:**

```python
        others = menu.addAction("Close Others")
        right = menu.addAction("Close to the Right")
        duplicate = menu.addAction("Duplicate View Right")
        detach = menu.addAction("Detach Tab")
        attach = menu.addAction("Attach to Main Window")
        attach.setEnabled(group.host is not None)
        copy = menu.addAction("Copy Path")
        reveal = menu.addAction("Reveal in File Manager")
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 23 — _show_tab_context_menu

**Operation:** REPLACE. **File:** `main.py`. **Where:** `_show_tab_context_menu`, matching the context below.

**Why / Writing walkthrough:** Connect the two menu choices to the retained workspace, not a second MainWindow. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
                    if self.close_editor(target) is False:
                        break
        elif selected is duplicate:
            self._duplicate_view(view)
        elif selected is copy:
```

**Exact old block to replace/remove:**

```python
        elif selected is duplicate:
            self._duplicate_view(view)
```

**CODE TO REPLACE WITH:**

```python
        elif selected is duplicate:
            self._duplicate_view(view)
        elif selected is detach:
            self.tab_view.detach_editor(view)
        elif selected is attach:
            self.tab_view.attach_editor(view)
```

**AFTER — combined result:**

```python
                    if self.close_editor(target) is False:
                        break
        elif selected is duplicate:
            self._duplicate_view(view)
        elif selected is detach:
            self.tab_view.detach_editor(view)
        elif selected is attach:
            self.tab_view.attach_editor(view)
        elif selected is copy:
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 24 — show_hide_tab

**Operation:** REPLACE. **File:** `main.py`. **Where:** `show_hide_tab`, matching the context below.

**Why / Writing walkthrough:** Update new-file sidebar sizing as well. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
            sizes = self.hs_split.sizes()
            if sizes and sizes[0] == 0:
                self.hs_split.setSizes([300, 550, 550])
```

**Exact old block to replace/remove:**

```python
                self.hs_split.setSizes([300, 550, 550])
```

**CODE TO REPLACE WITH:**

```python
                self.hs_split.setSizes([300, 1100])
```

**AFTER — combined result:**

```python
            sizes = self.hs_split.sizes()
            if sizes and sizes[0] == 0:
                self.hs_split.setSizes([300, 1100])
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step main.py: 25 — module imports

**Operation:** REMOVE. **File:** `main.py`. **Where:** `module imports`, matching the context below.

**Why / Writing walkthrough:** The browser import now belongs to document_page.py. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/main.py).

**BEFORE — copied source context:**

```python
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import *
```

**Exact old block to replace/remove:**

```python
from PyQt5.QtWebEngineWidgets import QWebEngineView
```

**Code operation:** remove that exact old block; add no substitute.

**AFTER — combined result:**

```python
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step python_editor/pythoneditor.py: 1 — contextMenuEvent

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `contextMenuEvent`, matching the context below.

**Why / Writing walkthrough:** Resolve application services through the retained MainWindow, not the current top-level host. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/python_editor/pythoneditor.py).

**BEFORE — copied source context:**

```python
        #A mirrored view routes fixes through the sole document synchronizer
        controller = self.ruff_lsp
        store = getattr(self.window(), "documents", None)
```

**Exact old block to replace/remove:**

```python
store = getattr(self.window(), "documents", None)
```

**CODE TO REPLACE WITH:**

```python
store = getattr(getattr(self, "_workspace_window", self.window()), "documents", None)
```

**AFTER — combined result:**

```python
        #A mirrored view routes fixes through the sole document synchronizer
        controller = self.ruff_lsp
        store = getattr(getattr(self, "_workspace_window", self.window()), "documents", None)
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.

### Step python_editor/pythoneditor.py: 2 — find_all_references

**Operation:** REPLACE. **File:** `python_editor/pythoneditor.py`. **Where:** `find_all_references`, matching the context below.

**Why / Writing walkthrough:** Resolve application services through the retained MainWindow, not the current top-level host. Start by locating this original block in the named method. Change only the stated lines; preserve the surrounding calls. The resulting context below shows their exact indentation and connection. The relevant ownership, preview or group APIs are explained in Section 3 and the new-file walkthroughs.

**Source:** [Pinned file](https://github.com/ConfidentCupcake/MyCodeEditor/blob/c181743e43194ef50e43ede352e25a6ae818653c/python_editor/pythoneditor.py).

**BEFORE — copied source context:**

```python
        if self._shutting_down or not self.is_python_file:
            return
        window = self.window()
        self._reference_request_path = self.full_path
        line, column = self.getCursorPosition()
```

**Exact old block to replace/remove:**

```python
        window = self.window()
        self._reference_request_path
```

**CODE TO REPLACE WITH:**

```python
        window = getattr(self, "_workspace_window", self.window())
        self._reference_request_path
```

**AFTER — combined result:**

```python
        if self._shutting_down or not self.is_python_file:
            return
        window = getattr(self, "_workspace_window", self.window())
        self._reference_request_path = self.full_path
        line, column = self.getCursorPosition()
```

**Verify:** compile the modified module; then run the matching scenario in Section 6. Source matching and compilation were executed; full-editor UI behavior remains a Windows integration check.


## 5.4 Add the focused tests

**Operation:** CREATE `tests/test_detachable_tabs.py`. **BEFORE:** absent. **Sources:** [pytest-qt tutorial](https://pytest-qt.readthedocs.io/en/latest/tutorial.html) and the APIs discussed above. The complete following file is its AFTER state.

Start with a small Editor based on QPlainTextEdit and a Web substitute that records submitted JavaScript. These are deliberately narrow test substitutes. They exercise the real page, workspace, groups and floating hosts without requiring Chromium or the full editor's analysis services.

The fixture gives the workspace an actual QMainWindow parent and a page factory. Its cleanup removes remaining views so canceled-window tests do not leave hosts alive. Use explicit identity assertions when moving: equal text is not enough to prove the editor or page was preserved. Use undo after a round trip as a separate behavioral check. Close tests connect a removal handler or deliberately retain a view to model the existing prompt's outcome.

The final tests check preview focus, delayed empty-group cleanup during a drag, and token rejection. They test the move protocol and registry; they do not simulate the operating system's native drag loop. That distinction matters when interpreting a green test result.

**File: `tests/test_detachable_tabs.py`**

<!-- source-file:tests/test_detachable_tabs.py -->
```python
import pytest
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QWidget,QMainWindow,QPlainTextEdit
from code_intelligence.document_page import DocumentPage
from code_intelligence.detachable_tabs import DetachableTabView

class Web(QWidget):
    loadFinished=pyqtSignal(bool)
    def __init__(self):
        super().__init__(); self.scripts=[]
    def setHtml(self,html):
        self.html=html
    def page(self):
        return self
    def runJavaScript(self,script):
        self.scripts.append(script)

class Editor(QPlainTextEdit):
    def text(self):
        return self.toPlainText()

@pytest.fixture
def workspace(qtbot):
    host=QMainWindow()
    manager=DetachableTabView(host,lambda e: DocumentPage(e,lambda text:'<p>'+text+'</p>',web_factory=Web))
    host.setCentralWidget(manager); host.resize(900,600)
    qtbot.addWidget(host); host.show()
    yield manager
    for editor in list(manager.all_editors()):
        manager.remove_editor(editor); editor.deleteLater()

def add(manager,title='one'):
    editor=Editor(); editor.setPlainText(title)
    manager.add_editor(editor,title)
    return editor

@pytest.mark.parametrize('mode',['source','split','preview'])
def test_modes(workspace,mode):
    editor=add(workspace); page=workspace.pages[editor]; page.set_mode(mode)
    assert workspace.current_editor() is editor and editor.text()=='one'
    assert editor.isHidden()==(mode=='preview')
    assert page.web.isHidden()==(mode=='source')

def test_move_preserves_page_undo(workspace):
    editor=add(workspace); editor.insertPlainText('edit'); before=editor.text()
    page=workspace.pages[editor]; page.set_mode('preview')
    host=workspace.detach_editor(editor)
    assert host.group.currentWidget() is editor and workspace.pages[editor] is page
    workspace.attach_editor(editor)
    assert page.mode=='preview' and editor.text()==before
    editor.undo(); assert editor.text()=='one'

def test_grouping_reordering(workspace):
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one); workspace.drop_editor(two,host.group,0)
    assert host.group.widget(0) is two and set(workspace.all_editors())=={one,two}

def test_close_cancel(workspace):
    editor=add(workspace); host=workspace.detach_editor(editor)
    assert not host.close() and host.isVisible() and editor in workspace.all_editors()

def test_close_accept(workspace):
    editor=add(workspace); host=workspace.detach_editor(editor)
    workspace.closeEditorRequested.connect(workspace.remove_editor)
    assert host.close() and not workspace.all_editors()

def test_partial_close(workspace):
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one); workspace.move_editor(two,host.group)
    workspace.closeEditorRequested.connect(lambda e:workspace.remove_editor(e) if e is one else None)
    assert not host.close() and workspace.all_editors()==[two]

def test_render_visibility(workspace):
    editor=add(workspace); page=workspace.pages[editor]; page.loaded(True)
    page.set_mode('source'); page.render(); assert not page.web.scripts
    page.set_mode('split'); page.render(); assert 'one' in page.web.scripts[-1]

def test_independent_previews(workspace):
    one,two=add(workspace,'one'),add(workspace,'two'); workspace.detach_editor(one)
    for editor in (one,two):
        page=workspace.pages[editor]; page.loaded(True); page.render()
        assert editor.text() in page.web.scripts[-1]

def test_cleanup(workspace):
    one,two=add(workspace),add(workspace); page=workspace.pages[one]
    workspace.remove_editor(one)
    assert page.stopped and not page.timer.isActive() and two in workspace.pages

@pytest.mark.parametrize('mode',[None,'invalid',99])
def test_invalid_mode(workspace,mode):
    editor=add(workspace); workspace.set_mode(editor,mode)
    assert workspace.mode_for(editor)=='source'

def test_main_group_survives(workspace):
    workspace.detach_editor(add(workspace))
    assert len(workspace.attached_groups())==1 and workspace.attached_groups()[0].count()==0

def test_metadata(workspace):
    editor=add(workspace); workspace.set_editor_title(editor,'* name'); workspace.set_editor_tooltip(editor,'file.md')
    host=workspace.detach_editor(editor)
    assert host.group.tabText(0)=='* name' and host.group.tabToolTip(0)=='file.md'

def test_preview_focus_is_active(workspace):
    from PyQt5.QtWidgets import QApplication
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one)
    workspace.pages[one].set_mode('preview')
    host.activateWindow()
    workspace.pages[one].web.setFocus()
    QApplication.processEvents()
    assert workspace.current_editor() is one

def test_drag_cleanup_deferred(workspace):
    one=add(workspace)
    host=workspace.detach_editor(one)
    workspace.dragging=True
    workspace.attach_editor(one)
    assert host.group in workspace.groups()
    workspace.dragging=False
    workspace._remove_empty_group(host.group)
    assert host.group not in workspace.groups()

def test_external_payload_rejected(workspace):
    from PyQt5.QtCore import QMimeData
    from code_intelligence.detachable_tabs import MIME
    one=add(workspace)
    workspace.drag_editor=one; workspace.drag_token=b'private-token'
    data=QMimeData(); data.setData(MIME,b'wrong-token')
    class Event:
        def mimeData(self):
            return data
    assert not workspace.active_group().tabBar().valid(Event())
    data.setData(MIME,b'private-token')
    assert workspace.active_group().tabBar().valid(Event())
    workspace.drag_editor=None
    assert not workspace.active_group().tabBar().valid(Event())
```


# 6. Verification and debugging

## 6.1 What ran, and what did not

| Area | Actual result |
|---|---|
| Reference implementation | Created in an isolated workspace; not installed in the user's repository. |
| Source anchors | 25 unique cumulative MainWindow edits and two PythonEditor edits matched inspected source; modified modules compiled. |
| Focused Qt tests | **19 passed in 0.41 seconds** in the recorded run. |
| Small teaching example | Programmatic mode switching and moving the same page out/back passed. |
| Environment | Linux, Python 3.12, PyQt5 5.15.11, Qt 5.15.19, pytest 8.4.2, pytest-qt 4.5.0; offscreen Qt platform. |
| Browser test scope | The automated suite used a QWidget browser substitute. It verified render routing and visibility gating, not Chromium rendering. |
| Not executed | Full MainWindow startup, real QScintilla editor integration, real WebEngine rendering, native Windows drag/drop, packaged executable, and the complete existing repository test suite. |
| Not claimed | A lint-clean project, native accessibility certification, or that the user has implemented or mastered the lessons. |

The offscreen platform reports that it cannot implement native raise/size-hint operations. The tests still passed, but those warnings are another reason not to equate them with a native Windows window-manager test.

Run from the repository root after applying the guide:

```powershell
python -m compileall -q code_intelligence/document_page.py code_intelligence/detachable_tabs.py
python -m py_compile main.py python_editor/pythoneditor.py
python -m pytest -q tests/test_detachable_tabs.py
python main.py
```

The first two commands check syntax. The test command checks the focused behavior described above. Launching the actual editor is the next integration layer. The project's existing test configuration and dependency set may reveal additional issues that the isolated test host cannot exercise.

## 6.2 Verify the full editor on Windows

| Scenario | Steps | Expected observation |
|---|---|---|
| Python tab movement | Edit text, select a range, scroll, detach, move the window, attach again. | Same editor contents, selection and undo history; save and diagnostics still target that document. |
| Three Markdown modes | Open Markdown and select all three buttons. | Source only, both, preview only; one tab throughout. |
| Mode survives moves | Select Preview, detach, move between floating groups and reattach. | Preview remains selected; source editor is retained but hidden. |
| Two live previews | Put two different Markdown documents in visible separate windows and edit each. | Each browser renders its own document, including while the other window is active. |
| Safe rendering | Preview Markdown containing raw script/event-handler HTML. | Existing sanitizer behavior is retained; moving tabs does not introduce raw unsanitized rendering. |
| Native drag cancel | Drag out and press Escape; also return to the original bar. | No accidental detached window or lost tab. |
| Drop between hosts | Drag tabs into empty main-bar space and existing floating bars, including the first slot. | Correct destination and order; title, icon and tooltip follow the page. |
| Last tab moved out | Move the only tab into a detached window. | Main window retains an empty group as a drop/reattach target. |
| Close clean window | Put several clean tabs in a floating window, then click its ×. | Its tabs close through the existing close path; other windows remain open. |
| Unsaved close choices | Try Save, Discard and Cancel on a dirty final document view. | Existing prompts apply. Cancel/save failure keeps the relevant tab and window open. |
| Partial cancellation | Close a window with several dirty tabs, accepting one then canceling the next. | Earlier accepted closes remain closed; remaining tabs stay in the window. |
| Pinned view | Close a window containing a pinned tab. | Pin protection retains it. Unpin through its context menu before closing. |
| Shared duplicate view | Duplicate a dirty file into another group/window, close one view, then the final view. | Shared document state remains; the final dirty view receives the save prompt. |
| Save As conversion | Save an untitled/Markdown/Python view under an extension that changes editor class. | Replacement remains in the same group; no stale wrapper; valid view mode is preserved. |
| Preview focus | Click the browser, then use Save, Find and the command palette. | Commands identify the active document; source-editing commands may require returning to a source-visible mode. |
| Python services | Invoke references and mirrored-view diagnostic actions in a detached Python editor. | They use MainWindow's existing workspace/interpreter/document services. |
| Restart | Save files in multiple detached windows, with different modes; close the application normally and restart. | Saved files return to main groups, floating tabs map to the first group, and modes are retained. |
| Old session data | Restore a session saved before this feature. | Missing mode defaults to Source + Preview for Markdown; Python stays Source. |
| Unsaved app close canceled | Cancel the main window's unsaved document prompt. | Editor and detached hosts remain usable; no worker/widget teardown has already discarded them. |
| Screens and DPI | Move detached windows between monitors at different Windows scaling settings. | Usable tab bars, drag targets and preview controls; manually check native geometry/focus. |
| Packaged executable | Build with your existing workflow and run away from the source directory. | Both new modules import and existing WebEngine resources/processes still work. No new asset path is required. |

Mode persistence is intentionally per editor view, matching the existing session records. Two duplicate views of a file can therefore restore with different modes. Detached window coordinates are not serialized, avoiding off-screen window restoration when monitors change.

## 6.3 Follow the failing connection rather than replacing everything

| Symptom | Inspect first | Reason |
|---|---|---|
| Global preview still appears | Old global setup and outer-splitter edits | A remaining `self.preview` call means the migration is incomplete. |
| Save sees a wrapper instead of an editor | EditorGroup.widget/currentWidget/indexOf | Existing document maps are keyed by editors. |
| Detached references fail | `_workspace_window` assignment and two PythonEditor edits | QWidget.window now correctly returns the detached host, which does not own application services. |
| All buttons select Preview | Lambda's bound `value=mode` | A loop variable read later can refer to the final mode. |
| Wrong document rendered | Per-page editor reference and textChanged connection | Rendering must not consult the globally active editor. |
| Blank browser | This page's loadFinished result, ready flag and sanitizer | A fixed shell must load before its content element can be updated. |
| Tab vanishes during drag | Source cleanup timing | The source bar must remain alive through QDrag's nested event loop. |
| Cancel closes window anyway | Close handler's retained-tab check | Signal emission does not provide the close handler's Boolean return. |
| A close waits indefinitely | Pinned view or a save cancellation | Those intentionally retain the tab and veto window closure. |
| Missing tabs in Save All | Workspace groups/all_editors registry | Floating groups must remain in global document enumeration. |
| Restored floating layout appears | Session group mapping | Detached groups should serialize into main group 0, not window geometry. |

For debugging, inspect `window.tab_view.pages`, `window.tab_view.groups()`, `window.tab_view.attached_groups()` and `window.tab_view.mode_for(editor)` on your actual MainWindow instance. Do not copy document text into a new editor as a workaround for a move bug: that would conceal the ownership problem and lose state.

The implementation is taught and built as a reference. The focused checks are verified. Applying it to your checkout and running the Windows/full-editor matrix remain separate, explicit steps.

# 7. Complete reference implementation

These are the same complete new files from the lessons, collected for reference. Create each only once. The existing-file integration is fully specified in Section 5.3; it is required in addition to these files. The original MultiTabView base and the rest of the repository remain dependencies, not omitted replacement files.

## code_intelligence/document_page.py

**File: `code_intelligence/document_page.py`**

<!-- source-file:code_intelligence/document_page.py -->
```python
"""One movable page per editor view; Markdown mode belongs to this page."""
import json
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QToolButton, QButtonGroup, QSplitter
from PyQt5.QtWebEngineWidgets import QWebEngineView


class DocumentPage(QWidget):
    """Retain the original editor while switching its presentation.

    renderer is None for source-only languages, otherwise a callable accepting
    Markdown text and returning sanitized HTML. web_factory is injectable for
    tests; production uses the project's existing Qt WebEngine dependency.
    """
    MODES = ('source', 'split', 'preview')

    def __init__(self, editor, renderer=None, css='', web_factory=QWebEngineView):
        super().__init__()
        self.editor = editor
        self.renderer = renderer
        self.mode = 'split' if renderer else 'source'
        self.ready = False
        self.dirty = True
        self.stopped = False
        self.web = None
        self.buttons = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.render)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.addWidget(editor)
        self.splitter.setChildrenCollapsible(False)
        if renderer:
            controls = QHBoxLayout()
            self.button_group = QButtonGroup(self)
            self.button_group.setExclusive(True)
            for mode, title in zip(self.MODES, ('Source', 'Source + Preview', 'Preview')):
                button = QToolButton(self)
                button.setText(title)
                button.setAccessibleName(title)
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, value=mode: self.set_mode(value))
                self.button_group.addButton(button)
                controls.addWidget(button)
                self.buttons.append(button)
            controls.addStretch()
            layout.addLayout(controls)
            self.web = web_factory()
            self.web.setAccessibleName('Markdown preview')
            self.splitter.addWidget(self.web)
            self.web.loadFinished.connect(self.loaded)
            self.web.setHtml('<!doctype html><html><head><meta charset="utf-8">'
                             f'<style>{css}</style></head><body><div id="content"></div></body></html>')
            editor.textChanged.connect(self.request_render)
        layout.addWidget(self.splitter)
        self.set_mode(self.mode, focus=False)

    def set_mode(self, mode, focus=True):
        """Change visibility only: never replace editor text or its document."""
        if mode not in self.MODES or not self.web:
            mode = 'source'
        self.mode = mode
        self.timer.stop()
        self.editor.setVisible(mode != 'preview')
        if self.web:
            self.web.setVisible(mode != 'source')
            for value, button in zip(self.MODES, self.buttons):
                button.setChecked(value == mode)
        self.setFocusProxy(self.web if mode == 'preview' else self.editor)
        if focus:
            self.focus_content()
        self.request_render()

    def focus_content(self):
        """Focus the visible content instead of the hidden source editor."""
        (self.web if self.mode == 'preview' else self.editor).setFocus(Qt.OtherFocusReason)

    def loaded(self, ok):
        """Render only after this page's HTML shell has loaded."""
        self.ready = bool(ok)
        self.request_render()

    def request_render(self):
        """Mark stale content; debounce only visible preview work."""
        self.dirty = True
        if not self.stopped and self.web and self.isVisible() and self.mode != 'source':
            self.timer.start()

    def render(self):
        """Use the editor's sanitizer, then JSON-encode the JavaScript payload."""
        if self.stopped or not self.ready or not self.isVisible() or self.mode == 'source' or not self.dirty:
            return
        payload = json.dumps(self.renderer(self.editor.text()))
        self.web.page().runJavaScript(f'document.getElementById("content").innerHTML = {payload};')
        self.dirty = False

    def sync_scroll(self):
        """Preserve the existing source-to-preview proportional scrolling."""
        if not self.web or not self.ready or self.mode == 'source' or not self.isVisible():
            return
        denominator = max(self.editor.lines() - self.editor.SendScintilla(2370), 1)
        ratio = min(max(self.editor.firstVisibleLine() / denominator, 0.0), 1.0)
        self.web.page().runJavaScript('window.scrollTo(0, (document.documentElement.scrollHeight'
                                     f' - window.innerHeight) * {ratio});')

    def showEvent(self, event):
        super().showEvent(event)
        if self.dirty:
            self.request_render()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def release(self):
        """Dispose presentation; editor shutdown remains MainWindow's job."""
        self.stopped = True
        self.timer.stop()
        if self.renderer:
            self.editor.textChanged.disconnect(self.request_render)
        self.editor.setParent(None)
        self.deleteLater()
```

## code_intelligence/detachable_tabs.py

**File: `code_intelligence/detachable_tabs.py`**

<!-- source-file:code_intelligence/detachable_tabs.py -->
```python
"""Extend the existing editor-oriented tab API with movable document pages."""
from uuid import uuid4
from PyQt5.QtCore import Qt, QEvent, QMimeData, QPoint
from PyQt5.QtGui import QDrag, QCursor
from PyQt5.QtWidgets import QApplication, QTabWidget, QTabBar, QMainWindow, QAction
from .multi_tab_view import MultiTabView

MIME = 'application/x-mycodeeditor-tab'


class TabBar(QTabBar):
    """Use native reorder inside the bar, MIME moves after leaving its bounds."""
    def __init__(self, group):
        super().__init__(group)
        self.group = group
        self.origin = QPoint()
        self.pressed_editor = None
        self.setAcceptDrops(True)

    def mousePressEvent(self, event):
        self.origin = event.pos()
        index = self.tabAt(event.pos())
        self.pressed_editor = self.group.widget(index) if event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.pressed_editor is not None and event.buttons() & Qt.LeftButton
                and (event.pos() - self.origin).manhattanLength() >= QApplication.startDragDistance()
                and not self.rect().contains(event.pos())):
            editor, self.pressed_editor = self.pressed_editor, None
            self.group.manager.start_drag(editor, self)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.pressed_editor = None
        super().mouseReleaseEvent(event)

    def valid(self, event):
        manager = self.group.manager
        return (manager.drag_editor is not None and event.mimeData().hasFormat(MIME)
                and bytes(event.mimeData().data(MIME)) == manager.drag_token)

    def dragEnterEvent(self, event):
        if self.valid(event):
            event.setDropAction(Qt.MoveAction)
            event.accept()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        if not self.valid(event):
            event.ignore()
            return
        index = self.tabAt(event.pos())
        self.group.manager.drop_editor(self.group.manager.drag_editor, self.group, index)
        event.setDropAction(Qt.MoveAction)
        event.accept()


class EditorGroup(QTabWidget):
    """Expose editors to existing callers while Qt internally owns full pages.

    widget/currentWidget/indexOf intentionally preserve MultiTabView's old
    editor contract. page() explicitly retrieves the underlying Qt page.
    """
    def __init__(self, manager):
        super().__init__(manager)
        self.manager = manager
        self.host = None
        self.setTabBar(TabBar(self))

    def page(self, index):
        return super().widget(index)

    def widget(self, index):
        page = self.page(index)
        return page.editor if page else None

    def currentWidget(self):
        return self.widget(self.currentIndex())

    def indexOf(self, editor):
        return super().indexOf(self.manager.pages.get(editor)) if editor in self.manager.pages else -1

    def addTab(self, editor, *args):
        page = self.manager.pages.get(editor)
        if page is None:
            page = self.manager.page_factory(editor)
            self.manager.pages[editor] = page
        return super().addTab(page, *args)


class DetachedWindow(QMainWindow):
    """A tab-group host, not another MainWindow or another analysis service."""
    def __init__(self, manager, group):
        super().__init__(manager.window(), Qt.Window)
        self.manager, self.group = manager, group
        self.closing_tabs = False
        self.setWindowTitle('MyCodeEditor — Detached tabs')
        self.setWindowIcon(manager.window().windowIcon())
        self.setCentralWidget(group)
        self.resize(1000, 700)
        # Associate the same actions; do not duplicate handlers or shortcuts.
        self.addActions(manager.window().findChildren(QAction))

    def closeEvent(self, event):
        """Use the existing close path; a retained tab vetoes window closure.

        Already closed earlier tabs stay closed if a later prompt is canceled,
        matching the existing sequential close-all behavior. Pinned tabs also
        veto closure until explicitly unpinned; no data is silently discarded.
        """
        self.closing_tabs = True
        try:
            while self.group.count():
                editor = self.group.widget(0)
                self.manager.closeEditorRequested.emit(editor)
                if self.group.count() and self.group.widget(0) is editor:
                    event.ignore()
                    return
                # Save As can replace the editor. Retry the replacement via
                # the same close path on the next loop iteration.
            event.accept()
        finally:
            self.closing_tabs = False
        self.manager._remove_empty_group(self.group)


class DetachableTabView(MultiTabView):
    """Keep the existing editor registry and add window/page ownership.

    page_factory(editor) returns one DocumentPage. Groups includes attached
    and detached groups so Save All, close, search and session traversal keep
    seeing all editor views. At least one attached group always remains.
    """
    def __init__(self, parent=None, page_factory=None):
        self.pages = {}
        self.page_factory = page_factory
        self.drag_editor = None
        self.drag_token = b''
        self.drag_cancelled = False
        self.dragging = False
        super().__init__(parent)
        QApplication.instance().focusChanged.connect(self._focus_changed)

    def _create_group(self, after=None):
        group = EditorGroup(self)
        group.setTabsClosable(True)
        group.setMovable(True)
        group.setDocumentMode(True)
        group.setElideMode(Qt.ElideMiddle)
        group.currentChanged.connect(lambda index, target=group: self._on_group_current_changed(target, index))
        group.tabCloseRequested.connect(lambda index, target=group: self._on_group_close_requested(target, index))
        group.setContextMenuPolicy(Qt.CustomContextMenu)
        group.customContextMenuRequested.connect(lambda pos, target=group: self.tabContextMenuRequested.emit(target, pos))
        group.tabBar().installEventFilter(self)
        position = self._groups.index(after) + 1 if after in self._groups else len(self._groups)
        self._groups.insert(position, group)
        self.insertWidget(len(self.attached_groups()) - 1, group)
        self._set_active_group(group)
        self._resize_groups()
        return group

    def attached_groups(self):
        return [group for group in self._groups if group.host is None]

    def _resize_groups(self):
        count = len(self.attached_groups())
        if count:
            self.setSizes([max(self.width() // count, 1)] * count)

    def _focus_changed(self, old, current):
        if current:
            for editor, page in self.pages.items():
                if current is page or page.isAncestorOf(current):
                    group = self.group_for_editor(editor)
                    if group:
                        self._set_active_group(group)
                    break

    def focus_editor(self, editor):
        group = self.group_for_editor(editor)
        if not group:
            return False
        group.setCurrentIndex(group.indexOf(editor))
        self._set_active_group(group)
        host = group.window()
        host.show()
        host.raise_()
        host.activateWindow()
        self.pages[editor].focus_content()
        return True

    def add_editor(self, editor, title, group=None):
        result = super().add_editor(editor, title, group)
        self.pages[editor].focus_content()
        return result

    def move_editor(self, editor, destination):
        result = super().move_editor(editor, destination)
        if result:
            self.focus_editor(editor)
        return result

    def detach_editor(self, editor, position=None):
        if self.group_for_editor(editor) is None:
            return None
        group = self._create_group()
        host = DetachedWindow(self, group)
        group.host = host
        if position is not None:
            host.move(position)
        host.show()
        self.move_editor(editor, group)
        self._resize_groups()
        return host

    def attach_editor(self, editor):
        return self.move_editor(editor, self.attached_groups()[0])

    def drop_editor(self, editor, destination, index=-1):
        if self.move_editor(editor, destination) and index >= 0:
            destination.tabBar().moveTab(destination.indexOf(editor), min(index, destination.count() - 1))

    def _remove_empty_group(self, group):
        if group not in self._groups or group.count() or self.dragging:
            return
        if group.host and group.host.closing_tabs:
            return
        if group.host is None and len(self.attached_groups()) == 1:
            return
        self._groups.remove(group)
        host = group.host
        if host:
            host.hide()
            host.deleteLater()
        else:
            group.setParent(None)
            group.deleteLater()
        self._set_active_group(self.attached_groups()[0])
        self._resize_groups()

    def remove_editor(self, editor):
        if editor not in self.pages:
            return False
        result = super().remove_editor(editor)
        if result:
            self.pages.pop(editor).release()
        return result

    def mode_for(self, editor):
        page = self.pages.get(editor)
        return page.mode if page else 'source'

    def set_mode(self, editor, mode):
        if editor in self.pages:
            self.pages[editor].set_mode(mode, focus=False)

    def eventFilter(self, watched, event):
        if self.dragging and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.drag_cancelled = True
        return super().eventFilter(watched, event)

    def start_drag(self, editor, bar):
        """Keep the source alive until QDrag's nested event loop has ended."""
        self.drag_editor = editor
        self.drag_token = uuid4().hex.encode('ascii')
        self.drag_cancelled = False
        self.dragging = True
        app = QApplication.instance()
        app.installEventFilter(self)
        drag = QDrag(bar)
        mime = QMimeData()
        mime.setData(MIME, self.drag_token)
        drag.setMimeData(mime)
        try:
            action = drag.exec_(Qt.MoveAction)
            point = QCursor.pos()
            over_bar = any(group.tabBar().rect().contains(group.tabBar().mapFromGlobal(point))
                           for group in self._groups if group.isVisible())
            if action == Qt.IgnoreAction and not self.drag_cancelled and not over_bar:
                self.detach_editor(editor, point)
        finally:
            app.removeEventFilter(self)
            self.dragging = False
            self.drag_editor = None
            self.drag_token = b''
            drag.deleteLater()
            for group in list(self._groups):
                self._remove_empty_group(group)
```

## tests/test_detachable_tabs.py

**File: `tests/test_detachable_tabs.py`**

<!-- source-file:tests/test_detachable_tabs.py -->
```python
import pytest
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QWidget,QMainWindow,QPlainTextEdit
from code_intelligence.document_page import DocumentPage
from code_intelligence.detachable_tabs import DetachableTabView

class Web(QWidget):
    loadFinished=pyqtSignal(bool)
    def __init__(self):
        super().__init__(); self.scripts=[]
    def setHtml(self,html):
        self.html=html
    def page(self):
        return self
    def runJavaScript(self,script):
        self.scripts.append(script)

class Editor(QPlainTextEdit):
    def text(self):
        return self.toPlainText()

@pytest.fixture
def workspace(qtbot):
    host=QMainWindow()
    manager=DetachableTabView(host,lambda e: DocumentPage(e,lambda text:'<p>'+text+'</p>',web_factory=Web))
    host.setCentralWidget(manager); host.resize(900,600)
    qtbot.addWidget(host); host.show()
    yield manager
    for editor in list(manager.all_editors()):
        manager.remove_editor(editor); editor.deleteLater()

def add(manager,title='one'):
    editor=Editor(); editor.setPlainText(title)
    manager.add_editor(editor,title)
    return editor

@pytest.mark.parametrize('mode',['source','split','preview'])
def test_modes(workspace,mode):
    editor=add(workspace); page=workspace.pages[editor]; page.set_mode(mode)
    assert workspace.current_editor() is editor and editor.text()=='one'
    assert editor.isHidden()==(mode=='preview')
    assert page.web.isHidden()==(mode=='source')

def test_move_preserves_page_undo(workspace):
    editor=add(workspace); editor.insertPlainText('edit'); before=editor.text()
    page=workspace.pages[editor]; page.set_mode('preview')
    host=workspace.detach_editor(editor)
    assert host.group.currentWidget() is editor and workspace.pages[editor] is page
    workspace.attach_editor(editor)
    assert page.mode=='preview' and editor.text()==before
    editor.undo(); assert editor.text()=='one'

def test_grouping_reordering(workspace):
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one); workspace.drop_editor(two,host.group,0)
    assert host.group.widget(0) is two and set(workspace.all_editors())=={one,two}

def test_close_cancel(workspace):
    editor=add(workspace); host=workspace.detach_editor(editor)
    assert not host.close() and host.isVisible() and editor in workspace.all_editors()

def test_close_accept(workspace):
    editor=add(workspace); host=workspace.detach_editor(editor)
    workspace.closeEditorRequested.connect(workspace.remove_editor)
    assert host.close() and not workspace.all_editors()

def test_partial_close(workspace):
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one); workspace.move_editor(two,host.group)
    workspace.closeEditorRequested.connect(lambda e:workspace.remove_editor(e) if e is one else None)
    assert not host.close() and workspace.all_editors()==[two]

def test_render_visibility(workspace):
    editor=add(workspace); page=workspace.pages[editor]; page.loaded(True)
    page.set_mode('source'); page.render(); assert not page.web.scripts
    page.set_mode('split'); page.render(); assert 'one' in page.web.scripts[-1]

def test_independent_previews(workspace):
    one,two=add(workspace,'one'),add(workspace,'two'); workspace.detach_editor(one)
    for editor in (one,two):
        page=workspace.pages[editor]; page.loaded(True); page.render()
        assert editor.text() in page.web.scripts[-1]

def test_cleanup(workspace):
    one,two=add(workspace),add(workspace); page=workspace.pages[one]
    workspace.remove_editor(one)
    assert page.stopped and not page.timer.isActive() and two in workspace.pages

@pytest.mark.parametrize('mode',[None,'invalid',99])
def test_invalid_mode(workspace,mode):
    editor=add(workspace); workspace.set_mode(editor,mode)
    assert workspace.mode_for(editor)=='source'

def test_main_group_survives(workspace):
    workspace.detach_editor(add(workspace))
    assert len(workspace.attached_groups())==1 and workspace.attached_groups()[0].count()==0

def test_metadata(workspace):
    editor=add(workspace); workspace.set_editor_title(editor,'* name'); workspace.set_editor_tooltip(editor,'file.md')
    host=workspace.detach_editor(editor)
    assert host.group.tabText(0)=='* name' and host.group.tabToolTip(0)=='file.md'

def test_preview_focus_is_active(workspace):
    from PyQt5.QtWidgets import QApplication
    one,two=add(workspace,'one'),add(workspace,'two')
    host=workspace.detach_editor(one)
    workspace.pages[one].set_mode('preview')
    host.activateWindow()
    workspace.pages[one].web.setFocus()
    QApplication.processEvents()
    assert workspace.current_editor() is one

def test_drag_cleanup_deferred(workspace):
    one=add(workspace)
    host=workspace.detach_editor(one)
    workspace.dragging=True
    workspace.attach_editor(one)
    assert host.group in workspace.groups()
    workspace.dragging=False
    workspace._remove_empty_group(host.group)
    assert host.group not in workspace.groups()

def test_external_payload_rejected(workspace):
    from PyQt5.QtCore import QMimeData
    from code_intelligence.detachable_tabs import MIME
    one=add(workspace)
    workspace.drag_editor=one; workspace.drag_token=b'private-token'
    data=QMimeData(); data.setData(MIME,b'wrong-token')
    class Event:
        def mimeData(self):
            return data
    assert not workspace.active_group().tabBar().valid(Event())
    data.setData(MIME,b'private-token')
    assert workspace.active_group().tabBar().valid(Event())
    workspace.drag_editor=None
    assert not workspace.active_group().tabBar().valid(Event())
```

## lessons/moving_page.py

**File: `lessons/moving_page.py`**

<!-- source-file:lessons/moving_page.py -->
```python
"""Run: python lessons/moving_page.py. Requires only PyQt5.

Small ownership example: move ONE source/preview container between windows.
The preview is plain text here, not the production Markdown renderer.
"""
import sys
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QSplitter,QTextEdit,QTabWidget

class Demo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('One page, two possible hosts')
        self.tabs=QTabWidget(self)
        self.setCentralWidget(self.tabs)
        self.floating=QMainWindow(self,Qt.Window)
        self.floating.setWindowTitle('Detached example — use Attach to move back')
        self.other_tabs=QTabWidget(self.floating)
        self.floating.setCentralWidget(self.other_tabs)
        self.page=QWidget()
        layout=QVBoxLayout(self.page)
        controls=QHBoxLayout()
        self.splitter=QSplitter(Qt.Horizontal)
        self.source=QTextEdit('Edit this text. Moving the page keeps its undo history.')
        self.preview=QTextEdit()
        self.preview.setReadOnly(True)
        self.source.textChanged.connect(self.update_preview)
        self.splitter.addWidget(self.source)
        self.splitter.addWidget(self.preview)
        for title,mode in [('Source','source'),('Both','split'),('Preview','preview')]:
            button=QPushButton(title)
            button.clicked.connect(lambda checked=False,value=mode:self.mode(value))
            controls.addWidget(button)
        for title,destination in [('Detach',self.other_tabs),('Attach',self.tabs)]:
            button=QPushButton(title)
            button.clicked.connect(lambda checked=False,target=destination:self.move_page(target))
            controls.addWidget(button)
        layout.addLayout(controls)
        layout.addWidget(self.splitter)
        self.tabs.addTab(self.page,'Example')
        self.update_preview()
        self.resize(900,400)
        self.floating.resize(900,400)

    def update_preview(self):
        self.preview.setPlainText(self.source.toPlainText())

    def mode(self,value):
        self.source.setVisible(value!='preview')
        self.preview.setVisible(value!='source')

    def move_page(self,target):
        source=self.tabs if self.tabs.indexOf(self.page)>=0 else self.other_tabs
        if source is target:
            return
        source.removeTab(source.indexOf(self.page))
        target.addTab(self.page,'Example')
        target.window().show()
        target.window().raise_()
        if target is self.tabs:
            self.floating.hide()

if __name__=='__main__':
    app=QApplication(sys.argv)
    window=Demo()
    window.show()
    raise SystemExit(app.exec_())
```

## Existing-file changes, consolidated

Apply the following ordered replacements to the pinned source only. The full BEFORE/AFTER context and explanations are in Section 5.3. Replacements later in this list assume the earlier ones were applied.

### `main.py` — replacement 1

**OLD:**

```python
from code_intelligence.multi_tab_view import MultiTabView
```

**NEW:**

```python
from code_intelligence.detachable_tabs import DetachableTabView
from code_intelligence.document_page import DocumentPage
```

### `main.py` — replacement 2

**OLD:**

```python
        self.tab_view = MultiTabView(self)
```

**NEW:**

```python
        self.tab_view = DetachableTabView(self, page_factory=self._make_document_page)
```

### `main.py` — replacement 3

**OLD:**

```python
        self.preview = QWebEngineView()
```

**NEW:**

Remove OLD; insert nothing.

### `main.py` — replacement 4

**OLD:**

```python
        self._preview_ready = False
        self.preview.loadFinished.connect(self._on_preview_loaded)
        base = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{self._preview_css}</style></head><body><div id="content"></div></body></html>"""
        self.preview.setHtml(base)
```

**NEW:**

Remove OLD; insert nothing.

### `main.py` — replacement 5

**OLD:**

```python
        self.hs_split.addWidget(self.editor_stack)
        self.hs_split.addWidget(self.preview)
```

**NEW:**

```python
        self.hs_split.addWidget(self.editor_stack)
```

### `main.py` — replacement 6

**OLD:**

```python

        self.hs_split.setSizes([300, 550, 550])
```

**NEW:**

```python

        self.hs_split.setSizes([300, 1100])
```

### `main.py` — replacement 7

**OLD:**

```python
            # Give the sidebar 250px, let the editor and preview share the rest
            self.hs_split.setSizes([250, 575, 575])
```

**NEW:**

```python
            # Give the sidebar 250px and the workspace the remaining width.
            self.hs_split.setSizes([250, 1150])
```

### `main.py` — replacement 8

**OLD:**

```python
            self.hs_split.setSizes([0, 575, 575])
```

**NEW:**

```python
            self.hs_split.setSizes([0, 1400])
```

### `main.py` — replacement 9

**OLD:**

```python
    def toggle_preview(self):
        """Hide/Show the Markdown preview panel."""
        currently_visible = self.preview.isVisible()
        self.preview.setVisible(not currently_visible)

        if currently_visible:
            # Hiding preview: give all space to sidebar + editor
            self.hs_split.setSizes([250, 850, 0])
        else:
            # Showing preview: restore even split
            self.hs_split.setSizes([250, 575, 575])
```

**NEW:**

```python
    def toggle_preview(self):
        """Cycle only the active Markdown tab's source/split/preview mode."""
        page = self.tab_view.pages.get(self.current_editor())
        if page and page.web:
            index = page.MODES.index(page.mode)
            page.set_mode(page.MODES[(index + 1) % len(page.MODES)])
```

### `main.py` — replacement 10

**OLD:**

```python
        if isinstance(editor, MarkdownEditor):
            self.preview.show()
            self.render_preview()
        else:
            self.preview.hide()
```

**NEW:**

```python
        if isinstance(editor, MarkdownEditor):
            self.render_preview()
```

### `main.py` — replacement 11

**OLD:**

```python
        self._swap_editor(PythonEditor)
        self.preview.hide()
```

**NEW:**

```python
        self._swap_editor(PythonEditor)
```

### `main.py` — replacement 12

**OLD:**

```python
        self._swap_editor(MarkdownEditor)
        self.preview.show()
```

**NEW:**

```python
        self._swap_editor(MarkdownEditor)
```

### `main.py` — replacement 13

**OLD:**

```python
    @timed("gui.markdown_render")
    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
        editor = self.current_editor()

        if not isinstance(editor, MarkdownEditor) or not self._preview_ready:
            return

        safe_body = self._render_markdown_safely(editor.text())
        # json.dumps creats a valid JavaScript string literal. Never interpolate
        # document text directly into JavaScript source.
        payload = json.dumps(safe_body)
        script = f'document.getElementById("content").innerHTML = {payload};'
        self.preview.page().runJavaScript(script)
```

**NEW:**

```python
    @timed("gui.markdown_render")
    def render_preview(self):
        """Request a render on the active document page only."""
        page = self.tab_view.pages.get(self.current_editor())
        if page:
            page.request_render()
```

### `main.py` — replacement 14

**OLD:**

```python
    def _on_preview_loaded(self, ok):
        """Enable rendering only when the fixed preview shell loads."""
        self._preview_ready = bool(ok)
        if self._preview_ready:
            self.render_preview()
        else:
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)
```

**NEW:**

```python
    def _make_document_page(self, editor):
        """Keep the existing sanitizer and CSS, with one browser per Markdown view."""
        editor._workspace_window = self
        renderer = self._render_markdown_safely if isinstance(editor, MarkdownEditor) else None
        return DocumentPage(editor, renderer, self._preview_css)
```

### `main.py` — replacement 15

**OLD:**

```python
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
            return
        total = editor.lines()
        visible = editor.SendScintilla(2370)
        first = editor.firstVisibleLine()
        denom = max(total - visible, 1)
        ratio = min(max(first / denom, 0.0), 1.0)
        js = f"""
        var h = document.documentElement.scrollHeight - window.innerHeight;
        window.scrollTo(0, h * {ratio});
        """
        self.preview.page().runJavaScript(js)
```

**NEW:**

```python
    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        """Scroll the preview belonging to this editor, including detached views."""
        page = self.tab_view.pages.get(editor)
        if page:
            page.sync_scroll()
```

### `main.py` — replacement 16

**OLD:**

```python
            self.preview.hide()
```

**NEW:**

Remove OLD; insert nothing.

### `main.py` — replacement 17

**OLD:**

```python
        groups = list(self.tab_view.groups())
        views = self.tab_view.all_editors()
```

**NEW:**

```python
        groups = self.tab_view.attached_groups()
        views = self.tab_view.all_editors()
```

### `main.py` — replacement 18

**OLD:**

```python
"group": groups.index(self.tab_view.group_for_editor(view)),
```

**NEW:**

```python
"group": groups.index(self.tab_view.group_for_editor(view)) if self.tab_view.group_for_editor(view) in groups else 0,
                           "markdown_mode": self.tab_view.mode_for(view),
```

### `main.py` — replacement 19

**OLD:**

```python
            self.documents.tab(view).pinned = item.get("pinned") is True
```

**NEW:**

```python
            self.documents.tab(view).pinned = item.get("pinned") is True
            self.tab_view.set_mode(view, item.get("markdown_mode", "split"))
```

### `main.py` — replacement 20

**OLD:**

```python
                self.tab_view.add_editor(new, "", group)
                group.tabBar().moveTab
```

**NEW:**

```python
                self.tab_view.add_editor(new, "", group)
                self.tab_view.set_mode(new, self.tab_view.mode_for(view))
                group.tabBar().moveTab
```

### `main.py` — replacement 21

**OLD:**

```python
        self.tab_view.add_editor(view, "", group)
        view.setCursorPosition
```

**NEW:**

```python
        self.tab_view.add_editor(view, "", group)
        self.tab_view.set_mode(view, self.tab_view.mode_for(source))
        view.setCursorPosition
```

### `main.py` — replacement 22

**OLD:**

```python
        duplicate = menu.addAction("Duplicate View Right")
        copy = menu.addAction("Copy Path")
```

**NEW:**

```python
        duplicate = menu.addAction("Duplicate View Right")
        detach = menu.addAction("Detach Tab")
        attach = menu.addAction("Attach to Main Window")
        attach.setEnabled(group.host is not None)
        copy = menu.addAction("Copy Path")
```

### `main.py` — replacement 23

**OLD:**

```python
        elif selected is duplicate:
            self._duplicate_view(view)
```

**NEW:**

```python
        elif selected is duplicate:
            self._duplicate_view(view)
        elif selected is detach:
            self.tab_view.detach_editor(view)
        elif selected is attach:
            self.tab_view.attach_editor(view)
```

### `main.py` — replacement 24

**OLD:**

```python
                self.hs_split.setSizes([300, 550, 550])
```

**NEW:**

```python
                self.hs_split.setSizes([300, 1100])
```

### `main.py` — replacement 25

**OLD:**

```python
from PyQt5.QtWebEngineWidgets import QWebEngineView
```

**NEW:**

Remove OLD; insert nothing.

### `python_editor/pythoneditor.py` — replacement 1

**OLD:**

```python
store = getattr(self.window(), "documents", None)
```

**NEW:**

```python
store = getattr(getattr(self, "_workspace_window", self.window()), "documents", None)
```

### `python_editor/pythoneditor.py` — replacement 2

**OLD:**

```python
        window = self.window()
        self._reference_request_path
```

**NEW:**

```python
        window = getattr(self, "_workspace_window", self.window())
        self._reference_request_path
```

