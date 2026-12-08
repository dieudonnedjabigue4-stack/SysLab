
"""
Gestion des fichiers de projets SysLab.

- Sauvegarde des projets au format JSON .syslab.
- Vérification du format et de la version.
- Limitation de la taille des fichiers à 5 Mo.
- Écriture temporaire et remplacement atomique.
- Refus des valeurs JSON non standard.
"""

import json
import os
import tempfile

from datetime import datetime
from pathlib import Path


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

PROJECT_EXTENSION = ".syslab"

PROJECT_VERSION = 1

MAX_PROJECT_SIZE = 5 * 1024 * 1024  # 5 Mo

APPLICATION_NAME = "SysLab"


# ==========================================================
# 2. VALIDATION JSON
# ==========================================================

def reject_json_constant(value):
    """
    Refuse les constantes JSON non standard :
    NaN, Infinity et -Infinity.
    """

    raise ValueError(
        f"Valeur JSON non autorisée : {value}"
    )


def validate_project_data(project_data):
    """
    Vérifie que les données principales du projet
    sont bien représentées par un objet JSON.
    """

    if not isinstance(project_data, dict):
        raise ValueError(
            "Les données du projet doivent être un objet."
        )

    try:

        serialized = json.dumps(
            project_data,
            ensure_ascii=False,
            allow_nan=False,
        )

        # Vérifier également que les données peuvent
        # être relues comme un objet JSON.
        decoded = json.loads(
            serialized,
            parse_constant=reject_json_constant,
        )

    except (TypeError, ValueError, RecursionError) as error:

        raise ValueError(
            "Les données du projet ne peuvent pas être "
            "enregistrées au format JSON."
        ) from error

    if not isinstance(decoded, dict):
        raise ValueError(
            "La structure des données du projet est invalide."
        )

    return serialized


# ==========================================================
# 3. VALIDATION DU CHEMIN
# ==========================================================

def normalize_project_path(file_path):
    """
    Vérifie et normalise le chemin du fichier projet.
    """

    if not file_path:
        raise ValueError(
            "Aucun emplacement de sauvegarde n'a été fourni."
        )

    try:
        path = Path(file_path).expanduser()

    except (TypeError, ValueError, OSError) as error:

        raise ValueError(
            "L'emplacement du fichier projet est invalide."
        ) from error

    if path.suffix.lower() != PROJECT_EXTENSION:
        path = path.with_suffix(PROJECT_EXTENSION)

    return path


# ==========================================================
# 4. SAUVEGARDE D'UN PROJET
# ==========================================================

def save_project(file_path, project_data):
    """
    Enregistre les données d'un projet SysLab.

    La sauvegarde est effectuée dans un fichier temporaire
    situé dans le même dossier que le fichier final.

    Le remplacement final utilise os.replace afin d'éviter
    de laisser un fichier partiellement écrit.
    """

    path = normalize_project_path(file_path)

    # ------------------------------------------
    # VALIDER LES DONNÉES
    # ------------------------------------------

    serialized_project = validate_project_data(
        project_data
    )

    document = {
        "application": APPLICATION_NAME,
        "format_version": PROJECT_VERSION,
        "saved_at": datetime.now().astimezone().isoformat(),
        "project": json.loads(serialized_project),
    }

    temporary_path = None

    try:

        # ------------------------------------------
        # CONSTRUIRE LE DOCUMENT JSON
        # ------------------------------------------

        content = json.dumps(
            document,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

        # Vérifier la taille réelle en octets UTF-8.
        content_bytes = content.encode("utf-8")

        if len(content_bytes) > MAX_PROJECT_SIZE:

            raise ValueError(
                "Le projet dépasse la taille maximale autorisée "
                "de 5 Mo."
            )

        # ------------------------------------------
        # PRÉPARER LE DOSSIER
        # ------------------------------------------

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if path.exists() and not path.is_file():

            raise ValueError(
                "L'emplacement choisi n'est pas un fichier valide."
            )

        # ------------------------------------------
        # CRÉER UN FICHIER TEMPORAIRE UNIQUE
        # ------------------------------------------

        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=".syslab_",
            suffix=".tmp",
            dir=str(path.parent),
        )

        temporary_path = Path(temporary_name)

        try:

            with os.fdopen(
                file_descriptor,
                "wb"
            ) as temporary_file:

                temporary_file.write(content_bytes)

                temporary_file.flush()

                os.fsync(temporary_file.fileno())

        except Exception:

            # Fermer le descripteur si fdopen ou l'écriture échoue.
            try:
                os.close(file_descriptor)
            except OSError:
                pass

            raise

        # ------------------------------------------
        # REMPLACEMENT ATOMIQUE
        # ------------------------------------------

        os.replace(
            temporary_path,
            path
        )

        temporary_path = None

        return str(path)

    except (TypeError, ValueError, OSError, RecursionError) as error:

        raise ValueError(
            f"Impossible d'enregistrer le projet : {error}"
        ) from error

    finally:

        # Nettoyer le fichier temporaire en cas d'échec.
        if temporary_path is not None:

            try:

                temporary_path.unlink(
                    missing_ok=True
                )

            except OSError:
                pass


