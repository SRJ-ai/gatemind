@echo off
echo =============================================
echo   GATEMind Frontend — React + Vite
echo   Solasta 2026 / PS1 / GDG IIITDM Kurnool
echo =============================================

cd /d "%~dp0frontend"

echo.
echo [1/2] Installing npm dependencies...
npm install

echo [2/2] Starting Vite dev server on http://localhost:5173
echo.
npm run dev

pause
