"""Windowed entry point for MyCodeEditor; keeps external Python separate.

The frozen executable runs the GUI. An ordinary Python installation/venv runs
user scripts, Ruff, Basedpyright and Jedi's helper process. Startup validates
that interpreter before constructing MainWindow, whose frozen branch searches
PATH. No sys.executable monkey-patching or application-source edits are used.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback


def prepare_logging() -> Path:
    """Provide stdout/stderr in a windowed build and rotate one startup log.

    PyInstaller's --windowed mode may set these streams to None. The current
    app prints diagnostics, so redirect missing streams before importing it.
    """
    folder = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'MyCodeEditor' / 'logs'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'startup.log'
    if path.exists() and path.stat().st_size > 2_000_000:
        path.replace(folder / 'startup.previous.log')
    if sys.stdout is None or sys.stderr is None:
        stream = path.open('a', encoding='utf-8', buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    return path


@contextmanager
def external_dll_search():
    """Temporarily restore Windows' normal DLL search for interpreter probes.

    This is used before background workers exist. Restore the bundled search
    path immediately afterward so Qt/WebEngine can load their bundled DLLs.
    """
    if os.name != 'nt' or not getattr(sys, 'frozen', False):
        yield
        return
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetDllDirectoryW.argtypes = [ctypes.c_ulong, ctypes.c_wchar_p]
    kernel.GetDllDirectoryW.restype = ctypes.c_ulong
    kernel.SetDllDirectoryW.argtypes = [ctypes.c_wchar_p]
    kernel.SetDllDirectoryW.restype = ctypes.c_int
    size = kernel.GetDllDirectoryW(0, None)
    buffer = ctypes.create_unicode_buffer(size + 1)
    kernel.GetDllDirectoryW(len(buffer), buffer)
    previous = buffer.value
    kernel.SetDllDirectoryW(None)
    try:
        yield
    finally:
        kernel.SetDllDirectoryW(previous or None)


def probe_python(candidate: str) -> dict | None:
    """Return interpreter identity after a bounded subprocess probe, or None.

    Reject the GUI executable itself and Windows Store aliases. Arguments are
    passed directly without a shell. Isolated mode prevents PYTHONPATH from
    changing the identity check; it still recognizes a selected virtualenv.
    """
    if not candidate:
        return None
    path = Path(candidate).expanduser()
    if (not path.is_file() or path.resolve() == Path(sys.executable).resolve()
            or 'windowsapps' in str(path).casefold()):
        return None
    code = ('import json,sys; print(json.dumps({"executable":sys.executable,'
            '"prefix":sys.prefix,"version":list(sys.version_info[:2])}))')
    try:
        with external_dll_search():
            result = subprocess.run([str(path), '-I', '-c', code], capture_output=True,
                                    text=True, encoding='utf-8', errors='replace',
                                    timeout=8, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        data = json.loads(result.stdout)
        if (result.returncode or not isinstance(data, dict)
                or tuple(data.get('version', [])) < (3, 11)):
            return None
        if not Path(data['executable']).is_file() or not Path(data['prefix']).is_dir():
            return None
        return data
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None


def choose_python(settings, dialog, message_box) -> dict | None:
    """Prefer saved/local build interpreters; prompt only when none validates."""
    bundle = Path(sys.executable).resolve().parent
    candidates = [settings.value('interpreter', '', type=str)]
    hint = bundle / 'python-interpreter.txt'
    try:
        candidates.append(hint.read_text(encoding='utf-8').strip())
    except OSError:
        pass
    candidates += [str(bundle / '.venv' / 'Scripts' / 'python.exe'),
                   shutil.which('python') or '', shutil.which('python3') or '']
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        identity = probe_python(candidate)
        if identity is not None:
            return identity
    while True:
        selected, _ = dialog.getOpenFileName(None, 'Choose the Python used by MyCodeEditor', '',
                                             'Python executable (python.exe);;All files (*)')
        if not selected:
            return None
        identity = probe_python(selected)
        if identity is not None:
            return identity
        message_box.warning(None, 'Python could not be started',
                            'Choose a working Python 3.11+ python.exe, such as .venv\\Scripts\\python.exe.')


def main() -> int:
    """Configure startup, launch the existing MainWindow and retain Qt ownership."""
    multiprocessing.freeze_support()
    log_path = prepare_logging()
    try:
        from PyQt5.QtCore import QSettings, Qt
        from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox
        # WebEngine is imported by main.py after application creation below.
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
        app = QApplication(sys.argv)
        app.setApplicationName('MyCodeEditor')
        app.setOrganizationName('CodeEditor')
        settings = QSettings('CodeEditor', 'CodeEditor')
        identity = choose_python(settings, QFileDialog, QMessageBox)
        if identity is None:
            return 0
        interpreter = identity['executable']
        settings.setValue('interpreter', interpreter)
        settings.sync()
        # MainWindow's frozen startup uses shutil.which('python') first.
        os.environ['PATH'] = str(Path(interpreter).parent) + os.pathsep + os.environ.get('PATH', '')
        # Jedi's public environment discovery recognizes this interpreter prefix.
        os.environ['VIRTUAL_ENV'] = identity['prefix']
        os.environ.pop('CONDA_PREFIX', None)
        print('External Python:', interpreter, flush=True)
        from main import MainWindow
        window = MainWindow()
        window.show()
        return app.exec()
    except Exception:
        traceback.print_exc()
        if os.name == 'nt':
            ctypes.windll.user32.MessageBoxW(None,
                f'MyCodeEditor could not start.\nSee:\n{log_path}', 'MyCodeEditor startup error', 0x10)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
