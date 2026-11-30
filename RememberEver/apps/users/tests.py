from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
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


class ActualizarTiempoLibreTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="free_time_user",
            email="free-time@test.com",
            password="Password123!",
        )
        self.client.force_login(self.user)

    def test_base_muestra_modal_y_actualiza_tiempo_libre(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'id="freeTimeModal"')
        self.assertContains(response, 'name="tiempo_libre_semanal"')

        response = self.client.post(
            reverse("actualizar_tiempo_libre"),
            {
                "tiempo_libre_semanal": "240",
                "next": reverse("dashboard"),
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.tiempo_libre_semanal, 240)

    def test_tiempo_libre_negativo_no_se_guarda(self):
        response = self.client.post(
            reverse("actualizar_tiempo_libre"),
            {"tiempo_libre_semanal": "-5"},
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.tiempo_libre_semanal, 0)


class AutenticacionPublicaTests(TestCase):
    def test_paginas_de_autenticacion_renderizan_sus_formularios(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="email"')
        self.assertContains(response, 'class="modal-input"')

        response = self.client.get(reverse("registro"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="tiempo_libre_semanal"')
        self.assertContains(response, 'class="modal-input"')

    def test_home_publica_y_redirige_al_dashboard_si_hay_sesion(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Crear mi cuenta")

        usuario = Usuario.objects.create_user(
            username="home_user",
            email="home@test.com",
            password="Password123!",
        )
        self.client.force_login(usuario)
        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(reverse("dashboard"), "/dashboard/")

    def test_registro_crea_usuario_con_email_y_tiempo_libre(self):
        response = self.client.post(
            reverse("registro"),
            {
                "username": "nuevo_usuario",
                "email": "nuevo@test.com",
                "tiempo_libre_semanal": "180",
                "password1": "UnaClaveSegura123!",
                "password2": "UnaClaveSegura123!",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        usuario = Usuario.objects.get(email="nuevo@test.com")
        self.assertEqual(usuario.tiempo_libre_semanal, 180)
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_login_usa_email_y_logout_solo_acepta_post(self):
        Usuario.objects.create_user(
            username="login_user",
            email="login@test.com",
            password="Password123!",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "login@test.com", "password": "Password123!"},
        )
        self.assertRedirects(response, reverse("dashboard"))
        self.assertContains(
            self.client.get(reverse("dashboard")), "Cerrar sesión"
        )

        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)