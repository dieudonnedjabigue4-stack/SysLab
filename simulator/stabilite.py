"""
Étude de la stabilité : critère de Routh-Hurwitz et lieu d'Evans.

Convention : boucle fermée à retour unitaire négatif, donc
D(p) + K × N(p) = 0, avec les coefficients par puissances décroissantes.
"""

import numpy as np
from scipy.optimize import linear_sum_assignment

from .calculations import (
    AMBER, GRID, INDIGO, RED, _axe, _liste, _serie, _vers_uri,
    analyser_stabilite, fmt, fmt_complexe, plt, poly_str,
)

EPSILON = 1e-6


# ==========================================================
# 1. TABLEAU DE ROUTH
# ==========================================================

def tableau_routh(coefficients):
    """Construit le tableau de Routh et compte les pôles à droite."""
    coef = np.trim_zeros(np.asarray(coefficients, dtype=float), "f")
    if coef.size == 0:
        raise ValueError("Le polynôme caractéristique est nul.")
    ordre = len(coef) - 1
    largeur = ordre // 2 + 1
    table = np.zeros((ordre + 1, largeur))
    table[0, :len(coef[0::2])] = coef[0::2]
    if ordre >= 1:
        table[1, :len(coef[1::2])] = coef[1::2]
    notes = {}
    ligne_nulle = False

    for i in range(1, ordre + 1):
        if i >= 2:
            haut, bas = table[i - 2], table[i - 1]
            for j in range(largeur - 1):
                produit_a = bas[0] * haut[j + 1]
                produit_b = haut[0] * bas[j + 1]
                valeur = produit_a - produit_b
                # Annule les résidus d'arrondi.
                if abs(valeur) <= 1e-10 * max(abs(produit_a), abs(produit_b)):
                    valeur = 0.0
                table[i, j] = valeur / bas[0]

        if not np.any(table[i]):
            # Ligne nulle : on la remplace par la dérivée du polynôme
            # auxiliaire, formé avec la ligne du dessus.
            puissances = ordre - i + 1 - 2 * np.arange(largeur)
            table[i] = table[i - 1] * np.maximum(puissances, 0)
            notes[i] = "Ligne nulle : dérivée du polynôme auxiliaire"
            ligne_nulle = True
        elif table[i, 0] == 0:
            table[i, 0] = EPSILON
            notes[i] = "Zéro remplacé par ε = 10⁻⁶"

    signes = np.sign(table[:, 0])
    changements = int(np.sum(signes[:-1] * signes[1:] < 0))

    lignes = [{
        "exposant": ordre - i,
        # Les cases vides complètent la ligne pour garder un tableau régulier.
        "cellules": [
            fmt(table[i, j]) if j <= (ordre - i) // 2 else ""
            for j in range(largeur)
        ],
        "note": notes.get(i, ""),
    } for i in range(ordre + 1)]

    if changements:
        conclusion = (
            f"Nombre de changements de signe dans la première colonne : "
            f"{changements}, soit autant de pôles à partie réelle positive. "
            "Le système est instable.")
    elif ligne_nulle:
        conclusion = (
            "Aucun changement de signe, mais une ligne nulle : des pôles sont "
            "sur l’axe imaginaire. Le système n’est pas asymptotiquement "
            "stable.")
    else:
        conclusion = (
            "Aucun changement de signe dans la première colonne : tous les "
            "pôles sont à partie réelle négative. Le système est stable.")
    return {"lignes": lignes, "changements": changements,
            "notes": bool(notes), "conclusion": conclusion}


# ==========================================================
# 2. GAINS CRITIQUES ET DOMAINE DE STABILITÉ
# ==========================================================

def polynome_ferme(num, den, k):
    """Polynôme caractéristique D(p) + K·N(p)."""
    return np.trim_zeros(np.polyadd(den, k * np.asarray(num)), "f")


