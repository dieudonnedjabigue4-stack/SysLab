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


def create_graph(t, y, title, valeur_finale=None):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(t, y, linewidth=2.4, color=INDIGO)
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
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.tight_layout()
    return _vers_uri(fig)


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
# 4. SIMULATION COMPLETE
# ==========================================================

def simulate_system(
    numerator,
    denominator,
    input_type="step",
    duration=10,
    pulse_amplitude=1,
    pulse_width=0.1,
    with_images=True,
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
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Les paramètres de simulation sont invalides.")

    if not np.isfinite(duration) or not 0 < duration <= MAX_DURATION:
        raise ValueError(
            f"La durée doit être comprise entre 0 et {MAX_DURATION:g} secondes."
        )
    if input_type not in ("step", "impulse", "ramp"):
        raise ValueError("Le type d'entrée sélectionné est invalide.")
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
    t_step, y_step = signal.step(systeme, T=t)
    verifier_resultats(t_step, y_step)

    images = {}
    if with_images:
        t_imp, y_imp = signal.impulse(systeme, T=t)
        u_pulse = np.where(t < pulse_width, pulse_amplitude, 0.0)
        t_pulse, y_pulse, _ = signal.lsim(systeme, U=u_pulse, T=t)
        t_ramp, y_ramp, _ = signal.lsim(systeme, U=t, T=t)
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

    noms_entree = {"step": "Échelon unitaire", "impulse": "Impulsion idéale",
                   "ramp": "Rampe unitaire"}

    # ---- indicateurs de la réponse indicielle ---------------------------
    depassement = t_pic = t_montee = t_rep = erreur = "Non applicable"
    y_max = None
    if stable:
        erreur = abs(1 - gain)
        if abs(gain) > 1e-12:
            if gain > 0:
                y_max = float(np.max(y_step))
                depassement = max(0.0, (y_max - gain) / abs(gain) * 100)
                t_pic = float(t_step[np.argmax(y_step)])
            else:
                y_max = float(np.min(y_step))
                depassement = max(0.0, (gain - y_max) / abs(gain) * 100)
                t_pic = float(t_step[np.argmin(y_step)])
            t_rep = calculer_temps_reponse(t_step, y_step, float(gain))
            t_montee = calculer_temps_montee(t_step, y_step, float(gain))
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
         fmt(gain) if stable else "Non applicable", "y(∞) = H(0)"),
        ("Erreur statique", fmt(erreur), "ε = |1 − H(0)| pour un échelon"),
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
            (f"En régime permanent, la sortie à un échelon unitaire tend vers "
             f"{fmt(gain)}." if stable else
             "La valeur finale n’existe que si le système est stable.")))
    else:
        etapes.append(_etape(
            "Gain statique",
            ["D(0) = 0 : H(p) possède un pôle en p = 0",
             "H(0) n’est pas défini (intégrateur)"],
            "non défini", "Le gain statique est infini pour un intégrateur."))

    if stable:
        com_err = ("Erreur nulle : le système est précis en régime permanent."
                   if erreur < 1e-6 else
                   f"Écart de {fmt(erreur * 100, 3)} % entre la sortie finale "
                   "et la consigne.")
        etapes.append(_etape(
            "Erreur statique",
            [f"y(∞) = H(0) = {fmt(gain)}",
             f"ε = |1 − y(∞)| = |1 − {fmt(gain)}| = {fmt(erreur)}"],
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
            [f"D = (y_max − y∞) / |y∞| × 100 = ({fmt(y_max)} − {fmt(gain)}) / "
             f"{fmt(abs(gain))} × 100 = {fmt(depassement)} %",
             f"t_pic = {fmt(t_pic)} s (instant du maximum)",
             f"t_m = t(90 %) − t(10 %) = {avec_unite(t_montee, 's')}",
             f"t_r(2 %) = dernier instant hors de la bande ±2 % de y∞ = "
             f"{avec_unite(t_rep, 's')}"],
            f"D = {fmt(depassement)} % · t_r = {avec_unite(t_rep, 's')}",
            "Ces indicateurs sont mesurés sur la réponse à un échelon unitaire."))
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
                 if erreur < 1e-6 else
                 f"Erreur statique de {fmt(erreur)} à l’échelon unitaire.")
    else:
        c_pre = "Non évaluée : le système n’est pas stable."

    conclusion = [("Stabilité", c_stab), ("Rapidité", c_rap),
                  ("Précision", c_pre)]

    # ---- graphiques ----------------------------------------------------
    if with_images:
        choix = {"step": (t_step, y_step), "impulse": (t_imp, y_imp),
                 "ramp": (t_ramp, y_ramp)}[input_type]
        images = {
            "selected": create_graph(
                choix[0], choix[1],
                f"Réponse à l’entrée choisie : {noms_entree[input_type].lower()}",
                float(gain) if (stable and input_type == "step") else None),
            "impulse": create_graph(
                t_imp, y_imp, "Réponse impulsionnelle idéale"),
            "pulse": create_graph(
                t_pulse, y_pulse, "Réponse à une impulsion rectangulaire"),
            "pz": create_pz_map(poles, zeros),
        }

    return {
        "images": images,
        "stability": stabilite,
        "stability_class": {"Stable": "ok", "Instable": "bad"}.get(
            stabilite, "warn"),
        "input_name": noms_entree[input_type],
        "duration": duration,
        "identification": identification,
        "performance": performance,
        "calculs": etapes,
        "conclusion": conclusion,
    }
