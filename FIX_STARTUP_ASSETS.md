# Startup fix — missing packaged icons and stylesheet

The attached startup log identifies this fatal error:

```text
FileNotFoundError: ...\dist\MyCodeEditor\_internal\markdowneditor_assets\icons\folder.svg
```

It also shows `QSS exists: False` for `markdowneditor_assets\css\style.qss`.

**This was a mistake in the build kit I supplied.** I inspected the legacy `markdowneditor_assets/paths.py` helper, but the application actually imports `asset_path` from `markdowneditor_assets/__init__.py`. That active resolver uses `importlib.resources.files("markdowneditor_assets")`. The old build placed the folders at `_internal/icons`, `_internal/css` and `_internal/themes`; the app requires them below `_internal/markdowneditor_assets/`.

Your selected `.venv\Scripts\python.exe` was found. There is no need to rebuild the lexer or change your Python interpreter to address this missing-file error.

## Fast repair — no recompilation needed

1. Close MyCodeEditor, including its startup-error dialog.
2. Extract this corrected kit directly into your repository beside `main.py`. Replace the previous kit's files when asked.
3. Double-click **`repair_exe_assets.cmd`**. It asks you to confirm the app is closed, then copies the old bundle's `css`, `icons` and `themes` folders into the missing package directory.
4. Wait for **Asset layout repaired**.
5. Start **`dist\MyCodeEditor\MyCodeEditor.exe`** again.

The repair copies from the already-built `_internal` folders, preserving the asset versions that belong to that build. It does not delete those originals, modify your application source, or change interpreter settings. It adds/updates copies under `_internal/markdowneditor_assets/`. The complete output folder must still be kept together.

If the repair reports that the previous build's folders are missing, use the rebuild route below.

## Rebuild route and future builds

After replacing the kit files, double-click **`build_exe.cmd`**. The corrected build script supplies destinations like:

```python
destination = f'markdowneditor_assets/{name}'
arguments += ['--add-data', f'{ROOT / "markdowneditor_assets" / name}:{destination}']
```

It also validates that the output contains the required resources inside that package. At minimum these files must exist:

```text
dist\MyCodeEditor\_internal\markdowneditor_assets\icons\folder.svg
dist\MyCodeEditor\_internal\markdowneditor_assets\icons\app-icon-256.png
dist\MyCodeEditor\_internal\markdowneditor_assets\css\style.qss
dist\MyCodeEditor\_internal\markdowneditor_assets\themes\theme.json
```

The new validation also checks nested resources such as cat sprites, and refuses to print BUILD COMPLETE if a required packaged resource is absent. No `main.py` change is needed for this fix.

## What about the Ruff timeout?

Your log also contains `Ruff initialization failed` with `LSP request timed out`. The GUI fails during sidebar construction after the Ruff process has already been started. That timing means the old log alone cannot establish whether the timeout is independent of the aborted startup. This patch fixes the proven asset-layout failure; it does not claim to fix an unrelated Ruff transport issue.

If the editor starts but Ruff still times out, use the new log from that successful GUI startup for diagnosis. The log appends entries, so its old failure lines may remain. Do not interpret old entries as a new failure.

## Verification

- Regression tests reproduce failure with the old folder layout and success with the corrected layout using the repository's actual `asset_path` implementation.
- Build argument checks include paths containing spaces and package-relative destinations.
- Output validation rejects missing nested sprite assets.
- The Windows `.cmd` repair and the complete Windows GUI have not been executed in this Linux workspace.

Reference: [PyInstaller: placing data files at the expected package locations](https://pyinstaller.org/en/stable/runtime-information.html#placing-data-files-at-expected-locations-inside-the-bundle).

Additional check: a minimal PyInstaller-frozen Linux executable using the real package resolver successfully read the bundled folder icon, application icon, stylesheet and theme from the corrected package locations while launched outside the source tree. This validates frozen resource lookup, not the complete Windows GUI.
