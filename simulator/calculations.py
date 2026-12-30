import base64
import io
 
import matplotlib
import numpy as np
from scipy import signal
 
matplotlib.use("Agg")
 
import matplotlib.pyplot as plt  # noqa: E402
 
INDIGO = "#4F46E5"
AMBER = "#B45309"
RED = "#B91C1C"
GRID = "#E6E9EF"
 
# Limites de sécurité pour les simulations
MAX_COEFFICIENTS = 30
MAX_COEFFICIENT_VALUE = 1e12
MAX_DURATION = 100.0
SIMULATION_POINTS = 2000
FREQUENCY_POINTS = 1000
 
 
# ==========================================================
# 1. OUTILS DE FORMATAGE
# ==========================================================
 
def fmt(x, digits=4):
    """Nombre au format français (virgule décimale, vrai signe moins)."""
    if isinstance(x, str):
        return x
    x = float(x)
    if abs(x) < 1e-12:
        return "0"
    texte = f"{x:.{digits}g}"
    if "e" in texte:
        mantisse, exposant = texte.split("e")
        texte = f"{mantisse}×10^{int(exposant)}"
    return texte.replace(".", ",").replace("-", "−")
 
 
def fmt_complexe(p, digits=4):
    if abs(p.imag) < 1e-9:
        return fmt(p.real, digits)
    signe = "+" if p.imag >= 0 else "−"
    return f"{fmt(p.real, digits)} {signe} {fmt(abs(p.imag), digits)}j"
 
 
def avec_unite(valeur, unite):
    if isinstance(valeur, str):
        return valeur
    return f"{fmt(valeur)} {unite}"
 
 
_EXPOSANTS = {2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹"}
 
 
def poly_str(coefficients, var="p"):
    """Écrit un polynôme (plus haut degré en premier), ex. p² + 3p + 2."""
    n = len(coefficients) - 1
    termes = []
    for i, c in enumerate(coefficients):
        c = float(c)
        puissance = n - i
        if abs(c) < 1e-15:
            continue
        module = abs(c)
        if puissance == 0:
            corps = fmt(module)
        else:
            coef = "" if abs(module - 1) < 1e-12 else fmt(module)
            if puissance == 1:
                corps = f"{coef}{var}"
            else:
                exposant = _EXPOSANTS.get(puissance, f"^{puissance}")
                corps = f"{coef}{var}{exposant}"
        termes.append(("−" if c < 0 else "+", corps))
    if not termes:
        return "0"
    texte = ("−" if termes[0][0] == "−" else "") + termes[0][1]
    for signe, corps in termes[1:]:
        texte += f" {signe} {corps}"
    return texte
 
 
# ==========================================================
# 2. GRAPHIQUES
# ==========================================================
 
def _vers_uri(fig):
    """Convertit une figure en URI PNG et la ferme toujours ensuite."""
    try:
        tampon = io.BytesIO()
        fig.savefig(tampon, format="png", dpi=120, bbox_inches="tight")
        tampon.seek(0)
        encode = base64.b64encode(tampon.read()).decode("utf-8")
        return "data:image/png;base64," + encode
    finally:
        plt.close(fig)
 
 
def _cadrer(ax, t, *courbes):
    """Fait commencer le temps à 0, et l'amplitude aussi si rien n'est négatif."""
    ax.set_xlim(0, float(t[-1]))
    bas = min(float(np.min(c)) for c in courbes)
    haut = max(float(np.max(c)) for c in courbes)
    if haut > 0 and bas >= -1e-9 * haut:
        ax.set_ylim(0, haut * 1.06)
    elif bas < 0 and haut <= -1e-9 * bas:
        ax.set_ylim(bas * 1.06, 0)
 
 
def create_graph(t, y, title, valeur_finale=None, entree=None):
    """Trace une réponse et, si possible, le signal d'entrée en pointillés."""
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(t, y, linewidth=2.4, color=INDIGO,
            label="sortie" if entree is not None else None)
    if entree is not None:
        ax.plot(t, entree, color="#5B6A89", linestyle=":", linewidth=1.8,
                label="entrée")
        ax.legend(loc="best", frameon=False)
    if valeur_finale is not None:
        ax.axhline(valeur_finale, color=AMBER, linestyle="--", linewidth=1.4,
                   label=f"valeur finale = {fmt(valeur_finale)}")
        ax.legend(loc="best", frameon=False)
    ax.set_title(title, fontsize=13)
    ax.set_xlabel("Temps (s)")
    ax.set_ylabel("Amplitude")
    ax.grid(True, color=GRID)
    ax.axhline(0, color="#8791A5", linewidth=0.8)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    courbes = [y]
    if entree is not None:
        courbes.append(entree)
    if valeur_finale is not None:
        courbes.append([valeur_finale])
    _cadrer(ax, t, *courbes)
    fig.tight_layout()
    return _vers_uri(fig)
 
 
def create_pz_map(poles, zeros):
    fig, ax = plt.subplots(figsize=(4.6, 3.6))
    points = list(poles) + list(zeros)
    etendue = max([1.0] + [abs(p) for p in points]) * 1.3
    ax.axvspan(-etendue, 0, color="#ECFDF5")
    ax.axhline(0, color="#8791A5", linewidth=0.9)
    ax.axvline(0, color="#8791A5", linewidth=0.9)
    ax.scatter(np.real(poles), np.imag(poles), marker="x", s=90,
               linewidths=2.4, color=RED, label="pôles", zorder=3)
    if len(zeros):
        ax.scatter(np.real(zeros), np.imag(zeros), marker="o", s=80,
                   facecolors="none", edgecolors="#3730A3", linewidths=2.2,
                   label="zéros", zorder=3)
    ax.set_xlim(-etendue, etendue * 0.5)
    ax.set_ylim(-etendue * 0.8, etendue * 0.8)
    ax.set_xlabel("Partie réelle")
    ax.set_ylabel("Partie imaginaire")
    ax.grid(True, color=GRID)
    # Légende hors du tracé : sa croix ne doit pas ressembler à un pôle.
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2,
              frameon=False, fontsize=9)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.tight_layout()
    return _vers_uri(fig)
 
 
# ==========================================================
# 2 bis. DONNÉES DES GRAPHIQUES AVEC CURSEUR (graphe.js)
# ==========================================================
 
def _liste(valeurs):
    """Nombres courts pour la page ; une valeur absente devient None."""
    return [float(f"{v:.7g}") if np.isfinite(v) else None
            for v in np.asarray(valeurs, dtype=float)]
 
 
def _axe(nom, unite, titre, log=False):
    return {"nom": nom, "unite": unite, "titre": titre, "log": log}
 
 
def _serie(x, y, nom="", couleur=INDIGO, tiret="", lire=True):
    return {"x": _liste(x), "y": _liste(y), "nom": nom, "couleur": couleur,
            "tiret": tiret, "lire": lire}
 
 
