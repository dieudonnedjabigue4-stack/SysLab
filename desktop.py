 
"""
Point d'entrée de l'application de bureau SysLab.
 
- Démarre Django et Waitress en local.
- Affiche l'interface dans PyWebView.
- Utilise une fenêtre native Tkinter pour confirmer la fermeture.
- Enregistre et ouvre les projets .syslab.
- Vérifie les mises à jour GitHub en arrière-plan.
"""
 
import os
import re
import secrets
import socket
import sys
import threading
import time
import traceback
import json
import hashlib
import urllib.request
import urllib.error
import subprocess
import tempfile
 
from pathlib import Path
from urllib.parse import urlparse
 
 
# ==========================================================
# 1. CONFIGURATION
# ==========================================================
 
CURRENT_VERSION = "2.0.0"
 
GITHUB_OWNER = "dieudonnedjabigue4-stack"
GITHUB_REPO = "SysLab"
 
INSTALLER_NAME = "SysLab-Setup.exe"
 
MAX_INSTALLER_SIZE = 150 * 1024 * 1024
MAX_GITHUB_RESPONSE_SIZE = 2 * 1024 * 1024
 
GITHUB_API = (
    f"https://api.github.com/repos/"
    f"{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
 
pending_installer = None
update_lock = threading.Lock()
 
allow_window_close = threading.Event()
 
close_dialog_lock = threading.Lock()
close_dialog_open = False
 
 
# ==========================================================
# 2. DOSSIER DES DONNÉES LOCALES
# ==========================================================
 
LOCAL_DATA = (
    Path(
        os.environ.get(
            "LOCALAPPDATA",
            str(Path.home())
        )
    )
    / "SysLab"
)
 
LOCAL_DATA.mkdir(
    parents=True,
    exist_ok=True
)
 
 
# ==========================================================
# 3. JOURNALISATION
# ==========================================================
 
def write_log(filename, message):
    """Écrit un message dans un journal local sans données sensibles."""
 
    try:
        log_path = LOCAL_DATA / filename
 
        with open(
            log_path,
            "a",
            encoding="utf-8"
        ) as file:
 
            file.write(
                time.strftime("%Y-%m-%d %H:%M:%S")
                + " - "
                + str(message)
                + "\n"
            )
 
    except Exception:
        pass
 
 
# ==========================================================
# 4. MESSAGES WINDOWS
# ==========================================================
 
def show_message(message, title="SysLab"):
 
    try:
        import ctypes
 
        ctypes.windll.user32.MessageBoxW(
            0,
            str(message),
            title,
            0x40
        )
 
    except Exception:
        print(message)
 
 
def show_startup_error(message):
 
    try:
        import ctypes
 
        ctypes.windll.user32.MessageBoxW(
            0,
            str(message),
            "SysLab - Problème de démarrage",
            0x10
        )
 
    except Exception:
        print(message)
 
 
def ask_update():
 
    try:
        import ctypes
 
        result = ctypes.windll.user32.MessageBoxW(
            0,
            "Une nouvelle mise à jour de SysLab est disponible.\n\n"
            "Souhaitez-vous la télécharger et l'installer ?",
            "Mise à jour disponible",
            4 | 64
        )
 
        return result == 6
 
    except Exception:
        return False
 
 
# ==========================================================
# 5. GESTION DES VERSIONS
# ==========================================================
 
def version_tuple(version):
    """
    Convertit une version comme 1.2.3 ou v1.2.3 en tuple.
 
    Refuse les versions mal formées pour éviter les erreurs
    pendant la vérification des mises à jour.
    """
 
    if not isinstance(version, str):
        raise ValueError("Format de version invalide.")
 
    version = version.strip()
 
    if version.lower().startswith("v"):
        version = version[1:]
 
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Format de version invalide.")
 
    return tuple(
        int(part) for part in version.split(".")
    )
 
 
# ==========================================================
# 6. SÉCURITÉ DES TÉLÉCHARGEMENTS
# ==========================================================
 
def verify_github_url(url):
    """
    Autorise uniquement les URL HTTPS provenant des domaines
    utilisés pour les téléchargements GitHub.
    """
 
    if not isinstance(url, str) or not url:
        return False
 
    try:
        parsed = urlparse(url)
 
        allowed_hosts = {
            "github.com",
            "objects.githubusercontent.com",
            "release-assets.githubusercontent.com",
        }
 
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() in allowed_hosts
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
        )
 
    except (ValueError, TypeError):
        return False
 
 
