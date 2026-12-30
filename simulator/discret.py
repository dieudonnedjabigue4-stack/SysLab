"""
Passage de H(p) à H(z) avec une période d'échantillonnage Te.
 
Trois méthodes : bloqueur d'ordre zéro, Tustin (bilinéaire) et Euler.
"""
 
import numpy as np
from scipy import signal
 
from .calculations import (
    AMBER, _EXPOSANTS, _serie, fmt, fmt_complexe, tracer_temps,
)
 
METHODES = {
    "zoh": ("Bloqueur d’ordre zéro",
            "H(z) = (z − 1) / z × Z(H(p) / p)",
            "C’est ce que fait un vrai système commandé par ordinateur : "
            "la commande reste constante entre deux échantillons."),
    "tustin": ("Tustin (bilinéaire)",
               "p = (2 / T_e) × ((z − 1) / (z + 1))",
               "Très utilisée pour programmer un correcteur. Elle garde "
               "toujours la stabilité."),
    "euler": ("Euler",
              "p = (z − 1) / (T_e × z)",
              "La plus simple à faire à la main, mais la moins précise."),
}
 
ECHANTILLONS_MAX = 5000
 
 
def periode_conseillee(den, duree):
    """Environ dix échantillons pour le pôle le plus rapide."""
    poles = np.roots(den)
    rapide = float(np.max(np.abs(poles))) if len(poles) else 0.0
    te = 0.5 / rapide if rapide > 1e-9 else duree / 50
    te = min(te, duree / 10)
    te = max(te, duree / 1000)
    # Arrondi à 1, 2 ou 5 fois une puissance de dix
    puissance = 10.0 ** np.floor(np.log10(te))
    return float(max(m for m in (1, 2, 5) if m * puissance <= te * 1.0001)
                 * puissance)
 
 
def lire_periode(texte, duree):
    try:
        te = float(str(texte).strip().replace(",", "."))
    except ValueError:
        raise ValueError("La période Te doit être un nombre.")
    if not 0 < te <= duree:
        raise ValueError(
            f"La période Te doit être plus grande que 0 et ne pas dépasser "
            f"la durée de la simulation ({fmt(duree)} s).")
    if duree / te > ECHANTILLONS_MAX:
        raise ValueError(
            f"Te est trop petite : prenez au moins "
            f"{fmt(duree / ECHANTILLONS_MAX)} s pour cette durée.")
    return te
 
 
def _remplacer(num, den, haut, bas):
    """Remplace p par haut(z) / bas(z) dans num(p) / den(p)."""
    n = len(den) - 1
 
    def developper(poly):
        total = np.zeros(1)
        for i, coefficient in enumerate(poly):
            puissance = len(poly) - 1 - i
            terme = np.array([coefficient])
            for _ in range(puissance):
                terme = np.polymul(terme, haut)
            for _ in range(n - puissance):
                terme = np.polymul(terme, bas)
            total = np.polyadd(total, terme)
        return total
 
    return developper(num), developper(den)
 
 
def convertir(num, den, te, methode):
    """Coefficients de H(z), dénominateur unitaire."""
    num = np.trim_zeros(np.asarray(num, dtype=float), "f")
    den = np.asarray(den, dtype=float)
    if len(den) == 1:
        return num / den[0], np.array([1.0])
 
    if methode == "zoh":
        numz, denz, _ = signal.cont2discrete((num, den), te, "zoh")
        numz = np.atleast_1d(np.squeeze(numz))
    elif methode == "tustin":
        numz, denz = _remplacer(num, den, np.array([2.0, -2.0]),
                                np.array([te, te]))
    else:
        numz, denz = _remplacer(num, den, np.array([1.0, -1.0]),
                                np.array([te, 0.0]))
 
    n = len(den)
    denz = np.concatenate([np.zeros(n - len(denz)), denz])
    if abs(denz[0]) < 1e-12 * np.max(np.abs(denz)):
        raise ValueError(
            "Cette méthode ne marche pas avec cette valeur de Te : "
            "changez un peu Te.")
    numz, denz = numz / denz[0], denz / denz[0]
    numz[np.abs(numz) < 1e-13 * np.max(np.abs(numz))] = 0.0
    denz[np.abs(denz) < 1e-13 * np.max(np.abs(denz))] = 0.0
    numz = np.trim_zeros(numz, "f")
    if not np.all(np.isfinite(numz)) or not np.all(np.isfinite(denz)):
        raise ValueError("Te est trop grande pour ce système.")
    return numz, denz
 
 
