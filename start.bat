@echo off
REM ===================== MCLite 启动脚本 =====================
REM 双击就能跑。如果提示找不到 python，请先装 Python 3.8+（推荐 3.10 以上）。
REM =========================================================

setlocal

cd /d "%~dp0"

REM 优先用 py launcher，否则用 python
where py >nul 2>nul
if %ERRORLEVEL%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul
    if %ERRORLEVEL%==0 (
        set "PY=python"
    ) else (
        echo [错误] 没找到 Python，请先装 Python 3.8 以上版本。
        echo 下载地址：https://www.python.org/downloads/
        pause
        exit /b 1
    )
)

%PY% main.py
if %ERRORLEVEL% neq 0 (
    echo.
    echo [错误] 启动器异常退出，按任意键关闭……
    pause >nul
)