def calculate_sha256(file_path):
 
    sha256 = hashlib.sha256()
 
    with open(file_path, "rb") as file:
 
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            sha256.update(chunk)
 
    return sha256.hexdigest()
 
 
def valid_sha256(value):
 
    if not isinstance(value, str):
        return False
 
    return bool(
        re.fullmatch(
            r"[0-9a-fA-F]{64}",
            value
        )
    )
 
 
# ==========================================================
# 7. SAUVEGARDE DU PROJET
# ==========================================================
 
def recuperer_donnees_projet(window):
    """
    Récupère les données de la session Django depuis PyWebView.
    """
 
    cle_resultat = "syslab_export_" + secrets.token_hex(16)
 
    javascript = f"""
    (function() {{
 
        const storageKey = {json.dumps(cle_resultat)};
 
        localStorage.removeItem(storageKey);
 
        fetch(
            window.location.origin + "/projet/exporter/",
            {{
                method: "GET",
                credentials: "same-origin",
                headers: {{
                    "Accept": "application/json"
                }}
            }}
        )
        .then(async response => {{
 
            let data;
 
            try {{
                data = await response.json();
            }} catch (error) {{
                data = {{
                    success: false,
                    message: "Le serveur a retourné une réponse invalide."
                }};
            }}
 
            localStorage.setItem(
                storageKey,
                JSON.stringify({{
                    status: response.status,
                    data: data
                }})
            );
 
        }})
        .catch(error => {{
 
            localStorage.setItem(
                storageKey,
                JSON.stringify({{
                    status: 0,
                    error: "Erreur de communication avec le serveur."
                }})
            );
 
        }});
 
        return "started";
 
    }})();
    """
 
    try:
 
        resultat_demarrage = window.evaluate_js(javascript)
 
    except Exception as error:
 
        raise ValueError(
            "Impossible de lancer la récupération des données "
            "dans le navigateur."
        ) from error
 
    if resultat_demarrage != "started":
 
        raise ValueError(
            "Le navigateur n'a pas démarré la récupération "
            "des données du projet."
        )
 
    delai_maximal = 20
    debut = time.monotonic()
 
    cle_js = json.dumps(cle_resultat)
 
    while time.monotonic() - debut < delai_maximal:
 
        try:
 
            resultat = window.evaluate_js(
                f"""
                (function() {{
 
                    const value = localStorage.getItem({cle_js});
 
                    if (!value) {{
                        return null;
                    }}
 
                    localStorage.removeItem({cle_js});
 
                    return value;
 
                }})();
                """
            )
 
        except Exception as error:
 
            raise ValueError(
                "Impossible de lire les données reçues "
                "par le navigateur."
            ) from error
 
        if resultat:
 
            if isinstance(resultat, str):
 
                try:
                    resultat = json.loads(resultat)
 
                except json.JSONDecodeError as error:
 
                    raise ValueError(
                        "La réponse du navigateur n'est pas "
                        "un JSON valide."
                    ) from error
 
            if not isinstance(resultat, dict):
 
                raise ValueError(
                    "La réponse du serveur est invalide."
                )
 
            if resultat.get("status") != 200:
 
                donnees = resultat.get("data", {})
 
                message = (
                    donnees.get("message")
                    if isinstance(donnees, dict)
                    else None
                )
 
                raise ValueError(
                    message
                    or resultat.get("error")
                    or "Aucune simulation disponible."
                )
 
            donnees = resultat.get("data")
 
            if not isinstance(donnees, dict):
                raise ValueError(
                    "Les données reçues du serveur sont invalides."
                )
 
            if not donnees.get("success"):
                raise ValueError(
                    donnees.get("message")
                    or "Impossible de récupérer le projet."
                )
 
            projet = donnees.get("project")
 
            if not isinstance(projet, dict):
                raise ValueError(
                    "Le contenu du projet est invalide."
                )
 
            return projet
 
        time.sleep(0.1)
 
    raise TimeoutError(
        "Le serveur n'a pas répondu dans les délais. "
        "Vérifie que SysLab est toujours ouvert."
    )
 
 
