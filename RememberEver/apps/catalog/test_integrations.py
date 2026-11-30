from datetime import date, datetime, timedelta, timezone as dt_timezone
from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.catalog.integrations.importer import ImportadorContenidoService
from apps.catalog.integrations.streaming_client import MovieOfTheNightClient
from apps.catalog.integrations.tmdb_client import TMDBClient
from apps.catalog.models import Pelicula, Serie
from apps.subscriptions.models import Plataforma
from apps.users.models import Notificacion

Usuario = get_user_model()


class IntegracionAPIsCatalogoTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            username="api_tester", email="api@test.com", password="Password123!"
        )

    @patch("apps.catalog.integrations.tmdb_client.requests.get")
    def test_tmdb_client_busqueda_filtra_personas_y_normaliza(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "id": 693134,
                    "media_type": "movie",
                    "title": "Dune: Part Two",
                    "release_date": "2024-02-27",
                    "poster_path": "/dune2.jpg",
                },
                {
                    "id": 999,
                    "media_type": "person",  # Debe ser ignorado
                    "name": "Denis Villeneuve",
                },
            ]
        }
        mock_get.return_value = mock_response

        resultados = TMDBClient(api_key="fake_key").buscar_contenido("Dune")
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["tmdb_id"], 693134)
        self.assertEqual(resultados[0]["tipo"], "pelicula")
        self.assertTrue(resultados[0]["poster_url"].endswith("/dune2.jpg"))

    @patch("apps.catalog.integrations.streaming_client.requests.get")
    def test_movie_of_the_night_filtra_suscripciones_y_convierte_expiracion(self, mock_get):
        fecha_expira = datetime.now(dt_timezone.utc) + timedelta(days=4)
        timestamp_expira = int(fecha_expira.timestamp())

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "streamingOptions": {
                "mx": [
                    {
                        "type": "rent",  # Debe ignorarse (no es suscripción)
                        "service": {"name": "Apple TV Store"},
                    },
                    {
                        "type": "subscription",
                        "service": {"name": "Max", "homePage": "https://max.com"},
                        "link": "https://max.com/dune-2",
                        "expiresOn": timestamp_expira,
                    },
                ]
            }
        }
        mock_get.return_value = mock_response

        opciones = MovieOfTheNightClient(api_key="fake_rapid", country="mx").obtener_disponibilidad(
            693134, "pelicula"
        )
        self.assertEqual(len(opciones), 1)
        self.assertEqual(opciones[0]["plataforma_nombre"], "Max")
        self.assertEqual(opciones[0]["fecha_limite_visualizacion"], fecha_expira.date())

    @patch("apps.catalog.integrations.streaming_client.requests.get")
    def test_movie_of_the_night_convierte_expiracion_en_milisegundos(self, mock_get):
        fecha_expira = datetime(2026, 12, 31, tzinfo=dt_timezone.utc)
        timestamp_expira_ms = int(fecha_expira.timestamp() * 1000)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "streamingOptions": {
                "mx": [
                    {
                        "type": "subscription",
                        "service": {"name": "Max"},
                        "expiresOn": timestamp_expira_ms,
                    }
                ]
            }
        }
        mock_get.return_value = mock_response

        opciones = MovieOfTheNightClient(api_key="fake_rapid", country="mx").obtener_disponibilidad(
            693134, "pelicula"
        )

        self.assertEqual(opciones[0]["fecha_limite_visualizacion"], fecha_expira.date())

    @patch.object(MovieOfTheNightClient, "obtener_disponibilidad")
    @patch.object(TMDBClient, "obtener_detalle_pelicula")
    def test_importador_crea_pelicula_plataforma_y_dispara_observer(
        self, mock_detalle_peli, mock_disponibilidad
    ):
        vence_pronto = date.today() + timedelta(days=3)
        mock_disponibilidad.return_value = [
            {
                "plataforma_nombre": "Netflix",
                "url_web": "https://netflix.com",
                "fecha_limite_visualizacion": vence_pronto,
            }
        ]
        mock_detalle_peli.return_value = {
            "tmdb_id": 329865,
            "titulo": "Arrival",
            "duracion_total": 116,
            "poster_url": "https://image.tmdb.org/t/p/w500/arrival.jpg",
        }

        importador = ImportadorContenidoService()
        pelicula = importador.importar_desde_tmdb(self.user, 329865, "pelicula")

        self.assertIsInstance(pelicula, Pelicula)
        self.assertEqual(pelicula.plataforma.nombre, "Netflix")
        self.assertEqual(pelicula.fecha_limite_visualizacion, vence_pronto)
        # Verifica integración completa con el Patrón Observer (Signal)
        self.assertEqual(Notificacion.objects.filter(usuario=self.user).count(), 1)

    @patch.object(MovieOfTheNightClient, "obtener_disponibilidad")
    @patch.object(TMDBClient, "obtener_detalle_serie")
    def test_importador_crea_serie_con_temporadas_y_episodios(
        self, mock_detalle_serie, mock_disponibilidad
    ):
        mock_disponibilidad.return_value = [
            {
                "plataforma_nombre": "Apple TV+",
                "url_web": "https://tv.apple.com",
                "fecha_limite_visualizacion": None,
            }
        ]
        mock_detalle_serie.return_value = {
            "tmdb_id": 95396,
            "titulo": "Severance",
            "total_temporadas": 1,
            "duracion_total": 450,
            "poster_url": "https://image.tmdb.org/t/p/w500/severance.jpg",
            "temporadas": [{"numero": 1, "titulo": "Temporada 1", "episodios": 3}],
        }

        serie = ImportadorContenidoService().importar_desde_tmdb(self.user, 95396, "serie")

        self.assertIsInstance(serie, Serie)
        self.assertEqual(serie.temporadas.count(), 1)
        self.assertEqual(serie.temporadas.first().episodios.count(), 3)

    @patch.object(TMDBClient, "buscar_contenido")
    def test_endpoint_ajax_buscar_tmdb(self, mock_buscar):
        mock_buscar.return_value = [
            {"tmdb_id": 95396, "tipo": "serie", "titulo": "Severance", "fecha_estreno": "2022-02-18"}
        ]
        self.client.force_login(self.user)
        response = self.client.get(reverse("buscar_tmdb_api"), {"q": "Severance"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["resultados"][0]["titulo"], "Severance")