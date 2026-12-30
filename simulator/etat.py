"""
Représentation d'état : ẋ = A·x + B·u et y = C·x + D·u.
 
- H(p) vers les matrices (forme commandable).
- Matrices vers H(p) = C·(pI − A)⁻¹·B + D.
- Commandabilité, observabilité, point critique (point d'équilibre).
"""
 
from fractions import Fraction
 
import numpy as np
 
from .calculations import analyser_stabilite, fmt, fmt_complexe, poly_str
 
ORDRE_MAX = 8
VALEUR_MAX = 1e9
 
 
def matrices_depuis_h(num, den):
    """Forme canonique commandable de H(p)."""
    den = np.asarray(den, dtype=float)
    num = np.trim_zeros(np.asarray(num, dtype=float), "f") / den[0]
    den = den / den[0]
    n = len(den) - 1
    num = np.concatenate([np.zeros(n + 1 - len(num)), num])
    d = num[0]
    reste = (num - d * den)[1:]
    a = np.zeros((n, n))
    a[:-1, 1:] = np.eye(n - 1)
    a[-1] = -den[:0:-1]
    b = np.zeros((n, 1))
    b[-1, 0] = 1.0
    # + 0.0 transforme −0 en 0
    return a + 0.0, b, reste[::-1].reshape(1, n) + 0.0, np.array([[d + 0.0]])
 
 
def lire_matrices(post):
    """Lit les cases du formulaire. Une case vide vaut 0."""
    try:
        n = int(post.get("ordre", ""))
    except ValueError:
        raise ValueError("L'ordre du système est invalide.")
    if not 1 <= n <= ORDRE_MAX:
        raise ValueError(f"L'ordre doit être compris entre 1 et {ORDRE_MAX}.")
 
    def lire(lettre, lignes, colonnes):
        m = np.zeros((lignes, colonnes))
        for i in range(lignes):
            for j in range(colonnes):
                texte = post.get(f"{lettre}_{i}_{j}", "").strip()
                if not texte:
                    continue
                try:
                    m[i, j] = float(texte.replace(",", ".").replace("−", "-"))
                except ValueError:
                    raise ValueError(
                        f"Matrice {lettre}, ligne {i + 1}, colonne {j + 1} : "
                        f"« {texte[:20]} » n'est pas un nombre.")
                if not abs(m[i, j]) <= VALEUR_MAX:
                    raise ValueError(
                        f"Matrice {lettre} : une valeur est trop grande.")
        return m
 
    return lire("A", n, n), lire("B", n, 1), lire("C", 1, n), lire("D", 1, 1)
 
 
def h_depuis_matrices(a, b, c, d):
    """
    Numérateur et dénominateur de H(p), par l'algorithme de Leverrier :
    det(pI − A) et la matrice adjointe s'obtiennent coefficient par
    coefficient. Le calcul se fait en fractions exactes, sans arrondi.
    """
    def exact(m):
        return [[Fraction(repr(float(v))) for v in ligne] for ligne in m]
 
    def produit(x, y):
        return [[sum(u * v for u, v in zip(ligne, colonne))
                 for colonne in zip(*y)] for ligne in x]
 
    n = len(a)
    a, b, c, gain = exact(a), exact(b), exact(c), exact(d)[0][0]
    m = [[Fraction(i == j) for j in range(n)] for i in range(n)]
    den, adjointe = [Fraction(1)], [Fraction(0)]
    for k in range(1, n + 1):
        adjointe.append(produit(produit(c, m), b)[0][0])
        m = produit(a, m)
        den.append(-sum(m[i][i] for i in range(n)) / k)
        for i in range(n):
            m[i][i] += den[-1]
    num = [x + gain * y for x, y in zip(adjointe, den)]
    return tuple(np.array([float(v) for v in p])
                 for p in (num, den, adjointe))
 
 
def _rang(vecteurs):
    """Rang d'une matrice, colonnes ramenées à la même taille."""
    normes = np.linalg.norm(vecteurs, axis=0)
    utiles = vecteurs[:, normes > 1e-300] / normes[normes > 1e-300]
    return int(np.linalg.matrix_rank(utiles, tol=1e-9)) if utiles.size else 0
 
 
def _krylov(a, b):
    colonnes = [b]
    for _ in range(len(a) - 1):
        colonnes.append(a @ colonnes[-1])
    return np.hstack(colonnes)
 
 
def _nature(valeurs):
    """Nom du point critique d'après les valeurs propres."""
    re, im = valeurs.real, valeurs.imag
    stabilite = analyser_stabilite(valeurs)
    fin = {"Stable": "stable", "Instable": "instable"}.get(
        stabilite, "à la limite de la stabilité")
    if len(valeurs) != 2:
        return f"Point critique {fin}"
    if np.max(np.abs(im)) > 1e-9:
        return "Centre (oscillations entretenues)" \
            if np.max(np.abs(re)) < 1e-8 else f"Foyer {fin}"
    if re[0] * re[1] < 0:
        return "Point selle (col), instable"
    return f"Nœud {fin}"
 
 
def _texte(m):
    return [[fmt(v) for v in ligne] for ligne in m]
 
 
def etudier_etat(a, b, c, d, entree=1.0):
    """Tous les résultats affichés dans la page."""
    n = len(a)
    num, den, adjointe = h_depuis_matrices(a, b, c, d)
    valeurs = np.linalg.eigvals(a)
    valeurs = valeurs[np.argsort(-valeurs.real, kind="stable")]
    rang_c, rang_o = _rang(_krylov(a, b)), _rang(_krylov(a.T, c.T))
 
    def cote(p):
        if abs(p.real) < 1e-8:
            return "sur l’axe imaginaire"
        return "à gauche" if p.real < 0 else "à droite"
 
    # Point critique : ẋ = 0, donc x = −A⁻¹·B·u
    echelle = max(1.0, float(np.max(np.abs(a))))
    if np.min(np.abs(valeurs)) < 1e-9 * echelle:
        critique = None
    else:
        x = np.linalg.solve(a, -b * entree) + 0.0
        critique = {
            "x": [(i + 1, fmt(v)) for i, v in enumerate(x[:, 0])],
            "y": fmt(float((c @ x + d * entree)[0, 0])),
            "nature": _nature(valeurs),
        }
 
    num_utile = np.trim_zeros(num, "f")
    return {
        "ordre": n,
        "matrices": {"A": _texte(a), "B": _texte(b), "C": _texte(c),
                     "D": _texte(d)},
        "nul": not len(num_utile),
        "numerateur": poly_str(num_utile) if len(num_utile) else "0",
        "denominateur": poly_str(den),
        "adjointe": poly_str(np.trim_zeros(adjointe, "f"))
        if np.any(adjointe) else "0",
        "d": fmt(float(d[0, 0])),
        "coef_num": ", ".join(repr(float(v)) for v in num_utile),
        "coef_den": ", ".join(repr(float(v)) for v in den),
        "valeurs": [{"texte": fmt_complexe(v), "cote": cote(v)}
                    for v in valeurs],
        "stabilite": analyser_stabilite(valeurs),
        "commandable": rang_c == n, "rang_c": rang_c,
        "observable": rang_o == n, "rang_o": rang_o,
        "critique": critique, "entree": fmt(entree),
    }
 