# Wire the completion UI, editor signals and asynchronous Jedi worker together.
from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PyQt5.QtWidgets import QApplication, QWidget

from code_intelligence.completion_data import (
    Snapshot,
    cursor_coordinates,
    replacement_range,
    should_complete,
)
from code_intelligence.completion_popup import CompletionPopup, ParameterPopup
from code_intelligence.completion_session import PrefixSession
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
        self._session = None
        self._preview = False
        self._docs_ready = False
        
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(0)
        self.refresh_timer.timeout.connect(self.refresh_view)
        
        self.position_timer = QTimer(self)
        self.position_timer.setSingleShot(True)
        self.position_timer.setInterval(0)
        self.position_timer.timeout.connect(self._reposition)
        
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(70)
        self.timer.timeout.connect(self._request)
        
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
        self.detail_timer.setInterval(220)
        self.detail_timer.timeout.connect(self._request_details)
        
        editor.SCN_MODIFIED.connect(self._modified)
        editor.textChanged.connect(self.changed)
        editor.cursorPositionChanged.connect(self._cursor_changed)
        editor.SCN_ZOOM.connect(self.dismiss)
        editor.verticalScrollBar().valueChanged.connect(self._schedule_reposition)
        editor.horizontalScrollBar().valueChanged.connect(self._schedule_reposition)
        
        self.worker.completed.connect(self._completed)
        self.worker.signatures.connect(self._signatures)
        self.worker.detailed.connect(self._detailed)
        self.worker.failed.connect(self._failed)
        
        self.popup.selected.connect(self._selection_changed)
        self.popup.visible_rows_changed.connect(self.detail_timer.start)
        self.popup.accepted.connect(self.accept)
        
        QApplication.instance().installEventFilter(self)
        self.apply_theme()
        
    def apply_theme(self):
        """Refresh popup appearance after the existing editor theme is applied."""
        self.popup.apply_editor_theme(self.editor)
        self.parameters.apply_editor_theme(self.popup)
        self.dismiss()
        
    
    def dismiss(self, *unused):
        """Hide UI and invalidate queued/in-flight work, including before it appears."""
        self._token += 1
        self.timer.stop()
        self.detail_timer.stop()
        self.worker.invalidate()
        self.popup.hide()
        self.parameters.hide()
        self._calls = ()
        self._snapshot = None
        self._session = None
        self._preview = False
        self._docs_ready = False
        self.refresh_timer.stop()
        self.position_timer.stop()
        
    
    def _schedule_reposition(self, *unused):
        """Queue geometry-only work when a completion surface is visible."""
        if not self._closing and (self.popup.isVisible() or self.parameters.isVisible()):
            self.position_timer.start()
            
    
    def _reposition(self):
        """Follow window motion while preserving request tokens and candidates.
        
        Power Mode deliberately moves the window six times after a key. None
        of those moves changes the surface snapshot. If the caret scrolls out
        of view, dismiss normally rather than showing and unanchored popup.
        """
        if not self._available():
            self.dismiss()
            return
        
        line, x = self._anchor()
        viewport = self.editor.viewport()
        visible = QRect(viewport.mapToGlobal(QPoint(0, 0)), viewport.size())
        if line.bottom() < visible.top() or line.top() > visible.bottom():
            self.dismiss()
            return
        
        if self.popup.isVisible():
            docs_visible = self.popup.docs_window.isVisible()
            self.popup.reposition(line, x)
            if docs_visible:
                self.popup.show_details()
        elif self.parameters.isVisible():
            self._show_parameters()
        
    
    
    def _modified(self, position, modification, text, length, *unused):
        """Invalidate a prefix cache when actual edits touch another location.
        
        Scintilla also emits styling and BEFORE notifications. Only actual
        insertion/deletion changes move the tracked byte interval
        """
        if self._session is not None:
            e = self.editor
            if modification & e.SC_MOD_INSERTTEXT:
                self._session.observe(position, length, True)
            elif modification & e.SC_MOD_DELETETEXT:
                self._session.observe(position, length, False)
                
    
    def _cursor_changed(self, *unused):
        """Ignore layout notifications that report the same byte caret.
        
        textChanged independently invalidates edits. A same-position cursor
        notification during layout/scroll must not cancel that current result.
        A real caret move changed environment still follows changed().
        """
        caret = self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS)
        if self._snapshot is not None and self._current(self._snapshot):
            return
        if (self._session is not None and self._session.valid and caret == self._session.end and self._context() == self._session.context):
            return
        self.changed()

    
    def changed(self, *unused):
        """Reject old replies immediately, but keep compatible cached row visible.
        
        No whole-document copy happens here. The zero-delay combines
        textChanged and cursorPositionChanged into one local-line refresh.
        Full source capture occurs only for analysis or accepting a preview.
        """
        if self._inserting:
            return
        self._token += 1
        self.worker.invalidate()
        self._snapshot = None
        self._calls = ()
        self.detail_timer.stop()
        self._docs_ready = False
        self.popup.docs_window.hide()
        self.parameters.hide()
        self.timer.stop()
        if self._session is None or not self._session.valid:
            self.popup.hide()
        if self._available():
            self.refresh_timer.start()
        else:
            self.dismiss()


    def refresh_view(self):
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
        # Cached filtering already gave immediate feedback. Wait for a brief
        # pause before redoing interface; new context retain the short delay.
        self.timer.start(180 if rows is not None else 70)
        

    def _available(self):
        """Require a live focused Python vire with no selected replacement region."""
        e = self.editor
        return (not self._closing and not e._shutting_down and not e._loading_text and e.is_python_file and e.hasFocus() and not e.isReadOnly() and not e.hasSelectedText())
    
    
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
        self.refresh_timer.stop()
        self.timer.stop()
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
        if items:
            self.parameters.hide()
            self._session = PrefixSession(snapshot, items)
            self._preview = False
            line, x = self._anchor()
            self.popup.show_items(items, line, x)
            self._docs_ready = False
            self.detail_timer.start()
        else:
            self._session = None
            self._preview = False
            self.popup.hide()
            
            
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
        self._docs_ready = True
        self.popup.show_details()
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
        if self._docs_ready and current and current.ordinal == detail.ordinal:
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
            line, x = self._anchor()
            self.parameters.show_signatures(self._calls, line, self.popup, x)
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
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self.refresh_view()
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
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self.refresh_view()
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
            active = self._snapshot is not None or self.timer.isActive() or self.popup.isVisible()
            self.dismiss()
            return active
        if self.popup.isVisible() and modifiers == Qt.NoModifier:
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
            inside = isinstance(watched, QWidget) and any(watched is popup or popup.isAncestorOf(watched) for popup in (self.popup, self.popup.docs_window, self.parameters))
            if not inside:
                self.dismiss()
        elif kind in (QEvent.Move, QEvent.Resize) and (watched is self.editor or watched is self.editor.window()):
            self._schedule_reposition()
        elif kind == QEvent.ApplicationDeactivate or (watched is self.editor and kind in (QEvent.Hide, QEvent.FocusOut)):
            self.dismiss()
        return False
    
    
    def shutdown(self):
        """Stop timers and requests; PythonEditor keeps the worker alive until finished."""
        self._closing = True
        self.dismiss()
        QApplication.instance().removeEventFilter(self)
        self.worker.shutdown()