def tracer_temps(t, courbes, titre, valeur_finale=None):
    """Courbes en fonction du temps. courbes = liste de _serie(...)."""
    lignes = []
    if valeur_finale is not None:
        lignes.append({"y": float(valeur_finale), "couleur": AMBER,
                       "nom": f"valeur finale = {fmt(valeur_finale)}"})
    return {"titre": titre, "curseur": "x", "zero": True,
            "x": _axe("t", "s", "Temps (s)"),
            "y": _axe("sortie", "", "Amplitude"),
            "xlim": [0, float(t[-1])], "series": courbes, "lignes": lignes}
 
 
def tracer_poles(poles, zeros):
    """Carte des pôles et des zéros."""
    points = list(poles) + list(zeros)
    etendue = max([1.0] + [abs(p) for p in points]) * 1.3
 
    def cote(p):
        if abs(p.real) < 1e-8:
            return "sur l’axe imaginaire"
        return "à gauche" if p.real < 0 else "à droite"
 
    return {
        "titre": "Carte des pôles et des zéros", "curseur": "point",
        "forme": 0.8, "zone": True,
        "x": _axe("Re", "", "Partie réelle"),
        "y": _axe("Im", "", "Partie imaginaire"),
        "xlim": [-etendue, etendue * 0.5],
        "ylim": [-etendue * 0.8, etendue * 0.8],
        "series": [],
        "points": [
            {"x": float(p.real), "y": float(p.imag), "forme": forme,
             "couleur": couleur, "nom": nom + "s",
             "texte": f"{nom} {fmt_complexe(p)}, {cote(p)}"}
            for groupe, forme, couleur, nom in (
                (zeros, "rond", "#3730A3", "zéro"),
                (poles, "croix", RED, "pôle"))
            for p in np.asarray(groupe, dtype=complex)],
    }
 
 
def tracer_frequentiel(w, reponse, gain_db, phase_deg):
    """Bode, Nyquist et Black-Nichols."""
    omega = _axe("ω", "rad/s", "Pulsation ω (rad/s)", True)
    parametre = {"nom": "ω", "unite": "rad/s", "valeurs": _liste(w)}
 
    module = np.abs(reponse)
    limite = max(3.0, 3.0 * float(np.median(module)))
    coupe = module.max() > 20 * limite
    visible = np.where(module <= 4 * limite, reponse, np.nan) if coupe \
        else reponse
    positif = _serie(np.real(visible), np.imag(visible), "ω ≥ 0")
    positif["parametre"] = parametre
    nyquist = {
        "titre": "Diagramme de Nyquist", "curseur": "point", "egal": True,
        "forme": 0.7,
        "x": _axe("Re", "", "Partie réelle"),
        "y": _axe("Im", "", "Partie imaginaire"),
        "series": [
            _serie(np.real(visible), -np.imag(visible), "ω ≤ 0", AMBER,
                   "6 4", False),
            positif],
        "points": [{"x": -1, "y": 0, "forme": "croix", "couleur": RED,
                    "nom": "point critique (−1, 0)",
                    "texte": "point critique (−1, 0)"}],
    }
    if coupe:
        nyquist["xlim"] = nyquist["ylim"] = [-limite, limite]
    else:
        reel, imaginaire = np.real(visible), np.abs(np.imag(visible))
        gauche, droite = min(-1.0, reel.min()), max(0.0, reel.max())
        bord = 0.08 * max(droite - gauche, 2 * imaginaire.max())
        nyquist["xlim"] = [float(gauche - bord), float(droite + bord)]
        nyquist["ylim"] = [float(-imaginaire.max() - bord),
                           float(imaginaire.max() + bord)]
 
    nichols = _serie(phase_deg, gain_db)
    nichols["parametre"] = parametre
    return {
        "bode_gain": {
            "titre": "Diagramme de Bode, gain", "curseur": "x", "forme": 0.36,
            "x": omega, "y": _axe("gain", "dB", "Gain (dB)"),
            "series": [_serie(w, gain_db)]},
        "bode_phase": {
            "titre": "Diagramme de Bode, phase", "curseur": "x",
            "forme": 0.36,
            "x": omega, "y": _axe("phase", "°", "Phase (°)"),
            "series": [_serie(w, phase_deg, couleur=AMBER)]},
        "nyquist": nyquist,
        "nichols": {
            "titre": "Diagramme de Black-Nichols", "curseur": "point",
            "forme": 0.55,
            "x": _axe("phase", "°", "Phase (°)"),
            "y": _axe("gain", "dB", "Gain (dB)"),
            "series": [nichols],
            "xlim": [float(min(-190.0, phase_deg.min() - 10)),
                     float(phase_deg.max() + 10)],
            "lignes": [{"x": -180, "couleur": RED,
                        "nom": "phase critique : −180°"}]},
    }
 
 
# ==========================================================
# 3. ANALYSE
# ==========================================================
 
def analyser_stabilite(poles):
    tolerance = 1e-8
    parties_reelles = np.real(poles)
 
    if np.any(parties_reelles > tolerance):
        return "Instable"
 
    poles_axe = poles[np.abs(parties_reelles) <= tolerance]
 
    if len(poles_axe) > 0:
        for pole in poles_axe:
            multiplicite = np.sum(np.abs(poles - pole) < tolerance)
            if multiplicite > 1:
                return "Instable"
        return "Stabilité limite"
 
    return "Stable"
 
 
def calculer_temps_reponse(t, y, valeur_finale):
    if abs(valeur_finale) < 1e-12:
        return "Non applicable"
    tolerance = 0.02 * abs(valeur_finale)
    hors_zone = np.where(np.abs(y - valeur_finale) > tolerance)[0]
    if len(hors_zone) == 0:
        return 0.0
    dernier = hors_zone[-1]
    if dernier >= len(t) - 1:
        return "Non atteint"
    return round(float(t[dernier + 1]), 4)
 
 
def calculer_temps_montee(t, y, valeur_finale):
    if abs(valeur_finale) < 1e-12:
        return "Non applicable"
    seuil_10 = 0.1 * valeur_finale
    seuil_90 = 0.9 * valeur_finale
    if valeur_finale > 0:
        idx_10 = np.where(y >= seuil_10)[0]
        idx_90 = np.where(y >= seuil_90)[0]
    else:
        idx_10 = np.where(y <= seuil_10)[0]
        idx_90 = np.where(y <= seuil_90)[0]
    if len(idx_10) == 0 or len(idx_90) == 0:
        return "Non atteint"
    t10, t90 = t[idx_10[0]], t[idx_90[0]]
    if t90 < t10:
        return "Non déterminé"
    return round(float(t90 - t10), 4)
 
 
