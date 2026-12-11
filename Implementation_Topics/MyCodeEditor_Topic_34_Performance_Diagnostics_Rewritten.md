# CHAPTER 34: Performance diagnostics mode — typing-lag investigation

**First completed topic in the responsiveness and diagnostics rewrite.** Source baseline: [MyCodeEditor commit 9e709f8f274d](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813), checked 20 November 2026. The user confirmed the local checkout matches it. This is an instructional implementation; no remote repository changes were made.

## Scope and acceptance milestone

Add opt-in timing capture, a bounded in-memory report, runtime lexer-backend confirmation and an event-loop lateness probe. Preserve the existing syntax palette, lexers, diagnostic semantics and Git behavior. This chapter measures the problem; it does not claim that adding a profiler fixes the lag.

**Milestone:** capture typing in main.py, export a report, and identify which measured operations correlate with pauses. Keep the original topic number even though this measurement chapter is implemented before the optimization topics.

## Audit findings: what is established and what is still a hypothesis

| Finding in inspected source | Consequence / evidence boundary |
| --- | --- |
| PyCustomLexer.styleText reads the complete editor text and encodes it on every call | Confirmed whole-buffer copying in the GUI styling path. |
| The same method converts byte offsets to characters and back | Confirmed redundant work to investigate; Scintilla positions are already bytes. |
| Both backend paths reconstruct state by scanning from byte zero | Confirmed prefix scan; compilation changes speed, not the amount of scanned source. |
| FoldingController.recalculate reads, hashes and models the full document | Confirmed GUI-thread work after the 180 ms debounce; debounce does not move work off-thread. |
| sync_scroll has no MarkdownEditor guard | Python cursor/scroll updates can enqueue JavaScript for the preview. Its actual cost is not measured yet. |
| Ruff's edit handler clears Problems rows every edit | Confirmed edit-time UI work; inspect separately from indicator retention and stale navigation. |
| PowerMode.attach_editor only assigns a field | Its frequent connection alone is not evidence of significant lag. |
| Current minimap clears _samples correctly | The earlier cache-accumulation typo is fixed; do not attribute this version's lag to the old bug. |
| Git status/history use worker paths | Long Git wall times alone do not prove the GUI is blocked; measure publication/paint separately if evidence points there. |
| No basedpyright or spelling implementation is present in the inspected source tree | Their guide topics describe future work, not currently active diagnostics. |

The dominant cause on your Windows machine is **not yet established by a GUI profile**. Do not label all lag as the lexer or declare Ruff responsible without measurements.

### Measurement actually run here

The actual Python fallback state-scanner functions were extracted from the inspected lexer using Python AST and executed on the repository's main.py bytes. No lexer logic was rewritten for this benchmark. The file is 179,508 bytes / 4,099 lines. Seven runs per offset, Python 3.12.14 in this environment:

| Prefix scanned | Median | Maximum |
| --- | --- | --- |
| 10% (17,950 bytes) | 2.914 ms | 3.110 ms |
| 50% (89,754 bytes) | 15.654 ms | 16.868 ms |
| 90% (161,557 bytes) | 28.488 ms | 30.818 ms |

These are **isolated Python-fallback timings**, not the compiled backend, GUI frame time, or your machine's input delay. They demonstrate the increasing prefix-scan cost but cannot estimate your Cython speedup or prove it dominates your app. Cython and PyQt5 were not installed here.

## Alignment with the original 63-topic guide

The repository's current `ImplementationGuides/MyCodeEditor_63_Topic.md` was read directly (blob 92c7169207d4a1c0cf5d218bf60bd187b5c6809b). Its Topic 34 describes bounded timings but references cumulative UI and scheduler code absent from the current checkout. Its package spelling is `code_inteligence`; the live package is `code_intelligence`. This rewrite has no dependency on an unimplemented scheduler or other future chapters.

The remaining relevant rewrite scope is Topics 37, 45 and 60 (incremental Python/Markdown lexing and string correctness); 35–42 where applicable (lazy work, hashing, preview, large files, scheduling, caches and hidden panels); 52, 47, 43, 44, 48, 03 and 04 (Ruff transport, Basedpyright, type/spelling diagnostics, underlines, Problems and fixes); 11 and 49 (Git). Existing folding, breadcrumbs, outline and minimap integration will be checked where they affect those topics. Each topic gets its own file; this file completes Topic 34 only.

## LESSON 34.01: Measure duration without changing behavior

A duration is the difference between two monotonic high-resolution clock readings. An inclusive duration includes nested calls and time waiting for other work. A worker's long duration is not equivalent to blocking the Qt event loop.

```python
from time import perf_counter
started = perf_counter()
result = sum(range(1000))
elapsed_ms = (perf_counter() - started) * 1000
print(result, elapsed_ms)
```

