"""Regression tests for the December popup repair; run with the rich suites."""
import unittest
from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPalette, QTextDocument
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QStyleOptionViewItem
import test_rich_completion as harness
from code_intelligence.completion_data import Details, Suggestion
from code_intelligence.completion_popup import CompletionDelegate
from code_intelligence.completion_presentation import beside_rect, safe_popup_rect, signature_markup

class HideCounter(QObject):
    """Count actual hide events, not just eventual visibility after reopening."""
    def __init__(self):
        super().__init__()
        self.hides = 0
    def eventFilter(self, watched, event):
        if event.type() == QEvent.Hide:
            self.hides += 1
        return False

class VisualFixTests(unittest.TestCase):
    setUp = harness.ControllerTests.setUp
    close_editor = harness.ControllerTests.close_editor
    install_result = harness.ControllerTests.install_result

    def test_scrolled_caret_is_the_anchor_not_document_start(self):
        self.editor.setText('\n'.join('line' for _ in range(150)))
        self.editor.setCursorPosition(145, 3)
        self.editor.ensureCursorVisible()
        harness.APP.processEvents()
        caret = self.editor.SendScintilla(self.editor.SCI_GETCURRENTPOS)
        line, x = self.c._anchor()
        expected = self.editor.viewport().mapToGlobal(QPoint(
            self.editor.SendScintilla(self.editor.SCI_POINTXFROMPOSITION, 0, caret),
            self.editor.SendScintilla(self.editor.SCI_POINTYFROMPOSITION, 0, caret)))
        self.assertEqual((x, line.top()), (expected.x(), expected.y()))
        self.assertGreater(line.top(), self.editor.mapToGlobal(QPoint(0, 0)).y())

    def test_typing_does_not_hide_the_list(self):
        self.install_result('p', item=Suggestion(0, 'print', 'print', 'function', 1))
        self.c.worker.submit = lambda *args: None  # Test the immediate cache path alone.
        counter = HideCounter()
        self.c.popup.installEventFilter(counter)
        for key in ('r', 'i', 'n'):
            QTest.keyClicks(self.editor, key)
            harness.APP.processEvents()
            self.assertTrue(self.c.popup.isVisible())
        self.assertEqual(counter.hides, 0)
        self.assertEqual(self.c.popup.current_item().prefix_length, 4)
        self.assertTrue(self.editor.hasFocus())

    def test_real_jedi_refresh_keeps_a_compatible_list_visible(self):
        self.editor.setText('def printable(value):\n    return value\np')
        self.editor.setCursorPosition(2, 1)
        self.c.dismiss()
        self.c._request(manual=True)
        harness.pump_until(lambda: self.c.popup.isVisible())
        counter = HideCounter()
        self.c.popup.installEventFilter(counter)
        for character in ('r', 'i'):
            QTest.keyClicks(self.editor, character)
            harness.APP.processEvents()
            self.assertTrue(self.c.popup.isVisible())
            harness.pump_until(lambda: self.c._snapshot is not None and not self.c._preview)
        self.assertEqual(counter.hides, 0)
        self.assertIn('printable', [row.name for row in self.c.popup.model.items])

    def test_accept_flushes_pending_refresh(self):
        self.install_result()
        self.c.refresh_timer.start()
        self.c.accept()
        self.assertEqual(self.editor.text(), 'print')

    def test_windows_do_not_accept_keyboard_focus(self):
        for window in (self.c.popup, self.c.popup.docs_window, self.c.parameters):
            self.assertEqual(window.focusPolicy(), Qt.NoFocus)
            self.assertTrue(window.testAttribute(Qt.WA_ShowWithoutActivating))

    def test_delegate_parameters_have_light_pixels_on_dark_paper(self):
        self.install_result('p', item=Suggestion(0, 'print', 'print', 'function', 1))
        self.c.popup.model.put_details(Details(0, ('print(value=42)',), '', '', False))
        option = QStyleOptionViewItem()
        option.font = QFont('DejaVu Sans Mono', 11)
        option.rect = QRect(0, 0, 450, 30)
        option.palette.setColor(QPalette.Base, QColor('#202020'))
        option.palette.setColor(QPalette.Text, QColor('#eeeeee'))
        canvas = QImage(450, 30, QImage.Format_ARGB32)
        canvas.fill(QColor('#202020'))
        painter = QPainter(canvas)
        try:
            CompletionDelegate().paint(painter, option, self.c.popup.model.index(0))
        finally:
            painter.end()
        # Right of the short name: parameter glyphs must be visibly light.
        self.assertGreater(sum(canvas.pixelColor(x,y).lightness() > 160
                               for x in range(100, 190) for y in range(30)), 10)

class PresentationFixTests(unittest.TestCase):
    def test_markup_preserves_all_text_and_has_explicit_fallback(self):
        for source in ('f(a="<tag>", n=42)', 'f(', ''):
            markup = signature_markup(source, {'default':'#eeeeee','numbers':'#aabbcc'})
            self.assertIn('#eeeeee', markup)
            document = QTextDocument()
            document.setHtml(markup)
            self.assertEqual(document.toPlainText(), source)
        self.assertIn('#aabbcc', signature_markup('f(n=42)', {'default':'#eeeeee','numbers':'#aabbcc'}))

    def test_documentation_tries_left_when_right_is_too_narrow(self):
        area = QRect(0, 0, 1200, 800)
        row = QRect(0, 600, 1200, 22)
        occupied = QRect(700, 300, 480, 290)
        result = beside_rect(area, row, occupied, QSize(350, 160))
        self.assertIsNotNone(result)
        self.assertLess(result.right(), occupied.left())
        self.assertFalse(result.intersects(row))

    def test_above_popup_touches_the_reserved_gap(self):
        row = QRect(0, 760, 1200, 22)
        result = safe_popup_rect(QRect(0,0,1200,800), row, 600, QSize(480,240))
        self.assertEqual(result.bottom(), row.top() - 5)
        self.assertFalse(result.intersects(row))