def _etape(titre, lignes, resultat, commentaire):
    return {"titre": titre, "lignes": lignes, "resultat": resultat,
            "commentaire": commentaire}
 
 
def verifier_resultats(*tableaux):
    """Refuse les résultats numériques contenant NaN ou l'infini."""
    for tableau in tableaux:
        valeurs = np.asarray(tableau)
        if not np.all(np.isfinite(valeurs)):
            raise ValueError(
                "Les calculs ont produit des valeurs numériques non valides. "
                "Vérifiez les coefficients du système."
            )
 
 
# ==========================================================
# 4. ANALYSE FRÉQUENTIELLE
# ==========================================================
 
def plage_frequences(poles, zeros):
    """Plage de pulsations adaptée aux pôles et aux zéros du système.
 
    La plage couvre toujours au moins 10^-3 à 10^3 rad/s, et s'élargit si un
    pôle ou un zéro se trouve en dehors.
    """
    points = np.concatenate([np.atleast_1d(poles), np.atleast_1d(zeros)])
    modules = np.abs(points)
    modules = modules[(modules > 1e-8) & (modules < 1e10)]
    bas, haut = -3.0, 3.0
    if len(modules):
        bas = min(bas, np.floor(np.log10(modules.min())) - 2)
        haut = max(haut, np.ceil(np.log10(modules.max())) + 2)
    nombre = int(FREQUENCY_POINTS * (haut - bas) / 6)
    grille = np.logspace(bas, haut, nombre)
    # Points supplémentaires autour des résonances peu amorties.
    fins = [m * (1 + np.linspace(-0.05, 0.05, 41)) for m in modules]
    return np.unique(np.concatenate([grille] + fins))
 
 
def decalage_phase(num, den, phase_depart):
    """Multiple de 360° qui place la phase sur sa valeur théorique.
 
    En basse fréquence, la phase vaut −90° par intégrateur et +90° par
    dérivateur, avec −180° de plus si le gain est négatif.
    """
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    i_num = np.flatnonzero(num)[-1]
    i_den = np.flatnonzero(den)[-1]
    derivateurs = len(num) - 1 - i_num
    integrateurs = len(den) - 1 - i_den
    theorique = 90.0 * (derivateurs - integrateurs)
    if num[i_num] / den[i_den] < 0:
        theorique -= 180.0
    return 360.0 * np.round((theorique - phase_depart) / 360.0)
 
 
def calculer_reponse_frequentielle(systeme):
    """Calcule la réponse fréquentielle, le gain en dB et la phase en degrés."""
    frequences = plage_frequences(systeme.poles, systeme.zeros)
    # Un point tombé exactement sur un pôle imaginaire donne l'infini.
    with np.errstate(divide="ignore", invalid="ignore"):
        w, reponse = signal.freqresp(systeme, w=frequences)
    valides = np.isfinite(reponse)
    w, reponse = w[valides], reponse[valides]
    if len(w) < 2:
        raise ValueError("La réponse fréquentielle ne peut pas être calculée.")
    gain_db = 20 * np.log10(np.maximum(np.abs(reponse), 1e-15))
    phase_deg = np.unwrap(np.angle(reponse)) * 180.0 / np.pi
    phase_deg = phase_deg + decalage_phase(systeme.num, systeme.den,
                                           phase_deg[0])
    verifier_resultats(gain_db, phase_deg)
    return w, reponse, gain_db, phase_deg
 
 
def franchissements(w, valeurs, cible, saut_max=np.inf):
    """
    Pulsations où la courbe traverse réellement la cible.
 
    Une courbe qui longe la cible sans la traverser n'est pas retenue, ni un
    saut brutal supérieur à saut_max (passage sur un pôle imaginaire).
    """
    w = np.asarray(w, dtype=float)
    ecart = np.asarray(valeurs, dtype=float) - cible
    utiles = np.flatnonzero(np.abs(ecart) > 1e-6)
    resultats = []
    for a, b in zip(utiles[:-1], utiles[1:]):
        if ecart[a] * ecart[b] < 0 and abs(ecart[b] - ecart[a]) <= saut_max:
            x1, x2 = np.log10(w[a]), np.log10(w[b])
            x = x1 - ecart[a] * (x2 - x1) / (ecart[b] - ecart[a])
            resultats.append(float(10 ** x))
    return resultats
 
 
def marge_la_plus_faible(pulsations, calcul):
    """Couple (pulsation, marge) dont la marge est la plus proche de zéro."""
    couples = [(omega, calcul(omega)) for omega in pulsations]
    if not couples:
        return None, None
    return min(couples, key=lambda couple: abs(couple[1]))
 
 