def gains_critiques(num, den, negatifs=False):
    """
    Gains K > 0 (et K < 0 si negatifs) pour lesquels un pôle de la boucle
    fermée se trouve sur l'axe imaginaire. Renvoie des couples (K, ω).

    Avec p = jω, K = −D(jω)/N(jω) doit être réel, donc la partie
    imaginaire de D(jω) × conjugué(N(jω)) doit être nulle.
    """
    def en_jw(coefficients):
        n = len(coefficients) - 1
        return np.array([c * 1j ** (n - i)
                         for i, c in enumerate(coefficients)])

    d, n = en_jw(den), en_jw(num)
    produit = np.imag(np.polymul(d, np.conj(n)))
    candidats = [0.0]
    produit = np.trim_zeros(produit, "f")
    if len(produit) > 1:
        for racine in np.roots(produit):
            if abs(racine.imag) < 1e-6 * max(1.0, abs(racine)) \
                    and racine.real > 1e-9:
                candidats.append(float(racine.real))

    resultats = []
    for omega in candidats:
        valeur_n = np.polyval(num, 1j * omega)
        if abs(valeur_n) < 1e-12 * np.max(np.abs(num)):
            continue
        k = float((-np.polyval(den, 1j * omega) / valeur_n).real)
        if (abs(k) if negatifs else k) > 1e-12 and not any(
                abs(k - autre) < 1e-6 * abs(k) and abs(omega - w) < 1e-6
                for autre, w in resultats):
            resultats.append((k, omega))
    # Degrés égaux : un pôle passe par l'infini lorsque K = −d0/n0.
    if len(num) == len(den) and (negatifs or -den[0] / num[0] > 0):
        resultats.append((float(-den[0] / num[0]), float("inf")))
    return sorted(resultats)


def domaine_stabilite(num, den, critiques):
    """Intervalles de K, négatifs compris, où la boucle fermée est stable."""
    def stable(k):
        ferme = polynome_ferme(num, den, k)
        if len(ferme) != len(den):
            return False
        return np.max(np.roots(ferme).real) < -1e-8

    bornes = sorted({0.0} | {k for k, _ in critiques})
    echelle = max(1.0, *(abs(b) for b in bornes))
    bornes = [-np.inf] + bornes + [np.inf]
    stables = []
    for bas, haut in zip(bornes[:-1], bornes[1:]):
        if haut - bas <= 1e-9 * echelle:
            continue
        if np.isinf(bas):
            essai = haut - echelle
        elif np.isinf(haut):
            essai = bas + echelle
        else:
            essai = (bas + haut) / 2
        if stable(essai):
            # K = 0 n'est une vraie limite que si un pôle y est sur l'axe.
            if stables and stables[-1][1] == bas and stable(bas):
                stables[-1][1] = haut
            else:
                stables.append([bas, haut])

    if not stables:
        return stables, "Aucune valeur de K ne rend la boucle stable."
    textes = []
    for bas, haut in stables:
        if np.isinf(bas) and np.isinf(haut):
            textes.append("toutes les valeurs de K")
        elif np.isinf(haut):
            textes.append(f"K > {fmt(bas)}")
        elif np.isinf(bas):
            textes.append(f"K < {fmt(haut)}")
        else:
            textes.append(f"{fmt(bas)} < K < {fmt(haut)}")
    return stables, " ou ".join(textes)


# ==========================================================
# 3. LIEU D'EVANS
# ==========================================================

