"""
Exportation des résultats : rapport PDF, tableau CSV et images PNG.
 
Le PDF est produit par Matplotlib, déjà utilisé par SysLab : aucune
bibliothèque supplémentaire n'est à installer ni à empaqueter.
"""
 
import base64
import csv
import io
import textwrap
import zipfile
 
import matplotlib.image as mpimg
import numpy as np
from django.utils import timezone
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from scipy import signal
 
from .calculations import INDIGO, poly_str
 
TITRES_IMAGES = {
    "selected": "Réponse à l’entrée choisie",
    "impulse": "Réponse impulsionnelle idéale",
    "pulse": "Réponse à une impulsion rectangulaire",
    "pz": "Carte des pôles et des zéros",
    "bode": "Diagramme de Bode",
    "nyquist": "Diagramme de Nyquist",
    "nichols": "Diagramme de Black-Nichols",
    "evans": "Lieu d’Evans",
}
 
NOMS_FICHIERS = {
    "selected": "01_reponse.png", "impulse": "02_impulsion_ideale.png",
    "pulse": "03_impulsion_rectangulaire.png", "pz": "04_poles_zeros.png",
    "bode": "05_bode.png", "nyquist": "06_nyquist.png",
    "nichols": "07_black_nichols.png", "evans": "08_lieu_evans.png",
}
 
 
def _octets_png(uri):
    return base64.b64decode(uri.split(",", 1)[1])
 
 
# ==========================================================
# 1. CSV (Excel en français : point-virgule et virgule décimale)
# ==========================================================
 
def creer_csv(donnees, resultat):
    """Indicateurs puis réponses temporelles échantillonnées."""
    tampon = io.StringIO()
    feuille = csv.writer(tampon, delimiter=";", lineterminator="\r\n")
 
    def nombre(valeur):
        return f"{valeur:.8g}".replace(".", ",")
 
    feuille.writerow(["SysLab", "Résultats de simulation"])
    feuille.writerow(["Numérateur N(p)", poly_str(donnees["numerator"])])
    feuille.writerow(["Dénominateur D(p)", poly_str(donnees["denominator"])])
    feuille.writerow(["Amplitude de l'entrée", nombre(donnees["amplitude"])])
    feuille.writerow([])
    feuille.writerow(["Indicateur", "Valeur"])
    for nom, valeur in resultat["identification"]:
        feuille.writerow([nom, valeur])
    for nom, valeur, _ in resultat["performance"]:
        feuille.writerow([nom, valeur])
    for nom, valeur in resultat["frequency_metrics"]:
        feuille.writerow([nom, valeur])
    feuille.writerow([])
 
    systeme = signal.TransferFunction(
        np.trim_zeros(np.asarray(donnees["numerator"], dtype=float), "f"),
        donnees["denominator"])
    t = np.linspace(0, donnees["duration"], 501)
    amplitude = donnees["amplitude"]
    _, echelon = signal.step(systeme, T=t)
    _, impulsion = signal.impulse(systeme, T=t)
    _, rampe, _ = signal.lsim(systeme, U=amplitude * t, T=t)
    echelon, impulsion = amplitude * echelon, amplitude * impulsion
    feuille.writerow(["Temps (s)", "Réponse à l'échelon",
                      "Réponse impulsionnelle", "Réponse à la rampe"])
    for ligne in zip(t, echelon, impulsion, rampe):
        feuille.writerow([nombre(v) for v in ligne])
 
    # La marque utf-8-sig permet à Excel de reconnaître les accents.
    return tampon.getvalue().encode("utf-8-sig")
 
 
# ==========================================================
# 2. IMAGES
# ==========================================================
 
def creer_zip_images(images):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as archive:
        for cle, uri in images.items():
            archive.writestr(NOMS_FICHIERS.get(cle, f"{cle}.png"),
                             _octets_png(uri))
    return tampon.getvalue()
 
 
# ==========================================================
# 3. RAPPORT PDF
# ==========================================================
 