def enregistrer_projet(window, file_path):
    """
    Enregistre le travail courant dans un fichier .syslab.
    L'historique SQLite n'est pas inclus.
    """
 
    from simulator.project_manager import save_project
 
    projet = recuperer_donnees_projet(window)
 
    if not isinstance(projet, dict):
        raise ValueError("Les données du projet sont invalides.")
 
    return save_project(
        file_path,
        projet
    )
 
 
# ==========================================================
# 8. OUVERTURE D'UN PROJET
# ==========================================================
 
def recuperer_projet_a_ouvrir():
    """
    Recherche un fichier .syslab parmi les arguments transmis
    au démarrage.
    """
 
    file_path = None
 
    for argument in sys.argv[1:]:
 
        argument = argument.strip().strip('"')
 
        if not argument:
            continue
 
        candidat = Path(argument).expanduser()
 
        if candidat.suffix.lower() == ".syslab":
            file_path = candidat.resolve()
            break
 
    if file_path is None:
        return None
 
    if not file_path.is_file():
        raise FileNotFoundError(
            "Le fichier projet est introuvable."
        )
 
    from simulator.project_manager import load_project
 
    return load_project(file_path)
 
 
# ==========================================================
# 9. IMPORTATION ET RESTAURATION DU PROJET
# ==========================================================
 
