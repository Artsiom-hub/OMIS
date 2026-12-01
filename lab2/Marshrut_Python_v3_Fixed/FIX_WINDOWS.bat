@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
    echo Python not found. Install Python 3.11 or newer.
    pause
    exit /b 1
)
echo Marshrut v3 -^> v4: Cancel, Roles, Operator permissions
python "%~dp0fix_marshrut_v4.py"
if errorlevel 1 (
    echo.
    echo Make sure this BAT and fix_marshrut_v4.py are inside the old
    echo Marshrut_Python project folder, or next to the v3 ZIP.
    pause
    exit /b 1
)
echo.
echo Success. Start RUN_WINDOWS.bat in the updated project.
echo The address is http://127.0.0.1:8790
pause
