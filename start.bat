@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 "%~dp0run.py" %*
goto finished

:use_python
python "%~dp0run.py" %*

:finished
set "status=%errorlevel%"
if not "%status%"=="0" pause
exit /b %status%
