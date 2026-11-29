
"""
Point d'entrée de l'application de bureau SysLab.
Démarre Django/Waitress en local puis affiche l'interface dans PyWebView.
Vérifie les mises à jour GitHub en arrière-plan.
"""

import os
import secrets
import socket
import sys
import threading
import time
import traceback
import json
import hashlib
import urllib.request
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse


# --------------------------------------------------
# CONFIGURATION DES MISES À JOUR
# --------------------------------------------------

CURRENT_VERSION = "1.0.0"

GITHUB_OWNER = "dieudonnedjabigue4-stack"
GITHUB_REPO = "SysLab"

INSTALLER_NAME = "SysLab-Setup.exe"

GITHUB_API = (
    f"https://api.github.com/repos/"
    f"{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)

pending_installer = None
update_lock = threading.Lock()


def show_message(message, title="SysLab"):
    """Affiche une boîte de dialogue Windows."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)
    except Exception:
        print(message)


def ask_update():
    """Demande l'autorisation d'installer une mise à jour."""
    try:
        import ctypes

        result = ctypes.windll.user32.MessageBoxW(
            0,
            "Une nouvelle mise à jour de SysLab est disponible.\n\n"
            "Souhaitez-vous la télécharger et l'installer ?",
            "Mise à jour disponible !",
            4 | 64
        )

        return result == 6

    except Exception:
        return False


def version_tuple(version):
    """Transforme une version en tuple comparable."""
    version = version.strip().lower().lstrip("v")
    return tuple(int(part) for part in version.split("."))


def verify_github_url(url):
    """Accepte uniquement les URL HTTPS des domaines GitHub attendus."""
    if not url:
        return False

    parsed = urlparse(url)

    allowed_hosts = {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }

    return (
        parsed.scheme == "https"
        and parsed.hostname in allowed_hosts
    )


def calculate_sha256(file_path):
    """Calcule l'empreinte SHA-256 d'un fichier."""
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def check_for_updates(webview):
    """
    Vérifie les mises à jour en arrière-plan.
    Ne bloque pas l'ouverture de la fenêtre.
    """

    global pending_installer

    installer_path = None

    try:
        request = urllib.request.Request(
            GITHUB_API,
            headers={
                "User-Agent": "SysLab-Updater",
                "Accept": "application/vnd.github+json",
            }
        )

        with urllib.request.urlopen(request, timeout=4) as response:
            release = json.loads(response.read().decode("utf-8"))

        latest_version = release.get("tag_name", "").strip()

        if not latest_version:
            return

        if version_tuple(latest_version) <= version_tuple(CURRENT_VERSION):
            return

        installer_url = None
        installer_digest = None

        for asset in release.get("assets", []):
            if asset.get("name") == INSTALLER_NAME:
                installer_url = asset.get("browser_download_url")
                installer_digest = asset.get("digest")
                break

        if not installer_url or not verify_github_url(installer_url):
            return

        if not installer_digest or not installer_digest.startswith("sha256:"):
            return

        expected_hash = installer_digest.removeprefix("sha256:").lower()

        if (
            len(expected_hash) != 64
            or not all(c in "0123456789abcdef" for c in expected_hash)
        ):
            return

        if not ask_update():
            return

        temp_dir = Path(tempfile.gettempdir()) / "SysLab_Update"
        temp_dir.mkdir(parents=True, exist_ok=True)

        installer_path = temp_dir / INSTALLER_NAME

        request = urllib.request.Request(
            installer_url,
            headers={"User-Agent": "SysLab-Updater"}
        )

        with urllib.request.urlopen(request, timeout=60) as response:

            if not verify_github_url(response.geturl()):
                return

            with open(installer_path, "wb") as installer_file:
                while True:
                    chunk = response.read(1024 * 1024)

                    if not chunk:
                        break

                    installer_file.write(chunk)

        actual_hash = calculate_sha256(installer_path)

        if actual_hash != expected_hash:
            installer_path.unlink(missing_ok=True)

            show_message(
                "La vérification de sécurité de la mise à jour a échoué.\n"
                "L'installation a été annulée.",
                "SysLab - Sécurité"
            )
            return

        # Prépare la fermeture de SysLab.
        with update_lock:
            pending_installer = installer_path

        # Ferme la fenêtre. L'installateur sera lancé
        # par le processus principal après la fermeture.
        try:
            if webview.windows:
                webview.windows[0].destroy()
        except Exception:
            with update_lock:
                pending_installer = None

            installer_path.unlink(missing_ok=True)

    except Exception:
        # Une erreur réseau ne doit pas empêcher SysLab de fonctionner.
        if installer_path and installer_path.exists():
            installer_path.unlink(missing_ok=True)

        return


# --------------------------------------------------
# DOSSIER DE L'APPLICATION
# --------------------------------------------------

def app_root():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)

    return Path(__file__).resolve().parent


ROOT = app_root()

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# --------------------------------------------------
# DONNÉES LOCALES
# --------------------------------------------------

LOCAL_DATA = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    / "SysLab"
)

LOCAL_DATA.mkdir(parents=True, exist_ok=True)


secret_file = LOCAL_DATA / "secret.key"

if not secret_file.exists():
    secret_file.write_text(
        secrets.token_urlsafe(50),
        encoding="utf-8"
    )

os.environ["SYSLAB_SECRET_KEY"] = (
    secret_file.read_text(encoding="utf-8").strip()
)

os.environ["DJANGO_SETTINGS_MODULE"] = "src.settings"
os.environ["SYSLAB_DEBUG"] = "0"
os.environ["SYSLAB_DATA_DIR"] = str(LOCAL_DATA)


# --------------------------------------------------
# ERREURS DE DÉMARRAGE
# --------------------------------------------------

def show_startup_error(message):
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            0,
            message,
            "SysLab - problème de démarrage",
            0x10
        )

    except Exception:
        print(message)


# --------------------------------------------------
# SERVEUR LOCAL
# --------------------------------------------------

def choose_local_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# --------------------------------------------------
# APPLICATION PRINCIPALE
# --------------------------------------------------

def main():

    log_path = LOCAL_DATA / "startup.log"

    try:
        import django
        django.setup()

        from django.core.management import call_command

        call_command(
            "migrate",
            interactive=False,
            verbosity=0
        )

        from django.core.wsgi import get_wsgi_application
        from waitress import serve
        import webview

        application = get_wsgi_application()

        port = choose_local_port()

        def run_server():
            serve(
                application,
                host="127.0.0.1",
                port=port,
                threads=4
            )

        server_thread = threading.Thread(
            target=run_server,
            daemon=True
        )

        server_thread.start()

        url = f"http://127.0.0.1:{port}/"

        deadline = time.time() + 20

        while time.time() < deadline:
            try:
                with socket.create_connection(
                    ("127.0.0.1", port),
                    timeout=0.5
                ):
                    break

            except OSError:
                time.sleep(0.25)

        else:
            raise RuntimeError(
                "Le serveur local SysLab n'a pas démarré à temps."
            )

        webview.create_window(
            "SysLab",
            url,
            width=1280,
            height=820,
            min_size=(900, 600),
            resizable=True,
        )

        # La vérification démarre en arrière-plan.
        update_thread = threading.Thread(
            target=check_for_updates,
            args=(webview,),
            daemon=True
        )

        update_thread.start()

        # Le programme principal attend la fermeture de la fenêtre.
        webview.start(debug=False)

        # Cette partie ne s'exécute qu'après la fermeture de SysLab.
        with update_lock:
            installer = pending_installer

        if installer and installer.exists():
            subprocess.Popen(
                [str(installer)],
                cwd=str(installer.parent)
            )

    except Exception:
        details = traceback.format_exc()

        try:
            log_path.write_text(
                details,
                encoding="utf-8"
            )
        except Exception:
            pass

        show_startup_error(
            "SysLab n'a pas pu démarrer.\n\n"
            "Le détail de l'erreur a été enregistré ici :\n"
            f"{log_path}\n\n"
            "Vérifie que Microsoft Edge WebView2 Runtime est installé."
        )


if __name__ == "__main__":
    main()
