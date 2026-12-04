@echo off
setlocal
cd /d "%~dp0"

echo === 1. Python environment ===
if not exist .venv (
  python -m venv .venv || goto :fail
)
call .venv\Scripts\activate || goto :fail
pip install --disable-pip-version-check -r requirements.txt || goto :fail

echo === 2. Configuration ===
if not exist .env copy .env.example .env >nul

echo === 3. Frontend ===
cd frontend
if not exist node_modules npm install --no-audit --no-fund || goto :fail
cd ..

echo === 4. Start ===
start "Fleet API" cmd /k "call .venv\Scripts\activate && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
cd frontend
start "Fleet UI" cmd /k "npm run dev"
cd ..

echo.
echo Open http://localhost:5173
echo API docs: http://localhost:8000/docs
echo Stop: close both "Fleet API" and "Fleet UI" windows.
exit /b 0

:fail
echo.ERROR: setup failed. Check Python and Node.js are installed.
exit /b 1
