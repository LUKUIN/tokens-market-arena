@echo off
setlocal
call "%~dp0..\tools\launch-windows.bat" agent
exit /b %errorlevel%
