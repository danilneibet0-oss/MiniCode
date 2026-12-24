@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY_EXE="
if exist "C:\Users\danil\AppData\Local\Python\pythoncore-3.14-64\python.exe" (
    set "PY_EXE=C:\Users\danil\AppData\Local\Python\pythoncore-3.14-64\python.exe"
) else (
    where py >nul 2>nul && set "PY_EXE=py"
)
if "%PY_EXE%"=="" set "PY_EXE=python"

echo [1/3] Проверяю PyInstaller...
"%PY_EXE%" -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo Устанавливаю PyInstaller...
    "%PY_EXE%" -m pip install pyinstaller
    if errorlevel 1 (
        echo Ошибка установки PyInstaller.
        pause
        exit /b 1
    )
)

echo [2/3] Очищаю старую сборку...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist MiniCode.spec del /q MiniCode.spec

echo [3/3] Собираю MiniCode.exe...
"%PY_EXE%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name "MiniCode" ^
    --icon "assets\icon.ico" ^
    --add-data "assets;assets" ^
    --collect-submodules PyQt6 ^
    main.py

if errorlevel 1 (
    echo.
    echo Ошибка при сборке MiniCode.exe!
    pause
    exit /b 1
)

echo.
echo Готово! Приложение собрано в папку:
echo   %~dp0dist\MiniCode\MiniCode.exe
echo.
echo Чтобы получить полноценный установочник MiniCode_Setup.exe:
echo   1. Установите Inno Setup (jrsoftware.org/isdl.php)
echo   2. Откройте MiniCode.iss и нажмите Build -^> Compile (Ctrl+F9)
echo   3. Готовый установочник появится в installer\MiniCode_Setup.exe
echo.
pause
