@echo off
chcp 65001 > nul

REM Переходим в папку, где лежит bat-файл
cd /d "%~dp0"

REM Проверяем наличие PyInstaller в виртуальном окружении
if not exist ".venv\Scripts\pyinstaller.exe" (
    echo [ИНФО] PyInstaller не найден в .venv. Устанавливаем...
    ".venv\Scripts\python.exe" -m pip install pyinstaller
)

echo [ИНФО] Запуск сборки exe-файла...
".venv\Scripts\pyinstaller.exe" --clean --noconfirm IncomeExpense.spec

REM Удаляем временную папку build
if exist "build" rmdir /s /q "build"

echo.
echo [ГОТОВО] Исполняемый файл находится в папке: dist\IncomeExpense.exe
pause