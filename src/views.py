
import math
import re
import uuid

from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from .models import SimulationHistory


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

SESSION_KEY = "simulation"
SESSION_CORRECTION_KEY = "correction_comparaison"

PULSE_WIDTH = 0.1
PULSE_AMPLITUDE = 1

INPUT_TYPES = ("step", "impulse", "ramp")

MAX_COEFFICIENTS = 30
MAX_COEFFICIENT_VALUE = 1e12
MAX_INPUT_LENGTH = 2000
MAX_DURATION = 100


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
# 2. FORMATAGE DES COEFFICIENTS
# ==========================================================

def formater_coefficients(coefficients):
    """
    Transforme une liste de coefficients en texte
    avec une virgule et un espace entre chaque valeur.

    Exemple :
    [1, 2, 3] devient "1, 2, 3"
    """

    return ", ".join(
        format(float(valeur), ".15g")
        for valeur in coefficients
    )


# ==========================================================
# 3. LECTURE ET VALIDATION DES COEFFICIENTS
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
# 4. VALIDATION DU FORMULAIRE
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
        "run_id": uuid.uuid4().hex,
    }

    return formulaire, simulation


# ==========================================================
# 5. VALIDATION DES DONNÉES DE SESSION
# ==========================================================

def donnees_session(request):

    donnees = request.session.get(SESSION_KEY)

    if not isinstance(donnees, dict):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if not all(cle in donnees for cle in CLES_SESSION):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    numerateur = donnees.get("numerator")
    denominateur = donnees.get("denominator")
    input_type = donnees.get("input_type")
    duree = donnees.get("duration")
    formulaire = donnees.get("form")
    run_id = donnees.get("run_id")

    if not isinstance(run_id, str) or not run_id:
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if not isinstance(numerateur, list):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if not isinstance(denominateur, list):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if (
        not 1 <= len(numerateur) <= MAX_COEFFICIENTS
        or not 1 <= len(denominateur) <= MAX_COEFFICIENTS
    ):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if not isinstance(formulaire, dict):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if not all(
        isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
        and abs(v) <= MAX_COEFFICIENT_VALUE
        for v in numerateur + denominateur
    ):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if denominateur[0] == 0:
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if all(v == 0 for v in numerateur):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if input_type not in INPUT_TYPES:
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if (
        not isinstance(duree, (int, float))
        or isinstance(duree, bool)
        or not math.isfinite(duree)
        or not 0 < duree <= MAX_DURATION
        or duree <= PULSE_WIDTH
    ):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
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
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    if (
        not isinstance(formulaire["numerator"], str)
        or not isinstance(formulaire["denominator"], str)
        or not isinstance(formulaire["input_type"], str)
        or not isinstance(formulaire["duration"], str)
    ):
        request.session.pop(SESSION_KEY, None)
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    return donnees


# ==========================================================
# 6. RÉCUPÉRATION DU FORMULAIRE ET DES RÉSULTATS
# ==========================================================

def formulaire_courant(request):

    donnees = donnees_session(request)

    if donnees:

        return {
            "numerator": formater_coefficients(
                donnees["numerator"]
            ),

            "denominator": formater_coefficients(
                donnees["denominator"]
            ),

            "input_type": donnees["input_type"],

            "duration": donnees["form"].get(
                "duration",
                str(donnees["duration"])
            ),
        }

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
# 7. RÉCUPÉRATION D'UNE CORRECTION ENREGISTRÉE
# ==========================================================

def obtenir_correction_session(request, donnees):

    correction_session = request.session.get(
        SESSION_CORRECTION_KEY
    )

    if not isinstance(correction_session, dict):
        return None

    if correction_session.get("run_id") != donnees["run_id"]:
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    type_correcteur = correction_session.get("type_correcteur")

    if type_correcteur not in ("P", "PI", "PD", "PID"):
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    kp = correction_session.get("kp")
    ki = correction_session.get("ki")
    kd = correction_session.get("kd")

    gains = (kp, ki, kd)

    if not all(
        isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
        and abs(v) <= MAX_COEFFICIENT_VALUE
        for v in gains
    ):
        request.session.pop(SESSION_CORRECTION_KEY, None)
        return None

    from .calculations import simuler_avec_correcteur

    return simuler_avec_correcteur(
        donnees["numerator"],
        donnees["denominator"],
        type_correcteur,
        kp,
        ki,
        kd,
        donnees["duration"],
    )


# ==========================================================
# 8. GESTION DES ERREURS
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

    except Exception as erreur:
        print("Erreur de simulation :", repr(erreur))

        contexte["error"] = (
            "Une erreur est survenue pendant la simulation. "
            "Vérifiez les paramètres et réessayez."
        )

    return contexte


