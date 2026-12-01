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