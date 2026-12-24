@echo off
rem HA-130TR data viewer (double-click). Optional: run_viewer.bat D:\other\folder  or  run_viewer.bat file.csv
rem (you can also drop a CSV file onto this .bat)
rem First run: creates .venv and installs requirements (needs internet once).
setlocal
cd /d "%~dp0"
call "%~dp0tools\setup_env.bat" || goto :fail
start "" ".venv\Scripts\pythonw.exe" data_viewer.py %*
goto :eof

:fail
echo.
echo [ERROR] Environment setup failed. See messages above.
pause
exit /b 1