class _Rapport:
    """Mise en page A4 minimale : titres, paragraphes, tableaux, images."""
 
    LARGEUR, HAUTEUR = 8.27, 11.69
    GAUCHE, DROITE = 0.75, 7.52
    HAUT, BAS = 10.75, 0.8
 
    def __init__(self, pdf, date):
        self.pdf, self.date = pdf, date
        self.page, self.fig = 0, None
        self.nouvelle_page()
 
    def nouvelle_page(self):
        self.terminer()
        self.page += 1
        self.fig = Figure(figsize=(self.LARGEUR, self.HAUTEUR))
        self.y = self.HAUT
        self._texte(self.GAUCHE, 11.15, "SysLab", 10, INDIGO, "bold")
        self._texte(self.DROITE, 11.15, self.date, 8.5, "#687386", ha="right")
        self._trait(11.05, INDIGO, 1.2)
        self._texte(self.LARGEUR / 2, 0.42, f"Page {self.page}", 8.5,
                    "#687386", ha="center")
 
    def terminer(self):
        if self.fig is not None:
            self.pdf.savefig(self.fig)
            self.fig = None
 
    def _texte(self, x, y, texte, taille, couleur="#182230", poids="normal",
               ha="left"):
        self.fig.text(x / self.LARGEUR, y / self.HAUTEUR, texte,
                      fontsize=taille, color=couleur, fontweight=poids,
                      ha=ha, va="baseline", parse_math=False)
 
    def _trait(self, y, couleur="#E1E6EF", epaisseur=0.7):
        from matplotlib.lines import Line2D
        self.fig.add_artist(Line2D(
            [self.GAUCHE / self.LARGEUR, self.DROITE / self.LARGEUR],
            [y / self.HAUTEUR] * 2, color=couleur, linewidth=epaisseur))
 
    def reserver(self, hauteur):
        if self.y - hauteur < self.BAS:
            self.nouvelle_page()
 
    def titre(self, texte, suite=0.6):
        self.reserver(0.45 + suite)
        self.y -= 0.32
        self._texte(self.GAUCHE, self.y, texte, 13.5, "#3730A3", "bold")
        self.y -= 0.12
 
    def paragraphe(self, texte, taille=9.5, couleur="#182230", retrait=0,
                   poids="normal"):
        largeur = self.DROITE - self.GAUCHE - retrait
        caracteres = int(largeur * 72 / (taille * 0.60))
        for ligne in textwrap.wrap(texte, caracteres) or [""]:
            pas = taille * 1.55 / 72
            self.reserver(pas)
            self.y -= pas
            self._texte(self.GAUCHE + retrait, self.y, ligne, taille, couleur,
                        poids)
 
    def tableau(self, lignes, separation=2.9):
        for nom, valeur in lignes:
            largeur = self.DROITE - self.GAUCHE - separation
            morceaux = textwrap.wrap(str(valeur), int(largeur * 72 / 5.6)) \
                or [""]
            self.reserver(0.12 + 0.19 * len(morceaux))
            self.y -= 0.2
            self._texte(self.GAUCHE, self.y, nom, 9.2, "#687386")
            for i, morceau in enumerate(morceaux):
                if i:
                    self.y -= 0.19
                self._texte(self.GAUCHE + separation, self.y, morceau, 9.2,
                            poids="bold")
            self.y -= 0.08
            self._trait(self.y)
 
    def image(self, uri, titre, hauteur_max=4.1):
        pixels = mpimg.imread(io.BytesIO(_octets_png(uri)), format="png")
        rapport = pixels.shape[0] / pixels.shape[1]
        largeur = self.DROITE - self.GAUCHE
        hauteur = largeur * rapport
        if hauteur > hauteur_max:
            hauteur, largeur = hauteur_max, hauteur_max / rapport
        self.reserver(hauteur + 0.5)
        self.y -= 0.3
        self._texte(self.GAUCHE, self.y, titre, 10.5, poids="bold")
        self.y -= hauteur + 0.08
        x = (self.LARGEUR - largeur) / 2
        axe = self.fig.add_axes([
            x / self.LARGEUR, self.y / self.HAUTEUR,
            largeur / self.LARGEUR, hauteur / self.HAUTEUR])
        axe.imshow(pixels, aspect="auto", interpolation="none")
        axe.axis("off")
 
 
