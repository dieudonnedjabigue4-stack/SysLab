"""
Choix automatique du correcteur (P, PI, PD ou PID) et de ses gains.
 
1. Les performances du système disent quelles actions sont utiles.
2. Pour chaque correcteur, du plus simple au plus complet, on cherche les
   gains qui respectent les limites de diagnostic.EXIGENCES.
3. Le premier correcteur qui respecte tout est retenu.
 
La boucle étudiée est fermée, à retour unitaire :
D(p)·Dc(p) + N(p)·Nc(p) = 0.
"""
 
import numpy as np
from scipy.optimize import minimize
 
from .calculations import fmt
from .diagnostic import EXIGENCES
 
 
def _correcteur(kp, ki, kd):
    """Nc et Dc de C(p) = Kp + Ki/p + Kd·p."""
    if ki:
        return np.array([kd, kp, ki]), np.array([1.0, 0.0])
    return np.array([kd, kp]), np.array([1.0])
 
 
class _Boucle:
    """Évalue rapidement une boucle fermée pour des gains donnés."""
 
    def __init__(self, num, den, cible, limite):
        self.num, self.den = num, den
        self.limite = limite
        self.cible = cible
        self.fin = 4 * cible
        self.t = np.unique(np.concatenate([
            np.linspace(0, self.fin, 700),
            np.geomspace(self.fin * 1e-5, self.fin, 150)]))
        self.jw = 1j * np.geomspace(1e-3 / cible, 1e3 / cible, 150)
        self.h = np.polyval(num, self.jw) / np.polyval(den, self.jw)
 
    def mesurer(self, gains):
        """Erreur (%), temps de réponse, dépassement (%), marge ; ou None."""
        nc, dc = _correcteur(*gains)
        haut = np.trim_zeros(np.polymul(nc, self.num), "f")
        bas = np.trim_zeros(
            np.polyadd(np.polymul(dc, self.den), haut), "f")
        if not len(haut) or len(haut) > len(bas) or len(bas) < 2:
            return None, 1e6
        poles = np.roots(bas)
        plus_a_droite = float(np.max(poles.real))
        if plus_a_droite > -1e-3 / self.cible:
            return None, 1e3 + plus_a_droite * self.cible
 
        finale = haut[-1] / bas[-1]
        y = self._echelon(haut, bas, poles, finale)
        if not np.all(np.isfinite(y)):
            return None, 1e6
        if abs(finale) < 1e-9:
            return None, 5e2
 
        ecart = (y - finale) / abs(finale)
        dehors = np.flatnonzero(np.abs(ecart) > 0.02)
        if not len(dehors):
            temps = 0.0
        elif dehors[-1] >= len(y) - 1:
            temps = np.inf
        else:
            temps = float(self.t[dehors[-1] + 1])
        depassement = float(max(0, np.max(ecart * np.sign(finale))) * 100)
 
        c = np.polyval(nc, self.jw) / np.polyval(dc, self.jw)
        sensibilite = float(np.max(1 / np.maximum(
            np.abs(1 + c * self.h), 1e-9)))
        # Écart restant à la fin : aide la recherche si rien n'est stabilisé.
        reste = float(np.mean(np.abs(ecart[-150:])))
        return (abs(1 - finale) * 100, temps, depassement, sensibilite,
                reste, -plus_a_droite), None
 
    def _echelon(self, haut, bas, poles, finale):
        """Réponse à un échelon par décomposition en éléments simples."""
        derivee = np.polyval(np.polyder(bas), poles)
        module = np.polyval(np.abs(np.polyder(bas)), np.abs(poles))
        if np.min(np.abs(derivee) / module) > 1e-9:
            r = np.polyval(haut, poles) / (poles * derivee)
            y = finale + np.real(np.exp(np.outer(self.t, poles)) @ r)
            y[0] = haut[0] / bas[0] if len(haut) == len(bas) else 0.0
            return y
        from scipy.signal import TransferFunction, lsim
        t = np.linspace(0, self.fin, 1500)
        _, y, _ = lsim(TransferFunction(haut, bas), np.ones_like(t), t)
        return np.interp(self.t, t, y)
 
    def cout(self, gains):
        mesures, penalite = self.mesurer(gains)
        if mesures is None:
            return penalite
        erreur, temps, depassement, sensibilite, reste, amorti = mesures
        lenteur = temps / self.cible if np.isfinite(temps) \
            else 5 + min(reste, 10)
        return (
            max(0, erreur / EXIGENCES["erreur"] - 0.8)
            + max(0, lenteur - 0.85)
            # Inutile d'aller bien plus vite que demandé : les gains
            # deviendraient énormes.
            + 0.8 * max(0, 0.6 - lenteur)
            # Un pôle très lent laisserait une petite erreur traîner.
            + 0.2 * max(0, 1 - amorti * self.cible / 2)
            + max(0, depassement / EXIGENCES["depassement"] - 0.6)
            + 0.02 * depassement / EXIGENCES["depassement"]
            + 0.5 * max(0, sensibilite - 1.9)
            + 0.02 * np.log10(1 + sum(abs(g) for g in gains)))
 
    def respecte(self, gains):
        """Critères non respectés, sous forme de noms."""
        mesures, _ = self.mesurer(gains)
        if mesures is None:
            return ["Stable"]
        erreur, temps, depassement = mesures[:3]
        manque = []
        if erreur > EXIGENCES["erreur"]:
            manque.append("Précis")
        if temps > self.limite:
            manque.append("Rapide")
        if depassement > EXIGENCES["depassement"]:
            manque.append("Amorti")
        return manque
 
 