def calculer_indicateurs_frequentiels(num, den, w, reponse, gain_db, phase_deg):
    """Calcule les principaux indicateurs fréquentiels du système."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    w = np.asarray(w, dtype=float)
    gain_db = np.asarray(gain_db, dtype=float)
    phase_deg = np.asarray(phase_deg, dtype=float)
 
    # Gain maximal
    indice_max = int(np.argmax(gain_db))
    gain_max = float(gain_db[indice_max])
    omega_max = float(w[indice_max])
 
    # Gain statique
    if abs(den[-1]) < 1e-15:
        gain_statique = "Non défini : intégrateur"
        gain_statique_db = "Non défini"
    else:
        gain0 = float(num[-1] / den[-1])
        gain_statique = fmt(gain0)
        if abs(gain0) > 1e-15:
            gain_statique_db = f"{fmt(20 * np.log10(abs(gain0)))} dB"
        else:
            gain_statique_db = "−∞ dB"
 
    # Le gain tend vers l'infini en basse fréquence (intégrateur) ou à la
    # pulsation d'un pôle imaginaire : le maximum tracé n'a pas de sens.
    integrateur = abs(den[-1]) < 1e-15 and abs(num[-1]) > 1e-15
    poles = np.roots(den)
    pole_imaginaire = bool(np.any(
        (np.abs(poles.real) < 1e-8) & (np.abs(poles.imag) > 1e-8)))
    gain_infini = integrateur or pole_imaginaire
 
    # Coupure à −3 dB par rapport au gain maximal
    seuil_3db = gain_max - 3.0
    crossings = np.where(
        (gain_db[:-1] - seuil_3db) * (gain_db[1:] - seuil_3db) <= 0)[0]
    frequences_3db = []
    for i in crossings:
        x1 = np.log10(w[i])
        x2 = np.log10(w[i + 1])
        y1 = gain_db[i]
        y2 = gain_db[i + 1]
        if abs(y2 - y1) < 1e-15:
            freq = float(w[i])
        else:
            x = x1 + (seuil_3db - y1) * (x2 - x1) / (y2 - y1)
            freq = float(10 ** x)
        frequences_3db.append(freq)
    frequences_3db = sorted(frequences_3db)
 
    if gain_infini:
        coupure = "Non définie : gain maximal infini"
        bande = "Non définie"
    elif len(frequences_3db) >= 2:
        omega_bas = frequences_3db[0]
        omega_haut = frequences_3db[-1]
        bande_passante = omega_haut - omega_bas
        coupure = (f"ω basse = {fmt(omega_bas)} rad/s ; ω haute = "
                   f"{fmt(omega_haut)} rad/s")
        bande = f"{fmt(bande_passante)} rad/s"
    elif len(frequences_3db) == 1:
        omega_coupure = frequences_3db[0]
        coupure = f"{fmt(omega_coupure)} rad/s"
        if omega_max < omega_coupure:
            bande = f"{fmt(omega_coupure)} rad/s (depuis 0)"
        else:
            bande = f"À partir de {fmt(omega_coupure)} rad/s (passe-haut)"
    else:
        coupure = "Aucune : le gain ne baisse pas de 3 dB"
        bande = "Toutes les pulsations"
 
    # Résonance : vrai maximum situé à l'intérieur de la plage étudiée
    frequence_max_hz = omega_max / (2 * np.pi)
    au_bord = indice_max in (0, len(gain_db) - 1)
    reference = max(gain_db[0], gain_db[-1])
    if pole_imaginaire:
        omega_r = float(np.max(np.abs(poles.imag[np.abs(poles.real) < 1e-8])))
        resonance = f"{fmt(omega_r)} rad/s (gain infini)"
        resonance_hz = f"{fmt(omega_r / (2 * np.pi))} Hz"
    elif not au_bord and gain_max - reference > 0.01:
        resonance = f"{fmt(omega_max)} rad/s"
        resonance_hz = f"{fmt(frequence_max_hz)} Hz"
    else:
        resonance = resonance_hz = "Aucune résonance"
 
    if gain_infini:
        texte_gain = "Infini"
        texte_omega = "ω → 0" if integrateur else resonance
        texte_freq = "f → 0" if integrateur else resonance_hz
    elif au_bord:
        texte_gain = f"{fmt(gain_max)} dB"
        limite = "ω → 0" if indice_max == 0 else "ω → ∞"
        texte_omega, texte_freq = limite, limite.replace("ω", "f")
    else:
        texte_gain = f"{fmt(gain_max)} dB"
        texte_omega = f"{fmt(omega_max)} rad/s"
        texte_freq = f"{fmt(frequence_max_hz)} Hz"
 
    def lire(courbe, omega):
        return float(np.interp(np.log10(omega), np.log10(w), courbe))
 
    # Sans franchissement, il n'y a pas de point de mesure. Si la boucle
    # fermée est stable, rien ne peut l'amener à l'instabilité de cette
    # façon : la marge est infinie. Sinon, il n'y a pas de marge.
    from .stabilite import gains_critiques, polynome_ferme
 
    racines = np.roots(polynome_ferme(num, den, 1.0))
    boucle_stable = analyser_stabilite(racines) == "Stable"
    sans_franchissement = "Infinie" if boucle_stable else "Aucune"
 
    # Marge de phase : mesurée quand le gain vaut 0 dB. S'il y a plusieurs
    # franchissements, la plus faible marge est la plus contraignante.
    omega_gc, valeur = marge_la_plus_faible(
        franchissements(w, gain_db, 0.0),
        lambda omega: 180.0 + lire(phase_deg, omega))
    if omega_gc is None:
        frequence_recouvrement = "Aucune"
        marge_phase = sans_franchissement
    else:
        frequence_recouvrement = f"{fmt(omega_gc)} rad/s"
        marge_phase = f"{fmt(valeur)}°"
 
    # Marge de gain : mesurée quand la phase vaut −180°. Les gains critiques
    # donnent ces points exactement, même en ω = 0 ou à l'infini.
    omega_pc = None
    if len(den) > 1:
        limites = [(omega, float(20 * np.log10(k)))
                   for k, omega in gains_critiques(num, den)]
        if limites:
            omega_pc, valeur = min(limites, key=lambda c: abs(c[1]))
    if omega_pc is None:
        frequence_phase = "Aucune"
        marge_gain = sans_franchissement
    else:
        frequence_phase = (f"{fmt(omega_pc)} rad/s" if np.isfinite(omega_pc)
                           else "ω → ∞")
        marge_gain = f"{fmt(valeur)} dB"
 
    return [
        ("Gain maximal", texte_gain),
        ("Pulsation au gain maximal", texte_omega),
        ("Fréquence au gain maximal", texte_freq),
        ("Gain statique", gain_statique),
        ("Gain statique en décibels", gain_statique_db),
        ("Pulsation de coupure à −3 dB", coupure),
        ("Bande passante", bande),
        ("Pulsation de résonance", resonance),
        ("Fréquence de résonance", resonance_hz),
        ("Pulsation de recouvrement en gain", frequence_recouvrement),
        ("Marge de phase", marge_phase),
        ("Pulsation de recouvrement de phase", frequence_phase),
        ("Marge de gain", marge_gain),
    ]
 
 
def creer_diagramme_bode(w, gain_db, phase_deg):
    """Génère le diagramme de Bode."""
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    axes[0].semilogx(w, gain_db, color=INDIGO, linewidth=2)
    axes[0].set_title("Diagramme de Bode")
    axes[0].set_ylabel("Gain (dB)")
    axes[0].grid(True, which="both", color=GRID)
    axes[1].semilogx(w, phase_deg, color=AMBER, linewidth=2)
    axes[1].set_xlabel("Pulsation ω (rad/s)")
    axes[1].set_ylabel("Phase (°)")
    axes[1].grid(True, which="both", color=GRID)
    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.tight_layout()
    return _vers_uri(fig)
 
 
def creer_diagramme_nyquist(reponse):
    """Génère le diagramme de Nyquist."""
    # Près d'un intégrateur ou d'une résonance, le module devient énorme et
    # masque le point critique : on limite alors la fenêtre du tracé.
    module = np.abs(reponse)
    limite = max(3.0, 3.0 * float(np.median(module)))
    coupe = module.max() > 20 * limite
    if coupe:
        reponse = np.where(module <= 4 * limite, reponse, np.nan)
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(np.real(reponse), np.imag(reponse), color=INDIGO, linewidth=2,
            label="ω ≥ 0")
    ax.plot(np.real(reponse), -np.imag(reponse), color=AMBER, linewidth=1.5,
            linestyle="--", label="ω ≤ 0")
    ax.scatter([-1], [0], color=RED, marker="x", s=100, linewidths=2.5,
               label="Point critique (−1, 0)")
    ax.axhline(0, color="#8791A5", linewidth=0.8)
    ax.axvline(0, color="#8791A5", linewidth=0.8)
    ax.set_title("Diagramme de Nyquist")
    ax.set_xlabel("Partie réelle")
    ax.set_ylabel("Partie imaginaire")
    ax.grid(True, color=GRID)
    ax.legend(frameon=False)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    if coupe:
        ax.set_xlim(-limite, limite)
        ax.set_ylim(-limite, limite)
        ax.set_aspect("equal", adjustable="box")
    else:
        ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    return _vers_uri(fig)
 
 
def creer_diagramme_black_nichols(gain_db, phase_deg):
    """Génère le diagramme de Black-Nichols."""
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(phase_deg, gain_db, color=INDIGO, linewidth=2)
    ax.axhline(0, color="#8791A5", linewidth=0.8, linestyle="--")
    ax.axvline(-180, color=RED, linewidth=1, linestyle="--",
               label="Phase critique : −180°")
    ax.set_title("Diagramme de Black-Nichols")
    ax.set_xlabel("Phase (°)")
    ax.set_ylabel("Gain (dB)")
    ax.grid(True, color=GRID)
    ax.legend(frameon=False)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.tight_layout()
    return _vers_uri(fig)
 
 
# ==========================================================
# 5. SIMULATION COMPLETE
# ==========================================================
 
def simulate_system(
    numerator,
    denominator,
    input_type="step",
    duration=10,
    pulse_amplitude=1,
    pulse_width=0.1,
    with_images=True,
    amplitude=1,
):
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
 
    # ---- vérifications de sécurité ---------------------------------
    if num.ndim != 1 or den.ndim != 1:
        raise ValueError("Les coefficients doivent être des listes simples.")
 
    if num.size == 0 or den.size == 0:
        raise ValueError("Les coefficients sont obligatoires.")
 
    if num.size > MAX_COEFFICIENTS or den.size > MAX_COEFFICIENTS:
        raise ValueError(
            f"Maximum autorisé : {MAX_COEFFICIENTS} coefficients par polynôme."
        )
 
    if not np.all(np.isfinite(num)):
        raise ValueError("Le numérateur contient une valeur invalide.")
    if not np.all(np.isfinite(den)):
        raise ValueError("Le dénominateur contient une valeur invalide.")
 
    if np.any(np.abs(num) > MAX_COEFFICIENT_VALUE):
        raise ValueError("Les coefficients du numérateur sont trop grands.")
    if np.any(np.abs(den) > MAX_COEFFICIENT_VALUE):
        raise ValueError("Les coefficients du dénominateur sont trop grands.")
 
    if den[0] == 0:
        raise ValueError(
            "Le premier coefficient du dénominateur ne peut pas être nul."
        )
    if np.all(num == 0):
        raise ValueError("Le numérateur ne peut pas être entièrement nul.")
 
    num = np.trim_zeros(num, "f")
 
    if len(num) > len(den):
        raise ValueError(
            "Le degré du numérateur ne doit pas dépasser celui du dénominateur."
        )
 
    try:
        duration = float(duration)
        pulse_amplitude = float(pulse_amplitude)
        pulse_width = float(pulse_width)
        amplitude = float(amplitude)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Les paramètres de simulation sont invalides.")
 
    if not np.isfinite(duration) or not 0 < duration <= MAX_DURATION:
        raise ValueError(
            f"La durée doit être comprise entre 0 et {MAX_DURATION:g} secondes."
        )
    if input_type not in ("step", "impulse", "ramp"):
        raise ValueError("Le type d'entrée sélectionné est invalide.")
    if not np.isfinite(amplitude) or amplitude <= 0:
        raise ValueError("L'amplitude de l'entrée doit être positive.")
    if not np.isfinite(pulse_amplitude):
        raise ValueError("L'amplitude de l'impulsion est invalide.")
    if (
        not np.isfinite(pulse_width)
        or pulse_width <= 0
        or pulse_width >= duration
    ):
        raise ValueError(
            "La largeur de l'impulsion doit être positive "
            "et inférieure à la durée de simulation."
        )
 
    # ---- système et réponses ------------------------------------------
    systeme = signal.TransferFunction(num, den)
    t = np.linspace(0, duration, SIMULATION_POINTS)
    # Le système est linéaire : une entrée A fois plus grande donne une
    # sortie A fois plus grande.
    t_step, y_step = signal.step(systeme, T=t)
    y_step = amplitude * y_step
    verifier_resultats(t_step, y_step)
 
    images = {}
    traces = {}
    frequency_metrics = []
    if with_images:
        t_imp, y_imp = signal.impulse(systeme, T=t)
        y_imp = amplitude * y_imp
        u_pulse = np.where(
            t < pulse_width, amplitude * pulse_amplitude, 0.0)
        t_pulse, y_pulse, _ = signal.lsim(systeme, U=u_pulse, T=t)
        t_ramp, y_ramp, _ = signal.lsim(systeme, U=amplitude * t, T=t)
        verifier_resultats(
            t_imp, y_imp,
            t_pulse, y_pulse,
            t_ramp, y_ramp,
        )
 
    # ---- identification -------------------------------------------------
    ordre = len(den) - 1
    poles = np.roots(den)
    zeros = np.roots(num) if len(num) > 1 else np.array([])
    verifier_resultats(poles, zeros)
    # pôles et zéros triés : le plus proche de l'axe imaginaire d'abord
    poles = poles[np.argsort(-np.real(poles), kind="stable")]
    if len(zeros):
        zeros = zeros[np.argsort(-np.real(zeros), kind="stable")]
    classe = int(np.sum(np.abs(poles) < 1e-8))
    gain = num[-1] / den[-1] if den[-1] != 0 else None
    stabilite = analyser_stabilite(poles)
    stable = stabilite == "Stable" and gain is not None
 
    # Valeur finale de la sortie pour un échelon d'amplitude A
    finale = amplitude * gain if gain is not None else None
 
    if amplitude == 1:
        noms_entree = {"step": "Échelon unitaire",
                       "impulse": "Impulsion idéale",
                       "ramp": "Rampe unitaire"}
    else:
        noms_entree = {"step": f"Échelon d’amplitude {fmt(amplitude)}",
                       "impulse": f"Impulsion idéale d’aire {fmt(amplitude)}",
                       "ramp": f"Rampe de pente {fmt(amplitude)}"}
 
    # ---- indicateurs de la réponse indicielle ---------------------------
    depassement = t_pic = t_montee = t_rep = erreur = "Non applicable"
    y_max = None
    if stable:
        erreur = abs(amplitude - finale)
        if abs(gain) > 1e-12:
            if gain > 0:
                y_max = float(np.max(y_step))
                depassement = max(
                    0.0, (y_max - finale) / abs(finale) * 100)
                t_pic = float(t_step[np.argmax(y_step)])
            else:
                y_max = float(np.min(y_step))
                depassement = max(
                    0.0, (finale - y_max) / abs(finale) * 100)
                t_pic = float(t_step[np.argmin(y_step)])
            t_rep = calculer_temps_reponse(t_step, y_step, float(finale))
            t_montee = calculer_temps_montee(t_step, y_step, float(finale))
            depassement = round(float(depassement), 2)
            t_pic = round(t_pic, 4)
 
    # ---- identification affichée ---------------------------------------
    poles_txt = ", ".join(fmt_complexe(p) for p in poles)
    zeros_txt = (", ".join(fmt_complexe(z) for z in zeros)
                 if len(zeros) else "Aucun zéro fini")
    identification = [
        ("Stabilité", stabilite),
        ("Ordre", str(ordre)),
        ("Classe", str(classe)),
        ("Gain statique", fmt(gain) if gain is not None else "Non défini"),
        ("Pôles", poles_txt),
        ("Zéros", zeros_txt),
    ]
    if ordre == 2 and den[0] * den[2] > 0:
        wn = float(np.sqrt(den[2] / den[0]))
        zeta = float(den[1] / (2 * np.sqrt(den[0] * den[2])))
        identification.append(("Pulsation propre ωn", f"{fmt(wn)} rad/s"))
        identification.append(("Amortissement ζ", fmt(zeta)))
 
    performance = [
        ("Valeur finale",
         fmt(finale) if stable else "Non applicable", "y(∞) = A × H(0)"),
        ("Erreur statique", fmt(erreur), "ε = |A − y(∞)| pour un échelon d’amplitude A"),
        ("Dépassement", avec_unite(depassement, "%"),
         "(y_max − y∞) / |y∞| × 100"),
        ("Instant du pic", avec_unite(t_pic, "s"), "instant du maximum de y(t)"),
        ("Temps de montée", avec_unite(t_montee, "s"), "de 10 % à 90 % de y(∞)"),
        ("Temps de réponse à 2 %", avec_unite(t_rep, "s"),
         "dernier instant hors de la bande ±2 %"),
    ]
 
    # ---- procédures de calcul détaillées -------------------------------
    etapes = []
 
    etapes.append(_etape(
        "Ordre et classe",
        [f"H(p) = N(p) / D(p) = ({poly_str(num)}) / ({poly_str(den)})",
         f"ordre n = degré de D(p) = {ordre}",
         f"classe = nombre de pôles en p = 0 = {classe}"],
        f"n = {ordre} · classe {classe}",
        ("Aucun pôle nul : le système n’a pas d’intégrateur."
         if classe == 0 else
         f"Le système contient {classe} intégrateur(s)."),
    ))
 
    lignes_poles = [f"D(p) = {poly_str(den)} = 0"]
    if ordre == 0:
        lignes_poles = ["D(p) est une constante : aucun pôle"]
    elif ordre == 1:
        lignes_poles.append(
            f"p = −b / a = −{fmt(den[1])} / {fmt(den[0])} = {fmt(poles[0].real)}")
    elif ordre == 2:
        a, b, c = den
        delta = b * b - 4 * a * c
        lignes_poles.append(
            f"a = {fmt(a)} ; b = {fmt(b)} ; c = {fmt(c)}")
        lignes_poles.append(
            f"Δ = b² − 4ac = {fmt(b)}² − 4 × {fmt(a)} × {fmt(c)} = {fmt(delta)}")
        lignes_poles.append("p = (−b ± √Δ) / 2a" if delta >= 0
                            else "p = (−b ± j√|Δ|) / 2a")
    else:
        lignes_poles.append(
            "Les racines de D(p) sont calculées numériquement (ordre ≥ 3).")
    partie_max = float(np.max(np.real(poles))) if len(poles) else 0.0
    if stabilite == "Stable":
        com_poles = ("Tous les pôles ont une partie réelle strictement "
                     "négative : le système est stable.")
    elif stabilite == "Instable":
        com_poles = (f"Un pôle a une partie réelle positive "
                     f"({fmt(partie_max)}), ou un pôle multiple est sur l’axe "
                     "imaginaire : le système est instable.")
    else:
        com_poles = ("Un pôle simple est sur l’axe imaginaire et aucun n’est "
                     "à droite : stabilité limite.")
    etapes.append(_etape(
        "Pôles", lignes_poles,
        " ; ".join(f"p{i + 1} = {fmt_complexe(p)}" for i, p in enumerate(poles))
        or "aucun pôle",
        com_poles,
    ))
 
    if len(num) == 1:
        etapes.append(_etape(
            "Zéros", ["N(p) est une constante : aucun zéro fini"],
            "aucun zéro fini", "La fonction de transfert n’a pas de zéro fini."))
    else:
        lignes_z = [f"N(p) = {poly_str(num)} = 0"]
        if len(num) == 2:
            lignes_z.append(
                f"z = −b / a = −{fmt(num[1])} / {fmt(num[0])} = {fmt(zeros[0].real)}")
        else:
            lignes_z.append("Les racines de N(p) sont calculées numériquement.")
        etapes.append(_etape(
            "Zéros", lignes_z,
            " ; ".join(f"z{i + 1} = {fmt_complexe(z)}"
                       for i, z in enumerate(zeros)),
            "Un zéro proche des pôles modifie l’allure de la réponse "
            "(dépassement, vitesse)."))
 
    if gain is not None:
        etapes.append(_etape(
            "Gain statique",
            [f"H(0) = N(0) / D(0) = {fmt(num[-1])} / {fmt(den[-1])}",
             f"H(0) = {fmt(gain)}"],
            f"H(0) = {fmt(gain)}",
            (f"En régime permanent, la sortie à un échelon d’amplitude "
             f"{fmt(amplitude)} tend vers {fmt(finale)}." if stable else
             "La valeur finale n’existe que si le système est stable.")))
    else:
        etapes.append(_etape(
            "Gain statique",
            ["D(0) = 0 : H(p) possède un pôle en p = 0",
             "H(0) n’est pas défini (intégrateur)"],
            "non défini", "Le gain statique est infini pour un intégrateur."))
 
    if stable:
        com_err = ("Erreur nulle : le système est précis en régime permanent."
                   if erreur < 1e-6 * amplitude else
                   f"Écart de {fmt(erreur / amplitude * 100, 3)} % entre la sortie finale "
                   "et la consigne.")
        etapes.append(_etape(
            "Erreur statique",
            [f"A = {fmt(amplitude)}",
             f"y(∞) = A × H(0) = {fmt(amplitude)} × {fmt(gain)} = "
             f"{fmt(finale)}",
             f"ε = |A − y(∞)| = |{fmt(amplitude)} − {fmt(finale)}| = "
             f"{fmt(erreur)}"],
            f"ε = {fmt(erreur)}", com_err))
    else:
        etapes.append(_etape(
            "Erreur statique",
            ["L’erreur statique n’est définie que pour un système stable "
             "ayant un gain statique."],
            "non applicable", "Rendez d’abord le système stable."))
 
    if stable and abs(gain) > 1e-12 and y_max is not None:
        etapes.append(_etape(
            "Réponse temporelle",
            [f"D = (y_max − y∞) / |y∞| × 100 = ({fmt(y_max)} − {fmt(finale)}) / "
             f"{fmt(abs(finale))} × 100 = {fmt(depassement)} %",
             f"t_pic = {fmt(t_pic)} s (instant du maximum)",
             f"t_m = t(90 %) − t(10 %) = {avec_unite(t_montee, 's')}",
             f"t_r(2 %) = dernier instant hors de la bande ±2 % de y∞ = "
             f"{avec_unite(t_rep, 's')}"],
            f"D = {fmt(depassement)} % · t_r = {avec_unite(t_rep, 's')}",
            f"Ces indicateurs sont mesurés sur la réponse à un échelon "
            f"d’amplitude {fmt(amplitude)}."))
    else:
        etapes.append(_etape(
            "Réponse temporelle",
            ["Les indicateurs de la réponse indicielle ne sont définis que "
             "pour un système stable de gain statique non nul."],
            "non applicable", ""))
 
    numero = 0
    for etape in etapes:
        lignes = []
        for texte in etape["lignes"]:
            numero += 1
            lignes.append({"t": texte, "n": numero})
        etape["lignes"] = lignes
 
    # ---- conclusion ----------------------------------------------------
    if stabilite == "Stable":
        c_stab = ("Le système est stable : tous ses pôles sont à partie "
                  "réelle négative, la réponse libre tend vers zéro.")
    elif stabilite == "Instable":
        c_stab = ("Le système est instable : la réponse peut diverger "
                  "avec le temps.")
    else:
        c_stab = ("Le système est à la limite de la stabilité : des "
                  "oscillations persistantes peuvent apparaître.")
 
    if stable and not isinstance(t_rep, str):
        d = depassement if not isinstance(depassement, str) else 0
        qualif = ("faible" if d < 5 else "modéré" if d < 20 else "important")
        c_rap = (f"Temps de réponse à 2 % de {fmt(t_rep)} s"
                 + (f" et temps de montée de {fmt(t_montee)} s"
                    if not isinstance(t_montee, str) else "")
                 + f", avec un dépassement {qualif} ({fmt(d)} %).")
    elif stable:
        c_rap = ("Le régime permanent n’est pas atteint sur la durée simulée : "
                 "augmentez la durée.")
    else:
        c_rap = "Non évaluée : le système n’est pas stable."
 
    if stable:
        c_pre = ("Erreur statique nulle : le système est précis."
                 if erreur < 1e-6 * amplitude else
                 f"Erreur statique de {fmt(erreur)} pour un échelon "
                 f"d’amplitude {fmt(amplitude)}.")
    else:
        c_pre = "Non évaluée : le système n’est pas stable."
 
    conclusion = [("Stabilité", c_stab), ("Rapidité", c_rap),
                  ("Précision", c_pre)]
 
    # ---- graphiques ----------------------------------------------------
    if with_images:
        choix = {"step": (t_step, y_step), "impulse": (t_imp, y_imp),
                 "ramp": (t_ramp, y_ramp)}[input_type]
        # L'entrée n'est tracée que si elle reste comparable à la sortie :
        # sinon elle écraserait la courbe.
        entree = {"step": np.full_like(t, amplitude), "impulse": None,
                  "ramp": amplitude * t}[input_type]
        if entree is not None:
            rapport = np.max(np.abs(choix[1])) / np.max(entree)
            if not 0.2 <= rapport <= 5:
                entree = None
        images = {
            "selected": create_graph(
                choix[0], choix[1],
                f"Réponse à l’entrée choisie : {noms_entree[input_type].lower()}",
                float(finale) if (stable and input_type == "step") else None,
                entree),
            "impulse": create_graph(
                t_imp, y_imp, "Réponse impulsionnelle idéale"),
            "pulse": create_graph(
                t_pulse, y_pulse, "Réponse à une impulsion rectangulaire"),
            "pz": create_pz_map(poles, zeros),
        }
 
        w, reponse, gain_db, phase_deg = calculer_reponse_frequentielle(systeme)
        frequency_metrics = calculer_indicateurs_frequentiels(
            num, den, w, reponse, gain_db, phase_deg)
        images.update({
            "bode": creer_diagramme_bode(w, gain_db, phase_deg),
            "nyquist": creer_diagramme_nyquist(reponse),
            "nichols": creer_diagramme_black_nichols(gain_db, phase_deg),
        })
 
        # Mêmes courbes, pour les graphiques avec curseur
        sorties = [_serie(t, choix[1], "sortie")]
        if entree is not None:
            sorties.append(_serie(t, entree, "entrée", "#5B6A89", "2 4",
                                  False))
        traces = {
            "selected": tracer_temps(
                t, sorties, "Réponse à l’entrée choisie",
                finale if (stable and input_type == "step") else None),
            "impulse": tracer_temps(
                t, [_serie(t, y_imp, "sortie")],
                "Réponse à une impulsion idéale"),
            "pulse": tracer_temps(
                t, [_serie(t, y_pulse, "sortie")],
                "Réponse à une impulsion rectangulaire"),
            "pz": tracer_poles(poles, zeros),
            **tracer_frequentiel(w, reponse, gain_db, phase_deg),
        }
 
    # ---- valeurs brutes pour le diagnostic ------------------------------
    parties = np.real(poles)
    mesures = {
        "stabilite": stabilite,
        "poles_gauche": int(np.sum(parties < -1e-8)),
        "poles_axe": int(np.sum(np.abs(parties) <= 1e-8)),
        "poles_droite": int(np.sum(parties > 1e-8)),
        "erreur": float(erreur / amplitude * 100) if stable else None,
        "depassement": depassement,
        "temps": t_rep,
        "duree": duration,
        "trainage": None,
    }
    if input_type == "ramp" and stable and len(den) > 1:
        # Écart final avec une rampe : A × (d1 − n1) / d0 si H(0) = 1.
        n1 = num[-2] if len(num) > 1 else 0.0
        if abs(gain - 1) < 1e-9:
            mesures["trainage"] = fmt(
                abs(amplitude * (den[-2] - n1) / den[-1]))
        else:
            mesures["trainage"] = "infini"
 
    return {
        "images": images,
        "mesures": mesures,
        "traces": traces,
        "frequency_metrics": frequency_metrics,
        "stability": stabilite,
        "stability_class": {"Stable": "ok", "Instable": "bad"}.get(
            stabilite, "warn"),
        "input_name": noms_entree[input_type],
        "duration": duration,
        "amplitude": amplitude,
        "identification": identification,
        "performance": performance,
        "calculs": etapes,
        "conclusion": conclusion,
    }
 
 
# ==========================================================
# 6. CORRECTEURS P, PI, PD ET PID
# ==========================================================
 
def simuler_avec_correcteur(num, den, type_correcteur, kp, ki, kd, duree,
                            amplitude=1):
    """Simule le système corrigé en boucle fermée à retour unitaire."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
 
    if den.size == 0 or abs(den[0]) < 1e-15:
        raise ValueError("Dénominateur invalide.")
    if type_correcteur not in ("P", "PI", "PD", "PID"):
        raise ValueError("Type de correcteur non reconnu.")
 
    valeurs = [kp]
    if type_correcteur in ("PI", "PID"):
        valeurs.append(ki)
    if type_correcteur in ("PD", "PID"):
        valeurs.append(kd)
    if not all(np.isfinite(v) for v in valeurs):
        raise ValueError("Les gains doivent être des nombres finis.")
 
    # Correcteur C(p) = num_c / den_c
    if type_correcteur == "P":
        num_c = np.array([kp])
        den_c = np.array([1.0])
    elif type_correcteur == "PI":
        num_c = np.array([kp, ki])
        den_c = np.array([1.0, 0.0])
    elif type_correcteur == "PD":
        num_c = np.array([kd, kp])
        den_c = np.array([1.0])
    else:
        num_c = np.array([kd, kp, ki])
        den_c = np.array([1.0, 0.0])
 
    # Boucle ouverte puis boucle fermée
    num_ouvert = np.polymul(num_c, num)
    den_ouvert = np.polymul(den_c, den)
    den_ferme = np.polyadd(den_ouvert, num_ouvert)
 
    num_ferme = np.trim_zeros(num_ouvert, "f")
    den_ferme = np.trim_zeros(den_ferme, "f")
 
    if num_ferme.size == 0 or den_ferme.size == 0:
        raise ValueError("Impossible de construire le système corrigé.")
    if len(num_ferme) > len(den_ferme):
        raise ValueError("Le système corrigé obtenu n'est pas propre.")
    if abs(den_ferme[0]) < 1e-15:
        raise ValueError("Dénominateur corrigé invalide.")
 
    facteur = den_ferme[0]
    num_ferme = num_ferme / facteur
    den_ferme = den_ferme / facteur
 
    resultats = simulate_system(
        num_ferme.tolist(), den_ferme.tolist(), "step", duree,
        with_images=True, amplitude=amplitude)
 
    return {
        "numerateur_corrige": num_ferme.tolist(),
        "denominateur_corrige": den_ferme.tolist(),
        "resultats": resultats,
    }
 
 
