from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.catalog.models import Pelicula, RegistroVisualizacion
from apps.subscriptions.models import Plataforma, Suscripcion
from apps.subscriptions.services import AnalizadorSuscripcionesService

Usuario = get_user_model()


class AnalizadorSuscripcionesTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="sub_user", email="sub@test.com", password="Password123!"
        )
        self.apple = Plataforma.objects.create(nombre="Apple TV+")
        self.hulu = Plataforma.objects.create(nombre="Hulu")

        self.sub_apple = Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.apple,
            costo_mensual=Decimal("100.00"),
            fecha_cierre_facturacion=timezone.localdate() + timedelta(days=10),
            activa=True,
        )
        self.sub_hulu = Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.hulu,
            costo_mensual=Decimal("150.00"),
            fecha_cierre_facturacion=timezone.localdate() + timedelta(days=10),
            activa=True,
        )

    def test_calculo_rentabilidad_costo_por_hora(self):
        peli = Pelicula.objects.create(
            usuario=self.user, plataforma=self.apple, titulo="Severance", duracion_total=300
        )
        RegistroVisualizacion.registrar_sesion(self.user, peli, 240)  # 4 horas vistas

        analizador = AnalizadorSuscripcionesService()
        historial = list(self.user.registros_visualizacion.all())

        # $100 / 4 hrs = $25.0 por hora -> Rentable (<= 30)
        costo_hora = analizador.calcular_rentabilidad(self.sub_apple, historial)
        self.assertEqual(costo_hora, 25.0)
        self.assertTrue(self.sub_apple.es_rentable(4.0))

        # Hulu sin horas vistas -> infinito -> No rentable
        self.assertEqual(analizador.calcular_rentabilidad(self.sub_hulu, historial), float("inf"))
        self.assertFalse(self.sub_hulu.es_rentable(0.0))

    def test_sugerencia_pausar_plataforma_sin_pendientes(self):
        analizador = AnalizadorSuscripcionesService()
        sugerencias = analizador.generar_sugerencias_suscripcion(
            [self.sub_hulu], []
        )
        self.assertTrue(any("pausar Hulu" in s for s in sugerencias))


class CrearSuscripcionTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="create_sub_user",
            email="create_sub@test.com",
            password="Password123!",
        )
        self.plataforma = Plataforma.objects.create(nombre="Netflix")
        self.client.force_login(self.user)

    def test_suscripciones_view_incluye_plataformas_disponibles(self):
        response = self.client.get(reverse("suscripciones"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["plataformas_disponibles"]),
            [self.plataforma],
        )

    def test_crear_suscripcion_actualiza_por_plataforma_y_respeta_checkbox(self):
        suscripcion = Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.plataforma,
            costo_mensual=Decimal("100.00"),
            fecha_cierre_facturacion=timezone.localdate(),
            activa=True,
        )
        fecha_cierre = timezone.localdate() + timedelta(days=20)

        response = self.client.post(
            reverse("crear_suscripcion"),
            {
                "plataforma_id": self.plataforma.pk,
                "costo_mensual": "250.50",
                "fecha_cierre_facturacion": fecha_cierre.isoformat(),
            },
        )

        self.assertRedirects(response, reverse("suscripciones"))
        self.assertEqual(
            Suscripcion.objects.filter(usuario=self.user).count(),
            1,
        )
        suscripcion.refresh_from_db()
        self.assertEqual(suscripcion.costo_mensual, Decimal("250.50"))
        self.assertEqual(suscripcion.fecha_cierre_facturacion, fecha_cierre)
        self.assertFalse(suscripcion.activa)

        response = self.client.post(
            reverse("crear_suscripcion"),
            {
                "plataforma_id": self.plataforma.pk,
                "costo_mensual": "250.50",
                "fecha_cierre_facturacion": fecha_cierre.isoformat(),
                "activa": "on",
            },
        )

        self.assertRedirects(response, reverse("suscripciones"))
        self.assertEqual(Suscripcion.objects.filter(usuario=self.user).count(), 1)
        suscripcion.refresh_from_db()
        self.assertTrue(suscripcion.activa)

    def test_editar_y_eliminar_suscripcion_del_usuario(self):
        suscripcion = Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.plataforma,
            costo_mensual=Decimal("100.00"),
            fecha_cierre_facturacion=timezone.localdate(),
            activa=False,
        )
        nueva_fecha = timezone.localdate() + timedelta(days=12)

        response = self.client.post(
            reverse("editar_suscripcion", args=[suscripcion.pk]),
            {
                "plataforma_id": self.plataforma.pk,
                "costo_mensual": "175.00",
                "fecha_cierre_facturacion": nueva_fecha.isoformat(),
                "activa": "on",
            },
        )

        self.assertRedirects(response, reverse("suscripciones"))
        suscripcion.refresh_from_db()
        self.assertEqual(suscripcion.costo_mensual, Decimal("175.00"))
        self.assertEqual(suscripcion.fecha_cierre_facturacion, nueva_fecha)
        self.assertTrue(suscripcion.activa)

        response = self.client.post(
            reverse("eliminar_suscripcion", args=[suscripcion.pk])
        )

        self.assertRedirects(response, reverse("suscripciones"))
        self.assertFalse(Suscripcion.objects.filter(pk=suscripcion.pk).exists())

    def test_acciones_de_suscripcion_estan_limitadas_al_usuario(self):
        otro_usuario = Usuario.objects.create_user(
            username="other_sub_user",
            email="other-sub@test.com",
            password="Password123!",
        )
        suscripcion_ajena = Suscripcion.objects.create(
            usuario=otro_usuario,
            plataforma=self.plataforma,
            costo_mensual=Decimal("100.00"),
            fecha_cierre_facturacion=timezone.localdate(),
        )

        response = self.client.post(
            reverse("eliminar_suscripcion", args=[suscripcion_ajena.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Suscripcion.objects.filter(pk=suscripcion_ajena.pk).exists())

    def test_modal_editar_muestra_costo_y_fecha_actuales(self):
        fecha_cierre = timezone.localdate() + timedelta(days=14)
        Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.plataforma,
            costo_mensual=Decimal("145.50"),
            fecha_cierre_facturacion=fecha_cierre,
        )

        response = self.client.get(reverse("suscripciones"))

        self.assertContains(response, 'data-cost="145.50"')
        self.assertContains(
            response,
            f'data-billing-date="{fecha_cierre:%Y-%m-%d}"',
        )