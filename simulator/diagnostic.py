"""
Diagnostic d'un système : est-il stable, précis, rapide et amorti ?
 
Les limites (temps de réponse, dépassement, erreur) sont dans EXIGENCES.
"""
 
from .calculations import fmt
 
EXIGENCES = {"temps": 2.0, "depassement": 10.0, "erreur": 5.0}
 
 
def _ligne(nom, etat, raison):
    """etat : True (oui), False (non) ou None (on ne peut pas conclure)."""
    return {
        "nom": nom, "etat": etat, "raison": raison,
        "reponse": {True: "Oui", False: "Non", None: "À vérifier"}[etat],
        "classe": {True: "ok", False: "bad", None: "warn"}[etat],
    }
 
 
def _pluriel(nombre, mot="pôle"):
    return f"{nombre} {mot}{'s' if nombre > 1 else ''}"
 
 
def diagnostiquer(mesures, exigences=EXIGENCES):
    """Répond aux quatre questions à partir des mesures de la simulation."""
    m = mesures
    droite, axe = m["poles_droite"], m["poles_axe"]
 
    # ---- Stable ? ------------------------------------------------------
    if m["stabilite"] == "Stable":
        stable = _ligne("Stable", True, "Tous les pôles sont à gauche.")
    elif droite:
        stable = _ligne("Stable", False,
                        f"{_pluriel(droite)} à droite de l’axe imaginaire.")
    elif m["stabilite"] == "Instable":
        stable = _ligne("Stable", False,
                        "Un pôle multiple est sur l’axe imaginaire.")
    else:
        stable = _ligne("Stable", False,
                        f"Limite de stabilité : {_pluriel(axe)} sur l’axe "
                        "imaginaire.")
 
    if m["stabilite"] != "Stable":
        raison = "La sortie ne se stabilise pas."
        return [stable] + [_ligne(nom, False, raison)
                           for nom in ("Précis", "Rapide", "Amorti")]
 
    # ---- Précis ? ------------------------------------------------------
    erreur = m["erreur"]
    precis = _ligne(
        "Précis", erreur <= exigences["erreur"] + 1e-6,
        "Erreur statique nulle." if erreur < 1e-4 else
        f"Erreur statique de {fmt(erreur, 3)}\u00a0% "
        f"(maximum {fmt(exigences['erreur'])}\u00a0%).")
 
    if m["temps"] == "Non applicable":
        raison = "La sortie revient à 0 : ce critère ne s’applique pas."
        return [stable, precis, _ligne("Rapide", None, raison),
                _ligne("Amorti", None, raison)]
 
    # ---- Rapide ? ------------------------------------------------------
    limite = exigences["temps"]
    if isinstance(m["temps"], str):
        if m["duree"] >= limite:
            rapide = _ligne("Rapide", False,
                            f"Pas encore stabilisé après {fmt(m['duree'])}\u00a0s "
                            f"(maximum {fmt(limite)}\u00a0s).")
        else:
            rapide = _ligne("Rapide", None,
                            "Augmentez la durée de la simulation.")
    else:
        rapide = _ligne("Rapide", m["temps"] <= limite,
                        f"Temps de réponse de {fmt(m['temps'])}\u00a0s "
                        f"(maximum {fmt(limite)}\u00a0s).")
 
    # ---- Amorti ? ------------------------------------------------------
    d = m["depassement"]
    if d < 0.01:
        amorti = _ligne("Amorti", True, "Aucun dépassement.")
    else:
        amorti = _ligne("Amorti", d <= exigences["depassement"],
                        f"Dépassement de {fmt(d)}\u00a0% "
                        f"(maximum {fmt(exigences['depassement'])}\u00a0%).")
 
    return [stable, precis, rapide, amorti]
 
 
def comparer_performances(comparaison):
    """Oui ou Non pour chaque critère, avant et après (ou A et B)."""
    return [
        {"nom": a["nom"], "a": a, "b": b}
        for a, b in zip(
            diagnostiquer(comparaison["resultat_a"]["mesures"]),
            diagnostiquer(comparaison["resultat_b"]["mesures"]))]
 
 
def _liste(noms):
    noms = [nom.lower() for nom in noms]
    return " et ".join([", ".join(noms[:-1]), noms[-1]] if len(noms) > 1
                       else noms)
 
 
def conclure(performances, nom):
    """Une phrase sur ce que le deuxième système apporte ou perd."""
    def cas(avant, apres):
        return [p["nom"] for p in performances
                if (p["a"]["etat"] is True) == avant
                and (p["b"]["etat"] is True) == apres]
 
    phrases = []
    if cas(False, True):
        phrases.append(f"{nom} est maintenant {_liste(cas(False, True))}, "
                       "ce que le système initial n’était pas."
                       if "corrigé" in nom else
                       f"{nom} est {_liste(cas(False, True))}, "
                       "contrairement au système initial.")
    if cas(True, False):
        phrases.append(f"{nom} n’est plus {_liste(cas(True, False))}."
                       if "corrigé" in nom else
                       f"Il n’est pas {_liste(cas(True, False))}, alors que "
                       "le système initial l’est.")
    if cas(False, False):
        phrases.append("Critères non respectés par les deux systèmes : "
                       f"{_liste(cas(False, False))}.")
    if len(cas(True, True)) == len(performances):
        phrases.append("Les deux systèmes sont stables, précis, rapides et "
                       "amortis. Regardez le temps de réponse et le "
                       "dépassement pour les départager.")
    return " ".join(phrases)
 