def importer_projet_au_demarrage(window, project_data):
    """
    Envoie le projet au serveur Django pour restaurer
    les sessions de simulation, de correction et de comparaison.
    """
 
    if not isinstance(project_data, dict):
        raise ValueError("Les données du projet ne sont pas valides.")
 
    write_log(
        "restauration.log",
        "Début de la restauration du projet."
    )
 
    cle_resultat = "syslab_import_" + secrets.token_hex(16)
 
    payload = json.dumps(
        {"project": project_data},
        ensure_ascii=False
    )
 
    javascript = f"""
    (function() {{
 
        const storageKey = {json.dumps(cle_resultat)};
        const payload = {json.dumps(payload)};
 
        localStorage.removeItem(storageKey);
 
        try {{
 
            const csrfInput = document.querySelector(
                'input[name="csrfmiddlewaretoken"]'
            );
 
            let csrfToken = csrfInput
                ? csrfInput.value
                : null;
 
            if (!csrfToken) {{
 
                const match = document.cookie.match(
                    /(?:^|; )csrftoken=([^;]*)/
                );
 
                csrfToken = match
                    ? decodeURIComponent(match[1])
                    : null;
            }}
 
            if (!csrfToken) {{
 
                localStorage.setItem(
                    storageKey,
                    JSON.stringify({{
                        status: 0,
                        data: {{
                            success: false,
                            message: "Jeton CSRF introuvable."
                        }}
                    }})
                );
 
                return "started";
            }}
 
            fetch(
                window.location.origin + "/projet/importer/",
                {{
                    method: "POST",
                    credentials: "same-origin",
 
                    headers: {{
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken
                    }},
 
                    body: payload
                }}
            )
            .then(async response => {{
 
                let data;
 
                try {{
                    data = await response.json();
                }} catch (error) {{
                    data = {{
                        success: false,
                        message: "Réponse invalide du serveur."
                    }};
                }}
 
                localStorage.setItem(
                    storageKey,
                    JSON.stringify({{
                        status: response.status,
                        data: data
                    }})
                );
 
            }})
            .catch(error => {{
 
                localStorage.setItem(
                    storageKey,
                    JSON.stringify({{
                        status: 0,
                        data: {{
                            success: false,
                            message: "Erreur de communication avec le serveur."
                        }}
                    }})
                );
 
            }});
 
        }} catch (error) {{
 
            localStorage.setItem(
                storageKey,
                JSON.stringify({{
                    status: 0,
                    data: {{
                        success: false,
                        message: "Erreur JavaScript."
                    }}
                }})
            );
        }}
 
        return "started";
 
    }})();
    """
 
    try:
        resultat_demarrage = window.evaluate_js(javascript)
 
    except Exception as error:
 
        write_log(
            "restauration.log",
            "Impossible de lancer l'importation dans le navigateur."
        )
 
        raise RuntimeError(
            "Impossible de lancer l'importation du projet."
        ) from error
 
    if resultat_demarrage != "started":
        raise RuntimeError(
            "Le navigateur n'a pas démarré l'importation."
        )
 
    debut = time.monotonic()
    delai_maximal = 30
 
    cle_js = json.dumps(cle_resultat)
 
    while time.monotonic() - debut < delai_maximal:
 
        try:
 
            resultat = window.evaluate_js(
                f"""
                (function() {{
 
                    const value = localStorage.getItem({cle_js});
 
                    if (!value) {{
                        return null;
                    }}
 
                    localStorage.removeItem({cle_js});
 
                    return value;
 
                }})();
                """
            )
 
        except Exception as error:
 
            raise RuntimeError(
                "Impossible de lire le résultat de l'importation."
            ) from error
 
        if resultat:
 
            if isinstance(resultat, str):
 
                try:
                    resultat = json.loads(resultat)
 
                except json.JSONDecodeError as error:
 
                    raise ValueError(
                        "La réponse d'importation n'est pas un JSON valide."
                    ) from error
 
            if not isinstance(resultat, dict):
                raise ValueError(
                    "La réponse d'importation est invalide."
                )
 
            status = resultat.get("status")
            donnees = resultat.get("data", {})
 
            if not isinstance(donnees, dict):
                raise ValueError(
                    "Les données retournées par le serveur sont invalides."
                )
 
            if status != 200:
 
                message = (
                    donnees.get("message")
                    or resultat.get("error")
                    or f"Échec de l'importation (HTTP {status})."
                )
 
                write_log(
                    "restauration.log",
                    f"Échec de l'importation : HTTP {status}."
                )
 
                raise ValueError(message)
 
            if not donnees.get("success"):
 
                message = (
                    donnees.get("message")
                    or "Django n'a pas confirmé la restauration."
                )
 
                write_log(
                    "restauration.log",
                    "Django n'a pas confirmé la restauration."
                )
 
                raise ValueError(message)
 
            try:
                window.evaluate_js(
                    "window.location.replace('/');"
                )
 
            except Exception as error:
 
                raise RuntimeError(
                    "Le projet a été importé, mais "
                    "l'interface n'a pas pu être rechargée."
                ) from error
 
            write_log(
                "restauration.log",
                "Restauration terminée avec succès."
            )
 
            return True
 
        time.sleep(0.1)
 
    write_log(
        "restauration.log",
        "Délai d'attente dépassé pendant la restauration."
    )
 
    raise TimeoutError(
        "Le serveur n'a pas répondu pendant l'importation du projet."
    )
 
 
# ==========================================================
# 10. FENÊTRE NATIVE DE CONFIRMATION
# ==========================================================
 