# ==========================================================
# 9. PAGE PRINCIPALE
# ==========================================================

def index(request):

    if request.method == "POST":

        try:
            formulaire, simulation = lire_formulaire(
                request.POST
            )

            request.session[SESSION_KEY] = simulation

            request.session.pop(SESSION_CORRECTION_KEY, None)

            SimulationHistory.objects.create(
                numerateur=simulation["numerator"],
                denominateur=simulation["denominator"],
                type_reponse=simulation["input_type"],
                duree=simulation["duration"],
            )

            request.session.cycle_key()

            return redirect("index")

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
# 10. PAGE DES GRAPHIQUES
# ==========================================================

def graphiques(request):

    return render(
        request,
        "simulator/graphiques.html",
        _contexte(request, "graphiques", True)
    )


# ==========================================================
# 11. PAGE DES INDICATEURS
# ==========================================================

def indicateurs(request):

    return render(
        request,
        "simulator/indicateurs.html",
        _contexte(request, "indicateurs", False)
    )


# ==========================================================
# 12. PAGE DES CALCULS
# ==========================================================

def calculs(request):

    return render(
        request,
        "simulator/calculs.html",
        _contexte(request, "calculs", False)
    )


# ==========================================================
# 13. PAGE DU SCHÉMA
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

        contexte["numerator_display"] = (
            formater_coefficients(numerateur)
        )

        contexte["denominator_display"] = (
            formater_coefficients(denominateur)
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
# 14. PAGE À PROPOS
# ==========================================================

def a_propos(request):

    return render(
        request,
        "simulator/a_propos.html",
        {
            "active_page": "a_propos"
        }
    )


# ==========================================================
# 15. ANALYSE FRÉQUENTIELLE
# ==========================================================

def frequentiel(request):

    return render(
        request,
        "simulator/frequentiel.html",
        _contexte(request, "frequentiel", True)
    )


# ==========================================================
# 16. CORRECTEURS P, PI, PD ET PID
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
            "Veuillez d'abord lancer une simulation "
            "dans la rubrique Simulation."
        )

        return render(
            request,
            "simulator/correcteurs.html",
            contexte
        )

    contexte["has_simulation"] = True

    contexte["numerator_display"] = (
        formater_coefficients(donnees["numerator"])
    )

    contexte["denominator_display"] = (
        formater_coefficients(donnees["denominator"])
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

        except Exception as erreur:
            print(
                "Erreur de récupération de correction :",
                repr(erreur)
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

            types_autorises = ("P", "PI", "PD", "PID")

            if type_correcteur not in types_autorises:
                raise ValueError(
                    "Veuillez sélectionner un correcteur valide."
                )

            def lire_gain(nom, obligatoire):

                valeur = request.POST.get(
                    nom, ""
                ).strip()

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

                if (
                    not math.isfinite(nombre)
                    or abs(nombre) > MAX_COEFFICIENT_VALUE
                ):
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

        except Exception as erreur:

            print(
                "Erreur dans la rubrique Correcteurs :",
                repr(erreur)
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
# 17. COMPARAISON DES SYSTÈMES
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

    contexte["numerator_display"] = (
        formater_coefficients(donnees["numerator"])
    )

    contexte["denominator_display"] = (
        formater_coefficients(donnees["denominator"])
    )

    contexte["duration"] = donnees["duration"]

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

            nom_a = "Système initial"
            nom_b = "Système corrigé"

        elif request.method == "POST":

            numerator_b = request.POST.get(
                "numerator_b", ""
            )

            denominator_b = request.POST.get(
                "denominator_b", ""
            )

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

            if den_b[0] == 0:
                raise ValueError(
                    "Le premier coefficient du deuxième "
                    "dénominateur ne peut pas être nul."
                )

            if all(v == 0 for v in num_b):
                raise ValueError(
                    "Le deuxième numérateur ne peut pas être nul."
                )

            num_reduit = list(num_b)

            while num_reduit and num_reduit[0] == 0:
                num_reduit.pop(0)

            den_reduit = list(den_b)

            while len(den_reduit) > 1 and den_reduit[0] == 0:
                den_reduit.pop(0)

            if len(num_reduit) > len(den_reduit):
                raise ValueError(
                    "Le degré du deuxième numérateur ne doit "
                    "pas dépasser celui de son dénominateur."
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

    except Exception as erreur:

        print(
            "Erreur dans la comparaison :",
            repr(erreur)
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
# 18. GUIDE ET DOCUMENTATION
# ==========================================================

def guide(request):

    return render(
        request,
        "simulator/guide.html",
        {
            "active_page": "guide",
        }
    )


# ==========================================================
# 19. HISTORIQUE DES SIMULATIONS
# ==========================================================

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
# 20. EXPORTATION DES RÉSULTATS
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
