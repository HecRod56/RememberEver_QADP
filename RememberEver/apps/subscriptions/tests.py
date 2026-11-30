from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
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