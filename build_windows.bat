@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo       Preparation de SysLab Windows
echo ==========================================

if not exist "venv\Scripts\python.exe" (
    echo Creation de l'environnement virtuel...
    python -m venv venv
    if errorlevel 1 (
        echo Impossible de creer venv. Verifie que Python est installe.
        pause
        exit /b 1
    )
)

call "venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo Echec pendant l'installation des dependances.
    pause
    exit /b 1
)

python -m PyInstaller --noconfirm --clean --onedir --windowed --name SysLab --icon "SysLab.ico" --collect-all simulator --collect-all django --collect-all webview --collect-all scipy --collect-all matplotlib --collect-all numpy --hidden-import src.settings --hidden-import config.urls --hidden-import simulator.views --hidden-import simulator.calculations desktop.py

if errorlevel 1 (
    echo.
    echo Echec de la creation de l'application.
    pause
    exit /b 1
)

echo.
echo Application creee dans : dist\SysLab\SysLab.exe
echo Pour creer l'installateur, compile SysLabSetup.iss avec Inno Setup.
pause
