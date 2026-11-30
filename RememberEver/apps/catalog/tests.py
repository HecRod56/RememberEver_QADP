from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.catalog.models import EstadoChoices, Pelicula, RegistroVisualizacion, Serie
from apps.catalog.patterns.state import TransicionEstadoInvalidaError
from apps.catalog.patterns.strategy import (
    EstrategiaPorExpiracion,
    EstrategiaPorSuscripcionActiva,
    EstrategiaPorTiempoDisponible,
)
from apps.catalog.services import CatalogoService, EstadisticasService
from apps.subscriptions.models import Plataforma, Suscripcion

Usuario = get_user_model()


class PatronStateCatalogoTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="hector", email="hector@test.com", password="Password123!"
        )
        self.netflix = Plataforma.objects.create(nombre="Netflix")
        self.pelicula = Pelicula.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Dune: Part Two",
            duracion_total=166,
        )

    def test_transicion_pendiente_a_en_curso_y_registro_sesion(self):
        self.assertEqual(self.pelicula.estado_actual, EstadoChoices.PENDIENTE)

        self.pelicula.estado.registrar_avance(self.pelicula, 60)
        self.pelicula.refresh_from_db()

        self.assertEqual(self.pelicula.estado_actual, EstadoChoices.EN_CURSO)
        self.assertEqual(self.pelicula.minutos_vistos, 60)
        self.assertEqual(RegistroVisualizacion.objects.count(), 1)

    def test_finalizacion_automatica_al_completar_duracion(self):
        self.pelicula.estado.registrar_avance(self.pelicula, 166)
        self.pelicula.refresh_from_db()

        self.assertEqual(self.pelicula.estado_actual, EstadoChoices.FINALIZADO)
        self.assertEqual(self.pelicula.obtener_progreso_global(), 100.0)

    def test_bloqueo_avance_en_contenido_expirado(self):
        self.pelicula.estado.expirar(self.pelicula)
        self.assertEqual(self.pelicula.estado_actual, EstadoChoices.EXPIRADO)

        with self.assertRaises(TransicionEstadoInvalidaError):
            self.pelicula.estado.registrar_avance(self.pelicula, 20)

    def test_progreso_serie_por_episodios(self):
        serie = Serie.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Severance",
            duracion_total=450,
            total_temporadas=1,
        )
        temp = serie.agregar_temporada(1, "Temporada 1")
        ep1 = temp.agregar_episodio(1, "Good News About Hell", 55)
        ep2 = temp.agregar_episodio(2, "Half Loop", 50)

        ep1.marcar_como_visto()
        self.assertEqual(serie.obtener_progreso_global(), 50.0)
        self.assertEqual(serie.obtener_episodio_siguiente(), ep2)


class PatronStrategyYServiciosTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="qa_user", email="qa@test.com", password="Password123!"
        )
        self.netflix = Plataforma.objects.create(nombre="Netflix")
        self.max_plat = Plataforma.objects.create(nombre="Max")

        Suscripcion.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            costo_mensual=Decimal("219.00"),
            fecha_cierre_facturacion=timezone.localdate() + timedelta(days=15),
            activa=True,
        )

        hoy = timezone.localdate()
        self.peli_urgente = Pelicula.objects.create(
            usuario=self.user,
            plataforma=self.max_plat,
            titulo="Arrival",
            duracion_total=116,
            fecha_limite_visualizacion=hoy + timedelta(days=2),
        )
        self.peli_corta_netflix = Pelicula.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Look Back",
            duracion_total=58,
            fecha_limite_visualizacion=hoy + timedelta(days=20),
        )

    def test_estrategia_por_expiracion_prioriza_urgentes(self):
        service = CatalogoService(
            contenido=[self.peli_corta_netflix, self.peli_urgente],
            estrategia_actual=EstrategiaPorExpiracion(dias_umbral_urgencia=7),
        )
        resultado = service.obtener_catalogo_priorizado()
        self.assertEqual(resultado[0], self.peli_urgente)

    def test_estrategia_por_tiempo_disponible(self):
        service = CatalogoService(
            contenido=[self.peli_urgente, self.peli_corta_netflix],
            estrategia_actual=EstrategiaPorTiempoDisponible(minutos_disponibles=60),
        )
        resultado = service.obtener_catalogo_priorizado()
        self.assertEqual(resultado[0], self.peli_corta_netflix)

    def test_estrategia_por_suscripcion_activa(self):
        service = CatalogoService(
            contenido=[self.peli_urgente, self.peli_corta_netflix],
            estrategia_actual=EstrategiaPorSuscripcionActiva(),
        )
        resultado = service.obtener_catalogo_priorizado()
        self.assertEqual(resultado[0], self.peli_corta_netflix)

    def test_estadisticas_horas_y_promedio(self):
        hoy = timezone.localdate()
        RegistroVisualizacion.registrar_sesion(self.user, self.peli_corta_netflix, 90)
        RegistroVisualizacion.registrar_sesion(self.user, self.peli_urgente, 30)

        stats = EstadisticasService()
        historial = list(self.user.registros_visualizacion.all())
        horas = stats.calcular_horas_consumidas(historial, hoy - timedelta(days=1), hoy)
        self.assertEqual(horas, 2.0)

    def test_vista_actualizar_progreso_post(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("actualizar_progreso"),
            {
                "tipo_contenido": "pelicula",
                "contenido_id": self.peli_corta_netflix.id,
                "estado_actual": EstadoChoices.EN_CURSO,
                "minutos_avance": 30,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.peli_corta_netflix.refresh_from_db()
        self.assertEqual(self.peli_corta_netflix.minutos_vistos, 30)