@echo off
rem Builds Beacon.exe: one file you can copy to any Windows PC and double-click. No Python needed on that PC.
rem Run this from the Beacon folder. The finished file lands in the "dist" folder beside this script.
rem Beacon itself stays plain Python with nothing to install. This script borrows one helper, PyInstaller, kept in a
rem throwaway folder under %TEMP%, only to pack the exe.
setlocal
set "HERE=%~dp0"
set "TOOLS=%TEMP%\beacon-exe-tools"
where py >nul 2>nul
if errorlevel 1 (
  echo Building the exe needs Python 3 on this PC. Install it from python.org, then run this again.
  exit /b 1
)
if not exist "%TOOLS%\Scripts\python.exe" py -3 -m venv "%TOOLS%" || exit /b 1
"%TOOLS%\Scripts\python.exe" -m pip install --quiet --upgrade pyinstaller || exit /b 1
"%TOOLS%\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --name Beacon ^
  --distpath "%HERE%dist" --workpath "%TEMP%\beacon-exe-work" --specpath "%TEMP%\beacon-exe-work" ^
  --add-data "%HERE%beacon\web;beacon\web" "%HERE%run.py" || exit /b 1
echo.
echo Done: %HERE%dist\Beacon.exe
echo Double-click it to open the dashboard. Its saved numbers live in %%LOCALAPPDATA%%\Beacon.
