from django.urls import path

from . import views

app_name = "students"

urlpatterns = [
    path("", views.OquvchiListView.as_view(), name="list"),
    path("qoshish/", views.OquvchiCreateView.as_view(), name="create"),
    path("<int:pk>/tahrir/", views.OquvchiUpdateView.as_view(), name="update"),
    path("<int:pk>/arxivlash/", views.OquvchiArchiveView.as_view(), name="archive"),
    path("<int:pk>/tiklash/", views.OquvchiRestoreView.as_view(), name="restore"),
]
