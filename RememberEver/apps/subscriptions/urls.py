from django.urls import path
from . import views

urlpatterns = [
    path("suscripciones/", views.suscripciones, name="suscripciones"),
    path("suscripciones/crear/", views.crear_suscripcion, name="crear_suscripcion"),
    path("suscripciones/<int:suscripcion_id>/editar/", views.editar_suscripcion, name="editar_suscripcion"),
    path("suscripciones/<int:suscripcion_id>/eliminar/", views.eliminar_suscripcion, name="eliminar_suscripcion"),
    path("suscripciones/<int:suscripcion_id>/alternar/", views.alternar_suscripcion, name="alternar_suscripcion"),
]