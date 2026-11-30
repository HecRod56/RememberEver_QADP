from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from apps.catalog.models import Pelicula
from apps.subscriptions.models import Plataforma
from apps.users.models import Notificacion
from apps.users.observers import NotificadorExpiracion

Usuario = get_user_model()


class PatronObserverNotificacionesTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="obs_user", email="obs@test.com", password="Password123!"
        )
        self.prime = Plataforma.objects.create(nombre="Prime Video")

    def test_signal_dispara_notificacion_automatica_por_vencimiento(self):
        # Al crear una película que vence en 3 días, el Signal invoca NotificadorExpiracion
        Pelicula.objects.create(
            usuario=self.user,
            plataforma=self.prime,
            titulo="Past Lives",
            duracion_total=106,
            fecha_limite_visualizacion=timezone.localdate() + timedelta(days=3),
        )
        self.assertEqual(Notificacion.objects.filter(usuario=self.user).count(), 1)

    def test_observer_evita_duplicados_el_mismo_dia(self):
        peli = Pelicula.objects.create(
            usuario=self.user,
            plataforma=self.prime,
            titulo="Past Lives",
            duracion_total=106,
            fecha_limite_visualizacion=timezone.localdate() + timedelta(days=2),
        )
        observer = NotificadorExpiracion(dias_anticipacion=7)
        observer.evaluar_vencimientos([peli])
        observer.evaluar_vencimientos([peli])

        self.assertEqual(Notificacion.objects.filter(usuario=self.user).count(), 1)