def creer_rapport_pdf(donnees, resultat, stabilite=None, correction=None,
                      type_correcteur="", gains=None):
    """Rapport complet : données, calculs, indicateurs, courbes, conclusion."""
    tampon = io.BytesIO()
    date = timezone.localtime().strftime("%d/%m/%Y à %H:%M")
    with PdfPages(tampon, metadata={
            "Title": "Rapport de simulation SysLab", "Creator": "SysLab"}) \
            as pdf:
        r = _Rapport(pdf, date)
        r.y -= 0.3
        r._texte(r.GAUCHE, r.y, "Rapport de simulation", 20, poids="bold")
        r.y -= 0.12
 
        r.titre("1. Système étudié")
        r.tableau([
            ("Numérateur N(p)", poly_str(donnees["numerator"])),
            ("Dénominateur D(p)", poly_str(donnees["denominator"])),
            ("Signal d’entrée", resultat["input_name"]),
            ("Durée simulée", f"{donnees['duration']:g} s".replace(".", ",")),
        ])
        r.titre("2. Identification")
        r.tableau(resultat["identification"])
        r.titre("3. Performances temporelles")
        r.tableau([(nom, valeur) for nom, valeur, _ in
                   resultat["performance"]])
        r.titre("4. Indicateurs fréquentiels")
        r.tableau(resultat["frequency_metrics"])
 
        r.titre("5. Détail des calculs")
        for etape in resultat["calculs"]:
            r.reserver(0.7)
            r.y -= 0.07
            r.paragraphe(etape["titre"], 10.5, poids="bold")
            for ligne in etape["lignes"]:
                r.paragraphe(ligne["t"], 9, retrait=0.2)
            r.paragraphe("Résultat : " + etape["resultat"], 9, "#3730A3",
                         retrait=0.2, poids="bold")
            if etape["commentaire"]:
                r.paragraphe(etape["commentaire"], 9, "#687386", retrait=0.2)
 
        r.titre("6. Courbes", 4.0)
        for cle, uri in resultat["images"].items():
            r.image(uri, TITRES_IMAGES.get(cle, cle))
 
        numero = 7
        if stabilite:
            r.titre(f"{numero}. Stabilité en boucle fermée", 1.2)
            r.tableau([
                ("Domaine de stabilité", stabilite["domaine"] or "—"),
                ("Gain étudié K", stabilite["k_texte"]),
                ("Pôles en boucle fermée", stabilite["poles_fermes"]),
                ("Stabilité", stabilite["stabilite_fermee"]),
            ])
            r.paragraphe("Critère de Routh : "
                         + stabilite["routh_ferme"]["conclusion"])
            if stabilite["lieu"]:
                r.image(stabilite["lieu"], TITRES_IMAGES["evans"])
            numero += 1
 
        if correction:
            r.titre(f"{numero}. Système corrigé ({type_correcteur})", 1.2)
            corrige = correction["resultats"]
            r.tableau(
                list(gains or [])
                + [("Numérateur corrigé",
                    poly_str(correction["numerateur_corrige"])),
                   ("Dénominateur corrigé",
                    poly_str(correction["denominateur_corrige"])),
                   ("Stabilité", corrige["stability"])]
                + [(nom, valeur) for nom, valeur, _ in corrige["performance"]])
            r.image(corrige["images"]["selected"],
                    "Réponse indicielle du système corrigé")
            numero += 1
 
        r.titre(f"{numero}. Conclusion")
        for nom, texte in resultat["conclusion"]:
            r.paragraphe(f"{nom} : {texte}")
        r.terminer()
    return tampon.getvalue()
 