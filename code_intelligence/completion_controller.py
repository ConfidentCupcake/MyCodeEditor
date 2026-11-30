# Wire the completion UI, editor signals and asynchronous Jedi worker together.
from PyQt5.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt5.QtWidgets import QApplication, QWidget

from code_intelligence.completion_data import (
    Snapshot,
    cursor_coordinates,
    replacement_range,
    should_complete,
)
from code_intelligence.completion_popup import CompletionPopup, ParameterPopup
from code_intelligence.completion_worker import CompletionWorker


class CompletionController(QObject):
    """Own one editor view's requests and popup's; never analyze code on GUI thread.
    
    Editor owns this QObject and both widgets. Its existing asynchronous tab 
    shutdown retains worker until finished. A monotonically increasing token
    invalidates results on edits, caret changes, dismissal and blocked loads.
    """
    def __init__(self, editor):
        """Connect all signals, once; construction itself starts no analysis."""
        super().__init__(editor)
        self.editor = editor
        self.worker = CompletionWorker()
        self.popup = CompletionPopup(editor)
        self.parameters = ParameterPopup(editor)
        
        self._token = 0
        self._snapshot = None
        self._calls = ()
        self._inserting = False
        self._closing = False
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
        self.timer.timeout.connect(self._request)
        
        self.detailed_timer = QTimer(self)
        self.detailed_timer.setSingleShot(True)
        self.detailed_timer.setInterval(90)
        self.detailed_timer.timeout.connect(self._request_details)
        
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self.changed)
        editor.verticalScrollBar().valueChanged.connect(self.dismiss)
        editor.horizontalScrollBar().valueChanged.connect(self.dismiss)
        
        self.worker.completed.connect(self._completed)
        self.worker.signatures.connect(self._signatures)
        self.worker.detailed.connect(self._detailed)
        self.worker.failed.connect(self._failed)
        
        self.popup.selected.connect(self._selection_changed)
        self.popup.visible_rows_changed.connect(self.detailed_timer.start)
        self.popup.accepted.connect(self.accept)
        
        QApplication.instance().installEventFilter(self)
        self.apply_theme()
        
    def apply_theme(self):
        """Refresh popup appearance after the existing editor theme is applied."""
        self.popup.apply_editor_theme(self.editor)
        
    
    def dismiss(self, *unused):
        """Hide UI and invalidate queued/in-flight work, including before it appears."""
        self._token += 1
        self.timer.stop()
        self.detailed_timer.stop()
        self.worker.invalidate()
        self.popup.hide()
        self.parameters.hide()
        self._calls = ()
        self._snapshot = None
        
        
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
        return (not self._closing and not e._shutting_down and not e._loading_text and e.is_python_file and e.hasFocus() and e.isReadOnly() and not e.hasSelectedText())
    
    
    def _context(self):
        """Read only cheap metadata, including Save As and project interpreter changes."""
        e = self.editor
        window = e.window()
        root = getattr(window, '_workspace_root', None)
        runner = getattr(window, 'python_runner', None)
        return (str(e.full_path) if e.full_path else None, str(root) if root else None, getattr(runner, 'interpreter', None))
    
    
    def _request(self, manual=False, offer=None):
        """Capture source ONCE after debounce, then submit immutable coordinates.
        
        Scintilla's byte caret is converted explicitly; this works with umlauts, 
        non-BMP characters before the caret, CRLF and a trailing empty line.
        """
        if not self._available():
            return
        e = self.editor
        code = e.text()
        caret = e.SendScintilla(e.SCI_GETCURRENTPOS)
        line, column = cursor_coordinates(code, caret)
        prefix = code.encode('utf-8')[:caret].decode('utf-8').rsplit('\n', 1)[-1]
        path, root, interpreter = self._context()
        offer = (manual or should_complete(prefix)) if offer is None else offer
        snapshot = Snapshot(self._token, code, path, root, interpreter, caret, line, column, offer)
        self._snapshot = snapshot
        self.worker.submit('analysis', snapshot)
        
        
    def _current(self, snapshot):
        """Reject results for stale text, caret, tab focus, path or environment."""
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
        if items:
            self.parameters.hide()
            self.popup.show_items(items, self._point())
            self.detailed_timer.start()
        else:
            self.popup.hide()
            
            
    def _selection_changed(self):
        """Shows cached docs immediately; otherwise debounce rapid arrow navigation."""
        self.popup.show_details()
        self.detailed_timer.start()
        
        
    def _request_details(self):
        """Resolve at most eight uncached visible rows, selected candidate first."""
        snapshot = self._snapshot
        if snapshot is None or not self._current(snapshot) or not self.popup.isVisible():
            return
        wanted = self.popup.wanted_rows()
        item = self.popup.current_item()
        if wanted and item:
            self.worker.submit('details', snapshot, wanted, item.ordinal)
    
    
    def _detailed(self, snapshot, detail):
        """Update a row and only its matching documentation; ignore obsolete results."""
        if not self._current(snapshot) or not self.popup.isVisible():
            return
        self.popup.model.put_details(detail)
        current = self.popup.current_item()
        if current and current.ordianl == detail.ordinal:
            self.popup.show_details()
        self.detail_timer.start()
        
        
    def _signatures(self, snapshot, calls):
        """Cache all overloads; avoid covering the completion list with another popup."""
        if not self._current(snapshot):
            return
        self._calls = calls
        self._show_parameters()
    
    
    def _show_parameters(self):
        """Show current signatures only when no completion list is occupying the caret."""
        if self._calls and not self.popup.isVisible():
            self.parameters.show_signatures(self._calls, self._point(), self.popup)
        else:
            self.parameters.hide()
            
    
    def _failed(self, snapshot, message):
        """Report only current errors in the existing status bar, without model dialogs."""
        if not self._current(snapshot):
            return
        self.popup.hide()
        self.parameters.hide()
        window = self.editor.window()
        if hasattr(window, 'statusBar'):
            window.statusBar().showMessage('Jedi completion: ' + message, 5000)
        else:
            print('Jedi completion: ', message)
            
    
    def accept(self):
        """Replace the exact identifier span in one undo action, preserving surrounding code.
        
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
        e = self.editor
        self.dismiss()
        self._inserting = True
        e.beginUndoAction()
        try:
            e.SendScintilla(e.SCI_SETTARGETSTART, start)
            e.SendScintilla(e.SCI_SETTARGETEND, end)
            e.SendScintilla(e.SCI_REPLACETARGET, len(raw), raw)
            e.SendScintilla(e.SCI_SETSEL, start + len(raw), start + len(raw))
        finally:
            e.endUndoAction()
            self._inserting = False
        self._request(offer=False) # Refresh call hints without reopening accepted list.
        
        
    def handle_key(self, event):
        """Route popup keys before the editor's normal identation/snippet handler.
        
        Active snippet Tab/Backtab wins. Enter accepts a visible completion;
        otherwise the existing editor newline logic runs. Escape cancel even a 
        still-pending result. Ctrl+Shift+Space explicitly requests parameter help.
        """
        key, modifiers = event.key(), event.modifiers()
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) and self.editor.snippets.active:
            self.dismiss()
            return False
        if key == Qt.Key.Key_Space and modifiers == Qt.ControlModifier:
            self.dismiss()
            self._request(manual=True)
            return True
        if key == Qt.Key.Key_Space and modifiers == (Qt.ControlModifier | Qt.ShiftModifier):
            self.dismiss()
            self._request(offer=False)
            return True
        if key == Qt.Key.Key_Escape:
            active = self._snapshot is not None or self.timer.isActive()
            self.dismiss()
            return active
        if self.popup.isVisible() and modifiers == Qt.NotModifier:
            offsets = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1, Qt.Key.Key_PageUp: -6, Qt.Key.Key_PageDown: 6}
            if key in offsets:
                self.popup.move_selection(offsets[key])
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
                self.accept()
                return True
        return False
    
    
    def eventFilter(self, watched, event):
        """Dismiss on outside interaction and window movement without eating the event.
        
        Clicking/Scrolling inside the popup is permitted. Hide catches tab
        switches; ApplicationDeactivate prevents late results after Alt+Tab.
        """
        kind = event.type()
        if kind == QEvent.MouseButtonPress:
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.parameters))
            if not inside:
                self.dismiss()
        elif (kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)) or (watched is self.editor.window() and kind in (QEvent.Move, QEvent.Resize))):
            self.dismiss()
        return False
    
    
    def shutdown(self):
        """Stop timers and requests; PythonEditor keeps the worker alive until finished."""
        self._closing = True
        self.dismiss()
        QApplication.instance().removeEventFilter(self)
        self.worker.shutdown()
        
                
        
            
    
    
    
    
    
    
    
    
    
    