from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import (
    EstadoChoices,
    Pelicula,
    RegistroVisualizacion,
    Serie,
)
from apps.subscriptions.models import Plataforma, Suscripcion
from apps.users.models import Notificacion


class Command(BaseCommand):
    help = "Crea datos de prueba para usuarios, catálogo, suscripciones y visualizaciones."

    @transaction.atomic
    def handle(self, *args, **options):
        usuario, creado = get_user_model().objects.get_or_create(
            email="demo@rememberever.test",
            defaults={
                "username": "demo",
                "first_name": "Usuario",
                "last_name": "Demo",
            },
        )
        if creado:
            usuario.set_password("Demo12345!")
            usuario.save(update_fields=["password"])

        hoy = timezone.localdate()
        plataformas = {}
        for nombre, url in (
            ("Netflix", "https://www.netflix.com"),
            ("Apple TV", "https://tv.apple.com"),
            ("Max", "https://www.max.com"),
            ("Disney+", "https://www.disneyplus.com"),
        ):
            plataformas[nombre], _ = Plataforma.objects.update_or_create(
                nombre=nombre,
                defaults={"url_web": url},
            )

        for nombre, costo, activa, dias_cierre in (
            ("Netflix", "219.00", True, 18),
            ("Apple TV", "129.00", True, 12),
            ("Max", "199.00", False, 8),
            ("Disney+", "179.00", True, 24),
        ):
            Suscripcion.objects.update_or_create(
                usuario=usuario,
                plataforma=plataformas[nombre],
                defaults={
                    "costo_mensual": Decimal(costo),
                    "fecha_cierre_facturacion": hoy + timedelta(days=dias_cierre),
                    "activa": activa,
                },
            )

        peliculas = []
        for titulo, plataforma, duracion, dias_limite, estado in (
            ("La órbita perdida", "Netflix", 118, 1, EstadoChoices.PENDIENTE),
            ("El último faro", "Max", 104, 3, EstadoChoices.EN_CURSO),
            ("Código Boreal", "Disney+", 132, 15, EstadoChoices.PENDIENTE),
            ("Jardín de invierno", "Apple TV", 97, None, EstadoChoices.EN_CURSO),
            ("Mareas de cristal", "Netflix", 145, None, EstadoChoices.PENDIENTE),
        ):
            pelicula, _ = Pelicula.objects.update_or_create(
                usuario=usuario,
                titulo=titulo,
                defaults={
                    "plataforma": plataformas[plataforma],
                    "duracion_total": duracion,
                    "fecha_limite_visualizacion": (
                        hoy + timedelta(days=dias_limite) if dias_limite else None
                    ),
                    "estado_actual": estado,
                },
            )
            peliculas.append(pelicula)

        series = []
        for titulo, plataforma, temporadas in (
            ("Frecuencia Cero", "Netflix", 2),
            ("Horizonte Azul", "Apple TV", 2),
        ):
            serie, _ = Serie.objects.update_or_create(
                usuario=usuario,
                titulo=titulo,
                defaults={
                    "plataforma": plataformas[plataforma],
                    "duracion_total": temporadas * 2 * 45,
                    "total_temporadas": temporadas,
                },
            )
            series.append(serie)

            for numero_temporada in range(1, temporadas + 1):
                temporada, _ = serie.temporadas.update_or_create(
                    numero_temporada=numero_temporada,
                    defaults={"titulo": f"Temporada {numero_temporada}"},
                )
                for numero_episodio in range(1, 3):
                    temporada.episodios.update_or_create(
                        numero_episodio=numero_episodio,
                        defaults={
                            "titulo": f"Episodio {numero_episodio}",
                            "duracion": 45,
                        },
                    )

        contenidos = peliculas + series
        minutos_por_sesion = (45, 70, 32, 90, 55, 48, 62, 38)
        for indice, contenido in enumerate(contenidos):
            fecha = hoy - timedelta(days=min(indice * 3, hoy.day - 1))
            fecha_hora = timezone.make_aware(
                datetime.combine(fecha, time(hour=9 + indice)),
                timezone.get_current_timezone(),
            )
            RegistroVisualizacion.objects.update_or_create(
                usuario=usuario,
                content_type=ContentType.objects.get_for_model(contenido),
                object_id=contenido.pk,
                fecha_hora=fecha_hora,
                defaults={"minutos_consumidos": minutos_por_sesion[indice]},
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Datos listos: usuario demo@rememberever.test, 4 plataformas, "
                "4 suscripciones, 5 películas, 2 series y 7 registros de visualización."
            )
        )
        if creado:
            self.stdout.write("Contraseña inicial del usuario de prueba: Demo12345!")
        self.stdout.write(
            f"Notificaciones de vencimiento generadas: "
            f"{Notificacion.objects.filter(usuario=usuario).count()}."
        )
