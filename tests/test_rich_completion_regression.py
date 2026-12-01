"""Additional regressions for the rich-completion branch repair.

Run alongside test_rich_completion.py with unittest discovery or pytest.
These use actual Qt widgets and Jedi; no language-server process is required.
"""
import time
import unittest
from types import SimpleNamespace

from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QKeyEvent, QPainter, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QStyleOptionViewItem

from code_intelligence.completion_controller import CompletionController
from code_intelligence.completion_data import (
    CallSignature,
    Details,
    Snapshot,
    Suggestion,
    cursor_coordinates,
    signature_html,
)
from code_intelligence.completion_popup import CompletionDelegate, CompletionModel

APP = QApplication.instance() or QApplication([])


def pump_until(predicate, seconds=12):
    """Deliver queued signals with a deadline, keeping Qt responsive while waiting."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError("Timed out waiting for Qt/Jedi")


class Harness(QsciScintilla):
    """Supply the editor contract without starting unrelated editor services."""
    def __init__(self):
        super().__init__()
        self.setUtf8(True)
        self.is_python_file = True
        self._loading_text = self._shutting_down = False
        self.full_path = None
        self.snippets = SimpleNamespace(active=False)
        self.completion = CompletionController(self)

    def keyPressEvent(self, event):
        if not self.completion.handle_key(event):
            super().keyPressEvent(event)


class ModelRegressions(unittest.TestCase):
    def setUp(self):
        self.model = CompletionModel()
        self.model.reset_items((Suggestion(0, 'hello', 'hello', 'function', 3),))

    def test_names_work_before_details_and_signatures_after_details(self):
        index = self.model.index(0)
        self.assertEqual(index.data(Qt.DisplayRole), 'hello')
        self.assertEqual(index.data(Qt.AccessibleTextRole), 'hello')
        self.model.put_details(Details(0, ('hello(name)',), 'example.hello', '', False))
        self.assertEqual(index.data(Qt.DisplayRole), 'hello(name)')

    def test_preview_cannot_erase_resolved_documentation(self):
        resolved = Details(0, ('hello(name)',), 'example.hello', 'Hello docs', True)
        self.model.put_details(resolved)
        self.model.put_details(Details(0, ('hello(name)',), 'example.hello', '', False))
        self.assertEqual(self.model.details[0], resolved)

    def test_delegate_paints_before_and_after_details(self):
        # Calling paint explicitly makes a bad Qt method name a test error,
        # rather than an uncaught exception inside Qt's virtual callback.
        pixmap = QPixmap(400, CompletionDelegate.ROW_HEIGHT)
        option = QStyleOptionViewItem()
        option.rect = QRect(0, 0, pixmap.width(), pixmap.height())
        painter = QPainter(pixmap)
        try:
            delegate = CompletionDelegate()
            delegate.paint(painter, option, self.model.index(0))
            self.model.put_details(Details(0, ('hello(name)',), 'example.hello', '', False))
            delegate.paint(painter, option, self.model.index(0))
        finally:
            painter.end()

    def test_unknown_active_parameter_is_supported(self):
        html = signature_html((CallSignature('f(a)', 'f', ('a',), None),))
        self.assertIn('No active parameter inferred', html)


class InteractionRegressions(unittest.TestCase):
    def setUp(self):
        self.editor = Harness()
        self.addCleanup(self.close_editor)
        self.editor.resize(900, 600)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)
        self.c = self.editor.completion

    def close_editor(self):
        self.editor.completion.shutdown()
        pump_until(lambda: not self.editor.completion.worker.isRunning())
        self.editor.close()
        APP.processEvents()

    def install_rows(self):
        """Install deterministic candidates while retaining real editor insertion."""
        self.editor.setText('ab')
        self.editor.setCursorPosition(0, 2)
        self.c.dismiss()
        line, column = cursor_coordinates('ab', 2)
        snap = Snapshot(self.c._token, 'ab', None, None, None, 2, line, column, True)
        self.c._snapshot = snap
        rows = tuple(Suggestion(i, f'abc{i}', f'abc{i}', 'function', 2) for i in range(20))
        self.c._completed(snap, rows)
        # This is an interaction test with synthetic rows, not a Jedi request.
        self.c.detail_timer.stop()
        return snap

    def test_read_only_editor_never_submits_or_shows_results(self):
        self.editor.setReadOnly(True)
        self.c._request(manual=True)
        self.assertIsNone(self.c._snapshot)
        self.assertFalse(self.c.worker.isRunning())
        self.editor.setReadOnly(False)
        self.assertTrue(self.c._available())

    def test_navigation_and_tab_acceptance(self):
        self.install_rows()
        for key, ordinal in ((Qt.Key_Down, 1), (Qt.Key_PageDown, 7),
                             (Qt.Key_PageUp, 1), (Qt.Key_Up, 0)):
            QTest.keyClick(self.editor, key)
            self.assertEqual(self.c.popup.current_item().ordinal, ordinal)
            self.c.detail_timer.stop()
        QTest.keyClick(self.editor, Qt.Key_Tab)
        self.assertEqual(self.editor.text(), 'abc0')
        self.assertTrue(self.editor.hasFocus())

    def test_mouse_accepts_and_leaves_editor_focus(self):
        self.install_rows()
        view = self.c.popup.list
        point = view.visualRect(view.model().index(1)).center()
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(self.editor.text(), 'abc1')
        self.assertTrue(self.editor.hasFocus())

    def test_automatic_completion_after_typing_a_longer_prefix(self):
        self.editor.setText('def greet(name):\n    return name\n')
        self.editor.setCursorPosition(2, 0)
        QTest.keyClicks(self.editor, 'gre')
        pump_until(lambda: self.c.popup.isVisible())
        self.assertIn('greet', [item.name for item in self.c.popup.model.items])

    def test_automatic_member_completion_after_dot(self):
        self.editor.setText('value = "hello"\nvalue')
        self.editor.setCursorPosition(1, 5)
        QTest.keyClicks(self.editor, '.')
        pump_until(lambda: self.c.popup.isVisible())
        self.assertIn('upper', [item.name for item in self.c.popup.model.items])

    def test_late_details_after_dismissal_do_not_reopen_popup(self):
        snap = self.install_rows()
        self.c.dismiss()
        self.c._detailed(snap, Details(0, ('abc0()',), 'example', 'Old docs', True))
        self.assertFalse(self.c.popup.isVisible())
        self.assertFalse(self.c.detail_timer.isActive())

    def test_interpreter_change_rejects_previous_snapshot(self):
        snap = self.install_rows()
        self.editor.python_runner = SimpleNamespace(interpreter='different-python')
        self.assertFalse(self.c._current(snap))


class EditorIntegrationRegressions(unittest.TestCase):
    def setUp(self):
        from python_editor.pythoneditor import PythonEditor
        self.editor = PythonEditor()
        self.addCleanup(self.close_editor)
        self.editor.resize(900, 600)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)

    def close_editor(self):
        self.editor.shutdown()
        pump_until(lambda: not any(w.isRunning() for w in self.editor._analysis_workers()))
        self.editor.close()
        APP.processEvents()

    def test_cut_without_selection_cuts_one_complete_line(self):
        e = self.editor
        e.setTextSafely('first\nsecond\n')
        e.setCursorPosition(0, 2)
        # Direct dispatch turns a misspelled API into a normal unittest error.
        e.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_X, Qt.ControlModifier))
        self.assertEqual(e.text(), 'second\n')
        self.assertEqual(APP.clipboard().text(), 'first\n')
    
    def test_shutdown_stops_all_completion_and_hover_timers(self):
        e = self.editor
        e._ruff_hover_timer.start(10_000)
        e.completion.timer.start(10_000)
        e.completion.detail_timer.start(10_000)
        e.shutdown()
        for timer in (e._ruff_hover_timer, e.completion.timer, e.completion.detail_timer):
            self.assertFalse(timer.isActive())

    def test_non_python_view_has_no_completion_worker_and_closes(self):
        from python_editor.pythoneditor import PythonEditor
        e = PythonEditor(is_python_file=False)
        try:
            self.assertFalse(hasattr(e, 'completion'))
        finally:
            e.shutdown()
            pump_until(lambda: not any(w.isRunning() for w in e._analysis_workers()))
            e.close()
            


if __name__ == '__main__':
    unittest.main()