def _branches(num, den, poles, signe):
    """Pôles de la boucle fermée pour K de 0 à +∞ (ou −∞ si signe = −1)."""
    ref = np.max(np.abs(den)) / np.max(np.abs(num))
    gains = np.concatenate([[0.0], np.logspace(-5, 5, 1200) * ref])
    # Points de séparation exacts : racines de D'(p)·N(p) − D(p)·N'(p).
    for p in np.roots(np.polysub(np.polymul(np.polyder(den), num),
                                 np.polymul(den, np.polyder(num)))):
        valeur_n = np.polyval(num, p)
        if abs(p.imag) < 1e-7 and abs(valeur_n) > 1e-12:
            gains = np.append(
                gains, signe * float((-np.polyval(den, p) / valeur_n).real))
    branches, retenus, precedent = [], [], None
    for gain in signe * np.unique(gains[gains >= 0]):
        racines = np.roots(polynome_ferme(num, den, gain))
        if len(racines) != len(poles):
            continue
        if precedent is not None:
            # Associe chaque racine à la branche la plus proche.
            cout = np.abs(precedent[:, None] - racines[None, :])
            racines = racines[linear_sum_assignment(cout)[1]]
        branches.append(racines)
        retenus.append(gain)
        precedent = racines
    return np.array(branches), retenus


def creer_lieu_evans(num, den, critiques, k):
    """Trace le lieu des pôles de la boucle fermée quand K varie.

    Renvoie l'image (pour le rapport) et les données du graphique avec curseur.
    """
    poles = np.roots(den)
    zeros = np.roots(num) if len(num) > 1 else np.array([])

    # Fenêtre centrée sur les points remarquables.
    points = list(poles) + list(zeros)
    points += [1j * w for gain, w in critiques
               if np.isfinite(w) and (gain > 0 or (k or 0) < 0)]
    if k is not None:
        points += list(np.roots(polynome_ferme(num, den, k)))
    points = np.array(points, dtype=complex)
    etendue = max(1.0, float(np.max(np.abs(points)))) if len(points) else 1.0
    droite = max(etendue * 0.5, float(np.max(points.real)) * 1.3)
    gauche = min(-etendue * 1.6, float(np.min(points.real)) * 1.3)
    hauteur = max(etendue * 0.9, float(np.max(np.abs(points.imag))) * 1.3)

    negatif = k is not None and k < 0
    traces_k = [(1, "K de 0 à +∞", INDIGO, "")]
    if negatif:
        # Lieu complémentaire, dessiné seulement si on étudie un K négatif.
        traces_k.append((-1, "K de 0 à −∞", "#0F766E", "7 4"))
    else:
        critiques = [(gain, w) for gain, w in critiques if gain > 0]

    fig, ax = plt.subplots(figsize=(9, 5.6))
    ax.axvspan(gauche, 0, color="#ECFDF5", zorder=0)
    ax.axhline(0, color="#8791A5", linewidth=0.9)
    ax.axvline(0, color="#8791A5", linewidth=0.9)
    series = []
    for signe, nom, couleur, tiret in traces_k:
        branches, retenus = _branches(num, den, poles, signe)
        for j in range(branches.shape[1]):
            x, y = branches[:, j].real.copy(), branches[:, j].imag.copy()
            # Coupe le trait si un pôle passe par l'infini.
            sauts = np.abs(np.diff(branches[:, j])) > 4 * (hauteur + etendue)
            x[1:][sauts] = np.nan
            ax.plot(x, y, color=couleur, linewidth=2,
                    linestyle="--" if tiret else "-",
                    label=nom if j == 0 else None)
            # Les points très loin de la fenêtre ne servent pas à l'écran.
            loin = np.abs(branches[:, j]) > 4 * (
                abs(gauche) + droite + hauteur)
            serie = _serie(np.where(loin, np.nan, x),
                           np.where(loin, np.nan, y), nom, couleur, tiret)
            serie["parametre"] = {"nom": "K", "unite": "",
                                  "valeurs": _liste(retenus)}
            series.append(serie)
    ax.scatter(poles.real, poles.imag, marker="x", s=90, linewidths=2.4,
               color=RED, zorder=4, label="pôles (K = 0)")
    if len(zeros):
        ax.scatter(zeros.real, zeros.imag, marker="o", s=80,
                   facecolors="white", edgecolors="#3730A3", linewidths=2.2,
                   zorder=4, label="zéros (K → ∞)")
    finis = [(gain, w) for gain, w in critiques if np.isfinite(w)]
    for i, (gain, w) in enumerate(finis):
        ordonnees = [w, -w] if w else [0]
        ax.scatter([0] * len(ordonnees), ordonnees, marker="D", s=46,
                   color=AMBER, zorder=5,
                   label="passage sur l’axe imaginaire" if i == 0 else None)
        ax.annotate(f"K = {fmt(gain)}", (0, w), xytext=(9, 7),
                    textcoords="offset points", color=AMBER, fontsize=9)
    if k is not None:
        choisis = np.roots(polynome_ferme(num, den, k))
        ax.scatter(choisis.real, choisis.imag, marker="s", s=48,
                   color="#0F766E", zorder=6, label=f"pôles pour K = {fmt(k)}")
    ax.set_xlim(gauche, droite)
    ax.set_ylim(-hauteur, hauteur)
    ax.set_title("Lieu d’Evans de la boucle fermée")
    ax.set_xlabel("Partie réelle")
    ax.set_ylabel("Partie imaginaire")
    ax.grid(True, color=GRID)
    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.tight_layout()

    def point(p, forme, couleur, nom, texte):
        return {"x": float(p.real), "y": float(p.imag), "forme": forme,
                "couleur": couleur, "nom": nom, "texte": texte}

    points = [point(z, "rond", "#3730A3", "zéros (K → ∞)",
                    f"zéro {fmt_complexe(z)}") for z in zeros]
    points += [point(p, "croix", RED, "pôles (K = 0)",
                     f"pôle {fmt_complexe(p)} pour K = 0") for p in poles]
    points += [point(signe * 1j * w, "losange", AMBER,
                     "passage sur l’axe imaginaire",
                     f"K = {fmt(gain)}, ω = {fmt(w)} rad/s")
               for gain, w in finis for signe in ((1, -1) if w else (1,))]
    if k is not None:
        points += [point(p, "carre", "#0F766E", f"pôles pour K = {fmt(k)}",
                         f"pôle {fmt_complexe(p)} pour K = {fmt(k)}")
                   for p in choisis]
    trace = {
        "titre": "Lieu d’Evans", "curseur": "point", "forme": 0.62,
        "zone": True,
        "x": _axe("Re", "", "Partie réelle"),
        "y": _axe("Im", "", "Partie imaginaire"),
        "xlim": [float(gauche), float(droite)],
        "ylim": [float(-hauteur), float(hauteur)],
        "series": series, "points": points,
    }
    return _vers_uri(fig), trace


