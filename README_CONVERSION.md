# SysLab — préparation application Windows

Cette version ajoute les fichiers de lancement et de construction de l'application Windows.
Les pages Django et leur style d'origine sont conservés.

## 1. Dépendances (une seule fois pour construire)

Depuis le dossier `mon projet`, lance `build_windows.bat`.
Le script crée `venv` s'il n'existe pas, installe les dépendances de construction,
puis prépare le dossier `dist\SysLab`.

Cette installation n'est pas répétée par les utilisateurs qui lancent l'application compilée.

## 2. Tester le lancement desktop depuis le code source

Dans PowerShell, après avoir installé les dépendances dans `venv` :

```powershell
.\venv\Scripts\Activate.ps1
python desktop.py
```

La fenêtre SysLab démarre avec un serveur Django local géré automatiquement.
Il n'est plus nécessaire de lancer `runserver` séparément.

## 3. Construire l'application Windows

Double-clique sur `build_windows.bat` ou lance-le depuis le terminal.
Le programme généré sera :

`dist\SysLab\SysLab.exe`

La construction est en mode dossier (`onedir`) pour une meilleure compatibilité avec
NumPy, SciPy et Matplotlib. Pour distribuer le logiciel, il faut partager tout le
dossier `dist\SysLab`, pas uniquement le fichier EXE.

## 4. Créer l'installateur

Installe Inno Setup sur Windows, ouvre `SysLabSetup.iss`, puis clique sur **Compile**.
L'installateur sera créé dans :

`installer\SysLab_Setup.exe`

L'installateur ajoute SysLab au menu Démarrer et propose un raccourci bureau.

## Données et fonctionnement hors ligne

- La base locale de l'application desktop est créée dans `%LOCALAPPDATA%\SysLab\db.sqlite3`.
- La base `db.sqlite3` incluse dans le ZIP source n'est pas utilisée par l'application compilée.
- Le lancement et les calculs fonctionnent localement, sans serveur Internet.
- Le lien Google Fonts dans la page existante est facultatif : hors ligne, les polices système de remplacement seront utilisées.
- Windows doit avoir le runtime Microsoft Edge WebView2. Il est généralement présent sur Windows 11 ; s'il manque, il faut l'installer.

## Identité visuelle

Le ZIP source ne contient pas de fichier image de logo dédié : le nom SysLab et le symbole S sont dessinés dans les pages HTML.
`SysLab.ico` est une icône d'application provisoire créée avec le monogramme S et les couleurs indigo/cyan du projet. On pourra la remplacer par le logo final si tu disposes du fichier officiel.

## Important

La préparation est faite à partir de la structure du ZIP. La compilation finale doit être exécutée et testée sur ton Windows, car PyInstaller doit collecter les bibliothèques Windows de ton environnement Python.

## Développement et tests

```powershell
.\venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py test
python manage.py runserver
```

`build_windows.bat` lance aussi les tests et arrête la construction si l'un d'eux échoue.

- `simulator/calculations.py` : simulation, analyse fréquentielle, correcteurs, comparaison.
- `simulator/stabilite.py` : tableau de Routh, gains critiques, lieu d'Evans.
- `simulator/exports.py` : rapport PDF, CSV et images.
