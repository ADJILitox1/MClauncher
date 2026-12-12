@echo off
REM 开发/调试模式：打开后不自动关窗口，方便看 traceback
setlocal
cd /d "%~dp0"
py -3 main.py
echo.
echo --- exit code %ERRORLEVEL% ---
pause