def afficher_confirmation_fermeture(window):
    """
    Affiche une fenêtre Tkinter native avec trois boutons.
    """
 
    global close_dialog_open
 
    import tkinter as tk
    from tkinter import filedialog
 
    root = None
 
    try:
 
        root = tk.Tk()
 
        root.title("SysLab - Confirmation")
        root.geometry("540x210")
        root.resizable(False, False)
 
        root.configure(bg="#FFFFFF")
        root.attributes("-topmost", True)
 
        root.protocol(
            "WM_DELETE_WINDOW",
            lambda: annuler()
        )
 
        root.update_idletasks()
 
        largeur = 540
        hauteur = 210
 
        x = (
            root.winfo_screenwidth() - largeur
        ) // 2
 
        y = (
            root.winfo_screenheight() - hauteur
        ) // 2
 
        root.geometry(
            f"{largeur}x{hauteur}+{x}+{y}"
        )
 
        titre = tk.Label(
            root,
            text="Quitter SysLab ?",
            font=("Segoe UI", 16, "bold"),
            fg="#182230",
            bg="#FFFFFF"
        )
 
        titre.pack(pady=(22, 8))
 
        message = tk.Label(
            root,
            text=(
                "Voulez-vous enregistrer votre travail "
                "avant de quitter ?"
            ),
            font=("Segoe UI", 10),
            fg="#687386",
            bg="#FFFFFF"
        )
 
        message.pack(pady=(0, 25))
 
        boutons = tk.Frame(
            root,
            bg="#FFFFFF"
        )
 
        boutons.pack(
            fill="x",
            padx=22
        )
 
        def terminer():
 
            global close_dialog_open
 
            with close_dialog_lock:
                close_dialog_open = False
 
            try:
                root.destroy()
            except Exception:
                pass
 
        def annuler():
            terminer()
 
        def ne_pas_enregistrer():
 
            terminer()
 
            allow_window_close.set()
 
            try:
                window.destroy()
 
            except Exception as error:
                write_log(
                    "startup.log",
                    "Erreur lors de la fermeture de la fenêtre."
                )
 
        def enregistrer():
 
            bouton_enregistrer.config(
                text="Enregistrement...",
                state="disabled"
            )
 
            bouton_sans.config(state="disabled")
            bouton_annuler.config(state="disabled")
 
            root.update_idletasks()
 
            try:
 
                chemin = filedialog.asksaveasfilename(
                    parent=root,
                    title="Enregistrer le projet SysLab",
                    defaultextension=".syslab",
                    filetypes=[
                        ("Projet SysLab", "*.syslab"),
                        ("Tous les fichiers", "*.*"),
                    ],
                    initialfile="Mon_projet.syslab",
                )
 
                if not chemin:
 
                    bouton_enregistrer.config(
                        text="Enregistrer",
                        state="normal"
                    )
 
                    bouton_sans.config(state="normal")
                    bouton_annuler.config(state="normal")
 
                    root.lift()
                    return
 
                saved_path = enregistrer_projet(
                    window,
                    chemin
                )
 
                terminer()
 
                show_message(
                    "Votre projet a été enregistré avec succès.\n\n"
                    f"Emplacement :\n{saved_path}",
                    "SysLab - Enregistrement réussi"
                )
 
                allow_window_close.set()
                window.destroy()
 
            except Exception as error:
 
                bouton_enregistrer.config(
                    text="Enregistrer",
                    state="normal"
                )
 
                bouton_sans.config(state="normal")
                bouton_annuler.config(state="normal")
 
                root.lift()
 
                show_message(
                    "L'enregistrement du projet a échoué.\n\n"
                    f"Détail : {error}\n\n"
                    "SysLab reste ouvert.",
                    "SysLab - Erreur"
                )
 
        bouton_enregistrer = tk.Button(
            boutons,
            text="Enregistrer",
            command=enregistrer,
            bg="#4F46E5",
            fg="#FFFFFF",
            activebackground="#4338CA",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            width=15,
            height=2
        )
 
        bouton_enregistrer.pack(
            side="left",
            expand=True,
            fill="x",
            padx=4
        )
 
        bouton_sans = tk.Button(
            boutons,
            text="Ne pas enregistrer",
            command=ne_pas_enregistrer,
            bg="#3730A3",
            fg="#FFFFFF",
            activebackground="#312E81",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            width=17,
            height=2
        )
 
        bouton_sans.pack(
            side="left",
            expand=True,
            fill="x",
            padx=4
        )
 
        bouton_annuler = tk.Button(
            boutons,
            text="Annuler",
            command=annuler,
            bg="#818CF8",
            fg="#172554",
            activebackground="#6366F1",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            width=13,
            height=2
        )
 
        bouton_annuler.pack(
            side="left",
            expand=True,
            fill="x",
            padx=4
        )
 
        root.bind(
            "<Escape>",
            lambda event: annuler()
        )
 
        root.focus_force()
        root.mainloop()
 
    except Exception as error:
 
        with close_dialog_lock:
            close_dialog_open = False
 
        if root:
 
            try:
                root.destroy()
            except Exception:
                pass
 
        show_message(
            "Impossible d'ouvrir la fenêtre de confirmation.\n\n"
            f"Détail : {error}",
            "SysLab - Erreur"
        )
 
 
# ==========================================================
# 11. INTERCEPTION DE LA FERMETURE PYWEBVIEW
# ==========================================================
 
