from django.test import TestCase
from django.urls import reverse


class RegistrationViewTests(TestCase):

    def test_register_rejects_unsafe_methods(self):
        """Métodos diferentes de GET e POST devem retornar 405"""

        for method in ["put", "patch", "delete", "head", "options", "trace"]:
            client_method = getattr(self.client, method)
            response = client_method(reverse("accounts:register"))

            self.assertEqual(
                response.status_code,
                405,
                f"{method.upper()} register deve retornar 405",
            )

    def test_register_allows_get_and_post(self):
        """GET e POST no cadastro devem funcionar"""

        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "novo_usuario",
                "email": "novo@teste.com",
                "password1": "SenhaTeste123!",
                "password2": "SenhaTeste123!",
            },
        )

        self.assertEqual(response.status_code, 302)
