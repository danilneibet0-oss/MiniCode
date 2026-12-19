@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist "C:\Users\danil\AppData\Local\Python\pythoncore-3.14-64\python.exe" (
    "C:\Users\danil\AppData\Local\Python\pythoncore-3.14-64\python.exe" main.py %*
    goto :done
)

where py >nul 2>nul
if not errorlevel 1 (
    py main.py %*
    goto :done
)

python main.py %*

:done
if errorlevel 1 (
    echo.
    echo Не удалось запустить редактор. Убедитесь, что установлены Python и PyQt6:
    echo   pip install -r requirements.txt
    pause
)
