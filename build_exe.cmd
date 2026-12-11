@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" goto localvenv
if exist "%~dp0venv\Scripts\python.exe" goto othervenv
where py >nul 2>nul
if not errorlevel 1 goto launcher
where python >nul 2>nul
if not errorlevel 1 goto systempython
echo Python was not found. Install Python or create this project's .venv first.
pause
exit /b 1
:localvenv
"%~dp0.venv\Scripts\python.exe" "%~dp0build_exe.py" %*
goto finished
:othervenv
"%~dp0venv\Scripts\python.exe" "%~dp0build_exe.py" %*
goto finished
:launcher
py -3 "%~dp0build_exe.py" %*
goto finished
:systempython
python "%~dp0build_exe.py" %*
:finished
set "build_result=%errorlevel%"
if not "%build_result%"=="0" echo Build failed. Read the error above.
echo.
pause
exit /b %build_result%
