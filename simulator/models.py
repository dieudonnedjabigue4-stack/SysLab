from django.db import models


class SimulationHistory(models.Model):
    date_creation = models.DateTimeField(auto_now_add=True)
    numerateur = models.JSONField()
    denominateur = models.JSONField()
    type_reponse = models.CharField(max_length=30)
    duree = models.FloatField(default=10)
    amplitude = models.FloatField(default=1)
    stabilite = models.CharField(max_length=100, blank=True)
    valeur_finale = models.CharField(max_length=100, blank=True)
    erreur_statique = models.CharField(max_length=100, blank=True)
    depassement = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-date_creation"]

    @property
    def numerateur_texte(self):
        from .calculations import poly_str
        return poly_str(self.numerateur)

    @property
    def denominateur_texte(self):
        from .calculations import poly_str
        return poly_str(self.denominateur)

    @property
    def entree_texte(self):
        return {
            "step": "Échelon",
            "impulse": "Impulsion",
            "ramp": "Rampe",
        }.get(self.type_reponse, self.type_reponse)

    def __str__(self):
        return f"Simulation du {self.date_creation:%d/%m/%Y à %H:%M}"