def _gains(nom, signe, x):
    """Gains à partir des logarithmes x = (Kp, 1/Ti, Td)."""
    kp = signe * np.exp(x[0])
    ki = kp * np.exp(x[1]) if "I" in nom else 0.0
    kd = kp * np.exp(x[-1]) if "D" in nom else 0.0
    return kp, ki, kd
 
 
def _arrondir(gains):
    return tuple(float(f"{g:.3g}") for g in gains)
 
 
def _regler(boucle, nom, signes=(1, -1), departs=4):
    """Meilleurs gains trouvés pour ce type de correcteur."""
    depart = []
    rapports_i = np.geomspace(0.03, 2, 6) if "I" in nom else [None]
    rapports_d = np.geomspace(0.1, 4, 5) if "D" in nom else [None]
    modules = np.abs(boucle.h)
    for w in np.geomspace(0.3, 60, 12) / boucle.cible:
        module = float(np.interp(np.log(w), np.log(boucle.jw.imag), modules))
        if not module > 1e-12:
            continue
        for a in rapports_i:
            for b in rapports_d:
                x = [-np.log(module)]
                if b is not None:
                    x[0] -= 0.5 * np.log(1 + b * b)
                if a is not None:
                    x.append(np.log(a * w))
                if b is not None:
                    x.append(np.log(b / w))
                for signe in signes:
                    depart.append(
                        (boucle.cout(_gains(nom, signe, x)), signe, x))
    depart.sort(key=lambda d: d[0])
    meilleur = (np.inf, None)
    for _, signe, x in depart[:departs]:
        r = minimize(lambda v: boucle.cout(_gains(nom, signe, v)), x,
                     method="Nelder-Mead",
                     options={"maxfev": 160, "xatol": 5e-3, "fatol": 1e-4})
        gains = _arrondir(_gains(nom, signe, r.x))
        cout = boucle.cout(gains)
        if cout < meilleur[0]:
            meilleur = (cout, gains)
    return meilleur
 
 
def _raisons(nom, avant, integrateur):
    """Explique chaque action du correcteur retenu."""
    raisons = []
    if "P" in nom:
        raisons.append(("P", "règle la force de la correction et la rapidité."))
    if "I" in nom:
        raisons.append((
            "I", "annule l’erreur statique : la sortie rejoint la consigne."))
    elif integrateur:
        raisons.append((
            "Sans I", "le système a déjà un intégrateur, donc l’erreur "
                      "statique est nulle en boucle fermée."))
    if "D" in nom:
        raisons.append((
            "D", "stabilise la boucle." if not avant["Stable"] else
                 "freine la sortie pour limiter le dépassement."))
    return [{"action": a, "texte": t} for a, t in raisons]
 
 