The clock returns seconds; multiply by 1,000 for milliseconds. Never use calendar time for elapsed measurements because it can jump. Do not print on every keypress: logging can introduce the delay you are trying to measure.

### Code walkthrough: monitor responsibilities

- `__init__` owns a bounded deque and lock; it starts disabled. No editor is stored.
- `set_enabled` changes capture state and generation. Generation separates one capture session from another.
- `clear` also increments generation, preventing a slow in-flight task from appearing in the newly cleared report.
- `record` rejects invalid or stale measurements; it stores three small values under a lock.
- `measure` is a context manager: code between enter and exit is timed, exceptions propagate unchanged, and finally records both normal and failed calls.
- `snapshot` copies the bounded sample window, releases the lock, groups values, then computes statistics. The report is a recent window, not lifetime totals.
- `timed` returns a decorator. Its wrapper calls the original function with the original arguments, returns its result, and uses `functools.wraps` to preserve metadata. The disabled path skips clock and collection work.

### Code walkthrough: window controls

`PerformanceTools` owns one timer and three menu actions. It references MainWindow for UI only; the pure monitor has no Qt dependency. Enabling starts a 50 ms event-loop probe. `_tick` records lateness above that nominal interval. A timer callback cannot report a freeze until the GUI becomes available again. OS scheduling and sleep also affect this value, so use it as a correlation signal.

`export` disables capture before opening a dialog, aggregates data, adds runtime versions and the actual lexer backend flag, and writes to a user-chosen JSON file. It does not save source, document paths or diagnostic messages. `shutdown` stops timer work on application exit. Avoid changing display themes or existing diagnostics while measuring baseline behavior.

### Alternatives and limits

A full sampling profiler can reveal native call stacks and is useful if these scopes do not explain the pause. This targeted collector is easier to install and avoids a new dependency, but it cannot measure Windows input latency, Chromium rendering completion, server response time, or work inside uninstrumented functions. Capture itself has overhead. Compare repeated short trials, including capture disabled.

## Step-by-step implementation

Apply every step once to the pinned baseline. If a BEFORE block differs locally, reconcile it before pasting. Import and decorator edits preserve method bodies. No function is removed and no syntax color changes.

**Inventory:** create `code_intelligence/performance.py`, `code_intelligence/performance_ui.py`, `tests/test_performance_monitor.py`; modify `main.py`, `python_editor/custompythonlexer.py`, `code_intelligence/folding_controller.py`, `ruff_implementation/ruff_lsp_controller.py`, `ruff_implementation/ruff_diagnostics_view.py`, `git_implementation/git_service.py`, and `python_editor/git_integration.py`. Keep pyproject.toml, themes, lexer_fast.pyx, indicator IDs, and existing diagnostics semantics unchanged. Package discovery already includes code_intelligence.

### IMPLEMENTATION STEP 34.01 — Create `code_intelligence/performance.py`

**Operation:** CREATE. **File:** `code_intelligence/performance.py`. **Where:** new file in `code_intelligence/`; create the directory only if absent.

**Why:** Collect bounded opt-in measurements.

**BEFORE:** This file is absent from the inspected repository. Compare first if it already exists locally.

**Code to ADD / AFTER — entire new file:**

