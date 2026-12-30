"""Tests automatiques de SysLab. Lancement : python manage.py test"""
 
import io
import json
import re
import zipfile
 
import numpy as np
from django.test import TestCase
from django.urls import reverse
 
from .calculations import simulate_system
from .models import SimulationHistory
from .stabilite import (
    domaine_stabilite, gains_critiques, polynome_ferme, tableau_routh,
)
 
SYSTEME = {"numerator": "10", "denominator": "1 3 2 0",
           "input_type": "step", "duration": "10"}
 
 
def indicateurs(num, den):
    return dict(simulate_system(num, den)["frequency_metrics"])
 
 
class TestCalculs(TestCase):
 
    def test_marges_connues(self):
        # 20 / (p+1)(p+2)(p+3) : ω180 = √11 et marge de gain = 20·log10(3)
        m = indicateurs([20], [1, 6, 11, 6])
        self.assertEqual(m["Pulsation de recouvrement de phase"],
                         "3,317 rad/s")
        self.assertEqual(m["Marge de gain"], "9,542 dB")
 
    def test_marges_sans_franchissement(self):
        self.assertEqual(indicateurs([25], [1, 4, 25])["Marge de gain"],
                         "Infinie")
        self.assertEqual(indicateurs([1], [1, 2])["Marge de phase"],
                         "Infinie")
        self.assertEqual(indicateurs([1], [1, -3])["Marge de phase"],
                         "Aucune")
 
    def test_pas_de_resonance_au_premier_ordre(self):
        self.assertEqual(indicateurs([5], [1, 2])["Pulsation de résonance"],
                         "Aucune résonance")
 
    def test_phase_du_triple_integrateur(self):
        self.assertEqual(indicateurs([1], [1, 0, 0, 0])["Marge de phase"],
                         "−90°")
 
    def test_pole_hors_de_la_plage_par_defaut(self):
        self.assertIn("10^4", indicateurs([100], [1, 1e5])[
            "Pulsation de coupure à −3 dB"])
 
 
class TestStabilite(TestCase):
 
    def test_routh_contre_les_racines(self):
        hasard = np.random.default_rng(3)
        for _ in range(400):
            coef = hasard.integers(-5, 12, hasard.integers(2, 8)).astype(float)
            coef[0] = abs(coef[0]) + 1
            poles = np.roots(coef)
            if np.min(np.abs(poles.real)) < 1e-3:
                continue
            self.assertEqual(tableau_routh(coef)["changements"],
                             int(np.sum(poles.real > 0)), coef)
 
    def test_gain_critique(self):
        # p³ + 3p² + 2p + 10K : limite de stabilité pour K = 0,6
        num, den = [10], [1, 3, 2, 0]
        critiques = gains_critiques(num, den)
        self.assertAlmostEqual(critiques[0][0], 0.6)
        self.assertAlmostEqual(critiques[0][1], np.sqrt(2))
        intervalles, _ = domaine_stabilite(num, den, critiques)
        self.assertAlmostEqual(intervalles[0][1], 0.6)
        self.assertLess(np.roots(polynome_ferme(num, den, .5)).real.max(), 0)
        self.assertGreater(np.roots(polynome_ferme(num, den, .7)).real.max(),
                           0)
 
 
