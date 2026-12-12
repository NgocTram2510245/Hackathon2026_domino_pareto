@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo =================================================================
echo   TRUSTGATE AI - CHAY DEMO (du lieu tong hop, chi tren may nay)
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

echo [2/3] Dang kiem tra thu vien Python...
".venv\Scripts\python.exe" -m pip install -q -r backend\requirements.txt

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
)

rem Demo luon dung registry tong hop (school.localhost, impostor.localhost...)
rem va tat mock. GEMINI_API_KEY (neu co) van doc tu backend\.env.
set "TRUSTGATE_DATA_MODE=demo"
set "TRUSTGATE_ENABLE_MOCKS=0"
rem Chrome Extension (ID fixed by the key in extension\manifest.json) may call the API.
set "TRUSTGATE_ALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000,chrome-extension://cldiglkommcdeedljhpenjfkhhmfonpi"

echo [3/3] Khoi dong TrustGate tai http://127.0.0.1:8000 (chi may nay truy cap duoc)
echo.
echo   Web App        : http://127.0.0.1:8000
echo   Danh sach demo : http://127.0.0.1:8000/demo/
echo   API docs       : http://127.0.0.1:8000/docs
echo   Extension      : chrome://extensions - Developer mode - Load unpacked - chon thu muc extension
echo.
echo   Dong cua so nay (hoac Ctrl+C) de tat server.
echo.
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000/demo/'"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause
