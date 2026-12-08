@echo off
REM Roda a demonstracao completa com dados ficticios, sem instalar nada.
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"

where py >nul 2>nul
if %errorlevel%==0 (
    py -m fundops demo
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python nao encontrado. Instale o Python 3.11+ em https://www.python.org/downloads/
        pause
        exit /b 1
    )
    python -m fundops demo
)
echo.
pause
