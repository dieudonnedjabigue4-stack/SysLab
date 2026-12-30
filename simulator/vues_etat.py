"""Page « Représentation d'état »."""
 
import logging
 
import numpy as np
from django.shortcuts import render
 
from .etat import (
    ORDRE_MAX, etudier_etat, lire_matrices, matrices_depuis_h,
)
from .views import donnees_session
 
logger = logging.getLogger(__name__)
 
 
def _cases(matrices):
    """Valeurs à remettre dans les cases du formulaire."""
    return {
        f"{lettre}_{i}_{j}": f"{v:.12g}".replace(".", ",")
        for lettre, m in zip("ABCD", matrices)
        for (i, j), v in np.ndenumerate(m)
    }
 
 
def etat(request):
    donnees = donnees_session(request)
    entree = donnees["amplitude"] if donnees else 1.0
    contexte = {
        "active_page": "etat", "ordre": 2, "ordres": range(1, ORDRE_MAX + 1),
        "cases": {}, "amplitude": f"{entree:.12g}",
        "duree": f"{donnees['duration']:g}" if donnees else "10",
    }
 
    try:
        matrices = None
 
        if request.method == "POST":
            contexte["cases"] = {
                cle: valeur for cle, valeur in request.POST.items()
                if cle[:2] in ("A_", "B_", "C_", "D_")}
            if request.POST.get("ordre", "").isdigit():
                contexte["ordre"] = int(request.POST["ordre"])
            matrices = lire_matrices(request.POST)
 
        elif donnees:
            ordre = len(donnees["denominator"]) - 1
            if ordre < 1:
                contexte["info"] = (
                    "Votre système est un simple gain : il n’a pas d’état. "
                    "Vous pouvez entrer d’autres matrices.")
            elif ordre > ORDRE_MAX:
                contexte["info"] = (
                    f"Cette page va jusqu’à l’ordre {ORDRE_MAX}. "
                    f"Votre système est d’ordre {ordre}.")
            else:
                matrices = matrices_depuis_h(
                    donnees["numerator"], donnees["denominator"])
                contexte["depuis_simulation"] = True
 
        if matrices is not None:
            contexte["ordre"] = len(matrices[0])
            contexte["cases"] = _cases(matrices)
            contexte["etat"] = etudier_etat(*matrices, entree=entree)
 
    except ValueError as erreur:
        contexte["error"] = str(erreur)
 
    except Exception:
        logger.exception("Erreur dans la représentation d'état.")
        contexte["error"] = (
            "Le calcul a échoué. Vérifiez les valeurs des matrices.")
 
    return render(request, "simulator/etat.html", contexte)
 