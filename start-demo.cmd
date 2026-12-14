@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python demo.py
) else (
    py -3 demo.py
)
set "result=%ERRORLEVEL%"
if not "%result%"=="0" echo Startup failed. Check the message above and the README.
pause
exit /b %result%
