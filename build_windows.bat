@echo off
rem Construit dist\SysLab\SysLab.exe
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Creation de l'environnement Python...
    py -3 -m venv venv
    if errorlevel 1 goto erreur
)

"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto erreur

"venv\Scripts\python.exe" manage.py test
if errorlevel 1 goto erreur

"venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean syslab.spec
if errorlevel 1 goto erreur

echo.
echo Termine : dist\SysLab\SysLab.exe
pause
exit /b 0

:erreur
echo.
echo La construction a echoue. Lis le message ci-dessus.
pause
exit /b 1
 