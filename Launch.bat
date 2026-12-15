@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>&1
if errorlevel 1 (
    python "%~dp0devlauncher.py"
) else (
    py -3 "%~dp0devlauncher.py"
)
if errorlevel 1 (
    echo 起動できませんでした。Python 3.11 以上と Tkinter を確認してください。
    pause
    exit /b 1
)
exit /b 0

