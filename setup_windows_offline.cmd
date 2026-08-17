@echo off
setlocal
call "%~dp0platforms\windows\setup_offline.cmd" %*
exit /b %ERRORLEVEL%
