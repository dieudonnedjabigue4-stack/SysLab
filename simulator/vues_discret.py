"""Page « Passage en Z »."""
 
import logging
 
from django.shortcuts import render
 
from .calculations import poly_str
from .discret import (
    METHODES, etudier_discret, lire_periode, periode_conseillee,
)
from .views import donnees_session
 
logger = logging.getLogger(__name__)
 
 
def discret(request):
    donnees = donnees_session(request)
    contexte = {
        "active_page": "discret",
        "methodes": [(cle, valeur[0]) for cle, valeur in METHODES.items()],
        "has_simulation": donnees is not None,
    }
 
    if donnees:
        num, den = donnees["numerator"], donnees["denominator"]
        duree = donnees["duration"]
        conseil = f"{periode_conseillee(den, duree):.6g}".replace(".", ",")
        methode = request.GET.get("methode", "zoh")
        if methode not in METHODES:
            methode = "zoh"
        saisie = request.GET.get("te", "").strip() or conseil
 
        contexte.update({
            "methode": methode, "te": saisie[:20], "conseil": conseil,
            "numerateur": poly_str(num), "denominateur": poly_str(den),
        })
 
        try:
            contexte["discret"] = etudier_discret(
                num, den, lire_periode(saisie, duree), methode, duree,
                donnees["amplitude"])
 
        except ValueError as erreur:
            contexte["error"] = str(erreur)
 
        except Exception:
            logger.exception("Erreur pendant le passage en Z.")
            contexte["error"] = (
                "Le calcul de H(z) a échoué. Essayez une autre valeur de Te.")
 
    return render(request, "simulator/discret.html", contexte)
 