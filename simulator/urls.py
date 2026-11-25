from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("graphiques/", views.graphiques, name="graphiques"),
    path("indicateurs/", views.indicateurs, name="indicateurs"),
    path("calculs/", views.calculs, name="calculs"),
    path("schema/", views.schema, name="schema"),
    path("a-propos/", views.a_propos, name="a_propos"),
]
