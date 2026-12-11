# MyCodeEditor — double-clickable Windows EXE build kit

**Corrected 27 November 2026:** package asset layout fixed. If you already built the previous kit and startup fails with missing `markdowneditor_assets/icons/folder.svg`, see `FIX_STARTUP_ASSETS.md`. You can repair that existing output without recompiling.

Prepared against [MyCodeEditor commit 3db6786f35abb522ddbf9fb461efcab2c1fc051a](https://github.com/ConfidentCupcake/MyCodeEditor/tree/3db6786f35abb522ddbf9fb461efcab2c1fc051a), inspected on 26 November 2026.

## Build it once

1. Extract the contents of this ZIP **directly into your MyCodeEditor repository**, beside `main.py` and `pyproject.toml`.
2. Close any previously built MyCodeEditor executable before rebuilding.
3. Double-click **`build_exe.cmd`** in File Explorer.
4. Wait for **BUILD COMPLETE**. The output folder opens automatically.
5. Double-click **`dist\MyCodeEditor\MyCodeEditor.exe`**.

You do not need to type a PowerShell command. The build itself displays a command window so you can see progress and errors; the finished application opens without that console window.

The extracted files are:

| File | Purpose |
|---|---|
| `build_exe.cmd` | Double-click entry point; prefers `.venv\Scripts\python.exe`, then `venv`, then installed Python |
| `repair_exe_assets.cmd` | Repairs the previous kit's asset layout in an existing build; no compilation |
| `FIX_STARTUP_ASSETS.md` | Startup failure explanation and repair instructions |
| `build_exe.py` | Installs build dependencies, verifies/rebuilds the native lexer, packages the app and checks the output |
| `packaging_windows\windows_launcher.py` | Starts the GUI with a validated external interpreter and usable logs |
| `BUILD_EXE_README.md` | These instructions |

Keep **the entire `dist\MyCodeEditor` folder**, including `_internal`. The EXE depends on the files beside it. For easy launching, right-click the EXE and create a desktop shortcut; on Windows 11 this may be under **Show more options → Send to → Desktop (create shortcut)**. Do not move just the EXE to the desktop.

## Requirements

Build on **Windows**, using the same working Python environment you use for this repository. Python 3.11 or newer is required by the project. A working `.venv` is preferred: the script installs build tools into the interpreter it selects and installs the project there in editable mode. It does not create or delete a virtual environment.

The first build requires internet access for missing packages. Build dependencies include PyInstaller, Pillow, Cython, setuptools, wheel and Pygments. Runtime dependencies come from your existing `pyproject.toml`, including PyQt5, WebEngine, QScintilla, Ruff, Basedpyright, pyspellchecker and the Windows terminal backend.

If the compiled lexer is missing or cannot import under this Python version, the script attempts to compile `python_editor/lexer_fast.pyx` using your existing `setup.py`. This requires **Visual Studio Build Tools with the Desktop development with C++ workload**. If your existing `.pyd` imports successfully and exposes the expected checkpoint API, it is reused.

After changing the `.pyx` source, explicitly rebuild the lexer. Importability alone does not prove that an existing binary contains your newest source changes.

## What is packaged

- The existing `main.py` and application modules, without rewriting them.
- PyQt5/QScintilla and Qt WebEngine support through PyInstaller's maintained hooks.
- Icons, cat graphics, QSS and themes inside **`_internal/markdowneditor_assets/`**, matching the active `asset_path()` exported by `markdowneditor_assets/__init__.py`.
- Your PNG application icon converted to a Windows ICO for the executable.
- The compatible native `lexer_fast` extension, when available.
- Dynamic Markdown extensions, distribution metadata and Pygments support.
- English and German spellchecker dictionary resources.
- Jedi/Parso package resources and Python helper sources.
- Windows terminal package resources through `winpty` collection.

The build uses **one-folder, windowed mode**. This provides a normal double-clickable EXE, avoids single-file extraction on every launch, and makes Qt/WebEngine packaging easier to inspect. It is not an installer or a completely single-file portable application.

## Why a normal Python interpreter is still used

PyInstaller bundles the runtime needed by the GUI. Your application also launches **external** Python processes for scripts, Ruff, Basedpyright and Jedi analysis. In a frozen application, `sys.executable` points to `MyCodeEditor.exe`; it cannot be used as if it were `python.exe`.

The included launcher validates a real interpreter before constructing MainWindow. It checks the saved interpreter, a local build hint, a neighboring `.venv`, and PATH; if none works, a file dialog asks you to choose `python.exe`. Canceling that dialog exits cleanly.

For your own machine, the build creates `python-interpreter.txt` beside the EXE with the build interpreter's path. Keep that virtual environment available. The launcher saves the validated choice in the same `CodeEditor/CodeEditor` settings store your application already uses, and prioritizes its directory on PATH for the application's frozen startup logic. It also sets the selected environment prefix before Jedi is imported.

Use **Run → Choose Interpreter...** to change the interpreter. For this initial packaging implementation, restart the EXE after changing it so Jedi's startup environment also follows the new selection. Ruff and Basedpyright must be installed in whichever interpreter you select; Git features still require an installed `git` executable. Using the same environment for building and external tools also reduces DLL-version mismatches.

This kit does not embed a separately runnable full Python installation, Git, or a standalone language-server runtime. If you later share the folder, remove your machine-specific `python-interpreter.txt`; the recipient must select their own prepared Python environment. The current request is a local EXE build, not a self-contained installer for other machines.

## Optional build switches

The ordinary double-click build needs none of these. If troubleshooting or rebuilding after lexer changes, run the relevant command in Command Prompt or PowerShell from the repository:

```powershell
.\build_exe.cmd --rebuild-lexer
```

Force a fresh native lexer build. Use this after editing `lexer_fast.pyx`.

```powershell
.\build_exe.cmd --console
```

Build with a visible application console for troubleshooting. Rebuild without the switch to hide the console again. Both variants use the same output folder; close the old EXE first.

```powershell
.\build_exe.cmd --skip-install
```

Skip dependency installation when the selected environment already contains all build and runtime dependencies. This is useful offline; it does not skip validation.

```powershell
.\build_exe.cmd --allow-python-lexer
```

Explicitly permit the Python lexer fallback if native compilation fails. The normal build stops on that failure rather than silently changing the backend. The fallback build excludes `lexer_fast` so its reported backend matches the actual packaged behavior. Given your previous performance issues, prefer a successful native build.

## Verify the finished application

Launch it from File Explorer with no PowerShell window open, then check:

1. Icons, theme, sidebar and cat graphics are visible.
2. A Python file highlights normally and accepts typing.
3. Markdown preview renders, including a fenced code block.
4. Ruff diagnostics and Basedpyright diagnostics appear with your selected interpreter.
5. English/German spelling checks run without missing-dictionary errors.
6. Completion, signature help and references work.
7. The integrated terminal opens and can accept input.
8. Close and reopen the EXE, including via its desktop shortcut.

The script verifies the EXE, all source resource files under the bundled `markdowneditor_assets` package, and native `.pyd` presence after packaging. Those checks cannot substitute for the Windows GUI smoke test above.

## Troubleshooting

**The build cannot find `main.py`:** the ZIP contents are one directory too deep. Move `build_exe.cmd`, `build_exe.py` and `packaging_windows` beside your existing `main.py`.

**The build fails compiling the lexer:** install the C++ build tools, use the interpreter matching your existing lexer, or deliberately choose the fallback option above.

**Access denied during packaging:** close the previous EXE and any process holding its output files, then retry. The script rebuilds the generated `dist\MyCodeEditor` output and uses `build\mycodeeditor_exe` for temporary files. It does not clean unrelated source folders.

**The EXE closes or cannot start:** inspect `%LOCALAPPDATA%\MyCodeEditor\logs\startup.log`. Missing stdout/stderr streams are redirected there in a windowed build. The launcher displays the log location for startup exceptions. Errors occurring before Python starts may instead be reported by the PyInstaller bootloader. A console build is useful for those cases.

**Ruff/Basedpyright are unavailable:** choose the same `.venv\Scripts\python.exe` used for a working source run, then restart the EXE. Packaging the GUI does not install tools into a different selected interpreter.

**You moved or deleted the old virtual environment:** select the new interpreter when prompted. `python-interpreter.txt` is a convenience hint, not a bundled executable. Existing valid saved settings take precedence over the hint.

**External processes report DLL-load errors:** verify with the same interpreter used to build the EXE. PyInstaller adjusts DLL lookup for bundled libraries; the launcher restores the normal lookup temporarily for startup probes, but it does not rewrite all application subprocess launch sites. A target environment using different Qt/native library versions may require per-launch DLL/environment isolation in those sites. Do not globally disable Qt's library lookup to hide the symptom.

## Validation performed here

Checked the repository's entry point, frozen asset resolver, interpreter selection, lexer import/build mechanism, spelling resources and external language-server launch paths. Validated both Python files' syntax, generated PyInstaller arguments (including paths with spaces and both lexer modes), successful real interpreter probing, missing/invalid/timed-out interpreter handling, and the Windows-only build guard.

For the asset correction, three regression tests reproduce the old layout failure, verify the corrected lookup using the actual package resolver, detect a missing nested sprite and check packaging destinations.

**A Windows build and Windows GUI execution were not performed in this Linux workspace.** The download is a build kit, not an already-built EXE or a claim of Windows runtime certification.

## References

- [PyInstaller command options](https://pyinstaller.org/en/stable/usage.html)
- [One-folder builds and platform-specific output](https://pyinstaller.org/en/stable/operating-mode.html)
- [Windowed standard streams and external-process DLL pitfalls](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html)
- [Jedi environments and interpreter discovery](https://jedi.readthedocs.io/en/stable/docs/api.html)
- [Inspected asset resolver](https://github.com/ConfidentCupcake/MyCodeEditor/blob/3db6786f35abb522ddbf9fb461efcab2c1fc051a/markdowneditor_assets/paths.py)

Additional check: a minimal PyInstaller-frozen Linux executable using the real package resolver successfully read the bundled folder icon, application icon, stylesheet and theme from the corrected package locations while launched outside the source tree. This validates frozen resource lookup, not the complete Windows GUI.
