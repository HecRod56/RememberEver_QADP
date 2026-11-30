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
        registro = RegistroVisualizacion.objects.get(usuario=self.user)
        self.assertEqual(registro.contenido, self.peli_corta_netflix)
        self.assertEqual(registro.minutos_consumidos, 30)

    def test_vista_actualizar_progreso_actualiza_plataforma_y_fecha_limite(self):
        self.client.force_login(self.user)
        fecha_limite = timezone.localdate() + timedelta(days=5)

        response = self.client.post(
            reverse("actualizar_progreso"),
            {
                "tipo_contenido": "pelicula",
                "contenido_id": self.peli_urgente.id,
                "estado_actual": "PENDIENTE",
                "minutos_avance": 0,
                "plataforma_id": self.netflix.pk,
                "fecha_limite_visualizacion": fecha_limite.isoformat(),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.peli_urgente.refresh_from_db()
        self.assertEqual(self.peli_urgente.plataforma, self.netflix)
        self.assertEqual(self.peli_urgente.fecha_limite_visualizacion, fecha_limite)

    def test_eliminar_contenido_solo_permite_eliminar_contenido_propio(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("eliminar_contenido"),
            {
                "tipo_contenido": "pelicula",
                "contenido_id": self.peli_urgente.pk,
            },
        )

        self.assertRedirects(response, reverse("catalogo"))
        self.assertFalse(Pelicula.objects.filter(pk=self.peli_urgente.pk).exists())

        otro_usuario = Usuario.objects.create_user(
            username="otro_usuario",
            email="otro@test.com",
            password="Password123!",
        )
        contenido_ajeno = Pelicula.objects.create(
            usuario=otro_usuario,
            plataforma=self.netflix,
            titulo="Contenido ajeno",
            duracion_total=90,
        )
        response = self.client.post(
            reverse("eliminar_contenido"),
            {
                "tipo_contenido": "pelicula",
                "contenido_id": contenido_ajeno.pk,
            },
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Pelicula.objects.filter(pk=contenido_ajeno.pk).exists())

    def test_vista_actualizar_progreso_registra_minutos_de_serie(self):
        serie = Serie.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Severance",
            duracion_total=95,
            total_temporadas=1,
        )
        episodio = serie.agregar_temporada(1).agregar_episodio(1, "Good News About Hell", 45)
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("actualizar_progreso"),
            {
                "tipo_contenido": "serie",
                "contenido_id": serie.id,
                "estado_actual": EstadoChoices.EN_CURSO,
                "minutos_avance": 20,
            },
        )

        self.assertEqual(response.status_code, 302)
        episodio.refresh_from_db()
        self.assertEqual(episodio.minutos_vistos, 20)
        registro = RegistroVisualizacion.objects.get(usuario=self.user)
        self.assertEqual(registro.contenido, serie)
        self.assertEqual(registro.minutos_consumidos, 20)

    def test_vista_actualizar_progreso_registra_episodios_de_serie(self):
        serie = Serie.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Severance",
            duracion_total=135,
            total_temporadas=1,
        )
        temporada = serie.agregar_temporada(1)
        episodio_1 = temporada.agregar_episodio(1, "Episodio 1", 45)
        episodio_2 = temporada.agregar_episodio(2, "Episodio 2", 50)
        episodio_3 = temporada.agregar_episodio(3, "Episodio 3", 40)
        episodio_1.actualizar_progreso(15)
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("actualizar_progreso"),
            {
                "tipo_contenido": "serie",
                "contenido_id": serie.id,
                "estado_actual": EstadoChoices.EN_CURSO,
                "episodios_avance": 2,
            },
        )

        self.assertEqual(response.status_code, 302)
        episodio_1.refresh_from_db()
        episodio_2.refresh_from_db()
        episodio_3.refresh_from_db()
        self.assertTrue(episodio_1.completado)
        self.assertTrue(episodio_2.completado)
        self.assertFalse(episodio_3.completado)
        registro = RegistroVisualizacion.objects.get(usuario=self.user)
        self.assertEqual(registro.contenido, serie)
        self.assertEqual(registro.minutos_consumidos, 80)

    def test_vista_informa_si_se_registran_mas_episodios_de_los_disponibles(self):
        serie = Serie.objects.create(
            usuario=self.user,
            plataforma=self.netflix,
            titulo="Severance",
            duracion_total=45,
            total_temporadas=1,
        )
        episodio = serie.agregar_temporada(1).agregar_episodio(1, "Episodio 1", 45)
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("actualizar_progreso"),
            {
                "tipo_contenido": "serie",
                "contenido_id": serie.id,
                "estado_actual": EstadoChoices.EN_CURSO,
                "episodios_avance": 2,
            },
            follow=True,
        )

        self.assertContains(response, "Solo quedan 1 episodio pendiente para registrar.")
        episodio.refresh_from_db()
        self.assertFalse(episodio.completado)
        self.assertEqual(RegistroVisualizacion.objects.count(), 0)

    def test_modal_de_progreso_se_renderiza_en_catalogo_y_dashboard(self):
        self.client.force_login(self.user)

        for url_name in ("catalogo", "dashboard"):
            with self.subTest(page=url_name):
                response = self.client.get(reverse(url_name))
                self.assertContains(response, 'id="progressForm"')
                self.assertContains(response, 'name="contenido_id"')
                self.assertContains(response, 'name="minutos_avance"')
                self.assertContains(response, "episodios_avance")
                self.assertContains(response, 'name="plataforma_id"')
                self.assertContains(response, 'name="fecha_limite_visualizacion"')
                self.assertContains(response, 'id="deleteContentForm"')