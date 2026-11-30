from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from apps.users.forms import RegistroUsuarioForm, TiempoLibreSemanalForm


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    next_url = request.POST.get("next", request.GET.get("next", ""))
    form = AuthenticationForm(
        request,
        data=request.POST if request.method == "POST" else None,
    )
    form.fields["username"].widget.attrs.update(
        {"class": "modal-input", "type": "email", "autocomplete": "email"}
    )
    form.fields["password"].widget.attrs.update(
        {"class": "modal-input", "autocomplete": "current-password"}
    )

    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        if url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("dashboard")

    return render(request, "users/login.html", {"form": form, "next": next_url})


@require_http_methods(["GET", "POST"])
def registro_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegistroUsuarioForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("dashboard")

    return render(request, "users/registro.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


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