```python
"""Opt-in bounded timings; never retain editor objects or source text."""
from collections import deque
from contextlib import contextmanager
from functools import wraps
from math import ceil, isfinite
from threading import Lock
from time import perf_counter


class PerformanceMonitor:
    """Collect recent operation durations across GUI and worker threads.

    Samples are (fixed operation name, milliseconds, failed) tuples. A global
    capacity bounds memory. This is an inclusive wall-clock profiler: nested
    method durations overlap and worker durations are not GUI blocking time.
    """

    def __init__(self, capacity=4000):
        """Initialize disabled; reject a nonpositive sample capacity."""
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._samples = deque(maxlen=capacity)
        self._capacity = capacity
        self._lock = Lock()
        self._enabled = False
        self._generation = 0
        self._dropped = 0

    @property
    def enabled(self):
        """Expose the capture flag without acquiring a lock on the disabled path."""
        return self._enabled

    def set_enabled(self, enabled):
        """Start/stop capture and invalidate measurements crossing that boundary."""
        with self._lock:
            self._enabled = bool(enabled)
            self._generation += 1

    def clear(self):
        """Remove retained samples and reject measurements started before clearing."""
        with self._lock:
            self._samples.clear()
            self._dropped = 0
            self._generation += 1

    def record(self, name, milliseconds, failed=False, generation=None):
        """Store a finite duration only for an active, current capture.

        Args:
            name: Fixed operation label; never pass source, paths or diagnostics.
            milliseconds: Nonnegative elapsed wall time.
            failed: Whether the timed function raised an exception.
            generation: Optional capture identity from measure().
        """
        if not isfinite(milliseconds) or milliseconds < 0:
            return
        with self._lock:
            if not self._enabled:
                return
            if generation is not None and generation != self._generation:
                return
            if len(self._samples) == self._capacity:
                self._dropped += 1
            self._samples.append((name, float(milliseconds), bool(failed)))

    @contextmanager
    def measure(self, name):
        """Measure a scope, preserve its exceptions, and avoid clocks when disabled."""
        if not self._enabled:
            yield
            return
        generation = self._generation
        started = perf_counter()
        failed = True
        try:
            yield
            failed = False
        finally:
            self.record(name, (perf_counter() - started) * 1000, failed, generation)

    def snapshot(self):
        """Return JSON-ready aggregates computed outside the collection lock.

        Counts and percentiles describe the retained window, not lifetime totals.
        p95 uses the nearest-rank definition; do not add nested operation totals.
        """
        with self._lock:
            samples = list(self._samples)
            dropped = self._dropped
        grouped = {}
        for name, duration, failed in samples:
            grouped.setdefault(name, []).append((duration, failed))
        operations = []
        for name, values in sorted(grouped.items()):
            durations = sorted(value[0] for value in values)
            count = len(durations)
            operations.append({
                "name": name, "count": count,
                "mean_ms": sum(durations) / count,
                "p95_ms": durations[max(0, ceil(count * 0.95) - 1)],
                "max_ms": durations[-1],
                "failures": sum(value[1] for value in values),
            })
        return {"capacity": self._capacity, "retained": len(samples),
                "overwritten": dropped, "operations": operations}


PERFORMANCE = PerformanceMonitor()


def timed(name):
    """Decorate a synchronous function without changing its result or exceptions.

    This wrapper measures the function's actual execution. Decorating a scheduler
    does not measure later asynchronous work; instrument the worker separately.
    """
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            if not PERFORMANCE.enabled:
                return function(*args, **kwargs)
            with PERFORMANCE.measure(name):
                return function(*args, **kwargs)
        return wrapped
    return decorate
```

**Explanation:** deque(maxlen=capacity) evicts old samples automatically; overwritten counts those evictions. The lock protects worker/GUI updates, but aggregation happens on a copy after releasing it. Each capture boundary increments a generation so a task that spans Clear or Disable/Enable cannot pollute the next sample window. The context manager records in finally and never swallows exceptions. timed uses wraps to retain function metadata and skips the clock entirely when disabled. It still adds one Python call layer, so compare capture-on and capture-off runs.

**Verify:** `python -m py_compile code_intelligence/performance.py` checks syntax. Runtime checks appear after integration.

### IMPLEMENTATION STEP 34.02 — Create `code_intelligence/performance_ui.py`

**Operation:** CREATE. **File:** `code_intelligence/performance_ui.py`. **Where:** new file in `code_intelligence/`; create the directory only if absent.

**Why:** Provide controls and GUI-loop measurements.

**BEFORE:** This file is absent from the inspected repository. Compare first if it already exists locally.

**Code to ADD / AFTER — entire new file:**

```python
"""Window-owned capture controls and an event-loop lateness probe."""
import json
import platform
from pathlib import Path
from time import perf_counter

from PyQt5.QtCore import QObject, QTimer, QT_VERSION_STR, PYQT_VERSION_STR
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from code_intelligence.performance import PERFORMANCE


class PerformanceTools(QObject):
    """Expose opt-in capture without logging or rebuilding tables while typing.

    Construct once after the window UI exists and before command discovery.
    The timer is owned by this object; shutdown on application quit stops it.
    """

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self._last_tick = None
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._tick)
        menu = window.menuBar().addMenu("Performance")
        self.capture_action = menu.addAction("Capture Timings")
        self.capture_action.setObjectName("performance.capture")
        self.capture_action.setCheckable(True)
        self.capture_action.toggled.connect(self.set_enabled)
        clear = menu.addAction("Clear Timings")
        clear.setObjectName("performance.clear")
        clear.triggered.connect(self.clear)
        export = menu.addAction("Export Timings")
        export.setObjectName("performance.export")
        export.triggered.connect(self.export)
        from PyQt5.QtWidgets import QApplication
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def set_enabled(self, enabled):
        """Toggle both collection and probing; do not persist capture across runs."""
        PERFORMANCE.set_enabled(enabled)
        self._last_tick = perf_counter() if enabled else None
        if enabled:
            self.timer.start()
        else:
            self.timer.stop()

    def clear(self):
        """Begin a fresh sample window without attributing the previous interval."""
        PERFORMANCE.clear()
        self._last_tick = perf_counter() if PERFORMANCE.enabled else None

    def _tick(self):
        """Record excess time beyond the nominal 50 ms GUI timer interval.

        This is an event-loop lateness proxy, not keystroke-to-pixel latency.
        OS scheduling, sleep and modal interaction can also cause long samples.
        """
        now = perf_counter()
        if self._last_tick is not None:
            PERFORMANCE.record("gui.timer_lateness",
                               max(0.0, (now - self._last_tick) * 1000 - 50))
        self._last_tick = now

    def export(self):
        """Stop capture before dialogs and write timing aggregates to a chosen file.

        The report contains runtime versions and lexer backend information, never
        document text or file paths. An export failure leaves in-memory data intact.
        """
        self.capture_action.setChecked(False)
        from python_editor import custompythonlexer
        report = PERFORMANCE.snapshot()
        report["runtime"] = {
            "python": platform.python_version(),
            "qt": QT_VERSION_STR, "pyqt": PYQT_VERSION_STR,
            "cython_lexer_loaded": bool(custompythonlexer._HAS_CYTHON),
        }
        path, _ = QFileDialog.getSaveFileName(
            self.window, "Export performance timings", "editor-timings.json",
            "JSON files (*.json)")
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(report, indent=2), encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(self.window, "Performance export failed", str(error))
            return
        self.window.statusBar().showMessage("Performance report exported", 4000)

    def shutdown(self):
        """Stop the owned timer and invalidate unfinished timing measurements."""
        self.timer.stop()
        PERFORMANCE.set_enabled(False)
        self._last_tick = None
```

