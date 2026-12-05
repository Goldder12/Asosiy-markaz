from django.urls import path

from .views import HomeView, health

app_name = "core"

urlpatterns = [
    path("bosh/", HomeView.as_view(), name="home"),
    path("healthz/", health, name="health"),
]