def _le_plus_rapide_possible(num, den, ordre, essais):
    """
    Le temps demandé est impossible : on accepte un temps un peu plus
    long, puis encore plus long, jusqu'à trouver un réglage bon par ailleurs.
    """
    stables = [e for e in essais if "Stable" not in e["manque"]]
    noms = [nom for nom in ordre if nom in [e["nom"] for e in essais]]
    signes = (1, -1)
    if stables:
        signes = (1 if stables[0]["gains"][0] > 0 else -1,)
    for facteur in (1.5, 2.2, 3.3, 4.2, 5, 7, 10, 20, 40) \
            if stables else (4,):
        cible = EXIGENCES["temps"] * facteur
        boucle = _Boucle(num, den, cible, cible)
        for nom in noms:
            cout, gains = _regler(boucle, nom, signes, 2)
            if gains is not None and not boucle.respecte(gains):
                return {"nom": nom, "manque": ["Rapide"], "cout": cout,
                        "gains": gains}
    if not stables:
        raise ValueError(
            "Aucun correcteur P, PI, PD ou PID ne stabilise ce système.")
    return min(stables, key=lambda e: (len(e["manque"]), e["cout"]))
 
 
def choisir_correcteur(num, den, diagnostic, temps_initial=None):
    """
    Renvoie le type, les gains et l'explication.
 
    diagnostic : résultat de diagnostiquer() pour le système sans correcteur.
    temps_initial : son temps de réponse, pour ne pas le ralentir.
    """
    num = np.trim_zeros(np.asarray(num, dtype=float), "f")
    den = np.asarray(den, dtype=float)
    if abs(num[-1]) < 1e-12 * np.max(np.abs(num)):
        raise ValueError(
            "La sortie de ce système revient toujours à 0 (zéro en p = 0) : "
            "un correcteur P, PI, PD ou PID ne peut pas le rendre précis.")
    avant = {d["nom"]: d["etat"] is True for d in diagnostic}
 
    cible = EXIGENCES["temps"]
    if isinstance(temps_initial, (int, float)) and temps_initial > 0:
        cible = min(cible, float(temps_initial))
    boucle = _Boucle(num, den, cible, EXIGENCES["temps"])
 
    # Avec un pôle en 0, la boucle est précise sans action intégrale.
    integrateur = abs(den[-1]) < 1e-12 * np.max(np.abs(den))
    ordre = ("P", "PD", "PI", "PID") if integrateur \
        else ("PI", "PID", "P", "PD")
 
    essais, retenu = [], None
    for nom in ordre:
        # Le système a déjà un intégrateur : si la boucle est stable sans
        # action I, l'ajouter n'apporterait rien.
        if integrateur and "I" in nom and any(
                "Stable" not in e["manque"] for e in essais):
            continue
        # L'action dérivée demande un dénominateur de degré plus élevé.
        if "D" in nom and len(num) >= len(den):
            continue
        cout, gains = _regler(boucle, nom)
        if gains is None:
            continue
        manque = boucle.respecte(gains)
        essais.append({"nom": nom, "manque": manque, "cout": cout,
                       "gains": gains})
        if not manque:
            retenu = essais[-1]
            break
 
    if retenu is None:
        retenu = _le_plus_rapide_possible(num, den, ordre, essais)
 
    kp, ki, kd = retenu["gains"]
    nom = retenu["nom"]
    return {
        "type": nom, "kp": kp, "ki": ki, "kd": kd,
        "gains": [(lettre, fmt(valeur)) for lettre, valeur in
                  (("Kp", kp), ("Ki", ki), ("Kd", kd))
                  if lettre[1].upper() in nom],
        "complet": not retenu["manque"],
        "manque": [m.lower() for m in retenu["manque"]],
        "utile": not all(avant.values()),
        "raisons": _raisons(nom, avant, integrateur),
        "essais": [
            {"nom": e["nom"],
             "manque": ", ".join("pas " + m.lower() for m in e["manque"])}
            for e in essais if e["nom"] != nom],
    }
 