**Explanation:** QObject parenting owns the timer. Capture creates no live table and writes no per-keystroke log. A 50 ms timer records excess delay, not true key-to-paint latency. Export unchecks Capture first so dialog time is excluded. The report states whether this process loaded the Cython entry point; that is more informative than merely finding a compiled file on disk. This module imports the lexer only inside export, avoiding an import cycle during startup.

**Verify:** `python -m py_compile code_intelligence/performance_ui.py` checks syntax. Runtime checks appear after integration.

### IMPLEMENTATION STEP 34.03 — Create `tests/test_performance_monitor.py`

**Operation:** CREATE. **File:** `tests/test_performance_monitor.py`. **Where:** new file in `tests/`; create the directory only if absent.

**Why:** Verify bounded storage, exceptions and capture boundaries.

**BEFORE:** This file is absent from the inspected repository. Compare first if it already exists locally.

**Code to ADD / AFTER — entire new file:**

```python
"""Run with python -m unittest discover -s tests -p test_performance_monitor.py."""
import unittest
from code_intelligence.performance import PerformanceMonitor, PERFORMANCE, timed


class MonitorTests(unittest.TestCase):
    def test_disabled_capture_is_empty(self):
        monitor = PerformanceMonitor()
        with monitor.measure("noop"):
            result = 2 + 2
        self.assertEqual(result, 4)
        self.assertEqual(monitor.snapshot()["retained"], 0)

    def test_capacity_and_percentile(self):
        monitor = PerformanceMonitor(3)
        monitor.set_enabled(True)
        for value in (1, 2, 3, 4):
            monitor.record("work", value)
        report = monitor.snapshot()
        self.assertEqual(report["overwritten"], 1)
        self.assertEqual(report["operations"][0]["mean_ms"], 3)
        self.assertEqual(report["operations"][0]["p95_ms"], 4)

    def test_clear_rejects_inflight_measurement(self):
        monitor = PerformanceMonitor()
        monitor.set_enabled(True)
        with monitor.measure("old"):
            monitor.clear()
        self.assertEqual(monitor.snapshot()["retained"], 0)

    def test_exception_is_recorded_and_propagated(self):
        monitor = PerformanceMonitor()
        monitor.set_enabled(True)
        with self.assertRaisesRegex(ValueError, "original"):
            with monitor.measure("failure"):
                raise ValueError("original")
        self.assertEqual(monitor.snapshot()["operations"][0]["failures"], 1)

    def test_toggle_rejects_cross_capture_measurement(self):
        monitor = PerformanceMonitor()
        monitor.set_enabled(True)
        with monitor.measure("old"):
            monitor.set_enabled(False)
            monitor.set_enabled(True)
        self.assertEqual(monitor.snapshot()["retained"], 0)

    def test_decorator_preserves_return_and_name(self):
        @timed("test.add")
        def add(left, right):
            return left + right
        PERFORMANCE.clear()
        PERFORMANCE.set_enabled(True)
        try:
            self.assertEqual(add(2, 3), 5)
            self.assertEqual(add.__name__, "add")
            self.assertEqual(PERFORMANCE.snapshot()["retained"], 1)
        finally:
            PERFORMANCE.set_enabled(False)
            PERFORMANCE.clear()


if __name__ == "__main__":
    unittest.main()
```

**Explanation:** Tests use controlled durations for percentile expectations rather than unstable time thresholds. They require only unittest, not PyQt or pytest. The six tests check behavior, including rejecting work that started before Clear or a capture transition.

