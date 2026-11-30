from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.users.forms import TiempoLibreSemanalForm


@login_required
@require_POST
def actualizar_tiempo_libre(request):
    form = TiempoLibreSemanalForm(request.POST)
    if form.is_valid():
        request.user.actualizar_tiempo_libre(
            form.cleaned_data["tiempo_libre_semanal"]
        )
        messages.success(request, "Tu tiempo libre semanal se actualizó.")
    else:
        errores = " ".join(
            error
            for errores_campo in form.errors.values()
            for error in errores_campo
        )
        messages.error(request, f"No se pudo actualizar el tiempo libre: {errores}")

    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = reverse("dashboard")
    return redirect(next_url)
