from apps.catalog.models import EstadoChoices


class AnalizadorSuscripcionesService:
    """Analiza la rentabilidad de las suscripciones y genera recomendaciones de contratación."""

    def calcular_rentabilidad(self, suscripcion, historial: list) -> float:
        """
        Calcula el costo por hora vista en la plataforma de la suscripción.
        Retorna 0.0 si la suscripción es gratuita, o float('inf') si hay costo sin consumo.
        """
        costo = float(suscripcion.costo_mensual)
        if costo <= 0:
            return 0.0

        minutos_plataforma = sum(
            registro.minutos_consumidos
            for registro in historial
            if registro.contenido
            and getattr(registro.contenido, "plataforma_id", None) == suscripcion.plataforma_id
        )
        horas_consumidas = minutos_plataforma / 60.0

        if horas_consumidas <= 0:
            return float("inf")

        return round(costo / horas_consumidas, 2)

    def generar_sugerencias_suscripcion(
        self,
        suscripciones: list,
        catalogo: list,
    ) -> list[str]:
        """Genera recomendaciones accionables comparando suscripciones vs. catálogo pendiente."""
        sugerencias: list[str] = []

        # Agrupar contenidos pendientes o en curso por ID de plataforma
        pendientes_por_plataforma: dict[int, list] = {}
        for item in catalogo:
            if item.estado_actual in (EstadoChoices.PENDIENTE, EstadoChoices.EN_CURSO):
                pendientes_por_plataforma.setdefault(item.plataforma_id, []).append(item)

        plataformas_registradas = {s.plataforma_id for s in suscripciones}

        # 1. Evaluar suscripciones existentes (activas y pausadas)
        for sub in suscripciones:
            nombre = sub.plataforma.nombre
            pendientes = pendientes_por_plataforma.get(sub.plataforma_id, [])
            urgentes = [c for c in pendientes if c.esta_proximo_a_vencer()]

            if sub.activa and not pendientes:
                sugerencias.append(
                    f"Considera pausar {nombre}: tienes la suscripción activa (${sub.costo_mensual}/mes) "
                    "pero no tienes contenido pendiente ni en curso en esa plataforma."
                )
            elif not sub.activa and urgentes:
                sugerencias.append(
                    f"Reactiva {nombre} pronto: tienes {len(urgentes)} título(s) pendiente(s) "
                    "que expiran en los próximos 7 días."
                )
            elif not sub.activa and len(pendientes) >= 3:
                sugerencias.append(
                    f"Buen momento para contratar {nombre}: acumulaste {len(pendientes)} títulos "
                    "pendientes en tu lista para aprovechar el mes."
                )

        # 2. Detectar plataformas con contenido en el catálogo que ni siquiera tienen suscripción creada
        plataformas_sin_sub: dict[int, list] = {}
        for item in catalogo:
            if (
                item.plataforma_id not in plataformas_registradas
                and item.estado_actual in (EstadoChoices.PENDIENTE, EstadoChoices.EN_CURSO)
            ):
                plataformas_sin_sub.setdefault(item.plataforma_id, []).append(item)

        for _, items in plataformas_sin_sub.items():
            nombre = items[0].plataforma.nombre
            sugerencias.append(
                f"Evalúa suscribirte a {nombre}: tienes {len(items)} título(s) en tu catálogo "
                "esperando en esa plataforma."
            )

        return sugerencias