# Configuration PyInstaller pour SysLab

import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

# PyInstaller charge les réglages de Django pendant la construction.
# Ces valeurs ne servent qu'à ce moment : desktop.py crée sa propre clé.
os.environ["DJANGO_SETTINGS_MODULE"] = "src.settings"
os.environ["SYSLAB_DEBUG"] = "1"
os.environ["SYSLAB_SECRET_KEY"] = (
    "cle-de-construction-syslab-a-ne-jamais-utiliser-en-production"
)

# Chemin du dossier contenant ce fichier .spec
ROOT = Path(SPECPATH)

# Chemin absolu de l'icône
ICON_PATH = ROOT / "sys-logo.ico"

if not ICON_PATH.exists():
    raise FileNotFoundError(f"Icône introuvable : {ICON_PATH}")

datas = []
binaries = []
hiddenimports = []

# Bibliothèques scientifiques et graphiques
for package in [
    "numpy",
    "scipy",
    "matplotlib",
    "django",
    "waitress",
    "webview",
]:
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

# Modules chargés dynamiquement par Django
hiddenimports += collect_submodules("config")
hiddenimports += collect_submodules("src")
hiddenimports += ["src", "src.settings", "src.urls", "src.asgi", "src.views"]
hiddenimports += collect_submodules("simulator")

# Ressources HTML et fichiers statiques
datas += [
    (str(ROOT / "simulator" / "templates"), "simulator/templates"),
    (str(ROOT / "simulator" / "static"), "simulator/static"),
]

a = Analysis(
    [str(ROOT / "desktop.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

# Ne jamais livrer la base de données ni la clé du développeur.
PRIVES = (".sqlite3", ".sqlite3-journal", ".db", ".env", "secret.key", ".log")
a.datas = [d for d in a.datas if not d[0].lower().endswith(PRIVES)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SysLab",
    icon=str(ICON_PATH),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="SysLab",
)