**Verify:** `python -m py_compile tests/test_performance_monitor.py` checks syntax. Runtime checks appear after integration.

### IMPLEMENTATION STEP 34.04 — Import the timing decorator

**Operation:** REPLACE. **File:** `main.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.Qsci import *
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import *
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import *
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.05 — Measure `gui.dirty`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `_on_editor_text_changed`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
            self.cat.add_xp(1)

    def _on_editor_text_changed(self, editor):
        """Mark the specific editor that emitted textChanged as dirty."""
```

**Code to REPLACE WITH — complete edit:**

```python
            self.cat.add_xp(1)

    @timed("gui.dirty")
    def _on_editor_text_changed(self, editor):
        """Mark the specific editor that emitted textChanged as dirty."""
```

**AFTER — literal combined context:**

```python
            self.cat.add_xp(1)

    @timed("gui.dirty")
    def _on_editor_text_changed(self, editor):
        """Mark the specific editor that emitted textChanged as dirty."""
```

**Explanation:** The decorator times the existing _on_editor_text_changed method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.06 — Measure `gui.breadcrumbs`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `_refresh_breadcrumbs`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
            self._breadcrumb_timer.start()

    def _refresh_breadcrumbs(self):
        """Use cached scope ranges on cursor moves; never parse every caret step."""
```

**Code to REPLACE WITH — complete edit:**

```python
            self._breadcrumb_timer.start()

    @timed("gui.breadcrumbs")
    def _refresh_breadcrumbs(self):
        """Use cached scope ranges on cursor moves; never parse every caret step."""
```

**AFTER — literal combined context:**

```python
            self._breadcrumb_timer.start()

    @timed("gui.breadcrumbs")
    def _refresh_breadcrumbs(self):
        """Use cached scope ranges on cursor moves; never parse every caret step."""
```

**Explanation:** The decorator times the existing _refresh_breadcrumbs method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.07 — Measure `gui.outline`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `_update_outline`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        QTimer.singleShot(5_000, lambda: self.cat.set_state("box_idle", 120_000))

    def _update_outline(self):
        editor = self.current_editor()
```

**Code to REPLACE WITH — complete edit:**

```python
        QTimer.singleShot(5_000, lambda: self.cat.set_state("box_idle", 120_000))

    @timed("gui.outline")
    def _update_outline(self):
        editor = self.current_editor()
```

**AFTER — literal combined context:**

```python
        QTimer.singleShot(5_000, lambda: self.cat.set_state("box_idle", 120_000))

    @timed("gui.outline")
    def _update_outline(self):
        editor = self.current_editor()
```

**Explanation:** The decorator times the existing _update_outline method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.08 — Measure `gui.markdown_render`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `render_preview`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        )

    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
```

**Code to REPLACE WITH — complete edit:**

```python
        )

    @timed("gui.markdown_render")
    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
```

**AFTER — literal combined context:**

```python
        )

    @timed("gui.markdown_render")
    def render_preview(self):
        """Render only sanitized Markdown into the already loaded shell."""
```

**Explanation:** The decorator times the existing render_preview method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.09 — Measure `gui.preview_scroll`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `sync_scroll`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)

    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
```

**Code to REPLACE WITH — complete edit:**

```python
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)

    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
```

**AFTER — literal combined context:**

```python
            self.statusBar().showMessage("Markdown preview failed to load.", 4000)

    @timed("gui.preview_scroll")
    def sync_scroll(self, editor):
        if not self._preview_ready or editor is not self.current_editor():
```

**Explanation:** The decorator times the existing sync_scroll method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.10 — Measure `gui.status`

**Operation:** REPLACE. **File:** `main.py`. **Where:** method `_refresh_document_status`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self.settings.setValue('layout_density', value)
        
    def _refresh_document_status(self):
        """Read only metadata and the selection, not the entire document."""
```

**Code to REPLACE WITH — complete edit:**

```python
        self.settings.setValue('layout_density', value)
        
    @timed("gui.status")
    def _refresh_document_status(self):
        """Read only metadata and the selection, not the entire document."""
```

**AFTER — literal combined context:**

```python
        self.settings.setValue('layout_density', value)
        
    @timed("gui.status")
    def _refresh_document_status(self):
        """Read only metadata and the selection, not the entire document."""
```

**Explanation:** The decorator times the existing _refresh_document_status method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.11 — Import the timing decorator

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.Qsci import QsciLexerCustom
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import QsciLexerCustom
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import QsciLexerCustom
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile python_editor/custompythonlexer.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.12 — Measure `lexer.total`

**Operation:** REPLACE. **File:** `python_editor/custompythonlexer.py`. **Where:** method `styleText`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self._prev_state = 0

    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
```

**Code to REPLACE WITH — complete edit:**

```python
        self._prev_state = 0

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
```

