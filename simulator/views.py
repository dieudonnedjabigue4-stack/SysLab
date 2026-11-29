
import math
import re
import uuid

from django.shortcuts import render

from .calculations import simulate_system


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

SESSION_KEY = "simulation"

PULSE_WIDTH = 0.1
PULSE_AMPLITUDE = 1

INPUT_TYPES = ("step", "impulse", "ramp")

MAX_COEFFICIENTS = 30
MAX_COEFFICIENT_VALUE = 1e12
MAX_INPUT_LENGTH = 2000
MAX_DURATION = 100

RUN_ID = uuid.uuid4().hex


EXEMPLE = {
    "numerator": "",
    "denominator": "",
    "input_type": "step",
    "duration": "",
}


CLES_SESSION = (
    "numerator",
    "denominator",
    "input_type",
    "duration",
    "form",
    "run_id",
)


# ==========================================================
# 2. LECTURE ET VALIDATION DES COEFFICIENTS
# ==========================================================

def parse_coefficients(brut, nom):
    if not isinstance(brut, str):
        raise ValueError(
            f"Le champ du {nom} est invalide."
        )

    if len(brut) > MAX_INPUT_LENGTH:
        raise ValueError(
            "Le texte des coefficients est trop long."
        )

    morceaux = [
        m for m in re.split(r"[,;\s]+", brut.strip()) if m
    ]

    if not morceaux:
        raise ValueError(
            f"Les coefficients du {nom} sont obligatoires."
        )

    if len(morceaux) > MAX_COEFFICIENTS:
        raise ValueError(
            f"Maximum autorisé : {MAX_COEFFICIENTS} "
            "coefficients par polynôme."
        )

    try:
        valeurs = [float(m) for m in morceaux]
    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            f"Le {nom} contient une valeur qui n’est pas un nombre."
        )

    if not all(math.isfinite(v) for v in valeurs):
        raise ValueError(
            "Les coefficients doivent être des nombres finis."
        )

    if any(abs(v) > MAX_COEFFICIENT_VALUE for v in valeurs):
        raise ValueError(
            "Un ou plusieurs coefficients sont trop grands."
        )

    return valeurs


# ==========================================================
# 3. VALIDATION DU FORMULAIRE
# ==========================================================

def lire_formulaire(post):

    formulaire = {
        "numerator": post.get("numerator", ""),
        "denominator": post.get("denominator", ""),
        "input_type": post.get("input_type", "step"),
        "duration": post.get("duration", ""),
    }

    numerateur = parse_coefficients(
        formulaire["numerator"],
        "numérateur"
    )

    denominateur = parse_coefficients(
        formulaire["denominator"],
        "dénominateur"
    )

    if denominateur[0] == 0:
        raise ValueError(
            "Le premier coefficient du dénominateur "
            "ne peut pas être nul."
        )

    if all(v == 0 for v in numerateur):
        raise ValueError(
            "Le numérateur ne peut pas être entièrement nul."
        )

    # Suppression des zéros placés avant le premier
    # coefficient non nul du numérateur.
    num_reduit = list(numerateur)

    while num_reduit and num_reduit[0] == 0:
        num_reduit.pop(0)

    den_reduit = list(denominateur)

    while len(den_reduit) > 1 and den_reduit[0] == 0:
        den_reduit.pop(0)

    if len(num_reduit) > len(den_reduit):
        raise ValueError(
            "Le degré du numérateur ne doit pas dépasser "
            "celui du dénominateur."
        )

    if formulaire["input_type"] not in INPUT_TYPES:
        raise ValueError(
            "Le type d'entrée sélectionné est invalide."
        )

    try:
        duree = float(formulaire["duration"])
    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            "La durée doit être un nombre valide."
        )

    if (
        not math.isfinite(duree)
        or duree <= 0
        or duree > MAX_DURATION
    ):
        raise ValueError(
            f"La durée doit être comprise entre 0 et "
            f"{MAX_DURATION} secondes."
        )

    if duree <= PULSE_WIDTH:
        raise ValueError(
            "La durée doit être supérieure à 0,1 seconde."
        )

    simulation = {
        "numerator": numerateur,
        "denominator": denominateur,
        "input_type": formulaire["input_type"],
        "duration": duree,
        "form": formulaire,
        "run_id": RUN_ID,
    }

    return formulaire, simulation


# ==========================================================
# 4. VALIDATION DES DONNÉES DE SESSION
# ==========================================================

