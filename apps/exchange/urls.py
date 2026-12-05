from django.urls import path

from . import views

app_name = "exchange"

urlpatterns = [
    path("almashinuv/", views.IndexView.as_view(), name="index"),
    path("almashinuv/eksport/<slug:nom>/", views.ExportView.as_view(), name="export"),
    path("almashinuv/import/<slug:nom>/", views.ImportView.as_view(), name="import"),
    path(
        "almashinuv/import/<slug:nom>/tasdiq/",
        views.ImportConfirmView.as_view(),
        name="import_confirm",
    ),
    path("almashinuv/shablon/<slug:nom>/", views.TemplateDownloadView.as_view(), name="template"),
]
