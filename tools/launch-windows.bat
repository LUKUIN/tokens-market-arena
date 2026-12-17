@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0.." || exit /b 1

if "%~1"=="agent" title Tokens 交易市场 - AI 参赛服务
if "%~1"=="host" title Tokens 交易市场 - 为 AI 启动对局
if "%~1"=="spectator" title Tokens 交易市场 - 观众席

set "PYARG="
python -c "import sys; sys.exit(not (3,11) <= sys.version_info[:2] <= (3,14))" >nul 2>&1
if not errorlevel 1 (
    set "PY=python"
    goto :python_ready
)
for %%V in (14 13 12 11) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python3%%V\python.exe" (
        set "PY=%LOCALAPPDATA%\Programs\Python\Python3%%V\python.exe"
        goto :python_ready
    )
    py -3.%%V -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PY=py"
        set "PYARG=-3.%%V"
        goto :python_ready
    )
)
echo   [错误] 需要 Python 3.11 至 3.14。
if not "%~1"=="agent" pause
exit /b 2

:python_ready
if "%~1"=="arena" goto :arena
if "%~1"=="spectator" goto :spectator
if "%~1"=="host" goto :confirm_host
if not "%~1"=="agent" exit /b 2
if not defined TM_IDLE_ABORT set "TM_IDLE_ABORT=0"
goto :start

:confirm_host
echo   已有 Agent 准备接入时，请在 5 秒内按 Y 启动对局服务。
choice /c YN /t 5 /d N /n /m " " 2>nul
if not "%errorlevel%"=="1" (
    echo   未确认，已取消启动。
    exit /b 0
)
if not defined TM_IDLE_ABORT set "TM_IDLE_ABORT=12"

:start
echo   正在启动 AI 对局服务，交易由接入的 Agent 通过 HTTP 发起。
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

:arena
"%PY%" %PYARG% arena.py
if errorlevel 1 pause
exit /b
