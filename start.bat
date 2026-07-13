@echo off
REM ============================================================
REM  Rural Triage AI - one-click launcher for Windows
REM  Double-click this file, then open http://localhost:8000
REM ============================================================
cd /d "%~dp0"

REM Find Python: prefer the "py" launcher, fall back to "python".
where py >nul 2>nul
if %errorlevel%==0 (
    set "PYEXE=py"
) else (
    set "PYEXE=python"
)

REM Seed sample cases the first time (only if the database doesn't exist yet),
REM so History and Dashboard have data to show immediately.
if not exist "data\triage.db" (
    echo First run: adding sample cases to the database...
    %PYEXE% seed.py --count 500 --days 30
    echo.
)

echo Starting Rural Triage backend...
echo Open your browser at: http://localhost:8000
echo (Close this window to stop the server.)
echo.

REM Open the browser after a short delay, then run the server.
start "" http://localhost:8000
%PYEXE% server.py --port 8000

echo.
echo Server stopped.
pause
