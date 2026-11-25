import math
import re

from django.shortcuts import render

from .calculations import simulate_system

SESSION_KEY = "simulation"
PULSE_WIDTH = 0.1
PULSE_AMPLITUDE = 1
INPUT_TYPES = ("step", "impulse", "ramp")

EXEMPLE = {
    "numerator": "2, 1",
    "denominator": "1, 3, 2",
    "input_type": "step",
    "duration": "10",
}


def parse_coefficients(brut, nom):
    morceaux = [m for m in re.split(r"[,;\s]+", brut.strip()) if m]
    if not morceaux:
        raise ValueError(f"Les coefficients du {nom} sont obligatoires.")
    try:
        valeurs = [float(m) for m in morceaux]
    except ValueError:
        raise ValueError(
            f"Le {nom} contient une valeur qui n’est pas un nombre.")
    if not all(math.isfinite(v) for v in valeurs):
        raise ValueError("Les coefficients doivent être finis.")
    return valeurs


def lire_formulaire(post):
    """Retourne (formulaire brut, simulation validée)."""
    formulaire = {
        "numerator": post.get("numerator", ""),
        "denominator": post.get("denominator", ""),
        "input_type": post.get("input_type", "step"),
        "duration": post.get("duration", ""),
    }
    numerateur = parse_coefficients(formulaire["numerator"], "numérateur")
    denominateur = parse_coefficients(formulaire["denominator"], "dénominateur")

    if denominateur[0] == 0:
        raise ValueError(
            "Le premier coefficient du dénominateur ne peut pas être nul.")
    if all(v == 0 for v in numerateur):
        raise ValueError("Le numérateur ne peut pas être entièrement nul.")
    if len(numerateur) > len(denominateur):
        # on ignore d'abord les zéros de tête du numérateur
        sans_zeros = list(numerateur)
        while sans_zeros and sans_zeros[0] == 0:
            sans_zeros.pop(0)
        if len(sans_zeros) > len(denominateur):
            raise ValueError(
                "Le degré du numérateur ne doit pas dépasser "
                "celui du dénominateur.")
    if formulaire["input_type"] not in INPUT_TYPES:
        raise ValueError("Le type d'entrée sélectionné est invalide.")
    try:
        duree = float(formulaire["duration"])
    except ValueError:
        raise ValueError("La durée doit être un nombre.")
    if not math.isfinite(duree) or duree <= 0 or duree > 100:
        raise ValueError("La durée doit être comprise entre 0 et 100 secondes.")
    if duree <= PULSE_WIDTH:
        raise ValueError("La durée doit être supérieure à 0,1 seconde.")

    simulation = {
        "numerator": numerateur,
        "denominator": denominateur,
        "input_type": formulaire["input_type"],
        "duration": duree,
        "form": formulaire,
    }
    return formulaire, simulation


CLES_SESSION = ("numerator", "denominator", "input_type", "duration", "form")


def donnees_session(request):
    """Simulation enregistrée en session, ou None.

    Une session créée par une ancienne version (clés manquantes) est ignorée
    et supprimée au lieu de provoquer une erreur.
    """
    donnees = request.session.get(SESSION_KEY)
    if not isinstance(donnees, dict) or not all(c in donnees for c in CLES_SESSION):
        request.session.pop(SESSION_KEY, None)
        return None
    return donnees


def formulaire_courant(request):
    donnees = donnees_session(request)
    return donnees["form"] if donnees else dict(EXEMPLE)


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


def _contexte(request, page, avec_images):
    contexte = {"active_page": page, "form": formulaire_courant(request)}
    try:
        contexte["result"] = obtenir_resultats(request, avec_images)
    except ValueError as erreur:
        contexte["error"] = str(erreur)
    except Exception as erreur:  # noqa: BLE001
        contexte["error"] = "Erreur pendant la simulation : " + str(erreur)
    return contexte


def index(request):
    if request.method == "POST":
        try:
            formulaire, simulation = lire_formulaire(request.POST)
            request.session[SESSION_KEY] = simulation
        except ValueError as erreur:
            contexte = {
                "active_page": "simulation",
                "form": {
                    "numerator": request.POST.get("numerator", ""),
                    "denominator": request.POST.get("denominator", ""),
                    "input_type": request.POST.get("input_type", "step"),
                    "duration": request.POST.get("duration", "10"),
                },
                "error": str(erreur),
            }
            return render(request, "simulator/index.html", contexte)

    return render(request, "simulator/index.html",
                  _contexte(request, "simulation", True))


def graphiques(request):
    return render(request, "simulator/graphiques.html",
                  _contexte(request, "graphiques", True))


def indicateurs(request):
    return render(request, "simulator/indicateurs.html",
                  _contexte(request, "indicateurs", False))


def calculs(request):
    return render(request, "simulator/calculs.html",
                  _contexte(request, "calculs", False))


def schema(request):
    return render(request, "simulator/schema.html", {"active_page": "schema"})


def a_propos(request):
    return render(request, "simulator/a_propos.html", {"active_page": "a_propos"})
