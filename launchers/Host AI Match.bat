@echo off
setlocal
call "%~dp0..\tools\launch-windows.bat" host
exit /b %errorlevel%
