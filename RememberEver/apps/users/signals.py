from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.catalog.models import Pelicula, Serie
from apps.users.observers import NotificadorExpiracion


@receiver(post_save, sender=Pelicula)
@receiver(post_save, sender=Serie)
def observar_vencimiento_contenido(sender, instance, **kwargs):
    notificador = NotificadorExpiracion(dias_anticipacion=7)
    notificador.evaluar_vencimientos([instance])