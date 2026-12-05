from django.contrib import admin
from django.urls import path
from django.conf.urls import handler404
from django.contrib.auth.decorators import login_required
from apptwo.views import *
from appone.views import *

handler404 = 'apptwo.views.custom_404_view'
app_name = 'appone'
urlpatterns = [
    path('admin/', admin.site.urls),

    # Autentifikatsiya talab qilinadigan URL lar
    path('guruh/', login_required(GuruhView.as_view()), name='guruh'),
    path('guruh_qoshish/', login_required(GuruhQoshishView.as_view()), name='guruh_qoshish'),
    path('fan_qoshish/', login_required(FanQoshishView.as_view()), name='fan_qoshish'),
    path('oqituvchi_qoshish/', login_required(OqituvchiQoshishView.as_view()), name='oqituvchi_qoshish'),
    path('guruh_ochir/<int:pk>', login_required(GuruhOchirView.as_view()), name='guruh_ochir'),
    path('guruh_edit/<int:pk>/', login_required(GuruhEditView.as_view()), name='guruh_edit'),
    path('fan_edit/<int:id>/', login_required(FanTahrirView.as_view()), name='fan_edit'),
    path('guruh_oquvchi/<int:pk>/', login_required(GuruhOquvchiView.as_view()), name='guruh_oquvchi'),
    path('guruh_oquvchi_qoshish/<int:pk>/', login_required(GuruhOquvchiQoshish.as_view()), name='guruh_oquvchi_qoshish'),
    path('export-guruh/', login_required(export_guruh), name='export_guruh'),
    path('import-guruh/', login_required(import_guruh), name='import_guruh'),

    # Login sahifasi
    path('', loginn, name='login'),
    path('bolimlar/', login_required(bolimlar), name='bolimlar'),

    # O'qituvchi URL'lari
    path('oqituvchi_tahrirla/<int:id>/', login_required(tahrir_oqituvchi), name='tahrir_oqituvchi'),
    path('oqituvchilar/', login_required(OqituvchiView.as_view()), name='oqituvchilar-list'),
    path('export/<str:model_type>/', login_required(ExportView.as_view()), name='export'),
    path('import/<str:model_type>/', login_required(ImportView.as_view()), name='import'),
    path('shablon_yuklab_olish/', login_required(yuklab_olish_shablon), name='shablon_yuklab_olish'),
    path('shablon_yuklab_olish2/', login_required(yuklab_olish_shablon2), name='shablon_yuklab_olish'),
    path('importt/', login_required(ImporttView.as_view()), name='import'),
    path('export2/', login_required(export_oquvchi), name='export_oquvchi'),
    path('import2/', login_required(import_oquvchi), name='import_oquvchi'),

    # Chiqimlar va Tolovlar
    path('chiqimlar/<int:id>/', login_required(ChiqimView.as_view()), name='chiqim_olish'),
    path('tolov_q/<int:id>/', login_required(oqituvchi_tolov), name='oqituvchilar-list'),
    path('oqituvchi_ochir/<int:id>/', login_required(oqituvchi_ochir), name='oqituvchilar-list'),

    # Fan va O'quvchilar
    path('fanlar/', login_required(FanView.as_view()), name='fanlar-list'),
    path('oquvchilar/', login_required(OquvchilarView.as_view()), name='oquvchilar_royxati'),
    path('oquvchi_tahrir/<int:pk>/', login_required(Oquvchi_tahrir.as_view()), name='oquvchi_tahrir'),
    path('oquvchi/<int:id>/delete/', login_required(oquvchi_delete), name='oquvchi_delete'),
    path('qidiruv_oquvchi/', login_required(qidiruv_oquvchi), name='qidiruv_oquvchi'),
    path('yangi_oquvchi/', login_required(YangiOquvchiView.as_view()), name='oquvchi_qoshish'),

    # Statistika va Tolovlar
    path('chart/', login_required(tolov_chart_view), name='tolov_chart'),
    path('chek/<int:id>/', login_required(chek), name='chek'),
    path('tolov-chart-data/', login_required(tolov_chart_data), name='tolov_chart_data'),
    path('exporttolov/', login_required(export_tolov), name='export_tolov'),
    path('exportstatistika/', login_required(export_statistika), name='export_statistika'),
    path('exportbugun/', login_required(export_bugun), name='export_bugun'),
    path('tolov_qabul/<int:pk>/', login_required(OquvchiToLovQabulView.as_view()), name='tolov_qabul'),
    path('tolov/', login_required(TolovView.as_view()), name='tolov'),
    path('tolov/<int:tolov>/<int:oquvch>/', login_required(TolovEditView.as_view()), name='tolov_edit'),
    path('tolov_royxati/', login_required(TolovRoyxatiView.as_view()), name='tolov_royxati'),
    path('statistika/', login_required(StatTolovView.as_view()), name='statistika'),
]

