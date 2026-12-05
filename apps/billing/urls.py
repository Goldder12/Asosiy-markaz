from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("tolovlar/", views.TolovRoyxatiView.as_view(), name="list"),
    path("tolovlar/qarzdorlik/", views.QarzdorlikView.as_view(), name="qarzdorlik"),
    path("tolovlar/qabul/<int:yozilish_pk>/", views.TolovQabulView.as_view(), name="qabul"),
    path("tolovlar/<uuid:uuid>/chek/", views.TolovChekView.as_view(), name="chek"),
    path("tolovlar/<int:pk>/bekor/", views.TolovBekorView.as_view(), name="bekor"),
    path("maosh/", views.MaoshRoyxatiView.as_view(), name="maosh_list"),
    path("maosh/<int:oqituvchi_pk>/", views.MaoshView.as_view(), name="payout"),
]
