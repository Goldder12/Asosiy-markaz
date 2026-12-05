from django.contrib.auth.views import LogoutView
from django.urls import path

from .views import LoginView

app_name = "accounts"

urlpatterns = [
    path("", LoginView.as_view(), name="login"),
    path("chiqish/", LogoutView.as_view(), name="logout"),  # faqat POST
]
