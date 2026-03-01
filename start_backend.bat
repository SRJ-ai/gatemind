@echo off
echo =============================================
echo   GATEMind Backend — FastAPI + Uvicorn
echo   Solasta 2026 / PS1 / GDG IIITDM Kurnool
echo =============================================

cd /d "%~dp0backend"

echo.
echo [1/3] Checking Python environment...
python --version 2>nul || (echo ERROR: Python not found. Install Python 3.10+ && pause && exit /b 1)

echo [2/3] Installing dependencies...
pip install -r requirements.txt -q

echo [3/3] Starting FastAPI server on http://localhost:8000
echo.
echo NOTE: Set your Gemini API key in backend\.env
echo       Copy .env.example to .env and add your key
echo.
uvicorn main:app --reload --host 0.0.0.0 --port 8000

pause