def ecrire(coefficients, var="z", digits=5):
    """Polynôme avec assez de chiffres : en z, ils comptent beaucoup."""
    n, texte = len(coefficients) - 1, ""
    for i, c in enumerate(coefficients):
        if c == 0:
            continue
        k = n - i
        module = fmt(abs(c), digits)
        lettre = "" if k == 0 else var if k == 1 \
            else var + _EXPOSANTS.get(k, f"^{k}")
        if module == "1" and k:
            module = ""
        signe = "−" if c < 0 else "+"
        texte += (f" {signe} " if texte else "−" if c < 0 else "") \
            + module + lettre
    return texte or "0"
 
 
def recurrence(numz, denz, digits=5):
    """Équation à programmer : y(k) en fonction des valeurs passées."""
    retard = len(denz) - len(numz)
 
    def terme(nom, decalage):
        return f"{nom}(k)" if decalage == 0 else f"{nom}(k−{decalage})"
 
    termes = [(-c, terme("y", i)) for i, c in enumerate(denz) if i and c]
    termes += [(c, terme("u", i + retard)) for i, c in enumerate(numz) if c]
    texte = ""
    for c, nom in termes:
        module = fmt(abs(c), digits)
        texte += (" − " if c < 0 else " + ") if texte \
            else "−" if c < 0 else ""
        texte += nom if module == "1" else f"{module} {nom}"
    return f"y(k) = {texte}"
 
 
def etudier_discret(num, den, te, methode, duree, amplitude=1.0):
    numz, denz = convertir(num, den, te, methode)
    poles_p = np.roots(den)
    poles_z = np.roots(denz)
    poles_z = poles_z[np.argsort(-np.abs(poles_z), kind="stable")]
 
    lignes = []
    for z in poles_z:
        module = abs(z)
        position = ("dans le cercle" if module < 1 - 1e-7 else
                    "hors du cercle" if module > 1 + 1e-7 else
                    "sur le cercle")
        lignes.append({
            "z": fmt_complexe(z), "module": fmt(module),
            "position": position,
            "classe": "ok" if position.startswith("dans") else "bad"})
    stable = all(ligne["classe"] == "ok" for ligne in lignes)
    stable_p = bool(np.all(poles_p.real < -1e-8))
 
    # Réponses à un échelon : sortie continue et sortie calculée en z
    t = np.linspace(0, duree, 1200)
    _, y = signal.step(signal.TransferFunction(
        np.trim_zeros(np.asarray(num, dtype=float), "f"), den), T=t)
    k = np.arange(int(np.floor(duree / te + 1e-9)) + 1)
    complet = np.concatenate([np.zeros(len(denz) - len(numz)), numz])
    with np.errstate(over="ignore", invalid="ignore"):
        yk = signal.lfilter(complet, denz, np.ones(len(k)))
    if not np.all(np.isfinite(yk)):
        raise ValueError(
            "La sortie calculée devient infinie : réduisez Te ou la durée.")
    tk = k * te
    escalier_t = np.append(np.repeat(tk, 2)[1:], duree)
    escalier_y = np.repeat(yk, 2)
    trace = tracer_temps(
        t, [_serie(t, amplitude * y, "continu, H(p)"),
            _serie(escalier_t, amplitude * escalier_y, "échantillonné, H(z)",
                   AMBER)],
        "Sortie continue et sortie échantillonnée")
 
    # Règle pratique : au moins dix échantillons par période rapide
    rapide = float(np.max(np.abs(poles_p))) if len(poles_p) else 0.0
    par_tour = 2 * np.pi / (rapide * te) if rapide > 1e-9 else np.inf
    if par_tour < 2:
        avis = ("bad", "Te est trop grande : la condition de Shannon n’est "
                       "pas respectée, H(z) ne représente plus bien le "
                       "système.")
    elif par_tour < 8:
        avis = ("warn", "Te est un peu grande : réduisez-la pour mieux "
                        "suivre la courbe continue.")
    else:
        avis = ("ok", "Te est bien choisie pour ce système.")
 
    nom, formule, explication = METHODES[methode]
    return {
        "nom": nom, "formule": formule, "explication": explication,
        "numerateur": ecrire(numz), "denominateur": ecrire(denz),
        "recurrence": recurrence(numz, denz),
        "poles": lignes, "stable": stable,
        "stabilite_changee": stable != stable_p and bool(len(poles_p)),
        "avis": {"classe": avis[0], "texte": avis[1]},
        "te": fmt(te), "fe": fmt(1 / te),
        "traces": {"discret": trace},
    }
 