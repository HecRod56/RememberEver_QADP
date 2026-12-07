from datetime import timedelta
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class EstadoChoices(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    EN_CURSO = "EN_CURSO", "En Curso"
    FINALIZADO = "FINALIZADO", "Finalizado"
    EXPIRADO = "EXPIRADO", "Expirado"


class ContenidoAudiovisual(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="%(class)ss",  # Genera usuario.peliculas y usuario.series
    )
    plataforma = models.ForeignKey(
        "subscriptions.Plataforma",
        on_delete=models.PROTECT,
        related_name="%(class)ss",
    )
    titulo = models.CharField(max_length=200)
    duracion_total = models.PositiveIntegerField(
        default=0,
        help_text="Duración total en minutos",
    )
    fecha_limite_visualizacion = models.DateField(null=True, blank=True)
    fecha_registro = models.DateField(auto_now_add=True)
    estado_actual = models.CharField(
        max_length=20,
        choices=EstadoChoices.choices,
        default=EstadoChoices.PENDIENTE,
    )
    tmdb_id = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    poster_url = models.URLField(blank=True, max_length=500)

    class Meta:
        abstract = True

    @property
    def estado(self):
        """Devuelve la instancia polimórfica del patrón State correspondiente."""
        from .patterns.state import obtener_instancia_estado
        return obtener_instancia_estado(self.estado_actual)

    def cambiar_estado(self, nuevo_estado_codigo: str) -> None:
        if nuevo_estado_codigo not in EstadoChoices.values:
            raise ValueError(f"Estado inválido: {nuevo_estado_codigo}")
        self.estado_actual = nuevo_estado_codigo
        self.save(update_fields=["estado_actual"])

    def obtener_progreso_global(self) -> float:
        raise NotImplementedError("Las subclases deben implementar obtener_progreso_global().")

    def esta_proximo_a_vencer(self, dias_umbral: int = 7) -> bool:
        if not self.fecha_limite_visualizacion:
            return False
        hoy = timezone.localdate()
        return hoy <= self.fecha_limite_visualizacion <= (hoy + timedelta(days=dias_umbral))

    def __str__(self) -> str:
        return f"{self.titulo} ({self.plataforma.nombre})"


class Pelicula(ContenidoAudiovisual):
    minutos_vistos = models.PositiveIntegerField(default=0)

    def actualizar_progreso(self, minutos: int) -> None:
        if minutos < 0:
            raise ValueError("Los minutos vistos no pueden ser negativos.")
        self.minutos_vistos = min(minutos, self.duracion_total) if self.duracion_total > 0 else minutos
        self.save(update_fields=["minutos_vistos"])

    def obtener_progreso_global(self) -> float:
        if self.duracion_total == 0:
            return 0.0
        return round((self.minutos_vistos / self.duracion_total) * 100, 2)


class Serie(ContenidoAudiovisual):
    total_temporadas = models.PositiveIntegerField(default=1)

    def agregar_temporada(self, numero_temporada: int, titulo: str = "") -> "Temporada":
        return Temporada.objects.create(
            serie=self,
            numero_temporada=numero_temporada,
            titulo=titulo or f"Temporada {numero_temporada}",
        )

    def obtener_episodio_siguiente(self):
        return (
            Episodio.objects.filter(temporada__serie=self, completado=False)
            .order_by("temporada__numero_temporada", "numero_episodio")
            .first()
        )

    def obtener_progreso_global(self) -> float:
        episodios = Episodio.objects.filter(temporada__serie=self)
        total = episodios.count()
        if total == 0:
            return 0.0
        completados = episodios.filter(completado=True).count()
        return round((completados / total) * 100, 2)


class Temporada(models.Model):
    serie = models.ForeignKey(
        Serie,
        on_delete=models.CASCADE,
        related_name="temporadas",
    )
    numero_temporada = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    titulo = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["numero_temporada"]
        unique_together = ("serie", "numero_temporada")

    def agregar_episodio(self, numero_episodio: int, titulo: str, duracion: int) -> "Episodio":
        return Episodio.objects.create(
            temporada=self,
            numero_episodio=numero_episodio,
            titulo=titulo,
            duracion=duracion,
        )

    def obtener_episodios(self):
        return self.episodios.all()

    def __str__(self) -> str:
        return f"{self.serie.titulo} - T{self.numero_temporada}"


class Episodio(models.Model):
    temporada = models.ForeignKey(
        Temporada,
        on_delete=models.CASCADE,
        related_name="episodios",
    )
    numero_episodio = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    titulo = models.CharField(max_length=200)
    duracion = models.PositiveIntegerField(help_text="Duración en minutos")
    minutos_vistos = models.PositiveIntegerField(default=0)
    completado = models.BooleanField(default=False)

    class Meta:
        ordering = ["numero_episodio"]
        unique_together = ("temporada", "numero_episodio")

    def actualizar_progreso(self, minutos: int) -> None:
        if minutos < 0:
            raise ValueError("Los minutos vistos no pueden ser negativos.")
        self.minutos_vistos = min(minutos, self.duracion)
        if self.duracion > 0 and self.minutos_vistos >= self.duracion:
            self.completado = True
        self.save(update_fields=["minutos_vistos", "completado"])

    def marcar_como_visto(self) -> None:
        self.minutos_vistos = self.duracion
        self.completado = True
        self.save(update_fields=["minutos_vistos", "completado"])

    def __str__(self) -> str:
        return f"T{self.temporada.numero_temporada}E{self.numero_episodio}: {self.titulo}"


class RegistroVisualizacion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="registros_visualizacion",
    )
    fecha_hora = models.DateTimeField(default=timezone.now)
    minutos_consumidos = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    # Relación polimórfica hacia Pelicula o Serie (ContenidoAudiovisual)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    contenido = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-fecha_hora"]
        verbose_name = "Registro de Visualización"
        verbose_name_plural = "Registros de Visualización"

    @classmethod
    def registrar_sesion(cls, usuario, contenido, minutos: int) -> "RegistroVisualizacion":
        return cls.objects.create(
            usuario=usuario,
            contenido=contenido,
            minutos_consumidos=minutos,
        )

    def __str__(self) -> str:
        return f"{self.usuario.email} - {self.minutos_consumidos} min ({self.fecha_hora:%Y-%m-%d})"