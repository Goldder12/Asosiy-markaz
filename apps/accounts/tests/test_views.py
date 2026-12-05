from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.permissions import Role

User = get_user_model()
PASSWORD = "Sinov-parol-123"


class ProfileSignalTests(TestCase):
    def test_yangi_foydalanuvchiga_rolsiz_profil(self):
        user = User.objects.create_user("oddiy", password=PASSWORD)
        self.assertEqual(user.profile.role, "")

    def test_superuser_admin_roli_bilan(self):
        user = User.objects.create_superuser("boss", password=PASSWORD)
        self.assertEqual(user.profile.role, Role.ADMIN)


@override_settings(LOGIN_MAX_ATTEMPTS=3, LOGIN_LOCKOUT_SECONDS=300)
class LoginLogoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("ali", password=PASSWORD)
        cls.user.profile.role = Role.KASSIR
        cls.user.profile.save()
        cls.other = User.objects.create_user("vali", password=PASSWORD)

    def setUp(self):
        cache.clear()
        self.login_url = reverse("accounts:login")
        self.home_url = reverse("core:home")

    def post_login(self, username="ali", password=PASSWORD, **extra):
        return self.client.post(
            self.login_url, {"username": username, "password": password, **extra}
        )

    def test_login_sahifasi(self):
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/login.html")

    def test_muvaffaqiyatli_kirish_bosh_sahifaga(self):
        response = self.post_login()
        self.assertRedirects(response, self.home_url, fetch_redirect_response=False)
        self.assertEqual(self.client.get(self.home_url).status_code, 200)

    def test_next_qollab_quvvatlanadi(self):
        response = self.post_login(next=self.home_url)
        self.assertRedirects(response, self.home_url, fetch_redirect_response=False)

    def test_tashqi_next_e_tiborga_olinmaydi(self):
        response = self.post_login(next="https://evil.example/")
        self.assertRedirects(response, self.home_url, fetch_redirect_response=False)

    def test_notogri_parol(self):
        response = self.post_login(password="xato")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_kirgan_foydalanuvchi_loginga_qaytmaydi(self):
        self.client.force_login(self.user)
        response = self.client.get(self.login_url)
        self.assertRedirects(response, self.home_url, fetch_redirect_response=False)

    def test_urinishlar_cheklanadi(self):
        for _ in range(3):
            self.assertEqual(self.post_login(password="xato").status_code, 200)
        # to'g'ri parol bilan ham bloklanadi
        response = self.post_login()
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_blok_boshqa_foydalanuvchiga_tegmaydi(self):
        for _ in range(3):
            self.post_login(password="xato")
        response = self.post_login(username="vali")
        self.assertRedirects(response, self.home_url, fetch_redirect_response=False)

    def test_muvaffaqiyatli_kirish_sanagichni_nolga_tushiradi(self):
        self.post_login(password="xato")
        self.post_login(password="xato")
        self.post_login()  # muvaffaqiyatli
        self.client.post(reverse("accounts:logout"))
        for _ in range(2):
            self.assertEqual(self.post_login(password="xato").status_code, 200)

    def test_logout_faqat_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertEqual(self.client.get(self.home_url).status_code, 200)  # hali kirgan

    def test_logout_post(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, self.login_url, fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(self.home_url).status_code, 302)

    def test_navbarda_chiqish_tugmasi_post_forma(self):
        self.client.force_login(self.user)
        html = self.client.get(self.home_url).content.decode()
        self.assertIn(f'action="{reverse("accounts:logout")}"', html)
        self.assertIn('method="post"', html)
