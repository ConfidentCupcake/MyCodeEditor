"""Build this repository as a Windows GUI application using the current Python.

Double-click build_exe.cmd. It prefers the project's existing .venv.
No application source is rewritten. Build dependencies are installed into the
selected interpreter unless --skip-install is supplied. PyInstaller must run
on Windows to produce the Windows executable.
"""
from __future__ import annotations

import argparse
import importlib.machinery
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(arguments: list[str], cwd: Path = ROOT) -> None:
    """Run one direct argument vector and propagate failure; never use a shell."""
    print('\n> ' + subprocess.list2cmdline(arguments), flush=True)
    subprocess.run(arguments, cwd=cwd, check=True)


def lexer_paths() -> list[str]:
    """Return both locations used by existing top-level lexer_fast imports."""
    return [str(ROOT), str(ROOT / 'python_editor')]


def has_native_lexer() -> bool:
    """Check that a matching extension exists and its required API imports.

    A .pyd built by another Python minor version/architecture is not sufficient.
    Probe in a child so native import failures cannot corrupt this build process.
    """
    spec = importlib.machinery.PathFinder.find_spec('lexer_fast', lexer_paths())
    if spec is None or not isinstance(spec.loader, importlib.machinery.ExtensionFileLoader):
        return False
    code = ('import sys; sys.path[:0] = ' + repr(lexer_paths()) + '; '
            'import lexer_fast as f; '
            'assert callable(f.style_chunk) and callable(f.compute_state_before); '
            'assert getattr(f, "CHECKPOINT_API_VERSION", 0) == 1; '
            'print("Native lexer:", f.__file__)')
    return subprocess.run([sys.executable, '-c', code], cwd=ROOT).returncode == 0


def pyinstaller_arguments(icon: Path, native: bool, console: bool) -> list[str]:
    """Assemble a one-folder build matching the project's actual resource paths.

    The active asset_path() is exported by markdowneditor_assets/__init__.py
    and uses importlib.resources.files("markdowneditor_assets"). Resources must
    therefore stay inside that package in the bundle. The legacy paths.py
    helper is not the resolver imported by MainWindow or the icon provider.
    Qt/WebEngine collection is left to PyInstaller's maintained Qt hooks.
    """
    work = ROOT / 'build' / 'mycodeeditor_exe'
    work.mkdir(parents=True, exist_ok=True)
    arguments = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                 '--onedir', '--console' if console else '--windowed',
                 '--name', 'MyCodeEditor', '--noupx', '--icon', str(icon),
                 '--distpath', str(ROOT / 'dist'), '--workpath', str(work / 'work'),
                 '--specpath', str(work)]
    for path in lexer_paths():
        arguments += ['--paths', path]
    for name in ('css', 'icons', 'themes'):
        destination = f'markdowneditor_assets/{name}'
        arguments += ['--add-data', f'{ROOT / "markdowneditor_assets" / name}:{destination}']
    # Dynamic Markdown extensions use installed entry-point metadata.
    arguments += ['--collect-submodules', 'markdown.extensions', '--copy-metadata', 'Markdown']
    # Jedi executes a helper Python source file in the external interpreter.
    # collect-all includes package data AND source files needed by that helper.
    for package in ('jedi', 'parso', 'winpty'):
        arguments += ['--collect-all', package]
    arguments += ['--collect-data', 'spellchecker', '--copy-metadata', 'pyspellchecker',
                  '--collect-submodules', 'pygments', '--copy-metadata', 'Pygments',
                  '--copy-metadata', 'my-code-editor']
    if native:
        arguments += ['--hidden-import', 'lexer_fast']
    else:
        arguments += ['--exclude-module', 'lexer_fast']
    arguments.append(str(ROOT / 'packaging_windows' / 'windows_launcher.py'))
    return arguments



def validate_bundle(bundle: Path, native: bool) -> None:
    """Reject missing package assets before reporting a successful build.

    Mirror the source resource tree inside _internal/markdowneditor_assets.
    This catches the exact startup failure caused by missing icons/folder.svg,
    plus missing styles, themes and nested cat sprite files. Read-only checks
    never repair a build silently or substitute source-tree files at runtime.
    """
    internal = bundle / '_internal'
    package = internal / 'markdowneditor_assets'
    expected = [bundle / 'MyCodeEditor.exe', package / 'icons' / 'folder.svg',
                package / 'icons' / 'app-icon-256.png',
                package / 'css' / 'style.qss', package / 'themes' / 'theme.json']
    source = ROOT / 'markdowneditor_assets'
    for name in ('css', 'icons', 'themes'):
        for original in (source / name).rglob('*'):
            if (original.is_file() and '__pycache__' not in original.parts
                    and original.suffix not in ('.pyc', '.pyo')):
                expected.append(package / original.relative_to(source))
    missing = list(dict.fromkeys(str(path.relative_to(bundle)) for path in expected if not path.is_file()))
    if missing:
        raise RuntimeError('Build is missing required package assets:\n' + '\n'.join(missing[:20])
                           + ('\n(more missing files omitted)' if len(missing) > 20 else ''))
    if native and not list(internal.glob('lexer_fast*.pyd')):
        raise RuntimeError('The compiled lexer was not included in the bundle.')


