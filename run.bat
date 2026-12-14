@echo off
cd /d "%~dp0"
py -3 app.py
if errorlevel 1 (
    echo.
    echo Nao foi possivel iniciar. Confira se Python 3 e as dependencias estao instalados.
    pause
)