def donnees_session(request):

    donnees = request.session.get(SESSION_KEY)

    if not isinstance(donnees, dict):
        request.session.pop(SESSION_KEY, None)
        return None

    if not all(cle in donnees for cle in CLES_SESSION):
        request.session.pop(SESSION_KEY, None)
        return None

    if donnees.get("run_id") != RUN_ID:
        request.session.pop(SESSION_KEY, None)
        return None

    numerateur = donnees.get("numerator")
    denominateur = donnees.get("denominator")
    input_type = donnees.get("input_type")
    duree = donnees.get("duration")
    formulaire = donnees.get("form")

    if not isinstance(numerateur, list):
        request.session.pop(SESSION_KEY, None)
        return None

    if not isinstance(denominateur, list):
        request.session.pop(SESSION_KEY, None)
        return None

    if (
        not 1 <= len(numerateur) <= MAX_COEFFICIENTS
        or not 1 <= len(denominateur) <= MAX_COEFFICIENTS
    ):
        request.session.pop(SESSION_KEY, None)
        return None

    if not isinstance(formulaire, dict):
        request.session.pop(SESSION_KEY, None)
        return None

    if not all(
        isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
        and abs(v) <= MAX_COEFFICIENT_VALUE
        for v in numerateur + denominateur
    ):
        request.session.pop(SESSION_KEY, None)
        return None

    if denominateur[0] == 0:
        request.session.pop(SESSION_KEY, None)
        return None

    if all(v == 0 for v in numerateur):
        request.session.pop(SESSION_KEY, None)
        return None

    if input_type not in INPUT_TYPES:
        request.session.pop(SESSION_KEY, None)
        return None

    if (
        not isinstance(duree, (int, float))
        or isinstance(duree, bool)
        or not math.isfinite(duree)
        or not 0 < duree <= MAX_DURATION
        or duree <= PULSE_WIDTH
    ):
        request.session.pop(SESSION_KEY, None)
        return None

    if not all(
        cle in formulaire
        for cle in (
            "numerator",
            "denominator",
            "input_type",
            "duration",
        )
    ):
        request.session.pop(SESSION_KEY, None)
        return None

    if (
        not isinstance(formulaire["numerator"], str)
        or not isinstance(formulaire["denominator"], str)
        or not isinstance(formulaire["input_type"], str)
        or not isinstance(formulaire["duration"], str)
    ):
        request.session.pop(SESSION_KEY, None)
        return None

    return donnees


# ==========================================================
# 5. RÉCUPÉRATION DU FORMULAIRE ET DES RÉSULTATS
# ==========================================================

def formulaire_courant(request):

    donnees = donnees_session(request)

    if donnees:
        return donnees["form"]

    return dict(EXEMPLE)


def obtenir_resultats(request, avec_images=True):

    donnees = donnees_session(request)

    if not donnees:
        return None

    return simulate_system(
        donnees["numerator"],
        donnees["denominator"],
        donnees["input_type"],
        donnees["duration"],
        PULSE_AMPLITUDE,
        PULSE_WIDTH,
        with_images=avec_images,
    )


# ==========================================================
# 6. GESTION DES ERREURS
# ==========================================================

def _contexte(request, page, avec_images):

    contexte = {
        "active_page": page,
        "form": formulaire_courant(request),
    }

    try:
        contexte["result"] = obtenir_resultats(
            request,
            avec_images
        )

    except ValueError as erreur:
        # Les erreurs de validation sont compréhensibles
        # et peuvent être affichées à l'utilisateur.
        contexte["error"] = str(erreur)

    except Exception:
        # Ne jamais exposer les détails internes
        # de Python, Django ou SciPy à l'utilisateur.
        contexte["error"] = (
            "Une erreur est survenue pendant la simulation. "
            "Vérifiez les paramètres et réessayez."
        )

    return contexte


# ==========================================================
# 7. PAGE PRINCIPALE
# ==========================================================

def index(request):

    if request.method == "POST":

        try:
            formulaire, simulation = lire_formulaire(
                request.POST
            )

            request.session[SESSION_KEY] = simulation

            # Renouvellement de la clé de session
            # après une opération réussie.
            request.session.cycle_key()

        except ValueError as erreur:

            contexte = {
                "active_page": "simulation",
                "form": {
                    "numerator": request.POST.get(
                        "numerator", ""
                    ),
                    "denominator": request.POST.get(
                        "denominator", ""
                    ),
                    "input_type": request.POST.get(
                        "input_type", "step"
                    ),
                    "duration": request.POST.get(
                        "duration", ""
                    ),
                },
                "error": str(erreur),
            }

            return render(
                request,
                "simulator/index.html",
                contexte
            )

    return render(
        request,
        "simulator/index.html",
        _contexte(request, "simulation", True)
    )


# ==========================================================
# 8. PAGE DES GRAPHIQUES
# ==========================================================

def graphiques(request):

    return render(
        request,
        "simulator/graphiques.html",
        _contexte(request, "graphiques", True)
    )


# ==========================================================
# 9. PAGE DES INDICATEURS
# ==========================================================

def indicateurs(request):

    return render(
        request,
        "simulator/indicateurs.html",
        _contexte(request, "indicateurs", False)
    )


# ==========================================================
# 10. PAGE DES CALCULS
# ==========================================================

def calculs(request):

    return render(
        request,
        "simulator/calculs.html",
        _contexte(request, "calculs", False)
    )


# ==========================================================
# 11. PAGE DU SCHÉMA
# ==========================================================

def schema(request):

    contexte = _contexte(
        request,
        "schema",
        False
    )

    donnees = donnees_session(request)

    contexte["has_simulation"] = (
        donnees is not None
        and contexte.get("result") is not None
    )

    if contexte["has_simulation"]:

        numerateur = donnees["numerator"]
        denominateur = donnees["denominator"]

        contexte["numerator_display"] = " ; ".join(
            f"{v:g}" for v in numerateur
        )

        contexte["denominator_display"] = " ; ".join(
            f"{v:g}" for v in denominateur
        )

        den_reduit = list(denominateur)

        while len(den_reduit) > 1 and den_reduit[0] == 0:
            den_reduit.pop(0)

        contexte["system_order"] = len(den_reduit) - 1

        contexte["input_type_display"] = {
            "step": "Échelon",
            "impulse": "Impulsion",
            "ramp": "Rampe",
        }.get(
            donnees["input_type"],
            "Inconnue"
        )

    return render(
        request,
        "simulator/schema.html",
        contexte
    )


# ==========================================================
# 12. PAGE À PROPOS
# ==========================================================

def a_propos(request):

    return render(
        request,
        "simulator/a_propos.html",
        {
            "active_page": "a_propos"
        }
    )
