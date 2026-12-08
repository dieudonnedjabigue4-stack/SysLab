
"""
Vues principales de SysLab.

Fonctionnalités :
- Simulation des systèmes linéaires.
- Affichage des résultats et graphiques.
- Calcul des correcteurs P, PI, PD et PID.
- Comparaison de systèmes.
- Gestion de l'historique.
- Exportation et importation des projets.
- Validation des données reçues et des sessions.
"""

import json
import logging
import math
import re
import uuid

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET

from .models import SimulationHistory


logger = logging.getLogger(__name__)


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

SESSION_KEY = "simulation"
SESSION_CORRECTION_KEY = "correction_comparaison"
SESSION_SYSTEME_B_KEY = "comparaison_systeme_b"

PULSE_WIDTH = 0.1
PULSE_AMPLITUDE = 1

INPUT_TYPES = ("step", "impulse", "ramp")
CORRECTOR_TYPES = ("P", "PI", "PD", "PID")

MAX_COEFFICIENTS = 30
MAX_COEFFICIENT_VALUE = 1e12
MAX_INPUT_LENGTH = 2000
MAX_DURATION = 100
MAX_PROJECT_SIZE = 5 * 1024 * 1024

EXEMPLE = {
    "numerator": "",
    "denominator": "",
    "input_type": "step",
    "duration": "",
}

CLES_FORMULAIRE = (
    "numerator",
    "denominator",
    "input_type",
    "duration",
)

CLES_SESSION = (
    "numerator",
    "denominator",
    "input_type",
    "duration",
    "form",
    "run_id",
)


# ==========================================================
# 2. VALIDATION DES DONNÉES NUMÉRIQUES
# ==========================================================

def _nombre_valide(valeur, maximum=MAX_COEFFICIENT_VALUE):
    """Vérifie qu'une valeur est un nombre fini et borné."""

    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and math.isfinite(valeur)
        and abs(valeur) <= maximum
    )


def parse_coefficients(brut, nom):
    """Transforme une chaîne de coefficients en liste de nombres."""

    if not isinstance(brut, str):
        raise ValueError(
            f"Le champ du {nom} est invalide."
        )

    if len(brut) > MAX_INPUT_LENGTH:
        raise ValueError(
            "Le texte des coefficients est trop long."
        )

    morceaux = [
        morceau
        for morceau in re.split(r"[,;\s]+", brut.strip())
        if morceau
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
        valeurs = [float(morceau) for morceau in morceaux]

    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            f"Le {nom} contient une valeur qui n'est pas un nombre."
        )

    if not all(_nombre_valide(v) for v in valeurs):
        raise ValueError(
            "Les coefficients doivent être des nombres finis "
            "et ne pas dépasser la limite autorisée."
        )

    return valeurs


def valider_polynomes(numerateur, denominateur, nom="système"):
    """
    Vérifie les listes de coefficients d'une fonction de transfert.

    Les coefficients sont supposés ordonnés par puissances
    décroissantes de s.
    """

    if not isinstance(numerateur, list):
        raise ValueError(
            f"Le numérateur du {nom} est invalide."
        )

    if not isinstance(denominateur, list):
        raise ValueError(
            f"Le dénominateur du {nom} est invalide."
        )

    if not 1 <= len(numerateur) <= MAX_COEFFICIENTS:
        raise ValueError(
            f"Le numérateur du {nom} doit contenir entre 1 "
            f"et {MAX_COEFFICIENTS} coefficients."
        )

    if not 1 <= len(denominateur) <= MAX_COEFFICIENTS:
        raise ValueError(
            f"Le dénominateur du {nom} doit contenir entre 1 "
            f"et {MAX_COEFFICIENTS} coefficients."
        )

    if not all(_nombre_valide(v) for v in numerateur + denominateur):
        raise ValueError(
            f"Les coefficients du {nom} sont invalides."
        )

    if denominateur[0] == 0:
        raise ValueError(
            f"Le premier coefficient du dénominateur du {nom} "
            "ne peut pas être nul."
        )

    if all(v == 0 for v in numerateur):
        raise ValueError(
            f"Le numérateur du {nom} ne peut pas être entièrement nul."
        )

    num_reduit = list(numerateur)

    while num_reduit and num_reduit[0] == 0:
        num_reduit.pop(0)

    den_reduit = list(denominateur)

    while len(den_reduit) > 1 and den_reduit[0] == 0:
        den_reduit.pop(0)

    if len(num_reduit) > len(den_reduit):
        raise ValueError(
            f"Le degré du numérateur du {nom} ne doit pas dépasser "
            "celui de son dénominateur."
        )

    return True


