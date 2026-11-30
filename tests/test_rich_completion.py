"""
Focused regressions using real PyQt5/QScintilla and Jedi, without the main window.

Run from the repository root: python -m unittest discover -s tests -p test_rich_completion.py -v
Use QT_QPA_PLATFORM=offscreen only for headless CI. These tests do not prove
Windows window-manager behavior or the latency of your full main.py workload.
"""
import time
import unittest
from threading import Event
from types import SimpleNamespace

from PyQt5.Qsci import QsciScintilla
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from code_intelligence.completion_controller import CompletionController
from code_intelligence.completion_data import (
    CallSignature,
    Snapshot,
    Suggestion,
    cursor_coordinates,
    replacement_range,
    should_complete,
    signature_html,
)
from code_intelligence.completion_worker import CompletionWorker

APP = QApplication.instance() or QApplication([])


def pump_until(predicate, seconds=12):
    """Process queued Qt signals until an assertion condition or a bounded timeout."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError('Timed out waiting for Qt/Jedi')


def snapshot(code, caret=None, token=1, offer=True):
    """Build realistic immutable input without an editor widget."""
    caret = len(code.encode('utf-8')) if caret is None else caret
    line, column = cursor_coordinates(code, caret)
    return Snapshot(token, code, None, None, None, caret, line, column, offer)


class DataTests(unittest.TestCase):
    """Position and rendering rules should be independently reproducible."""
    def test_unicode_and_crlf(self):
        self.assertEqual(cursor_coordinates('ä = "😀"\r\nfü', len('ä = "😀"\r\nfü'.encode())), (2, 2))
        self.assertEqual(cursor_coordinates('x\r\n', 3), (2, 0))

    def test_trigger(self):
        self.assertTrue(should_complete('self.'))
        self.assertTrue(should_complete('    grö'))
        self.assertFalse(should_complete('f('))
        self.assertFalse(should_complete('a'))

    def test_replace_unicode_middle(self):
        code = 'ä = "😀"; größe'
        caret = len('ä = "😀"; grö'.encode())
        s = snapshot(code, caret)
        item = Suggestion(0, 'größer', 'größer', 'function', 3)
        a, b = replacement_range(s, item)
        result = code.encode()[:a] + item.insertion.encode() + code.encode()[b:]
        self.assertEqual(result.decode(), 'ä = "😀"; größer')

    def test_keyword_argument_does_not_duplicate_equal(self):
        s = snapshot('f(tim=3)', len('f(tim'.encode()))
        item = Suggestion(0, 'timeout', 'timeout=', 'param', 3)
        a, b = replacement_range(s, item)
        self.assertEqual((s.code.encode()[:a] + item.insertion.encode() + s.code.encode()[b:]).decode(), 'f(timeout=3)')

    def test_zero_prefix_does_not_erase_left_text(self):
        s = snapshot('self.')
        self.assertEqual(replacement_range(s, Suggestion(0, 'run', 'run', 'function', 0)), (5, 5))

    def test_signature_escapes_source_and_marks_active(self):
        html = signature_html((CallSignature('f(a="<tag>", **kwargs)', 'f', ('a="<tag>"', '**kwargs'), 1),))
        self.assertIn('&lt;tag&gt;', html)
        self.assertIn('<b>**kwargs</b>', html)
        self.assertNotIn('<tag>', html)


class WorkerTests(unittest.TestCase):
    """Exercise real Jedi results and queued Qt signal delivery."""
    def setUp(self):
        self.worker = CompletionWorker()
        self.addCleanup(self.close_worker)

    def close_worker(self):
        self.worker.shutdown()
        pump_until(lambda: not self.worker.isRunning())
        APP.processEvents()

    def test_list_then_selected_documentation(self):
        code = 'def greet(name: str, count=1, *args, **kwargs) -> str:\n    """A greeting."""\n    return name\ngre'
        s = snapshot(code)
        results, details, failures = [], [], []
        self.worker.completed.connect(lambda snap, rows: results.append((snap, rows)))
        self.worker.detailed.connect(lambda snap, row: details.append(row))
        self.worker.failed.connect(lambda snap, text: failures.append(text))
        self.worker.submit('analysis', s)
        pump_until(lambda: bool(results or failures))
        self.assertEqual(failures, [])
        item = next(item for item in results[0][1] if item.name == 'greet')
        self.assertEqual(item.prefix_length, 3)
        self.worker.submit('details', s, (item.ordinal,), item.ordinal)
        pump_until(lambda: bool(details or failures))
        self.assertEqual(failures, [])
        self.assertIn('A greeting.', details[0].documentation)
        self.assertIn('*args', details[0].signatures[0])
        self.assertIn('**kwargs', details[0].signatures[0])
        self.assertIn('count=1', details[0].signatures[0])

    def test_active_keyword_parameter(self):
        code = 'def f(a, b=2, *, flag=True):\n    pass\nf(1, flag='
        results = []
        self.worker.signatures.connect(lambda snap, calls: results.append(calls))
        self.worker.submit('analysis', snapshot(code, offer=False))
        pump_until(lambda: bool(results))
        call = results[0][0]
        self.assertEqual(call.parameters[call.active], 'flag=True')

    def test_all_overloads(self):
        code = ('from typing import overload\n@overload\ndef f(x: int) -> int: ...\n'
                '@overload\ndef f(x: str) -> str: ...\ndef f(x):\n    return x\nf(')
        results = []
        self.worker.signatures.connect(lambda snap, calls: results.append(calls))
        self.worker.submit('analysis', snapshot(code, offer=False))
        pump_until(lambda: bool(results))
        self.assertEqual(len(results[0]), 2)
        self.assertTrue(any('int' in call.text for call in results[0]))
        self.assertTrue(any('str' in call.text for call in results[0]))

    def test_invalidated_running_job_and_latest_mailbox(self):
        self.close_worker()
        entered, release = Event(), Event()
        class ControlledWorker(CompletionWorker):
            def _evaluate(inner, job):
                entered.set()
                release.wait(3)
                if not inner._obsolete(job[0]):
                    inner.completed.emit(job[2], ())
        self.worker = ControlledWorker()
        results = []
        self.worker.completed.connect(lambda snap, rows: results.append(snap.token))
        self.worker.submit('analysis', snapshot('a', token=1))
        pump_until(entered.is_set)
        self.worker.invalidate()
        self.worker.submit('analysis', snapshot('ab', token=2))
        self.worker.submit('analysis', snapshot('abc', token=3))
        release.set()
        pump_until(lambda: bool(results))
        self.assertEqual(results, [3])


class EditorHarness(QsciScintilla):
    """Minimal real Scintilla host; unrelated app services are intentionally absent."""
    def __init__(self):
        super().__init__()
        self.setUtf8(True)
        self.setAutoCompletionSource(self.AcsNone)
        self.is_python_file = True
        self._loading_text = False
        self._shutting_down = False
        self.full_path = None
        self.snippets = SimpleNamespace(active=False)
        self.completion = CompletionController(self)

    def keyPressEvent(self, event):
        if not self.completion.handle_key(event):
            super().keyPressEvent(event)


class ControllerTests(unittest.TestCase):
    """Validate focus, insertion, stale replies and lifetime with actual widgets."""
    def setUp(self):
        self.editor = EditorHarness()
        self.editor.resize(700, 500)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)
        self.c = self.editor.completion
        self.addCleanup(self.close_editor)

    def close_editor(self):
        self.c.shutdown()
        pump_until(lambda: not self.c.worker.isRunning())
        self.editor.close()
        APP.processEvents()

    def install_result(self, code='pri', caret=None, item=None):
        e = self.editor
        e.setText(code)
        e.SendScintilla(e.SCI_EMPTYUNDOBUFFER)
        caret = len(code.encode()) if caret is None else caret
        e.SendScintilla(e.SCI_SETSEL, caret, caret)
        self.c.dismiss()
        s = snapshot(code, caret, self.c._token)
        self.c._snapshot = s
        item = item or Suggestion(0, 'print', 'print', 'function', 3)
        self.c._completed(s, (item,))
        return s

    def test_accept_and_one_undo(self):
        self.install_result()
        self.assertTrue(self.c.popup.isVisible())
        self.assertTrue(self.editor.hasFocus())
        self.c.accept()
        self.assertEqual(self.editor.text(), 'print')
        self.editor.undo()
        self.assertEqual(self.editor.text(), 'pri')

    def test_unicode_middle_accept(self):
        code = 'ä = "😀"; größe'
        self.install_result(code, len('ä = "😀"; grö'.encode()),
                            Suggestion(0, 'größer', 'größer', 'function', 3))
        self.c.accept()
        self.assertEqual(self.editor.text(), 'ä = "😀"; größer')

    def test_escape_rejects_late_list(self):
        s = self.install_result()
        QTest.keyClick(self.editor, Qt.Key_Escape)
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())

    def test_same_length_edit_invalidates(self):
        s = self.install_result()
        self.editor.setText('abs')
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())

    def test_path_change_rejects_old_result(self):
        s = self.install_result()
        self.editor.full_path = '/tmp/renamed.py'
        self.assertFalse(self.c._current(s))

    def test_snippet_tab_takes_precedence(self):
        self.install_result()
        self.editor.snippets.active = True
        from PyQt5.QtGui import QKeyEvent
        event = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Tab, Qt.NoModifier)
        self.assertFalse(self.c.handle_key(event))
        self.assertEqual(self.editor.text(), 'pri')

    def test_real_end_to_end_list_details(self):
        self.editor.setText('class A:\n    def method(self, count=1):\n        """Method docs."""\n        pass\na = A()\na.met')
        end = len(self.editor.text().encode())
        self.editor.SendScintilla(self.editor.SCI_SETSEL, end, end)
        self.c.dismiss()
        self.c._request(manual=True)
        pump_until(lambda: self.c.popup.isVisible())
        pump_until(lambda: 'Method docs.' in self.c.popup.docs.toPlainText())
        self.assertIn('count=1', self.c.popup.docs.toPlainText())
        QTest.keyClick(self.editor, Qt.Key_Return)
        self.assertTrue(self.editor.text().endswith('a.method'))

    def test_shutdown_rejects_late_result(self):
        s = self.install_result()
        self.c.shutdown()
        self.c._completed(s, (Suggestion(0, 'print', 'print', 'function', 3),))
        self.assertFalse(self.c.popup.isVisible())


class RealEditorTests(unittest.TestCase):
    """Check the actual repository PythonEditor constructor and integration edits."""
    def setUp(self):
        from python_editor.pythoneditor import PythonEditor
        self.editor = PythonEditor()
        self.editor.resize(900, 600)
        self.editor.show()
        self.editor.activateWindow()
        self.editor.setFocus()
        pump_until(self.editor.hasFocus)
        self.addCleanup(self.close_editor)

    def close_editor(self):
        self.editor.shutdown()
        pump_until(lambda: not any(w.isRunning() for w in self.editor._analysis_workers()))
        self.editor.close()
        APP.processEvents()

    def test_constructor_wires_one_worker_and_real_key_acceptance(self):
        e = self.editor
        self.assertIs(e.auto_completer, e.completion.worker)
        self.assertEqual(e._analysis_workers().count(e.completion.worker), 1)
        self.assertFalse(hasattr(e, 'signature_helper'))
        e.setTextSafely('def hello(name):\n    """Hello docs."""\n    return name\nhel')
        e.setCursorPosition(3, 3)
        QTest.keyClick(e, Qt.Key_Space, Qt.ControlModifier)
        pump_until(lambda: e.completion.popup.isVisible())
        pump_until(lambda: 'Hello docs.' in e.completion.popup.docs.toPlainText())
        QTest.keyClick(e, Qt.Key_Return)
        self.assertTrue(e.text().endswith('hello'))
        self.assertFalse(e.text().endswith('hello\n'))

    def test_blocked_load_invalidates_snapshot(self):
        e = self.editor
        e.setTextSafely('pri')
        e.setCursorPosition(0, 3)
        e.completion.dismiss()
        e.completion._request(manual=True)
        old = e.completion._snapshot
        e.setTextSafely('abs')
        self.assertFalse(e.completion._current(old))

    def test_return_without_completion_preserves_indentation(self):
        e = self.editor
        e.setTextSafely('if True:')
        e.setCursorPosition(0, 8)
        e.completion.dismiss()
        QTest.keyClick(e, Qt.Key_Return)
        self.assertEqual(e.text().replace('\r\n', '\n'), 'if True:\n    ')

    def test_snippet_tab_uses_actual_controller(self):
        e = self.editor
        e.setTextSafely('')
        e.snippets.insert('${1:first} ${2:second} $0')
        self.assertEqual(e.selectedText(), 'first')
        QTest.keyClick(e, Qt.Key_Tab)
        self.assertEqual(e.selectedText(), 'second')
        self.assertFalse(e.completion.popup.isVisible())

    def test_parameter_popup_updates_current_keyword(self):
        e = self.editor
        e.setTextSafely('def f(a, b=2, *, flag=True):\n    pass\nf(1, flag=')
        e.setCursorPosition(2, len('f(1, flag='))
        QTest.keyClick(e, Qt.Key_Space, Qt.ControlModifier | Qt.ShiftModifier)
        pump_until(lambda: e.completion.parameters.isVisible())
        self.assertIn('Current argument: flag=True', e.completion.parameters.browser.toPlainText())


if __name__ == '__main__':
    unittest.main()