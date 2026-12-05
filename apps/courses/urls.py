from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    # Fanlar
    path("fanlar/", views.FanListView.as_view(), name="fan_list"),
    path("fanlar/qoshish/", views.FanCreateView.as_view(), name="fan_create"),
    path("fanlar/<int:pk>/tahrir/", views.FanUpdateView.as_view(), name="fan_update"),
    path("fanlar/<int:pk>/ochirish/", views.FanDeleteView.as_view(), name="fan_delete"),
    # Guruhlar
    path("guruhlar/", views.GuruhListView.as_view(), name="guruh_list"),
    path("guruhlar/qoshish/", views.GuruhCreateView.as_view(), name="guruh_create"),
    path("guruhlar/<int:pk>/", views.GuruhDetailView.as_view(), name="guruh_detail"),
    path("guruhlar/<int:pk>/tahrir/", views.GuruhUpdateView.as_view(), name="guruh_update"),
    path("guruhlar/<int:pk>/arxivlash/", views.GuruhArchiveView.as_view(), name="guruh_archive"),
    path("guruhlar/<int:pk>/tiklash/", views.GuruhRestoreView.as_view(), name="guruh_restore"),
    # Guruhdagi o'quvchilar: ko'rish/tanlash sahifasi va ALOHIDA POST amallari
    path("guruhlar/<int:pk>/oquvchilar/", views.GuruhOquvchilarView.as_view(), name="oquvchilar"),
    path(
        "guruhlar/<int:pk>/oquvchilar/qoshish/",
        views.GuruhOquvchiQoshishView.as_view(),
        name="oquvchi_qoshish",
    ),
    path(
        "guruhlar/<int:pk>/yozilish/<int:yozilish_pk>/toxtatish/",
        views.YozilishPauseView.as_view(),
        name="yozilish_pause",
    ),
    path(
        "guruhlar/<int:pk>/yozilish/<int:yozilish_pk>/davom/",
        views.YozilishResumeView.as_view(),
        name="yozilish_resume",
    ),
    path(
        "guruhlar/<int:pk>/yozilish/<int:yozilish_pk>/tugatish/",
        views.YozilishFinishView.as_view(),
        name="yozilish_finish",
    ),
    path(
        "guruhlar/<int:pk>/yozilish/<int:yozilish_pk>/chegirma/",
        views.YozilishDiscountView.as_view(),
        name="yozilish_discount",
    ),
]