class TestPages(TestCase):
 
    PAGES = ("index", "graphiques", "indicateurs", "calculs", "schema",
             "frequentiel", "stabilite", "correcteurs", "comparaison",
             "exportation", "guide", "historique", "a_propos",
             "etat", "discret")
 
    def test_toutes_les_pages_avec_et_sans_simulation(self):
        for etape in range(2):
            for nom in self.PAGES:
                reponse = self.client.get(reverse(nom))
                self.assertEqual(reponse.status_code, 200, nom)
                if etape:
                    self.assertFalse(reponse.context.get("error"), nom)
            self.client.post(reverse("index"), SYSTEME)
 
    def test_correcteurs(self):
        self.client.post(reverse("index"), SYSTEME)
        for nom in ("P", "PI", "PD", "PID"):
            reponse = self.client.post(reverse("correcteurs"), {
                "type_correcteur": nom, "kp": "0.2", "ki": "0.1",
                "kd": "0.5"})
            self.assertIsNone(reponse.context.get("error"), nom)
        # Les gains décimaux doivent rester lisibles par le champ numérique.
        self.assertContains(self.client.get(reverse("correcteurs")),
                            'value="0.2"')
 
    def test_comparaison_avec_correcteur_actif(self):
        self.client.post(reverse("index"), SYSTEME)
        self.client.post(reverse("correcteurs"),
                         {"type_correcteur": "P", "kp": "0.2"})
        page = reverse("comparaison")
        self.assertEqual(
            self.client.get(page).context["comparaison"]["nom_b"],
            "Système corrigé")
        autre = self.client.post(
            page, {"numerator_b": "2", "denominator_b": "1 3 2"})
        self.assertEqual(autre.context["comparaison"]["nom_b"],
                         "Deuxième système")
 
    def test_historique(self):
        self.client.post(reverse("index"), {**SYSTEME, "numerator": "4",
                                            "denominator": "1 2.5 4"})
        ligne = SimulationHistory.objects.get()
        self.assertEqual(ligne.stabilite, "Stable")
        self.client.post(reverse("index"), SYSTEME)
        self.client.post(reverse("reprendre_simulation", args=[ligne.id]))
        formulaire = self.client.get(reverse("index")).context["form"]
        self.assertEqual(formulaire["denominator"], "1, 2.5, 4")
 
    def test_amplitude(self):
        entree = {"numerator": "4", "denominator": "1 2 5",
                  "input_type": "step", "duration": "10"}
        self.client.post(reverse("index"), {**entree, "amplitude": "2,5"})
        r = self.client.get(reverse("index")).context["result"]
        p = {nom: valeur for nom, valeur, _ in r["performance"]}
        self.assertEqual((p["Valeur finale"], p["Erreur statique"]),
                         ("2", "0,5"))
        self.client.post(reverse("index"), entree)
        r1 = self.client.get(reverse("index")).context["result"]
        for i in (2, 3, 4, 5):   # dépassement et temps ne changent pas
            self.assertEqual(r["performance"][i], r1["performance"][i])
        ligne = SimulationHistory.objects.last()
        self.client.post(reverse("reprendre_simulation", args=[ligne.id]))
        projet = self.client.get(reverse("exporter_projet")).json()["project"]
        self.assertEqual(projet["simulation"]["amplitude"], 2.5)
        for faux in ("0", "-2", "abc", "nan", ""):
            self.assertTrue(self.client.post(reverse("index"), {
                **entree, "amplitude": faux}).context["error"], faux)
 
    def test_diagnostic(self):
        def reponses(num, den, **plus):
            self.client.post(reverse("index"), {
                "numerator": num, "denominator": den, "input_type": "step",
                "duration": "10", **plus})
            return "".join({True: "O", False: "N", None: "?"}[d["etat"]]
                           for d in self.client.get(
                               reverse("index")).context["diagnostic"])
        self.assertEqual(reponses("25", "1 4 25"), "OOON")
        self.assertEqual(reponses("1", "1 2"), "ONOO")
        self.assertEqual(reponses("1", "1 1"), "OONO")
        self.assertEqual(reponses("1", "1 -1"), "NNNN")
        self.assertEqual(reponses("1", "1 0 1"), "NNNN")
        self.assertEqual(reponses("1 0", "1 1"), "ON??")
        self.assertEqual(reponses("1", "1 0.1", duration="1"), "ON?O")
 
    def test_choix_automatique(self):
        def essai(num, den):
            self.client.post(reverse("index"), {
                "numerator": num, "denominator": den, "input_type": "step",
                "duration": "10"})
            c = self.client.get(reverse("comparaison")).context
            return c, c.get("type_correcteur"), "".join(
                p["b"]["reponse"][0] for p in c.get("performances", []))
        for num, den, nom in (("25", "1 4 25", "PID"), ("1", "1 1", "PI"),
                              ("10", "1 3 2 0", "PD"), ("5", "1 0", "P")):
            self.assertEqual(essai(num, den)[1:], (nom, "OOOO"))
        # Pas assez rapide, mais une correction est quand même proposée.
        self.assertEqual(essai("1", "1 1 1 0")[2], "OONO")
        page = self.client.get(reverse("correcteurs"))
        self.assertTrue(page.context["correction"])
        self.assertNotIn("I", page.context["choix"]["type"])
        self.assertIn("stabilise", essai("1", "1 0 0 0")[0][
            "correcteur_impossible"])
        essai("1", "1 1")
        self.client.post(reverse("correcteurs"),
                         {"type_correcteur": "P", "kp": "3"})
        self.assertIsNone(self.client.get(
            reverse("correcteurs")).context["choix"])
        self.client.post(reverse("correcteurs"), {"auto": "1"})
        self.assertEqual(self.client.get(
            reverse("correcteurs")).context["choix"]["type"], "PI")
 
    def test_representation_etat(self):
        import scipy.signal as sg
        from .etat import etudier_etat, h_depuis_matrices, matrices_depuis_h
        h = np.random.default_rng(5)
        for _ in range(60):
            n = h.integers(1, 6)
            a, b = h.uniform(-3, 3, (n, n)), h.uniform(-3, 3, (n, 1))
            c, d = h.uniform(-3, 3, (1, n)), h.uniform(-1, 1, (1, 1))
            num, den, _ = h_depuis_matrices(a, b, c, d)
            num2, den2 = sg.ss2tf(a, b, c, d)
            np.testing.assert_allclose(den, den2, atol=1e-7)
            np.testing.assert_allclose(num, num2[0], atol=1e-7)
            num3, den3, _ = h_depuis_matrices(*matrices_depuis_h(num, den))
            np.testing.assert_allclose(num3, num, rtol=1e-6,
                                       atol=1e-7)
        e = etudier_etat(np.array([[0., 1], [-25, -4]]), np.array([[0.], [1]]),
                         np.array([[25., 0]]), np.zeros((1, 1)), 5)
        self.assertEqual((e["numerateur"], e["critique"]["y"],
                          e["critique"]["nature"]), ("25", "5", "Foyer stable"))
        r = self.client.post(reverse("etat"), {
            "ordre": "1", "A_0_0": "x", "B_0_0": "1", "C_0_0": "1"})
        self.assertIn("ligne 1", r.context["error"])
 
    def test_passage_en_z(self):
        import scipy.signal as sg
        from .discret import convertir, etudier_discret
        noms = {"zoh": "zoh", "tustin": "bilinear", "euler": "backward_diff"}
        for num, den in (([25], [1, 4, 25]), ([1, 2], [1, 3, 2, 0]),
                         ([2, 1], [1, 3]), ([1], [1, 6, 11, 6])):
            for methode, scipy_nom in noms.items():
                nz, dz = convertir(num, den, 0.1, methode)
                n2, d2, _ = sg.cont2discrete((num, den), 0.1, scipy_nom)
                n2 = np.trim_zeros(np.round(n2.ravel(), 13), "f")
                np.testing.assert_allclose(nz, n2, atol=1e-9)
                np.testing.assert_allclose(dz, d2, atol=1e-9)
        # 1/(p+1), Te = 0,1 : pôle en exp(−0,1)
        nz, dz = convertir([1], [1, 1], 0.1, "zoh")
        self.assertAlmostEqual(dz[1], -np.exp(-0.1))
        self.assertAlmostEqual(nz[0], 1 - np.exp(-0.1))
        r = etudier_discret([1], [1, 1], 0.1, "zoh", 5)
        self.assertEqual(r["recurrence"],
                         "y(k) = 0,90484 y(k−1) + 0,095163 u(k−1)")
        self.client.post(reverse("index"), SYSTEME)
        for te in ("abc", "0", "-1", "1000", "0.00001"):
            self.assertTrue(self.client.get(
                reverse("discret"), {"te": te}).context["error"], te)
 
    def test_erreur_de_trainage(self):
        for num, den, attendu in (("1", "1 1", "10"), ("25", "1 4 25", "1,6"),
                                  ("1", "1 2", "infini")):
            self.client.post(reverse("index"), {
                "numerator": num, "denominator": den, "input_type": "ramp",
                "amplitude": "10", "duration": "10"})
            r = self.client.get(reverse("index")).context["result"]
            self.assertEqual(r["mesures"]["trainage"], attendu)
 
    def test_gain_invalide(self):
        self.client.post(reverse("index"), SYSTEME)
        for k in ("abc", "0", "nan"):
            self.assertTrue(self.client.get(
                reverse("stabilite"), {"k": k}).context["error"])
        self.assertIn("Instable", self.client.get(
            reverse("stabilite"), {"k": "0,7"}).content.decode())
 
 
class TestExportation(TestCase):
 
    def telecharger(self, nom):
        return self.client.get(reverse("telecharger", args=[nom]))
 
    def test_sans_simulation(self):
        self.assertRedirects(self.telecharger("pdf"), reverse("exportation"))
        self.assertEqual(self.telecharger("exe").status_code, 404)
 
    def test_fichiers(self):
        self.client.post(reverse("index"), SYSTEME)
        pdf = self.telecharger("pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertIn("attachment", pdf["Content-Disposition"])
        archive = zipfile.ZipFile(io.BytesIO(self.telecharger("images").content))
        self.assertEqual(len(archive.namelist()), 8)
        texte = self.telecharger("csv").content.decode("utf-8-sig")
        self.assertEqual(len(re.findall(r"^\d[\d,e+-]*;", texte, re.M)), 501)
 
    def test_projet_syslab(self):
        self.client.post(reverse("index"), SYSTEME)
        projet = self.client.get(reverse("exporter_projet")).json()["project"]
        self.client.session.flush()
        retour = self.client.post(
            reverse("importer_projet"), json.dumps({"project": projet}),
            content_type="application/json")
        self.assertTrue(retour.json()["success"])
 