**AFTER — literal combined context:**

```python
        self._prev_state = 0

    @timed("lexer.total")
    def styleText(self, start: int, end: int) -> None:
        full_text = self.editor.text()
```

**Explanation:** The decorator times the existing styleText method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile python_editor/custompythonlexer.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.13 — Import the timing decorator

**Operation:** REPLACE. **File:** `code_intelligence/folding_controller.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.Qsci import QsciScintilla
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import QsciScintilla
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.Qsci import QsciScintilla
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile code_intelligence/folding_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.14 — Measure `gui.folding`

**Operation:** REPLACE. **File:** `code_intelligence/folding_controller.py`. **Where:** method `recalculate`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self._timer.start()
        
    def recalculate(self) -> None:
        """Compute and publish fold metadata when document text changed."""
```

**Code to REPLACE WITH — complete edit:**

```python
        self._timer.start()
        
    @timed("gui.folding")
    def recalculate(self) -> None:
        """Compute and publish fold metadata when document text changed."""
```

**AFTER — literal combined context:**

```python
        self._timer.start()
        
    @timed("gui.folding")
    def recalculate(self) -> None:
        """Compute and publish fold metadata when document text changed."""
```

**Explanation:** The decorator times the existing recalculate method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile code_intelligence/folding_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.15 — Import the timing decorator

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.QtCore import QObject, QPoint, QTimer, pyqtSignal
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QObject, QPoint, QTimer, pyqtSignal
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QObject, QPoint, QTimer, pyqtSignal
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.16 — Measure `gui.ruff_edit`

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** method `_on_text_changed`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    def _on_text_changed(self):
        """Advance document version and schedule one debounced didChange."""
```

**Code to REPLACE WITH — complete edit:**

```python
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    @timed("gui.ruff_edit")
    def _on_text_changed(self):
        """Advance document version and schedule one debounced didChange."""
```

**AFTER — literal combined context:**

```python
        self.client.change_document(self.uri, self.editor.text(), self.document_version)
    
    @timed("gui.ruff_edit")
    def _on_text_changed(self):
        """Advance document version and schedule one debounced didChange."""
```

**Explanation:** The decorator times the existing _on_text_changed method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.17 — Measure `gui.ruff_send`

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** method `_send_change`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
            self.change_timer.start()

    def _send_change(self):
        """Transmit the current complete QScintilla text buffer to Ruff."""
```

**Code to REPLACE WITH — complete edit:**

```python
            self.change_timer.start()

    @timed("gui.ruff_send")
    def _send_change(self):
        """Transmit the current complete QScintilla text buffer to Ruff."""
```

**AFTER — literal combined context:**

```python
            self.change_timer.start()

    @timed("gui.ruff_send")
    def _send_change(self):
        """Transmit the current complete QScintilla text buffer to Ruff."""
```

**Explanation:** The decorator times the existing _send_change method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.18 — Measure `gui.ruff_publish`

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_lsp_controller.py`. **Where:** method `_on_diagnostics_published`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        return min(column, len(value))

    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Render only current diagnostics belonging to this document."""
```

**Code to REPLACE WITH — complete edit:**

```python
        return min(column, len(value))

    @timed("gui.ruff_publish")
    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Render only current diagnostics belonging to this document."""
```

**AFTER — literal combined context:**

```python
        return min(column, len(value))

    @timed("gui.ruff_publish")
    def _on_diagnostics_published(self, uri: str, raw_diagnostics, version):
        """Render only current diagnostics belonging to this document."""
```

**Explanation:** The decorator times the existing _on_diagnostics_published method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile ruff_implementation/ruff_lsp_controller.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.19 — Import the timing decorator

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_diagnostics_view.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.QtGui import QColor
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.QtGui import QColor
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.QtGui import QColor
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile ruff_implementation/ruff_diagnostics_view.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.20 — Measure `gui.ruff_paint`

**Operation:** REPLACE. **File:** `ruff_implementation/ruff_diagnostics_view.py`. **Where:** method `render`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self.by_line = {}
    
    def render(self, diagnostics: list[RuffDiagnostic]):
        """Paint exact source ranges and cache diagnostics for hover/context menus."""
```

**Code to REPLACE WITH — complete edit:**

```python
        self.by_line = {}
    
    @timed("gui.ruff_paint")
    def render(self, diagnostics: list[RuffDiagnostic]):
        """Paint exact source ranges and cache diagnostics for hover/context menus."""
```

**AFTER — literal combined context:**

```python
        self.by_line = {}
    
    @timed("gui.ruff_paint")
    def render(self, diagnostics: list[RuffDiagnostic]):
        """Paint exact source ranges and cache diagnostics for hover/context menus."""