def handle_window_closing(window):
    """
    Empêche la fermeture directe et lance
    la fenêtre native de confirmation.
    """
 
    global close_dialog_open
 
    if allow_window_close.is_set():
        return True
 
    with close_dialog_lock:
 
        if close_dialog_open:
            return False
 
        close_dialog_open = True
 
    threading.Thread(
        target=afficher_confirmation_fermeture,
        args=(window,),
        daemon=True
    ).start()
 
    return False
 
 
# ==========================================================
# 12. VÉRIFICATION DES MISES À JOUR
# ==========================================================
 
def check_for_updates(webview):
    """
    Vérifie la dernière version publiée sur GitHub.
    Télécharge uniquement l'installateur attendu et vérifie
    son empreinte SHA-256 avant de le lancer.
    """
 
    global pending_installer
 
    installer_path = None
 
    try:
 
        # ------------------------------------------
        # RÉCUPÉRER LA DERNIÈRE RELEASE
        # ------------------------------------------
 
        request = urllib.request.Request(
            GITHUB_API,
            headers={
                "User-Agent": "SysLab-Updater",
                "Accept": "application/vnd.github+json",
            }
        )
 
        with urllib.request.urlopen(
            request,
            timeout=8
        ) as response:
 
            release_data = response.read(
                MAX_GITHUB_RESPONSE_SIZE + 1
            )
 
        if len(release_data) > MAX_GITHUB_RESPONSE_SIZE:
            raise ValueError("Réponse GitHub trop volumineuse.")
 
        release = json.loads(
            release_data.decode("utf-8")
        )
 
        if not isinstance(release, dict):
            raise ValueError("Réponse GitHub invalide.")
 
        latest_version = release.get("tag_name", "")
 
        try:
 
            latest_tuple = version_tuple(latest_version)
            current_tuple = version_tuple(CURRENT_VERSION)
 
        except ValueError:
 
            write_log(
                "updater.log",
                "Format de version GitHub invalide."
            )
 
            return
 
        if latest_tuple <= current_tuple:
            return
 
        # ------------------------------------------
        # TROUVER L'INSTALLATEUR
        # ------------------------------------------
 
        assets = release.get("assets", [])
 
        if not isinstance(assets, list):
            raise ValueError("Liste des fichiers GitHub invalide.")
 
        installer_url = None
        installer_digest = None
 
        for asset in assets:
 
            if not isinstance(asset, dict):
                continue
 
            if asset.get("name") == INSTALLER_NAME:
 
                installer_url = asset.get(
                    "browser_download_url"
                )
 
                installer_digest = asset.get(
                    "digest"
                )
 
                break
 
        if not verify_github_url(installer_url):
            write_log(
                "updater.log",
                "URL de téléchargement refusée."
            )
            return
 
        if (
            not isinstance(installer_digest, str)
            or not installer_digest.startswith("sha256:")
        ):
            write_log(
                "updater.log",
                "Empreinte SHA-256 absente de la release."
            )
            return
 
        expected_hash = installer_digest[len("sha256:"):].lower()
 
        if not valid_sha256(expected_hash):
            write_log(
                "updater.log",
                "Empreinte SHA-256 invalide."
            )
            return
 
        # ------------------------------------------
        # DEMANDER L'AUTORISATION DE L'UTILISATEUR
        # ------------------------------------------
 
        if not ask_update():
            return
 
        # ------------------------------------------
        # PRÉPARER LE TÉLÉCHARGEMENT
        # ------------------------------------------
 
        temp_dir = (
            Path(tempfile.gettempdir())
            / "SysLab_Update"
        )
 
        temp_dir.mkdir(
            parents=True,
            exist_ok=True
        )
 
        installer_path = (
            temp_dir
            / f"SysLab-Setup-{secrets.token_hex(8)}.exe"
        )
 
        request = urllib.request.Request(
            installer_url,
            headers={
                "User-Agent": "SysLab-Updater"
            }
        )
 
        # ------------------------------------------
        # TÉLÉCHARGER L'INSTALLATEUR
        # ------------------------------------------
 
        with urllib.request.urlopen(
            request,
            timeout=60
        ) as response:
 
            if not verify_github_url(response.geturl()):
                raise ValueError(
                    "La destination finale du téléchargement est refusée."
                )
 
            content_length = response.headers.get(
                "Content-Length"
            )
 
            if content_length is not None:
 
                try:
                    announced_size = int(content_length)
 
                except (TypeError, ValueError):
 
                    raise ValueError(
                        "Taille de téléchargement invalide."
                    )
 
                if (
                    announced_size <= 0
                    or announced_size > MAX_INSTALLER_SIZE
                ):
 
                    raise ValueError(
                        "La mise à jour dépasse la limite autorisée."
                    )
 
            downloaded_size = 0
 
            with open(installer_path, "xb") as installer_file:
 
                while True:
 
                    chunk = response.read(1024 * 1024)
 
                    if not chunk:
                        break
 
                    downloaded_size += len(chunk)
 
                    if downloaded_size > MAX_INSTALLER_SIZE:
                        raise ValueError(
                            "La mise à jour dépasse la limite autorisée."
                        )
 
                    installer_file.write(chunk)
 
            if downloaded_size == 0:
                raise ValueError(
                    "Le fichier de mise à jour est vide."
                )
 
        # ------------------------------------------
        # VÉRIFIER L'INTÉGRITÉ
        # ------------------------------------------
 
        actual_hash = calculate_sha256(installer_path)
 
        if actual_hash != expected_hash:
 
            raise ValueError(
                "La vérification SHA-256 de la mise à jour a échoué."
            )
 
        write_log(
            "updater.log",
            f"Téléchargement et vérification réussis : {latest_version}."
        )
 
        # ------------------------------------------
        # PRÉPARER LA FERMETURE DE SYS LAB
        # ------------------------------------------
 
        with update_lock:
            pending_installer = installer_path
 
        allow_window_close.set()
 
        try:
 
            if webview.windows:
                webview.windows[0].destroy()
 
            else:
                raise RuntimeError(
                    "Fenêtre SysLab introuvable."
                )
 
        except Exception:
 
            allow_window_close.clear()
 
            with update_lock:
                pending_installer = None
 
            raise
 
    except Exception as error:
 
        write_log(
            "updater.log",
            f"Échec de la mise à jour : {type(error).__name__}."
        )
 
        if installer_path and installer_path.exists():
 
            try:
                installer_path.unlink()
            except OSError:
                pass
 
        return
 
 
