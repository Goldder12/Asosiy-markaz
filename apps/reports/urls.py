from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("hisobotlar/", views.DashboardView.as_view(), name="dashboard"),
    path("hisobotlar/data.json", views.DataJsonView.as_view(), name="data"),
]