def main() -> int:
    """Validate inputs, preserve the lexer backend, build, and check the output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-install', action='store_true', help='Use already-installed build/runtime dependencies.')
    parser.add_argument('--rebuild-lexer', action='store_true', help='Recompile lexer_fast even if it imports successfully.')
    parser.add_argument('--allow-python-lexer', action='store_true', help='Explicitly permit the slower Python fallback if compilation fails.')
    parser.add_argument('--console', action='store_true', help='Keep a console for debugging the executable.')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Build the Windows .exe on Windows; this script does not cross-compile.')
    if sys.version_info < (3, 11):
        parser.error('The project requires Python 3.11 or newer.')
    required = ['main.py', 'pyproject.toml', 'resources_rc.py',
                'python_editor/lexer_fast.pyx', 'python_editor/setup.py',
                'markdowneditor_assets/icons/app-icon-256.png',
                'packaging_windows/windows_launcher.py']
    missing = [name for name in required if not (ROOT / name).is_file()]
    if missing:
        parser.error('Extract the kit beside main.py. Missing: ' + ', '.join(missing))
    print('Build interpreter:', sys.executable, flush=True)
    if not args.skip_install:
        run([sys.executable, '-m', 'pip', 'install', 'PyInstaller>=6.16,<7',
             'Pillow>=10', 'Cython>=3.1,<4', 'setuptools>=75', 'wheel', 'Pygments>=2.18,<3'])
        run([sys.executable, '-m', 'pip', 'install', '-e', str(ROOT)])
    run([sys.executable, '-m', 'pip', 'check'])
    native = has_native_lexer()
    if args.rebuild_lexer or not native:
        try:
            run([sys.executable, 'setup.py', 'build_ext', '--inplace'], ROOT / 'python_editor')
            native = has_native_lexer()
        except subprocess.CalledProcessError:
            native = False
        if not native and not args.allow_python_lexer:
            raise RuntimeError('The native lexer could not be built. Install Visual Studio Build Tools '
                               'with Desktop development with C++, or explicitly use --allow-python-lexer.')
    if not native:
        print('WARNING: building with the explicitly allowed Python lexer fallback.', flush=True)
    # Verify lazy/dynamic imports before launching a long PyInstaller build.
    run([sys.executable, '-c', 'from PyQt5 import Qsci, QtWebEngineWidgets; '
         'from winpty import PtyProcess; from spellchecker import SpellChecker; '
         'SpellChecker(language=["en", "de"]); '
         'from importlib.metadata import version; '
         'print("Ruff:", version("ruff"), "Basedpyright:", version("basedpyright"))'])
    from PIL import Image
    icon = ROOT / 'build' / 'mycodeeditor_exe' / 'app.ico'
    icon.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(ROOT / 'markdowneditor_assets/icons/app-icon-256.png') as image:
        image.convert('RGBA').save(icon, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])
    run(pyinstaller_arguments(icon, native, args.console))
    bundle = ROOT / 'dist' / 'MyCodeEditor'
    executable = bundle / 'MyCodeEditor.exe'
    validate_bundle(bundle, native)
    # This is a local-machine convenience hint, never an embedded Python runtime.
    (bundle / 'python-interpreter.txt').write_text(sys.executable + '\n', encoding='utf-8')
    (bundle / 'build-info.json').write_text(json.dumps({
        'python': sys.version, 'native_lexer': native, 'layout': 'onedir',
        'asset_layout': 'markdowneditor_assets', 'build_kit_revision': '2026-11-27-asset-fix',
    }, indent=2), encoding='utf-8')
    print('\nBUILD COMPLETE\nDouble-click:\n' + str(executable), flush=True)
    print('Keep the whole MyCodeEditor folder, including _internal. You may create a desktop shortcut.')
    os.startfile(str(bundle))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'\nBUILD FAILED: {error}', file=sys.stderr)
        raise SystemExit(1)