```

**Explanation:** The decorator times the existing render method without modifying its body. The label is fixed and contains no document text. This measurement is inclusive; nested instrumented calls overlap. Do not add their totals together.

**Verify:** `python -m py_compile ruff_implementation/ruff_diagnostics_view.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.21 — Import the timing decorator

**Operation:** REPLACE. **File:** `git_implementation/git_service.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.QtCore import QObject, QThread, pyqtSignal
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QObject, QThread, pyqtSignal
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QObject, QThread, pyqtSignal
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile git_implementation/git_service.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.22 — Measure `worker.git_history`

**Operation:** REPLACE. **File:** `git_implementation/git_service.py`. **Where:** method `run`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        self.limit = max(1, min(int(limit), 5000))

    def run(self) -> None:
        """Resolve repository root, identity, and bounded commit history."""
```

**Code to REPLACE WITH — complete edit:**

```python
        self.limit = max(1, min(int(limit), 5000))

    @timed("worker.git_history")
    def run(self) -> None:
        """Resolve repository root, identity, and bounded commit history."""
```

**AFTER — literal combined context:**

```python
        self.limit = max(1, min(int(limit), 5000))

    @timed("worker.git_history")
    def run(self) -> None:
        """Resolve repository root, identity, and bounded commit history."""
```

**Explanation:** The decorator times the existing run method without modifying its body. The label is fixed and contains no document text. This runs in a worker: elapsed time includes subprocess waits and is not direct GUI blocking time.

**Verify:** `python -m py_compile git_implementation/git_service.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.23 — Import the timing decorator

**Operation:** REPLACE. **File:** `python_editor/git_integration.py`. **Where:** module imports, immediately before the shown Qt import.

**BEFORE — exact original context:**

```python
from PyQt5.QtCore import QThread, pyqtSignal
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QThread, pyqtSignal
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed

from PyQt5.QtCore import QThread, pyqtSignal
```

**Explanation:** The collector has no Qt import, so it is safe to import from lexers and workers. Keep all future imports at the beginning of their module.

**Verify:** `python -m py_compile python_editor/git_integration.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.24 — Measure `worker.git_status`

**Operation:** REPLACE. **File:** `python_editor/git_integration.py`. **Where:** method `run`, immediately above its existing def line.

**BEFORE — exact original context:**

```python
        return result.stdout
    
    def run(self):
        if self._shutting_down:
```

**Code to REPLACE WITH — complete edit:**

```python
        return result.stdout
    
    @timed("worker.git_status")
    def run(self):
        if self._shutting_down:
```

**AFTER — literal combined context:**

```python
        return result.stdout
    
    @timed("worker.git_status")
    def run(self):
        if self._shutting_down:
```

**Explanation:** The decorator times the existing run method without modifying its body. The label is fixed and contains no document text. This runs in a worker: elapsed time includes subprocess waits and is not direct GUI blocking time.

**Verify:** `python -m py_compile python_editor/git_integration.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.25 — Import the performance controls

**Operation:** REPLACE. **File:** `main.py`. **Where:** module imports.

**BEFORE — exact original context:**

```python
from code_intelligence.performance import timed
```

**Code to REPLACE WITH — complete edit:**

```python
from code_intelligence.performance import timed
from code_intelligence.performance_ui import PerformanceTools
```

**AFTER — literal combined context:**

```python
from code_intelligence.performance import timed
from code_intelligence.performance_ui import PerformanceTools
```

**Explanation:** Definitions now exist in the new modules. No extra dependency is needed.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

### IMPLEMENTATION STEP 34.26 — Install capture controls once

**Operation:** REPLACE. **File:** `main.py`. **Where:** MainWindow.__init__, after init_ui and before existing installers.

**BEFORE — exact original context:**

```python
        self.init_ui()
        self._install_minimap()
```

**Code to REPLACE WITH — complete edit:**

```python
        self.init_ui()
        self.performance_tools = PerformanceTools(self)
        self._install_minimap()
```

**AFTER — literal combined context:**

```python
        self.init_ui()
        self.performance_tools = PerformanceTools(self)
        self._install_minimap()
