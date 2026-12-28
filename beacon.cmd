@echo off
rem Runs Beacon from anywhere:  beacon check, beacon numbers, beacon open ...
setlocal
set "HERE=%~dp0"
where py >nul 2>nul
if not errorlevel 1 goto withpy
if exist "%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" goto withlauncher
where python >nul 2>nul
if not errorlevel 1 goto withpython
echo Beacon needs Python 3. Install it from python.org, then try again.
exit /b 1

:withpy
py -3 -B "%HERE%run.py" %*
exit /b %errorlevel%

:withlauncher
"%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" -3 -B "%HERE%run.py" %*
exit /b %errorlevel%

:withpython
python -B "%HERE%run.py" %*
exit /b %errorlevel%
