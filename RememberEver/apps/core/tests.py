from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import Episodio, Pelicula, RegistroVisualizacion, Serie, Temporada
from apps.subscriptions.models import Plataforma, Suscripcion
from apps.users.models import Notificacion


class SeedDataCommandTests(TestCase):
    def test_seed_data_creates_demo_catalog_and_is_idempotent(self):
        call_command("seed_data", stdout=None)

        usuario = get_user_model().objects.get(email="demo@rememberever.test")
        self.assertEqual(Plataforma.objects.count(), 4)
        self.assertEqual(Suscripcion.objects.filter(usuario=usuario).count(), 4)
        self.assertEqual(
            Suscripcion.objects.filter(usuario=usuario, activa=True).count(), 3
        )
        self.assertEqual(Pelicula.objects.filter(usuario=usuario).count(), 5)
        self.assertEqual(Serie.objects.filter(usuario=usuario).count(), 2)
        self.assertEqual(Temporada.objects.filter(serie__usuario=usuario).count(), 4)
        self.assertEqual(Episodio.objects.filter(temporada__serie__usuario=usuario).count(), 8)
        self.assertEqual(RegistroVisualizacion.objects.filter(usuario=usuario).count(), 7)

        hoy = timezone.localdate()
        inicio_mes = hoy.replace(day=1)
        self.assertEqual(
            RegistroVisualizacion.objects.filter(
                usuario=usuario,
                fecha_hora__date__gte=inicio_mes,
                fecha_hora__date__lte=hoy,
            ).count(),
            7,
        )
        self.assertEqual(Notificacion.objects.filter(usuario=usuario).count(), 2)

        call_command("seed_data", stdout=None)

        self.assertEqual(Pelicula.objects.filter(usuario=usuario).count(), 5)
        self.assertEqual(RegistroVisualizacion.objects.filter(usuario=usuario).count(), 7)
        self.assertEqual(Notificacion.objects.filter(usuario=usuario).count(), 2)