```

**Explanation:** The menu bar and status bar already exist. Command-palette discovery occurs later and therefore sees these actions. No capture starts automatically.

**Verify:** `python -m py_compile main.py`. Complete the wiring before launching the application.

## Expected behavior and debugging

Run from the repository root with the existing virtual environment active:

```powershell
python -m unittest discover -s tests -p test_performance_monitor.py
python -m compileall -q main.py code_intelligence python_editor ruff_implementation git_implementation
python main.py
```

In the application, choose Performance → Clear Timings, then Capture Timings. Open main.py before the measured typing trial so file-open cost does not dominate it. Type for 20 seconds near the beginning, middle and end in separate trials. Use the same approximate text and pace. Export each report before changing conditions. Undo disposable edits and do not save unintended changes to the repository file.

Repeat with minimap disabled, then with Power Mode disabled, changing one condition at a time. Compare to a small Python file. Run one trial with capture disabled to assess instrumentation overhead. Treat typing in an incomplete statement as expected and verify errors do not interrupt input. Do not disable syntax highlighting or diagnostics permanently to produce a misleading improvement.

| Report label | Interpretation |
| --- | --- |
| lexer.total | Whole styleText duration, including snapshot, conversions, scanner and style application |
| gui.folding | Full model/hash/application work on the GUI thread |
| gui.outline / gui.breadcrumbs | UI parsing/navigation work; check counts as well as duration |
| gui.ruff_edit | Immediate per-edit work, not asynchronous server analysis |
| gui.ruff_send | Snapshot/serialization/send initiation, not response latency |
| gui.ruff_publish / gui.ruff_paint | Result processing and drawing initiation; inclusive scopes overlap |
| gui.preview_scroll | Cost of enqueueing preview JavaScript, not browser execution |
| worker.git_history / worker.git_status | Worker elapsed times; never add these to GUI time |
| gui.timer_lateness | Event-loop delay proxy; not keystroke-to-render latency |

Sort by max and p95 as well as mean. A small count of long callbacks can cause stutters even when the mean looks low. A high call count can make many tiny callbacks matter. Do not sum nested scopes. If the retained count equals capacity and overwritten is large, shorten the trial or compare equivalent windows. If the report is empty, verify Capture was checked before typing. If lexer.total is absent but typing was recorded elsewhere, verify the decorator landed on PyCustomLexer.styleText, not another class's method.

### Verification completed here

Six pure-Python tests passed. Every source anchor was replayed exactly once against the pinned source and all resulting Python files parsed successfully. The isolated fallback benchmark above ran. PyQt5, Cython compilation, the complete application, Windows GUI behavior and live LSP/Git integration were **not executed**. The menu, timer and decorated Qt virtual method require the local acceptance trial. No benchmark speedup is claimed.

## Practice exercises

### Beginner — distinguish worker duration from UI blocking

Predict whether a 500 ms Git worker sample proves a 500 ms freeze. Constraint: use only the meaning of the report; do not disable Git. Success: explain why thread placement matters.

<details><summary>Hint</summary>

Compare the worker label with gui.timer_lateness and GUI callbacks.

</details>
<details><summary>Solution</summary>

It does not prove a freeze. The worker can wait while the GUI remains responsive. A publication callback, contention or other GUI work would need separate evidence.

</details>

### Intermediate — capture boundary correctness

Explain why clearing a report must reject a measurement that began before Clear. Success: trace the generation field and name the passing regression test.

<details><summary>Hint</summary>

A worker can finish after the user clears the report.

</details>
<details><summary>Solution</summary>

measure captures the starting generation. Clear increments it; record rejects the old generation. `test_clear_rejects_inflight_measurement` demonstrates this without unstable timing assertions.

</details>

### Challenge — investigate a pause without changing several features at once

Design a three-trial comparison for main.py with identical file contents and editing region. Constraint: vary only minimap visibility, keep capture duration consistent. Success: identify evidence that would support or weaken minimap involvement.

<details><summary>Hint</summary>

Use enabled → disabled → enabled trials to detect unrelated drift.

</details>
<details><summary>Solution</summary>

Capture A enabled, B disabled, C enabled at the same region and pace. If GUI lateness decreases only in B and rises in C, investigate the map further; correlation alone is not proof. If lexer.total dominates consistently, investigate that path instead. A later dedicated minimap scope can isolate rendering cost.

</details>

## Knowledge check and checkpoint

Why can a debounce still freeze the GUI? Its callback still executes on the GUI thread. Why is mean insufficient? Occasional long callbacks cause stutters. Why is a compiled file's existence insufficient? The current process may not import that module; the export records _HAS_CYTHON.

**Taught:** timing, bounded collection, source-backed hot paths and controlled comparisons. **Implemented:** proposed code supplied and replayed in a disposable validation tree, not applied to your repository. **Verified:** six monitor tests, exact anchors, syntax and isolated fallback measurements. **Learner practiced:** not confirmed. **Pending:** local GUI timing and the remaining rewrite topics.

**Next topic:** Topic 37, incremental syntax highlighting, retaining your current style IDs and theme palette. Its scanner checkpoints must include all lexical context; caching only the existing packed flags would be an unsafe shortcut for multi-line signatures, strings and f-strings.

## References

- [Pinned source](https://github.com/ConfidentCupcake/MyCodeEditor/tree/9e709f8f274d6d53a143c83161f7802740f99813)
- [Python perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter)
- [Python deque](https://docs.python.org/3/library/collections.html#collections.deque)
- [Qt QTimer accuracy](https://doc.qt.io/qt-5/qtimer.html#accuracy-and-timer-resolution)
