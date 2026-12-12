@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo =================================================================
echo   TRUSTGATE AI - CHAY SERVER (che do official/cau hinh tu backend\.env)
echo   Luu y: De chay 2 bo demo tong hop, hay dung run_demo.bat
echo =================================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay Python! Hay cai Python 3 roi thu lai.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Dang tao moi truong ao .venv...
    python -m venv .venv
)

echo [2/3] Dang kiem tra va cai dat thu vien Python...
".venv\Scripts\python.exe" -m pip install -q -r backend\requirements.txt

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
)

echo [3/3] Khoi dong FastAPI + Giao dien tai http://localhost:8000 ...
echo       Swagger API Docs : http://localhost:8000/docs
start "" "http://localhost:8000"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
pause