# ==========================================================
# 3. VALIDATION DU FORMULAIRE
# ==========================================================

def lire_formulaire(post):
    """Valide les données du formulaire de simulation."""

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

    valider_polynomes(numerateur, denominateur)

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
        or duree <= PULSE_WIDTH
        or duree > MAX_DURATION
    ):
        raise ValueError(
            f"La durée doit être supérieure à {PULSE_WIDTH} "
            f"seconde et ne pas dépasser {MAX_DURATION} secondes."
        )

    simulation = {
        "numerator": numerateur,
        "denominator": denominateur,
        "input_type": formulaire["input_type"],
        "duration": duree,
        "form": formulaire,
        "run_id": uuid.uuid4().hex,
    }

    return formulaire, simulation


# ==========================================================
# 4. VALIDATION DES DONNÉES DE SESSION
# ==========================================================

def donnees_session(request):
    """Récupère et valide la simulation enregistrée en session."""

    donnees = request.session.get(SESSION_KEY)

    def invalider_session():
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        request.session.pop(SESSION_SYSTEME_B_KEY, None)
        return None

    if not isinstance(donnees, dict):
        return invalider_session()

    if not all(cle in donnees for cle in CLES_SESSION):
        return invalider_session()

    numerateur = donnees.get("numerator")
    denominateur = donnees.get("denominator")
    input_type = donnees.get("input_type")
    duree = donnees.get("duration")
    formulaire = donnees.get("form")
    run_id = donnees.get("run_id")

    if (
        not isinstance(run_id, str)
        or not re.fullmatch(r"[0-9a-f]{32}", run_id)
    ):
        return invalider_session()

    try:
        valider_polynomes(numerateur, denominateur)

    except (ValueError, TypeError):
        return invalider_session()

    if input_type not in INPUT_TYPES:
        return invalider_session()

    if (
        not _nombre_valide(duree, MAX_DURATION)
        or duree <= PULSE_WIDTH
    ):
        return invalider_session()

    if not isinstance(formulaire, dict):
        return invalider_session()

    if not all(cle in formulaire for cle in CLES_FORMULAIRE):
        return invalider_session()

    if not all(
        isinstance(formulaire[cle], str)
        for cle in CLES_FORMULAIRE
    ):
        return invalider_session()

    # Vérifier que le formulaire correspond aux données numériques.
    try:
        num_form = parse_coefficients(
            formulaire["numerator"],
            "numérateur"
        )

        den_form = parse_coefficients(
            formulaire["denominator"],
            "dénominateur"
        )

        if (
            num_form != numerateur
            or den_form != denominateur
            or formulaire["input_type"] != input_type
            or float(formulaire["duration"]) != duree
        ):
            return invalider_session()

    except (ValueError, TypeError, OverflowError):
        return invalider_session()

    return donnees


# ==========================================================
# 5. FORMULAIRE ET RÉSULTATS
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

    from .calculations import simulate_system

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
# 6. VALIDATION D'UN CORRECTEUR EN SESSION
# ==========================================================

def obtenir_correction_session(request, donnees):

    correction = request.session.get(
        SESSION_CORRECTION_KEY
    )

    if not isinstance(correction, dict):
        return None

    if correction.get("run_id") != donnees["run_id"]:
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    type_correcteur = correction.get("type_correcteur")

    if type_correcteur not in CORRECTOR_TYPES:
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    gains = {}

    for nom in ("kp", "ki", "kd"):

        valeur = correction.get(nom)

        if not _nombre_valide(valeur):
            request.session.pop(SESSION_CORRECTION_KEY, None)
            return None

        gains[nom] = float(valeur)

    from .calculations import simuler_avec_correcteur

    return simuler_avec_correcteur(
        donnees["numerator"],
        donnees["denominator"],
        type_correcteur,
        gains["kp"],
        gains["ki"],
        gains["kd"],
        donnees["duration"],
    )


# ==========================================================
# 7. CONTEXTE COMMUN DES PAGES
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
        contexte["error"] = str(erreur)

    except Exception:
        logger.exception("Erreur pendant une simulation.")
        contexte["error"] = (
            "Une erreur est survenue pendant la simulation. "
            "Vérifiez les paramètres et réessayez."
        )

    return contexte


# ==========================================================
# 8. PAGE PRINCIPALE
# ==========================================================

