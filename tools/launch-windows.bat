@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0.." || exit /b 1

if "%~1"=="agent" title Tokens Trading Market - AI contestant service
if "%~1"=="host" title Tokens Trading Market - Host an AI match
if "%~1"=="spectator" title Tokens Trading Market - Spectator

set "PYARG="
set "PY=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if exist "%PY%" goto :python_ready
py -3.14 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    set "PY=py"
    set "PYARG=-3.14"
    goto :python_ready
)
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 14))" >nul 2>&1
if not errorlevel 1 (
    set "PY=python"
    goto :python_ready
)
echo   [ERROR] Python 3.14 was not found. Install Python 3.14 and retry.
if not "%~1"=="agent" pause
exit /b 2

:python_ready
if "%~1"=="spectator" goto :spectator
if "%~1"=="host" goto :confirm_host
if not "%~1"=="agent" exit /b 2
if not defined TM_IDLE_ABORT set "TM_IDLE_ABORT=0"
goto :start

:confirm_host
echo   If an agent is ready to connect, press Y within 5 seconds to start the match service.
choice /c YN /t 5 /d N /n /m " " 2>nul
if not "%errorlevel%"=="1" (
    echo   Launch canceled without confirmation.
    exit /b 0
)
if not defined TM_IDLE_ABORT set "TM_IDLE_ABORT=12"

:start
echo   Starting the AI match service. The connected agent trades over HTTP.
"%PY%" %PYARG% run.py
set "RESULT=%errorlevel%"
if "%~1"=="host" pause
exit /b %RESULT%

:spectator
if not defined TM_PORT set "TM_PORT=8734"
"%PY%" %PYARG% run.py spectator 127.0.0.1 "%TM_PORT%"
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