# ==========================================================
# 7. COMPARAISON DE DEUX SYSTÈMES
# ==========================================================
 
def creer_graphique_comparaison(t, y_a, y_b, nom_a, nom_b, amplitude=1):
    """Superpose les réponses indicielles de deux systèmes."""
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(t, y_a, color=INDIGO, linewidth=2.3, label=nom_a)
    ax.plot(t, y_b, color=AMBER, linewidth=2.3, linestyle="--", label=nom_b)
    ax.set_title("Réponses à un échelon unitaire" if amplitude == 1 else
                 f"Réponses à un échelon d’amplitude {fmt(amplitude)}")
    ax.set_xlabel("Temps (s)")
    ax.set_ylabel("Amplitude")
    ax.grid(True, color=GRID)
    ax.axhline(0, color="#8791A5", linewidth=0.8)
    ax.legend(frameon=False)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    _cadrer(ax, t, y_a, y_b)
    fig.tight_layout()
    return _vers_uri(fig)
 
 
def comparer_systemes(num_a, den_a, num_b, den_b, duree,
                      nom_a="Système initial", nom_b="Système de comparaison",
                      amplitude=1):
    """Compare deux systèmes à partir de leur réponse indicielle."""
    resultat_a = simulate_system(
        num_a, den_a, input_type="step", duration=duree, with_images=False,
        amplitude=amplitude)
    resultat_b = simulate_system(
        num_b, den_b, input_type="step", duration=duree, with_images=False,
        amplitude=amplitude)
 
    systeme_a = signal.TransferFunction(
        np.asarray(num_a, dtype=float), np.asarray(den_a, dtype=float))
    systeme_b = signal.TransferFunction(
        np.asarray(num_b, dtype=float), np.asarray(den_b, dtype=float))
    t = np.linspace(0, float(duree), SIMULATION_POINTS)
    t_a, y_a = signal.step(systeme_a, T=t)
    t_b, y_b = signal.step(systeme_b, T=t)
    y_a, y_b = amplitude * y_a, amplitude * y_b
    verifier_resultats(t_a, y_a, t_b, y_b)
 
    graphique = creer_graphique_comparaison(
        t_a, y_a, y_b, nom_a, nom_b, amplitude)
 
    indicateurs = []
    performances_a = {
        nom: valeur for nom, valeur, formule in resultat_a["performance"]}
    performances_b = {
        nom: valeur for nom, valeur, formule in resultat_b["performance"]}
    criteres = ["Valeur finale", "Erreur statique", "Dépassement",
                "Instant du pic", "Temps de montée", "Temps de réponse à 2 %"]
    for critere in criteres:
        indicateurs.append({
            "nom": critere,
            "systeme_a": performances_a.get(critere, "Non disponible"),
            "systeme_b": performances_b.get(critere, "Non disponible"),
        })
 
    stabilite_a = resultat_a["stability"]
    stabilite_b = resultat_b["stability"]
    if stabilite_a == "Stable" and stabilite_b != "Stable":
        conclusion = f"{nom_a} est stable, contrairement à {nom_b}."
    elif stabilite_b == "Stable" and stabilite_a != "Stable":
        conclusion = f"{nom_b} est stable, contrairement à {nom_a}."
    elif stabilite_a == "Stable" and stabilite_b == "Stable":
        conclusion = (
            "Les deux systèmes sont stables. Comparez leurs temps de réponse, "
            "leurs dépassements et leurs erreurs statiques pour déterminer "
            "le plus performant.")
    else:
        conclusion = (
            "Les deux systèmes ne sont pas asymptotiquement stables. "
            "Une amélioration de leur stabilité est nécessaire.")
 
    return {
        "graphique": graphique,
        "nom_a": nom_a,
        "nom_b": nom_b,
        "numerateur_a": poly_str(num_a),
        "denominateur_a": poly_str(den_a),
        "numerateur_b": poly_str(num_b),
        "denominateur_b": poly_str(den_b),
        "stabilite_a": stabilite_a,
        "stabilite_b": stabilite_b,
        "indicateurs": indicateurs,
        "conclusion": conclusion,
        "traces": {"comparaison": tracer_temps(
            t, [_serie(t, y_a, nom_a), _serie(t, y_b, nom_b, AMBER, "7 4")],
            "Réponses à un échelon")},
        "resultat_a": resultat_a,
        "resultat_b": resultat_b,
    }
 