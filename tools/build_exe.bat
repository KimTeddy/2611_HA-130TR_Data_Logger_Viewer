@echo off
rem Builds a standalone Windows app folder (no Python needed on the target PC):
rem   dist\HA130TR\HA130TR-Logger.exe      (logger window)
rem   dist\HA130TR\HA130TR-Viewer.exe      (data viewer window)
rem   dist\HA130TR\HA130TR-LoggerCLI.exe   (console recording, no window)
rem   dist\HA130TR\HA130TR-CheckRate.exe   (rate check, console)
rem Uses its own venv (.venv-build) made from python.org Python 3.10+ (py launcher), not Anaconda.
setlocal
cd /d "%~dp0.."
if exist ".venv-build\Scripts\python.exe" goto :install
echo [build] Creating .venv-build ...
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv .venv-build || exit /b 1
    goto :install
)
python -m venv .venv-build || exit /b 1

:install
".venv-build\Scripts\python.exe" -m pip install -q -r requirements.txt pyinstaller || exit /b 1
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean tools\ha130tr.spec || exit /b 1
echo.
echo [build] Done: dist\HA130TR\
