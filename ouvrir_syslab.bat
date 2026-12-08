@echo off
setlocal

set "PROJET_DIR=D:\Dossier Personnel\lancement de l'application\SysLab_Windows_Preparation\mon projet"
set "PYTHON_EXE=%PROJET_DIR%\venv\Scripts\python.exe"
set "SCRIPT=%PROJET_DIR%\desktop.py"

if not exist "%PYTHON_EXE%" (
    echo Python est introuvable :
    echo %PYTHON_EXE%
    pause
    exit /b 1
)

if not exist "%SCRIPT%" (
    echo desktop.py est introuvable :
    echo %SCRIPT%
    pause
    exit /b 1
)

cd /d "%PROJET_DIR%"
start "" "%PYTHON_EXE%" "%SCRIPT%" "%~1"

endlocal