# ==========================================================
# 13. DOSSIER DE L'APPLICATION
# ==========================================================
 
def app_root():
 
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
 
    return Path(__file__).resolve().parent
 
 
ROOT = app_root()
 
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
 
 
# ==========================================================
# 14. CLÉ SECRÈTE DJANGO
# ==========================================================
 
secret_file = LOCAL_DATA / "secret.key"
 
if not secret_file.exists():
 
    nouvelle_cle = secrets.token_urlsafe(50)
 
    try:
 
        with open(
            secret_file,
            "x",
            encoding="utf-8"
        ) as fichier:
 
            fichier.write(nouvelle_cle)
 
    except FileExistsError:
        # Un autre lancement a éventuellement créé la clé.
        pass
 
if not secret_file.is_file():
 
    raise RuntimeError(
        "Le fichier de clé secrète SysLab est invalide."
    )
 
secret_key = secret_file.read_text(
    encoding="utf-8"
).strip()
 
if len(secret_key) < 50:
 
    raise RuntimeError(
        "La clé secrète SysLab est absente ou invalide."
    )
 
os.environ["SYSLAB_SECRET_KEY"] = secret_key
 
os.environ["DJANGO_SETTINGS_MODULE"] = "src.settings"
os.environ["SYSLAB_DEBUG"] = "0"
os.environ["SYSLAB_DATA_DIR"] = str(LOCAL_DATA)
 
 
# ==========================================================
# 15. SERVEUR LOCAL
# ==========================================================
 
def choose_local_port():
 
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    ) as sock:
 
        sock.bind(
            ("127.0.0.1", 0)
        )
 
        return sock.getsockname()[1]
 
 
# ==========================================================
# 16. APPLICATION PRINCIPALE
# ==========================================================
 