# ==========================================================
# 5. CHARGEMENT D'UN PROJET
# ==========================================================

def load_project(file_path):
    """
    Charge et vérifie un fichier projet SysLab.

    Le contenu est vérifié avant d'être retourné à Django.
    """

    path = normalize_project_path(file_path)

    # ------------------------------------------
    # VÉRIFIER L'EXTENSION
    # ------------------------------------------

    if path.suffix.lower() != PROJECT_EXTENSION:

        raise ValueError(
            "Le fichier doit avoir l'extension .syslab."
        )

    try:

        # ------------------------------------------
        # VÉRIFIER L'EXISTENCE
        # ------------------------------------------

        if not path.is_file():

            raise ValueError(
                "Le fichier projet est introuvable."
            )

        # ------------------------------------------
        # VÉRIFIER LA TAILLE
        # ------------------------------------------

        file_size = path.stat().st_size

        if file_size <= 0:

            raise ValueError(
                "Le fichier projet est vide."
            )

        if file_size > MAX_PROJECT_SIZE:

            raise ValueError(
                "Le fichier projet dépasse la taille maximale "
                "autorisée de 5 Mo."
            )

        # ------------------------------------------
        # LIRE LE CONTENU
        # ------------------------------------------

        content = path.read_text(
            encoding="utf-8"
        )

        document = json.loads(
            content,
            parse_constant=reject_json_constant,
        )

        # ------------------------------------------
        # VÉRIFIER LA STRUCTURE
        # ------------------------------------------

        if not isinstance(document, dict):

            raise ValueError(
                "Le contenu du projet est invalide."
            )

        # ------------------------------------------
        # VÉRIFIER L'APPLICATION
        # ------------------------------------------

        if document.get("application") != APPLICATION_NAME:

            raise ValueError(
                "Ce fichier n'est pas un projet SysLab."
            )

        # ------------------------------------------
        # VÉRIFIER LA VERSION DU FORMAT
        # ------------------------------------------

        format_version = document.get("format_version")

        if (
            isinstance(format_version, bool)
            or not isinstance(format_version, int)
            or format_version != PROJECT_VERSION
        ):

            raise ValueError(
                "Cette version du fichier projet n'est pas prise "
                "en charge par cette version de SysLab."
            )

        # ------------------------------------------
        # VÉRIFIER LA DATE DE SAUVEGARDE
        # ------------------------------------------

        saved_at = document.get("saved_at")

        if not isinstance(saved_at, str) or not saved_at:

            raise ValueError(
                "La date de sauvegarde du projet est invalide."
            )

        try:

            datetime.fromisoformat(saved_at)

        except ValueError as error:

            raise ValueError(
                "La date de sauvegarde du projet est incorrecte."
            ) from error

        # ------------------------------------------
        # VÉRIFIER LES DONNÉES DU PROJET
        # ------------------------------------------

        project_data = document.get("project")

        if not isinstance(project_data, dict):

            raise ValueError(
                "Les données du projet sont invalides."
            )

        # Vérifier que les données ne contiennent
        # aucune valeur JSON non standard.
        validate_project_data(project_data)

        return project_data

    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        RecursionError,
    ) as error:

        raise ValueError(
            f"Impossible de lire le projet : {error}"
        ) from error
