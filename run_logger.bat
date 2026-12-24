@echo off
rem HA-130TR logger (double-click). Options: run_logger.bat --port COM4 --unit N
rem   run_logger.bat --sim                 (virtual device, no hardware)
rem   run_logger.bat --no-plot --port COM4 (console recording, Ctrl+C to stop)
rem First run: creates .venv and installs requirements (needs internet once).
setlocal
cd /d "%~dp0"
call "%~dp0tools\setup_env.bat" || goto :fail
echo %* | findstr /i /c:"--no-plot" /c:"--list" >nul
if not errorlevel 1 (
    chcp 65001 > nul
    set PYTHONIOENCODING=utf-8
    ".venv\Scripts\python.exe" ha130tr_logger.py %*
    pause
    goto :eof
)
start "" ".venv\Scripts\pythonw.exe" ha130tr_logger.py %*
goto :eof

:fail
echo.
echo [ERROR] Environment setup failed. See messages above.
pause
exit /b 1
