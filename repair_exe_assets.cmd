@echo off
setlocal
cd /d "%~dp0"
set "bundle=%~dp0dist\MyCodeEditor\_internal"
if not exist "%~dp0dist\MyCodeEditor\MyCodeEditor.exe" goto missing
for %%D in (css icons themes) do (
    if not exist "%bundle%\%%D\" goto missing
)
echo Close MyCodeEditor before continuing.
echo This copies the existing bundled assets into the package directory.
echo No source files or Python settings are changed.
pause
for %%D in (css icons themes) do (
    robocopy "%bundle%\%%D" "%bundle%\markdowneditor_assets\%%D" /E /R:1 /W:1 /NFL /NDL /NJH /NJS
    if errorlevel 8 goto failed
)
if not exist "%bundle%\markdowneditor_assets\icons\folder.svg" goto failed
if not exist "%bundle%\markdowneditor_assets\css\style.qss" goto failed
if not exist "%bundle%\markdowneditor_assets\themes\theme.json" goto failed
echo.
echo Asset layout repaired. Start dist\MyCodeEditor\MyCodeEditor.exe again.
echo Future builds use the corrected build_exe.py included in this kit.
pause
exit /b 0
:missing
echo The old build's expected files were not found beside this script.
echo Extract this kit beside main.py and run build_exe.cmd to rebuild instead.
pause
exit /b 1
:failed
echo Repair failed. Close the application and check the copy error above.
echo You can rebuild using the corrected build_exe.cmd and build_exe.py.
pause
exit /b 1
