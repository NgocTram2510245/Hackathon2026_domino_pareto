@echo off
setlocal
cd /d "%~dp0"
set "VENV_PYTHON=.venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto :failed
)

fc /b requirements.txt .venv\requirements.installed >nul 2>&1
if errorlevel 1 (
    "%VENV_PYTHON%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto :failed
    copy /y requirements.txt .venv\requirements.installed >nul
    if errorlevel 1 goto :failed
)

"%VENV_PYTHON%" -m backend %*
if errorlevel 1 goto :failed
exit /b 0

:failed
echo.
echo Startup failed. See the error above. Python 3.10+ and internet access are needed for the first setup.
if /i not "%~1"=="--no-browser" pause
exit /b 1
