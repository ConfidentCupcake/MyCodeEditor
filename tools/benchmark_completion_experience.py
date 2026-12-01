"""Measure one actual main.py buffer; run each implementation in a fresh process."""
import json
import sys
import time
from pathlib import Path
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(root))

from python_editor.pythoneditor import PythonEditor
from python_editor.custompythonlexer import _HAS_CYTHON

app = QApplication([])
editor = PythonEditor(path=root / 'main.py')
editor.resize(1000, 700)
editor.show(); editor.activateWindow(); editor.setFocus()
def until(predicate):
    stop = time.perf_counter() + 35
    while time.perf_counter() < stop:
        app.processEvents()
        if predicate():
            return
        QTest.qWait(2)
    raise RuntimeError('Timed out')
until(editor.hasFocus)
source = (root / 'main.py').read_text()
results = []
try:
    for sample in ('cold', 'warm'):
        editor.setTextSafely(source + '\nMainWindow._di')
        end = len(editor.text().encode())
        editor.SendScintilla(editor.SCI_SETSEL, end, end)
        editor.completion.dismiss()
        ticks = [time.perf_counter()]
        heartbeat = QTimer(); heartbeat.setInterval(10)
        heartbeat.timeout.connect(lambda: ticks.append(time.perf_counter()))
        heartbeat.start()
        start = time.perf_counter()
        editor.completion._request(manual=True)
        until(lambda: editor.completion.popup.isVisible())
        initial = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        QTest.keyClicks(editor, 's')
        until(lambda: editor.completion.popup.isVisible() and
              any(i.name == '_discover_workspace_root' and i.prefix_length == 4
                  for i in editor.completion.popup.model.items))
        filtered = (time.perf_counter() - start) * 1000
        ticks.append(time.perf_counter()); heartbeat.stop()
        results.append(dict(sample=sample, manual_initial_ms=round(initial, 2),
                            type_and_filter_ms=round(filtered, 2),
                            max_heartbeat_gap_ms=round(max(b-a for a,b in zip(ticks,ticks[1:]))*1000, 2)))
        editor.completion.dismiss()
        until(lambda: not any(w.isRunning() for w in editor._analysis_workers()))
    print(json.dumps(dict(lines=len(source.splitlines()),bytes=len(source.encode()),
                          compiled_lexer=_HAS_CYTHON, results=results),indent=2))
finally:
    editor.shutdown()
    until(lambda: not any(w.isRunning() for w in editor._analysis_workers()))
    editor.close(); app.processEvents()