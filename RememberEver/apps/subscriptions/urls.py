from django.urls import path
from . import views

urlpatterns = [
    path("suscripciones/", views.suscripciones, name="suscripciones"),
    path("suscripciones/crear/", views.crear_suscripcion, name="crear_suscripcion"),
    path("suscripciones/<int:suscripcion_id>/alternar/", views.alternar_suscripcion, name="alternar_suscripcion"),
]