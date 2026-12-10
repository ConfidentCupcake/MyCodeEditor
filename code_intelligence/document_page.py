# One movable page per editor view; Markdown mode belongs to this page.
import json

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import QButtonGroup, QHBoxLayout, QSplitter, QToolButton, QVBoxLayout, QWidget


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
        self.css = css
        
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
                             f'<style id="preview-style">{css}</style></head><body><div id="content"></div></body></html>')
            editor.textChanged.connect(self.request_render)
        layout.addWidget(self.splitter)
        self.set_mode(self.mode, focus=False)
        
    def set_mode(self, mode, focus=True):
        """Change visibility only; never replace editor text or its document."""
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
        # A theme change may have arrived while the shell was still loading.
        self.set_css(self.css)
        self.request_render()
        
    def set_css(self, css):
        """Replace the preview style-sheet in place; content and scroll position stay."""
        self.css = css
        if self.web and self.ready:
            self.web.page().runJavaScript(
                f'document.getElementById("preview-style").textContent = {json.dumps(css)};')
        
    def request_render(self):
        """Mark stale content; debounce only visible preview work."""
        self.dirty = True
        if not self.stopped or not self.ready or not self.isVisible() or self.mode == 'source' or not self.dirty:
            self.timer.start()
        
    def render(self):
        """Use the editor's sanitizer, then JSON-encode the JavaScript payload."""
        if self.stopped or not self.ready or not self.isVisible() or self.mode == 'source' or not self.dirty:
            return
        payload = json.dumps(self.renderer(self.editor.text()))
        self.web.page().runJavaScript(f'document.getElementById("content").innerHTML = {payload};')
        self.dirty = False
        
    def sync_scroll(self):
        """Preserve the existing source to preview proportional scrolling."""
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
        """Dispose presentation; editor shutdown remains MainWindows's job."""
        self.stopped = True
        self.timer.stop()
        if self.renderer:
            self.editor.textChanged.disconnect(self.request_render)
        self.editor.setParent(None)
        self.deleteLater()