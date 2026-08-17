@echo off
setlocal
call "%~dp0platforms\windows\setup.cmd" %*
exit /b %ERRORLEVEL%
