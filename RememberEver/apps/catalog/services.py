from collections import defaultdict
from datetime import date
from apps.catalog.models import EstadoChoices
from apps.catalog.patterns.strategy import (
    EstrategiaPorExpiracion,
    IEstrategiaRecomendacion,
)


class CatalogoService:
    """Contexto del patrón Strategy para gestionar y priorizar el catálogo del usuario."""

    def __init__(
        self,
        contenido: list | None = None,
        estrategia_actual: IEstrategiaRecomendacion | None = None,
    ):
        self.contenido: list = list(contenido) if contenido is not None else []
        self.estrategia_actual: IEstrategiaRecomendacion = (
            estrategia_actual or EstrategiaPorExpiracion()
        )

    def agregar_contenido(self, c) -> None:
        if c not in self.contenido:
            self.contenido.append(c)

    def cambiar_estrategia(self, e: IEstrategiaRecomendacion) -> None:
        if not isinstance(e, IEstrategiaRecomendacion):
            raise TypeError("La estrategia debe implementar IEstrategiaRecomendacion.")
        self.estrategia_actual = e

    def obtener_catalogo_priorizado(self) -> list:
        return self.estrategia_actual.ordenar_catalogo(self.contenido)

    def filtrar_por_plataforma(self, plataforma) -> list:
        return [
            item for item in self.contenido
            if item.plataforma_id == plataforma.id
        ]


class EstadisticasService:
    """Servicio de cálculo de métricas de consumo audiovisual."""

    def calcular_horas_consumidas(
        self,
        historial: list,
        fecha_inicio: date,
        fecha_fin: date,
    ) -> float:
        if fecha_inicio > fecha_fin:
            raise ValueError("La fecha de inicio no puede ser posterior a la fecha de fin.")

        minutos_totales = sum(
            registro.minutos_consumidos
            for registro in historial
            if fecha_inicio <= registro.fecha_hora.date() <= fecha_fin
        )
        return round(minutos_totales / 60.0, 2)

    def obtener_distribucion_por_plataforma(self, historial: list) -> dict:
        """Devuelve un diccionario {Plataforma: horas_consumidas}."""
        minutos_por_plataforma = defaultdict(int)

        for registro in historial:
            contenido = registro.contenido
            if contenido and getattr(contenido, "plataforma", None):
                minutos_por_plataforma[contenido.plataforma] += registro.minutos_consumidos

        return {
            plataforma: round(minutos / 60.0, 2)
            for plataforma, minutos in minutos_por_plataforma.items()
        }

    def calcular_promedio_diario(self, historial: list) -> float:
        """Calcula el promedio de horas vistas por día activo o dentro del rango registrado."""
        if not historial:
            return 0.0

        fechas = [registro.fecha_hora.date() for registro in historial]
        dias_transcurridos = (max(fechas) - min(fechas)).days + 1
        minutos_totales = sum(registro.minutos_consumidos for registro in historial)

        return round((minutos_totales / 60.0) / dias_transcurridos, 2)