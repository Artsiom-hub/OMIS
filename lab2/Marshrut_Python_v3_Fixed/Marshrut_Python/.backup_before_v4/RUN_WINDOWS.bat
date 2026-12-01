@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
    echo Python 3.11+ не найден. Установите Python с python.org
    pause
    exit /b 1
)
echo ================================
echo Маршрут 3.0
 echo Адрес: http://127.0.0.1:8788
 echo Используется новый порт 8788, чтобы не открывать прежнюю версию на 8765.
echo ================================
python app.py --port 8788
if errorlevel 1 pause
