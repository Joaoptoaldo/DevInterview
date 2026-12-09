from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import StyledAuthenticationForm
from . import views

app_name = "accounts"

urlpatterns = [
    # Autenticação de usuários
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=StyledAuthenticationForm,
        ),
        name="login",
    ),

    path(
        "sair/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),

    path(
        "cadastro/",
        views.register,
        name="register",
    ),
]