def main():
 
    log_path = LOCAL_DATA / "startup.log"
 
    try:
 
        import django
 
        django.setup()
 
        # ------------------------------------------
        # APPLIQUER LES MIGRATIONS
        # ------------------------------------------
 
        from django.core.management import call_command
 
        call_command(
            "migrate",
            interactive=False,
            verbosity=0
        )
 
        from django.core.wsgi import get_wsgi_application
        from waitress import serve
        import webview
 
        # ------------------------------------------
        # RÉCUPÉRER LE PROJET À OUVRIR
        # ------------------------------------------
 
        project_to_open = recuperer_projet_a_ouvrir()
 
        # ------------------------------------------
        # DÉMARRER DJANGO ET WAITRESS
        # ------------------------------------------
 
        # Waitress ne distribue pas les fichiers statiques (logo, etc.) :
        # StaticFilesHandler s'en charge dans la version compilée.
        from django.contrib.staticfiles.handlers import StaticFilesHandler
 
        application = StaticFilesHandler(get_wsgi_application())
 
        port = choose_local_port()
 
        def run_server():
 
            try:
 
                serve(
                    application,
                    host="127.0.0.1",
                    port=port,
                    threads=4
                )
 
            except Exception as error:
 
                write_log(
                    "startup.log",
                    f"Erreur du serveur local : {type(error).__name__}."
                )
 
        server_thread = threading.Thread(
            target=run_server,
            daemon=True
        )
 
        server_thread.start()
 
        url = f"http://127.0.0.1:{port}/"
 
        deadline = time.monotonic() + 20
 
        while time.monotonic() < deadline:
 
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
 
        # ------------------------------------------
        # CRÉER LA FENÊTRE
        # ------------------------------------------
 
        # Nécessaire pour enregistrer les fichiers de la page Exportation.
        webview.settings["ALLOW_DOWNLOADS"] = True
 
        window = webview.create_window(
            "SysLab",
            url,
            width=1280,
            height=820,
            min_size=(900, 600),
            resizable=True,
        )
 
        # ------------------------------------------
        # INTERCEPTER LA FERMETURE
        # ------------------------------------------
 
        window.events.closing += lambda: handle_window_closing(
            window
        )
 
        # ------------------------------------------
        # RESTAURER UN PROJET À L'OUVERTURE
        # ------------------------------------------
 
        if project_to_open is not None:
 
            restauration_deja_lancee = threading.Event()
            restauration_lock = threading.Lock()
 
            def restaurer_projet():
 
                try:
 
                    importer_projet_au_demarrage(
                        window,
                        project_to_open
                    )
 
                    write_log(
                        "restauration.log",
                        "Restauration terminée avec succès."
                    )
 
                except Exception as error:
 
                    write_log(
                        "restauration.log",
                        f"Échec de restauration : {type(error).__name__}."
                    )
 
                    show_message(
                        "Impossible de restaurer le projet SysLab.\n\n"
                        f"Détail : {error}\n\n"
                        "Consulte le journal de restauration dans "
                        "le dossier local SysLab.",
                        "SysLab - Erreur de restauration"
                    )
 
            def demarrer_restauration(*args):
 
                with restauration_lock:
 
                    if restauration_deja_lancee.is_set():
                        return
 
                    restauration_deja_lancee.set()
 
                threading.Thread(
                    target=restaurer_projet,
                    daemon=True
                ).start()
 
            window.events.loaded += demarrer_restauration
 
        # ------------------------------------------
        # VÉRIFIER LES MISES À JOUR EN ARRIÈRE-PLAN
        # ------------------------------------------
 
        update_thread = threading.Thread(
            target=check_for_updates,
            args=(webview,),
            daemon=True
        )
 
        update_thread.start()
 
        # ------------------------------------------
        # DÉMARRER PYWEBVIEW
        # ------------------------------------------
 
        webview.start(debug=False)
 
        # ------------------------------------------
        # APRÈS LA FERMETURE DE LA FENÊTRE
        # ------------------------------------------
 
        with update_lock:
            installer = pending_installer
 
        if installer and installer.is_file():
 
            subprocess.Popen(
                [str(installer)],
                cwd=str(installer.parent),
                shell=False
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
            "Vérifie également que Microsoft Edge WebView2 Runtime "
            "est installé."
        )
 
 
# ==========================================================
# 17. LANCEMENT
# ==========================================================
 
if __name__ == "__main__":
    main()
 