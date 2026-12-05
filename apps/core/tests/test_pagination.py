from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.views.generic import ListView

from apps.core.pagination import PaginatedSearchMixin

User = get_user_model()


class UserList(PaginatedSearchMixin, ListView):
    model = User
    ordering = ["id"]
    search_fields = ("username", "first_name")
    template_name = "unused.html"


class PaginatedSearchMixinTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for i in range(30):
            User.objects.create_user(f"user{i:02d}", first_name="Ali" if i < 3 else "Zafar")

    def get_context(self, query=""):
        request = RequestFactory().get("/?" + query)
        view = UserList()
        view.setup(request)
        view.object_list = view.get_queryset()
        return view.get_context_data()

    def test_standart_limit(self):
        context = self.get_context()
        self.assertEqual(context["limit"], 25)
        self.assertEqual(len(context["page_obj"]), 25)

    def test_ruxsat_etilgan_limit(self):
        context = self.get_context("limit=10")
        self.assertEqual(len(context["page_obj"]), 10)
        self.assertEqual(context["page_obj"].paginator.num_pages, 3)

    def test_yaroqsiz_limit_standartga_qaytadi(self):
        for raw in ("limit=7", "limit=abc", "limit=-5", "limit=100000"):
            self.assertEqual(self.get_context(raw)["limit"], 25, raw)

    def test_qidiruv(self):
        context = self.get_context("q=ali")
        self.assertEqual(len(context["object_list"]), 3)
        self.assertEqual(context["q"], "ali")

    def test_bosh_qidiruv_hammasini_qaytaradi(self):
        self.assertEqual(self.get_context("q=%20")["paginator"].count, 30)

    def test_page_range(self):
        context = self.get_context("limit=10")
        self.assertEqual(context["page_range"], [1, 2, 3])
