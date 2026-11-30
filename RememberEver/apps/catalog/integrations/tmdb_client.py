import requests
from django.conf import settings


class TMDBClientError(Exception):
    """Error de comunicación con la API de TMDB."""


class TMDBClient:
    BASE_URL = "https://api.themoviedb.org/3"
    IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"

    def __init__(self, api_key: str | None = None, timeout: int = 8):
        self.api_key = api_key or settings.TMDB_API_KEY
        self.timeout = timeout

    def _get(self, endpoint: str, params: dict | None = None) -> dict:
        query = {"api_key": self.api_key, "language": "es-MX"}
        if params:
            query.update(params)

        try:
            response = requests.get(
                f"{self.BASE_URL}{endpoint}",
                params=query,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            raise TMDBClientError(f"Error consultando TMDB ({endpoint}): {exc}") from exc

    def buscar_contenido(self, query: str) -> list[dict]:
        """Busca películas y series por título y normaliza los resultados."""
        data = self._get("/search/multi", {"query": query, "include_adult": "false"})
        resultados = []

        for item in data.get("results", []):
            media_type = item.get("media_type")
            if media_type not in ("movie", "tv"):
                continue

            poster_path = item.get("poster_path")
            resultados.append({
                "tmdb_id": item["id"],
                "tipo": "pelicula" if media_type == "movie" else "serie",
                "titulo": item.get("title") or item.get("name"),
                "fecha_estreno": item.get("release_date") or item.get("first_air_date") or "",
                "poster_url": f"{self.IMAGE_BASE_URL}{poster_path}" if poster_path else "",
            })

        return resultados

    def obtener_detalle_pelicula(self, tmdb_id: int) -> dict:
        data = self._get(f"/movie/{tmdb_id}")
        poster_path = data.get("poster_path")
        return {
            "tmdb_id": data["id"],
            "titulo": data.get("title", ""),
            "duracion_total": data.get("runtime") or 0,
            "poster_url": f"{self.IMAGE_BASE_URL}{poster_path}" if poster_path else "",
        }

    def obtener_detalle_serie(self, tmdb_id: int) -> dict:
        data = self._get(f"/tv/{tmdb_id}")
        poster_path = data.get("poster_path")
        episodios_totales = data.get("number_of_episodes") or 1
        duracion_ep = (data.get("episode_run_time") or [45])[0]

        return {
            "tmdb_id": data["id"],
            "titulo": data.get("name", ""),
            "total_temporadas": data.get("number_of_seasons") or 1,
            "duracion_total": episodios_totales * duracion_ep,
            "poster_url": f"{self.IMAGE_BASE_URL}{poster_path}" if poster_path else "",
            "temporadas": [
                {
                    "numero": t["season_number"],
                    "titulo": t.get("name") or f"Temporada {t['season_number']}",
                    "episodios": t.get("episode_count") or 0,
                }
                for t in data.get("seasons", [])
                if t.get("season_number", 0) > 0
            ],
        }