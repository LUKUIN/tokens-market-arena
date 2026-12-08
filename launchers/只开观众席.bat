@echo off
setlocal
set "TM_WATCH_IMPL=py"
call "%~dp0..\tools\launch-windows.bat" spectator
exit /b %errorlevel%
