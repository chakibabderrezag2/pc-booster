@echo off
rem Starts PC Booster. First run creates a Python environment and installs what it needs.
setlocal
set "VENV=%USERPROFILE%\.venvs\pcbooster"
if not exist "%VENV%\Scripts\pythonw.exe" (
    echo Setting up PC Booster for the first time, this takes a minute...
    py -3 -m venv "%VENV%" || python -m venv "%VENV%" || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
    "%VENV%\Scripts\python.exe" -m pip install --upgrade pip >nul
    "%VENV%\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt" || (echo Installing packages failed. & pause & exit /b 1)
)
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0run.py" %*
