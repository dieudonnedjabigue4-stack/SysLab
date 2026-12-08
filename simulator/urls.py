
from django.urls import path

from . import views

urlpatterns = [
    # Rubriques existantes
    path("", views.index, name="index"),
    path("graphiques/", views.graphiques, name="graphiques"),
    path("indicateurs/", views.indicateurs, name="indicateurs"),
    path("calculs/", views.calculs, name="calculs"),
    path("schema/", views.schema, name="schema"),
    path("a-propos/", views.a_propos, name="a_propos"),

    # Nouvelles rubriques
    path("frequentiel/", views.frequentiel, name="frequentiel"),
    path("correcteurs/", views.correcteurs, name="correcteurs"),
    path("comparaison/", views.comparaison, name="comparaison"),
    path("guide/", views.guide, name="guide"),

    # Historique
    path("historique/", views.historique, name="historique"),
    path(
        "historique/supprimer/<int:simulation_id>/",
        views.supprimer_simulation,
        name="supprimer_simulation"
    ),
    path(
        "historique/vider/",
        views.supprimer_tout_historique,
        name="supprimer_tout_historique"
    ),

    # Gestion des projets SysLab
    path(
        "projet/exporter/",
        views.exporter_projet,
        name="exporter_projet"
    ),
    path(
        "projet/importer/",
        views.importer_projet,
        name="importer_projet"
    ),
]
