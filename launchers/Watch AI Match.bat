@echo off
setlocal
call "%~dp0..\tools\launch-windows.bat" spectator
exit /b %errorlevel%