# ==========================================================
# 4. ÉTUDE COMPLÈTE
# ==========================================================

def etudier_stabilite(num, den, k=1.0):
    """Rassemble Routh, gains critiques et lieu d'Evans."""
    num = np.trim_zeros(np.asarray(num, dtype=float), "f")
    den = np.asarray(den, dtype=float)

    critiques = gains_critiques(num, den, True) if len(den) > 1 else []
    ferme = polynome_ferme(num, den, k)
    if len(ferme) == 0:
        raise ValueError("Ce gain annule le polynôme caractéristique.")
    poles = np.roots(ferme)

    etude = {
        "k": k,
        "k_texte": fmt(k),
        "polynome_ouvert": poly_str(den),
        "routh_ouvert": tableau_routh(den),
        "polynome_ferme": poly_str(ferme),
        "routh_ferme": tableau_routh(ferme),
        "poles_fermes": (", ".join(fmt_complexe(p) for p in poles)
                         or "Aucun pôle"),
        "stabilite_fermee": analyser_stabilite(poles),
        "critiques": [
            {"k": fmt(gain),
             "omega": f"{fmt(w)} rad/s" if np.isfinite(w) else "∞"}
            for gain, w in critiques],
        "domaine": "", "lieu": None, "traces": None,
    }
    if len(den) > 1:
        etude["domaine"] = domaine_stabilite(num, den, critiques)[1]
        etude["lieu"], trace = creer_lieu_evans(num, den, critiques, k)
        etude["traces"] = {"evans": trace}
    return etude