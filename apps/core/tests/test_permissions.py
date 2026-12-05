from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.core.permissions import Role, has_role, user_role

User = get_user_model()
PASSWORD = "Sinov-parol-123"


def make_user(username, role=""):
    user = User.objects.create_user(username, password=PASSWORD)
    user.profile.role = role
    user.profile.save()
    return user


class RoleAccessTests(TestCase):
    def setUp(self):
        self.url = reverse("core:home")

    def test_kirmagan_foydalanuvchi_loginga_yuboriladi(self):
        response = self.client.get(self.url)
        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={self.url}", fetch_redirect_response=False
        )

    def test_rolsiz_foydalanuvchi_kira_olmaydi(self):
        self.client.force_login(make_user("rolsiz"))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "errors/403.html")

    def test_har_bir_rol_kiradi(self):
        for role in Role.values:
            with self.subTest(role=role):
                self.client.force_login(make_user(f"user_{role}", role))
                self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_superuser_admin_hisoblanadi(self):
        admin = User.objects.create_superuser("boss", password=PASSWORD)
        self.assertEqual(user_role(admin), Role.ADMIN)
        self.client.force_login(admin)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_has_role(self):
        kassir = make_user("kassir1", Role.KASSIR)
        self.assertTrue(has_role(kassir, ("admin", "kassir")))
        self.assertFalse(has_role(kassir, ("admin",)))
        self.assertFalse(has_role(make_user("bosh", ""), Role.values))

    def test_404_maxsus_shablon(self):
        self.client.force_login(make_user("k", Role.KASSIR))
        response = self.client.get("/mavjud-emas/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "errors/404.html")


class SingleBaseTemplateTests(TestCase):
    def test_login_sahifasi_base_html_dan(self):
        self.assertTemplateUsed(self.client.get(reverse("accounts:login")), "base.html")

    def test_bosh_sahifa_base_html_dan(self):
        self.client.force_login(make_user("k2", Role.KASSIR))
        self.assertTemplateUsed(self.client.get(reverse("core:home")), "base.html")
