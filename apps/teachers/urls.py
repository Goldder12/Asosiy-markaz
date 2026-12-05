from django.urls import path

from . import views

app_name = "teachers"

urlpatterns = [
    path("", views.OqituvchiListView.as_view(), name="list"),
    path("qoshish/", views.OqituvchiCreateView.as_view(), name="create"),
    path("<int:pk>/tahrir/", views.OqituvchiUpdateView.as_view(), name="update"),
    path("<int:pk>/arxivlash/", views.OqituvchiArchiveView.as_view(), name="archive"),
    path("<int:pk>/tiklash/", views.OqituvchiRestoreView.as_view(), name="restore"),
]