def index(request):

    if request.method == "POST":

        try:
            formulaire, simulation = lire_formulaire(
                request.POST
            )

            request.session[SESSION_KEY] = simulation
            request.session.pop(SESSION_CORRECTION_KEY, None)
            request.session.pop(SESSION_SYSTEME_B_KEY, None)

            try:
                SimulationHistory.objects.create(
                    numerateur=simulation["numerator"],
                    denominateur=simulation["denominator"],
                    type_reponse=simulation["input_type"],
                    duree=simulation["duration"],
                )

            except Exception:
                logger.exception(
                    "Impossible d'enregistrer la simulation dans l'historique."
                )

            request.session.cycle_key()

            return redirect("index")

        except ValueError as erreur:

            contexte = {
                "active_page": "simulation",
                "form": {
                    "numerator": request.POST.get("numerator", ""),
                    "denominator": request.POST.get("denominator", ""),
                    "input_type": request.POST.get("input_type", "step"),
                    "duration": request.POST.get("duration", ""),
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
# 9. PAGES DE RÉSULTATS
# ==========================================================

def graphiques(request):
    return render(
        request,
        "simulator/graphiques.html",
        _contexte(request, "graphiques", True)
    )


def indicateurs(request):
    return render(
        request,
        "simulator/indicateurs.html",
        _contexte(request, "indicateurs", False)
    )


def calculs(request):
    return render(
        request,
        "simulator/calculs.html",
        _contexte(request, "calculs", False)
    )


def schema(request):

    contexte = _contexte(request, "schema", False)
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
        }[donnees["input_type"]]

    return render(
        request,
        "simulator/schema.html",
        contexte
    )


def a_propos(request):
    return render(
        request,
        "simulator/a_propos.html",
        {"active_page": "a_propos"}
    )


def frequentiel(request):
    return render(
        request,
        "simulator/frequentiel.html",
        _contexte(request, "frequentiel", True)
    )


# ==========================================================
# 10. CORRECTEURS P, PI, PD ET PID
# ==========================================================

def correcteurs(request):

    contexte = {
        "active_page": "correcteurs",
        "has_simulation": False,
        "corrector_type": "P",
        "kp": "",
        "ki": "",
        "kd": "",
    }

    donnees = donnees_session(request)

    if not donnees:
        contexte["error"] = (
            "Aucune simulation initiale trouvée. "
            "Veuillez d'abord lancer une simulation."
        )

        return render(
            request,
            "simulator/correcteurs.html",
            contexte
        )

    contexte["has_simulation"] = True

    contexte["numerator_display"] = " ; ".join(
        f"{v:g}" for v in donnees["numerator"]
    )

    contexte["denominator_display"] = " ; ".join(
        f"{v:g}" for v in donnees["denominator"]
    )

    contexte["duration"] = donnees["duration"]

    correction_session = request.session.get(
        SESSION_CORRECTION_KEY
    )

    if (
        isinstance(correction_session, dict)
        and correction_session.get("run_id") == donnees["run_id"]
    ):

        contexte["corrector_type"] = correction_session.get(
            "type_correcteur", "P"
        )

        contexte["kp"] = correction_session.get("kp", "")
        contexte["ki"] = correction_session.get("ki", "")
        contexte["kd"] = correction_session.get("kd", "")

        try:
            contexte["correction"] = obtenir_correction_session(
                request,
                donnees
            )

        except Exception:
            logger.exception(
                "Impossible de récupérer la correction en session."
            )

            contexte["error"] = (
                "Impossible de récupérer la correction précédente."
            )

    if request.method == "POST":

        type_correcteur = request.POST.get(
            "type_correcteur", "P"
        ).upper()

        contexte["corrector_type"] = type_correcteur
        contexte["kp"] = request.POST.get("kp", "")
        contexte["ki"] = request.POST.get("ki", "")
        contexte["kd"] = request.POST.get("kd", "")

        try:

            if type_correcteur not in CORRECTOR_TYPES:
                raise ValueError(
                    "Veuillez sélectionner un correcteur valide."
                )

            def lire_gain(nom, obligatoire):

                valeur = request.POST.get(nom, "").strip()

                if not valeur:
                    if obligatoire:
                        raise ValueError(
                            f"Le gain {nom.upper()} est obligatoire."
                        )
                    return 0.0

                try:
                    nombre = float(valeur)

                except (ValueError, TypeError, OverflowError):
                    raise ValueError(
                        f"Le gain {nom.upper()} doit être un nombre."
                    )

                if not _nombre_valide(nombre):
                    raise ValueError(
                        f"Le gain {nom.upper()} est invalide "
                        "ou trop grand."
                    )

                return nombre

            kp = lire_gain("kp", True)
            ki = lire_gain(
                "ki",
                type_correcteur in ("PI", "PID")
            )
            kd = lire_gain(
                "kd",
                type_correcteur in ("PD", "PID")
            )

            from .calculations import simuler_avec_correcteur

            correction = simuler_avec_correcteur(
                donnees["numerator"],
                donnees["denominator"],
                type_correcteur,
                kp,
                ki,
                kd,
                donnees["duration"],
            )

            contexte["correction"] = correction

            request.session[SESSION_CORRECTION_KEY] = {
                "run_id": donnees["run_id"],
                "type_correcteur": type_correcteur,
                "kp": kp,
                "ki": ki,
                "kd": kd,
            }

            request.session.modified = True

            contexte["success"] = (
                "La simulation avec correcteur a été réalisée."
            )

        except ValueError as erreur:
            contexte["error"] = str(erreur)

        except Exception:
            logger.exception(
                "Erreur pendant le calcul d'un correcteur."
            )

            contexte["error"] = (
                "Une erreur est survenue pendant le calcul "
                "du système corrigé. Vérifiez les paramètres."
            )

    return render(
        request,
        "simulator/correcteurs.html",
        contexte
    )


# ==========================================================
# 11. COMPARAISON DES SYSTÈMES
# ==========================================================

def comparaison(request):

    contexte = {
        "active_page": "comparaison",
        "has_simulation": False,
        "has_correction": False,
        "comparaison": None,
        "correction": None,
        "error": None,
        "success": None,
        "numerator_b": "",
        "denominator_b": "",
    }

    donnees = donnees_session(request)

    if not donnees:
        contexte["error"] = (
            "Veuillez d'abord effectuer une simulation "
            "sur la page principale."
        )

        return render(
            request,
            "simulator/comparaison.html",
            contexte
        )

    contexte["has_simulation"] = True

    contexte["numerator_display"] = " ; ".join(
        f"{v:g}" for v in donnees["numerator"]
    )

    contexte["denominator_display"] = " ; ".join(
        f"{v:g}" for v in donnees["denominator"]
    )

    contexte["duration"] = donnees["duration"]

    systeme_b_session = request.session.get(
        SESSION_SYSTEME_B_KEY
    )

    if isinstance(systeme_b_session, dict):

        contexte["numerator_b"] = ", ".join(
            str(v) for v in systeme_b_session.get("numerator", [])
        )

        contexte["denominator_b"] = ", ".join(
            str(v) for v in systeme_b_session.get("denominator", [])
        )

    try:

        from .calculations import comparer_systemes

        correction = obtenir_correction_session(
            request,
            donnees
        )

        contexte["correction"] = correction
        contexte["has_correction"] = correction is not None

        if correction is not None:

            num_b = correction["numerateur_corrige"]
            den_b = correction["denominateur_corrige"]

            valider_polynomes(
                num_b,
                den_b,
                "système corrigé"
            )

            nom_a = "Système initial"
            nom_b = "Système corrigé"

        elif request.method == "POST":

            numerator_b = request.POST.get("numerator_b", "")
            denominator_b = request.POST.get("denominator_b", "")

            contexte["numerator_b"] = numerator_b
            contexte["denominator_b"] = denominator_b

            num_b = parse_coefficients(
                numerator_b,
                "numérateur du deuxième système"
            )

            den_b = parse_coefficients(
                denominator_b,
                "dénominateur du deuxième système"
            )

            valider_polynomes(
                num_b,
                den_b,
                "deuxième système"
            )

            request.session[SESSION_SYSTEME_B_KEY] = {
                "numerator": num_b,
                "denominator": den_b,
            }

            request.session.modified = True

            nom_a = "Système initial"
            nom_b = "Deuxième système"

        elif isinstance(systeme_b_session, dict):

            num_b = systeme_b_session.get("numerator")
            den_b = systeme_b_session.get("denominator")

            valider_polynomes(
                num_b,
                den_b,
                "deuxième système"
            )

            nom_a = "Système initial"
            nom_b = "Deuxième système"

        else:
            return render(
                request,
                "simulator/comparaison.html",
                contexte
            )

        resultat = comparer_systemes(
            donnees["numerator"],
            donnees["denominator"],
            num_b,
            den_b,
            donnees["duration"],
            nom_a,
            nom_b
        )

        contexte["comparaison"] = resultat

        contexte["success"] = (
            "La comparaison des deux systèmes "
            "a été réalisée avec succès."
        )

    except ValueError as erreur:
        contexte["error"] = str(erreur)

    except Exception:
        logger.exception(
            "Erreur pendant la comparaison des systèmes."
        )

        contexte["error"] = (
            "Une erreur est survenue pendant la comparaison. "
            "Vérifiez les paramètres des deux systèmes."
        )

    return render(
        request,
        "simulator/comparaison.html",
        contexte
    )


# ==========================================================
# 12. GUIDE ET HISTORIQUE
# ==========================================================

def guide(request):
    return render(
        request,
        "simulator/guide.html",
        {"active_page": "guide"}
    )


def historique(request):

    simulations = SimulationHistory.objects.all()

    return render(
        request,
        "simulator/historique.html",
        {
            "active_page": "historique",
            "simulations": simulations,
        }
    )


@require_POST
def supprimer_simulation(request, simulation_id):

    simulation = get_object_or_404(
        SimulationHistory,
        id=simulation_id
    )

    simulation.delete()

    return redirect("historique")


@require_POST
def supprimer_tout_historique(request):

    SimulationHistory.objects.all().delete()

    return redirect("historique")


# ==========================================================
# 13. EXPORTATION DES RÉSULTATS
# ==========================================================

def exportation(request):

    return render(
        request,
        "simulator/fonctionnalite_a_venir.html",
        {
            "active_page": "exportation",
            "titre": "Exportation des résultats",
            "description": (
                "Exportation des résultats, graphiques "
                "et rapports de simulation."
            ),
        }
    )


# ==========================================================
# 14. EXPORTATION DES DONNÉES D'UN PROJET
# ==========================================================

@require_GET
def exporter_projet(request):
    """
    Prépare les données de la session pour la sauvegarde
    au format .syslab.

    L'historique SQLite n'est pas exporté.
    """

    donnees = donnees_session(request)

    if not donnees:
        return JsonResponse(
            {
                "success": False,
                "message": "Aucune simulation à enregistrer.",
            },
            status=400
        )

    correction = request.session.get(
        SESSION_CORRECTION_KEY
    )

    if correction is not None:
        if not isinstance(correction, dict):
            correction = None

        elif correction.get("run_id") != donnees["run_id"]:
            correction = None

    systeme_b = request.session.get(
        SESSION_SYSTEME_B_KEY
    )

    if systeme_b is not None:

        try:
            valider_polynomes(
                systeme_b.get("numerator"),
                systeme_b.get("denominator"),
                "deuxième système"
            )

        except (ValueError, AttributeError):
            systeme_b = None

    projet = {
        "simulation": {
            "numerator": donnees["numerator"],
            "denominator": donnees["denominator"],
            "input_type": donnees["input_type"],
            "duration": donnees["duration"],
        },
        "correction": correction,
        "systeme_b": systeme_b,
    }

    return JsonResponse({
        "success": True,
        "project": projet,
    })


# ==========================================================
# 15. IMPORTATION DES DONNÉES D'UN PROJET
# ==========================================================

@require_POST
def importer_projet(request):
    """
    Vérifie les données reçues et restaure le projet
    dans la session Django.

    Toutes les données sont validées avant modification
    de la session.
    """

    try:

        # ----------------------------------------------
        # TAILLE DE LA REQUÊTE
        # ----------------------------------------------

        if len(request.body) > MAX_PROJECT_SIZE:
            raise ValueError(
                "Le fichier projet est trop volumineux."
            )

        # ----------------------------------------------
        # LECTURE JSON
        # ----------------------------------------------

        try:
            document = json.loads(
                request.body.decode("utf-8"),
                parse_constant=lambda valeur: (
                    (_ for _ in ()).throw(
                        ValueError(
                            f"Valeur JSON non autorisée : {valeur}"
                        )
                    )
                ),
            )

        except (UnicodeError, json.JSONDecodeError):
            raise ValueError(
                "Le fichier projet ne contient pas un JSON valide."
            )

        if not isinstance(document, dict):
            raise ValueError(
                "Le contenu du projet est invalide."
            )

        projet = document.get("project")

        if not isinstance(projet, dict):
            raise ValueError(
                "Les données du projet sont invalides."
            )

        # ----------------------------------------------
        # SIMULATION PRINCIPALE
        # ----------------------------------------------

        simulation_data = projet.get("simulation")

        if not isinstance(simulation_data, dict):
            raise ValueError(
                "La simulation est absente du projet."
            )

        numerateur_data = simulation_data.get("numerator")
        denominateur_data = simulation_data.get("denominator")

        # Ne pas convertir arbitrairement les objets en texte.
        if (
            not isinstance(numerateur_data, list)
            or not isinstance(denominateur_data, list)
        ):
            raise ValueError(
                "Les coefficients de la simulation sont invalides."
            )

        # Les valeurs doivent être de vrais nombres.
        if not all(_nombre_valide(v) for v in numerateur_data):
            raise ValueError(
                "Le numérateur du projet contient une valeur invalide."
            )

        if not all(_nombre_valide(v) for v in denominateur_data):
            raise ValueError(
                "Le dénominateur du projet contient une valeur invalide."
            )

        input_type = simulation_data.get("input_type")
        duration = simulation_data.get("duration")

        formulaire, simulation = lire_formulaire({
            "numerator": ", ".join(
                str(v) for v in numerateur_data
            ),
            "denominator": ", ".join(
                str(v) for v in denominateur_data
            ),
            "input_type": input_type,
            "duration": str(duration),
        })

        # ----------------------------------------------
        # CORRECTEUR
        # ----------------------------------------------

        correction = projet.get("correction")

        if correction is not None:

            if not isinstance(correction, dict):
                raise ValueError(
                    "Les données du correcteur sont invalides."
                )

            type_correcteur = correction.get(
                "type_correcteur"
            )

            if type_correcteur not in CORRECTOR_TYPES:
                raise ValueError(
                    "Le type de correcteur est invalide."
                )

            gains = {}

            for nom in ("kp", "ki", "kd"):

                valeur = correction.get(nom)

                if not _nombre_valide(valeur):
                    raise ValueError(
                        f"Le gain {nom.upper()} est invalide."
                    )

                gains[nom] = float(valeur)

            correction = {
                "run_id": simulation["run_id"],
                "type_correcteur": type_correcteur,
                "kp": gains["kp"],
                "ki": gains["ki"],
                "kd": gains["kd"],
            }

        # ----------------------------------------------
        # DEUXIÈME SYSTÈME
        # ----------------------------------------------

        systeme_b = projet.get("systeme_b")

        if systeme_b is not None:

            if not isinstance(systeme_b, dict):
                raise ValueError(
                    "Les données du deuxième système sont invalides."
                )

            numerateur_b = systeme_b.get("numerator")
            denominateur_b = systeme_b.get("denominator")

            if (
                not isinstance(numerateur_b, list)
                or not isinstance(denominateur_b, list)
            ):
                raise ValueError(
                    "Les coefficients du deuxième système sont invalides."
                )

            if not all(_nombre_valide(v) for v in numerateur_b):
                raise ValueError(
                    "Le numérateur du deuxième système est invalide."
                )

            if not all(_nombre_valide(v) for v in denominateur_b):
                raise ValueError(
                    "Le dénominateur du deuxième système est invalide."
                )

            valider_polynomes(
                numerateur_b,
                denominateur_b,
                "deuxième système"
            )

            systeme_b = {
                "numerator": numerateur_b,
                "denominator": denominateur_b,
            }

        # ----------------------------------------------
        # RESTAURATION DE LA SESSION
        # ----------------------------------------------

        # La session n'est modifiée qu'après validation
        # de toutes les données du projet.

        request.session[SESSION_KEY] = simulation

        if correction is not None:
            request.session[SESSION_CORRECTION_KEY] = correction
        else:
            request.session.pop(
                SESSION_CORRECTION_KEY,
                None
            )

        if systeme_b is not None:
            request.session[SESSION_SYSTEME_B_KEY] = systeme_b
        else:
            request.session.pop(
                SESSION_SYSTEME_B_KEY,
                None
            )

        request.session.cycle_key()
        request.session.modified = True

        return JsonResponse({
            "success": True,
            "message": "Le projet SysLab a été restauré.",
        })

    except ValueError as erreur:

        return JsonResponse(
            {
                "success": False,
                "message": str(erreur),
            },
            status=400
        )

    except Exception:
        logger.exception(
            "Erreur interne pendant l'importation d'un projet."
        )

        return JsonResponse(
            {
                "success": False,
                "message": (
                    "Une erreur interne est survenue pendant "
                    "l'importation du projet."
                ),
            },
            status=500
        )
