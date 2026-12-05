from datetime import timezone, datetime
from django.contrib import messages
from django.db.models import ProtectedError
from django.db.models import Sum
from django.utils import timezone
import openpyxl
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.encoding import smart_str
from django.views import View
from appone.models import *
from .models import Guruh, Tolov
from appone.models import Oquvchi, Fan, Oqituvchi
from django.utils.timezone import now
import pandas as pd
import csv

class GuruhView(View):
    def get(self, request):
        guruhlar = Guruh.objects.all()

        qidiruv = request.GET.get("qidirish")
        if qidiruv:
            guruhlar = guruhlar.filter(nomi__icontains=qidiruv)

        limit = request.GET.get("limit", "20")
        if limit != "all":
            try:
                limit = int(limit)
                guruhlar = guruhlar[:limit]
            except ValueError:
                pass

        context = {
            'guruh': guruhlar,
            'request': request
        }
        return render(request, 'guruh.html', context)

class GuruhQoshishView(View):
    def get(self, request):
        data = {
            'oqituvchi': Oquvchi.objects.all(),
            'fan': Fan.objects.all(),
            'guruh': Guruh.objects.all(),
            'oquvchi': Oquvchi.objects.all()
        }
        return render(request, 'guruh_qoshish.html', data)

    def post(self, request):
        kutish = request.POST.get('kut')
        if kutish == 'on':
             kutish = True
        else:
            kutish = False
        Guruh.objects.create(
            nomi = request.POST.get('nomi'),
            daraja = request.POST.get('daraja'),
            narx = request.POST.get('narx'),
            kutish = kutish

        )

        return redirect('/guruh/')

class GuruhOchirView(View):
    def get(self, request, pk):
        guruh = get_object_or_404(Guruh, id=pk)
        try:
            guruh.delete()
            messages.success(request, "Guruh muvaffaqiyatli o'chirildi.")
        except ProtectedError:
            messages.error(request, "To'lovlar borligi sababli o‘chirib bo‘lmaydi.")

        return redirect('/guruh/')

class GuruhEditView(View):
    def get(self, request, pk):
        data = {
            'guruh': Guruh.objects.get(id=pk),
            'fan': Fan.objects.all(),
            'oqituvchi': Oqituvchi.objects.all(),
            'guruh_h': Guruh.objects.all()
        }
        return render(request, 'guruh_update.html', data)

    def post(self, request, pk):
        try:
            narx = int(request.POST.get('narx'))

            guruh = Guruh.objects.get(id=pk)  # Guruhni topish

            guruh.daraja = request.POST.get('darajasi')
            guruh.nomi = request.POST.get('nomi')
            guruh.narx = narx
            guruh.kutish = 'kutish' in request.POST
            guruh.save()

            # Muvaffaqiyatli xabar
            messages.success(request, "Guruh muvaffaqiyatli tahrirlandi.")
        except Guruh.DoesNotExist:
            # Agar guruh topilmasa xato xabari
            messages.error(request, "Guruh topilmadi.")
        except ValueError:
            # Agar narxni noto‘g‘ri formatda kiritilsa xato xabari
            messages.error(request, "Narxni to‘g‘ri formatda kiriting.")
        except Exception as e:
            # Boshqa xatolar uchun umumiy xato xabari
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")

        return redirect('/guruh/')

class GuruhOquvchiView(View):
    def get(self,request, pk):
        oylar_uz = [
            "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
            "Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"
        ]

        guruh = Guruh.objects.get(id=pk)
        tolovlar = Tolov.objects.filter(guruh_id=pk)
        hozirgi_yil = datetime.now().year
        hozirgi_oy = oylar_uz[datetime.now().month - 1]

        oquvchi_tolov_yili = {}
        for t in tolovlar:
            if t.sana.year == hozirgi_yil and t.oy == hozirgi_oy:
                oquvchi_tolov_yili[t.oquvchi_id] = True

        return render(request, 'guruh_oquvchi.html', {
            'guruh': guruh,
            'hozirgi_yil': hozirgi_yil,
        })

class GuruhOquvchiQoshish(View):
    def get(self, request, pk):
        limit = request.GET.get("limit")

        oquvchi =Oquvchi.objects.all()[:20]

        if limit:
            if limit == "all":
                oquvchi = Oquvchi.objects.all()
            else:
                limit = int(limit)
                oquvchi = Oquvchi.objects.all()[:limit]
        data = {
            'oquvchi': oquvchi,
            'guruh': Guruh.objects.get(id=pk)

        }

        return render(request, 'guruh_oquvchi_qoshish.html', data)
    def post(self, request, pk):
        guruh = Guruh.objects.get(id=pk)

        oquvchilar = request.POST.getlist('chek')
        guruh.oquvchi.set(oquvchilar)
        return redirect('/guruh/')




    # TOLOVLAR

oy_lugat = {
    'january': 'Yanvar',
    'february': 'Fevral',
    'march': 'Mart',
    'april': 'Aprel',
    'may': 'May',
    'june': 'Iyun',
    'july': 'Iyul',
    'august': 'Avgust',
    'september': 'Sentyabr',
    'october': 'Oktyabr',
    'november': 'Noyabr',
    'december': 'Dekabr'
}
oy_lugat2 = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December', ]

class TolovView(View):
    def get(self, request):
        fanlar = request.GET.get('fan')
        ism = request.GET.get('ism')
        fam = request.GET.get('fam')
        oylar = request.GET.get('oy')
        oquvchi = Oquvchi.objects.all().order_by("familiya")
        tolov = Tolov.objects.all()
        if fanlar:
            oquvchi = Oquvchi.objects.filter(guruh__fan=fanlar)
        if ism:
            oquvchi = Oquvchi.objects.filter(ism__contains=ism)
        if fam:
            oquvchi = Oquvchi.objects.filter(familiya__contains=fam)
        if oylar:
            tolov = tolov.filter(oy=oylar)

        data = {
            "oquvchi": oquvchi,
            'fan': Fan.objects.all(),
            'guruh': Guruh.objects.all(),
            'tolov': tolov,
        }
        return render(request, 'guruh.html', data)

class OquvchView(View):
    def get(self, request):
        try:
            limit = request.GET.get('limit', '20')
            if limit == 'all':
                oquvchilar = Oquvchi.objects.all()
            else:
                limit = int(limit)
                oquvchilar = Oquvchi.objects.all()[:limit]
        except ValueError:
            oquvchilar = Oquvchi.objects.all()[:20]

        data = {
            "oquvchilar":oquvchilar,
        }

        return render(request, 'tolov_pilish.html',data)

class OquvchiToLovQabulView(View):
    def get(self, request, pk):
        oquvchi = get_object_or_404(Oquvchi, id=pk)
        guruhlar = Guruh.objects.filter(oquvchi=oquvchi)
        fanlar = Fan.objects.filter(guruh__in=guruhlar).distinct()
        oqituvchilar = Oqituvchi.objects.filter(fani__in=fanlar).distinct()

        hozirgi_sana = timezone.now().date()
        hozirgi_oy_eng = datetime.now().strftime('%B').lower()

        oy_lugat = {
            'january': 'Yanvar', 'february': 'Fevral', 'march': 'Mart',
            'april': 'Aprel', 'may': 'May', 'june': 'Iyun',
            'july': 'Iyul', 'august': 'Avgust', 'september': 'Sentyabr',
            'october': 'Oktyabr', 'november': 'Noyabr', 'december': 'Dekabr'
        }
        hozirgi_oy_uz = oy_lugat.get(hozirgi_oy_eng, hozirgi_oy_eng)

        tolovlar = Tolov.objects.filter(oquvchi=oquvchi, oy=hozirgi_oy_uz)

        context = {
            "oquvchi": oquvchi,
            "guruh": guruhlar,
            "fan": fanlar,
            "oqituvchi": oqituvchilar,
            "tolov": tolovlar,
            "hozirgi_sana": hozirgi_sana,
            "xozirgi_oy": hozirgi_oy_uz,
            "xozirgi_oy2": hozirgi_oy_eng,

        }
        return render(request, 'oquvchi_tolov_qabul.html', context)

    def post(self, request, pk):
        oquvchi = get_object_or_404(Oquvchi, id=pk)
        guruh_id = request.POST.get('guruh')
        fan_id = request.POST.get('fani')
        ustoz_id = request.POST.get('oqituvchi')
        oy = request.POST.get('oy')
        summa = request.POST.get('summa')

        if not all([guruh_id, fan_id, ustoz_id, oy, summa]):
            messages.error(request, "❌ Barcha maydonlarni to‘ldiring!")
            return redirect(request.path)

        guruh = get_object_or_404(Guruh, id=guruh_id)
        fan = get_object_or_404(Fan, id=fan_id)
        oqituvchi = get_object_or_404(Oqituvchi, id=ustoz_id)

        hozirgi_yil = timezone.now().year
        mavjud_tolov = Tolov.objects.filter(
            oquvchi=oquvchi,
            guruh=guruh,
            oy=oy,
            sana__year=hozirgi_yil
        ).exists()

        if mavjud_tolov:
            messages.error(request, f"❌ {oy} oyida bu guruhga allaqachon to‘lov qilingan.")
            return redirect(request.path)

        Tolov.objects.create(
            oquvchi=oquvchi,
            summa=int(summa),
            guruh=guruh,
            fan=fan,
            oqituvchi=oqituvchi,
            oy=oy,
            sana=timezone.now()
        )

        messages.success(request, "✅ To‘lov muvaffaqiyatli qabul qilindi.")
        return redirect('/tolov_royxati/')

class TolovRoyxatiView(View):
    def get(self, request):
        fan_id = request.GET.get('fan')
        ism = request.GET.get('ism', '').strip()
        fam = request.GET.get('fam', '').strip()
        limit = request.GET.get('limit', '20')

        hozirgi_sana = datetime.now()
        hozirgi_oy = hozirgi_sana.strftime('%B')  # Masalan: "June"
        hozirgi_yil = hozirgi_sana.year

        # To‘lov qilingan o‘quvchilar ro‘yxati
        tolovlar = Tolov.objects.filter(sana__year=hozirgi_yil, oy__iexact=hozirgi_oy)
        oquvchi_tolov_yili = {t.oquvchi_id for t in tolovlar}

        oquvchi_qs = Oquvchi.objects.all()

        if ism:
            oquvchi_qs = oquvchi_qs.filter(ism__icontains=ism)
        if fam:
            oquvchi_qs = oquvchi_qs.filter(familiya__icontains=fam)

        if fan_id:
            tolov_qs = Tolov.objects.filter(fan__id=fan_id).values_list('oquvchi_id', flat=True)
            oquvchi_qs = oquvchi_qs.filter(id__in=tolov_qs)

        if limit != 'all':
            try:
                limit = int(limit)
                oquvchi_qs = oquvchi_qs[:limit]
            except ValueError:
                oquvchi_qs = oquvchi_qs[:20]

        data = {
            "oquvchi": oquvchi_qs,
            'fan': Fan.objects.all(),
            'oquvchi_tolov_yili': oquvchi_tolov_yili,
        }
        return render(request, 'tolov_royxati.html', data)

class StatTolovView(View):
    def get(self, request):
        # bugun = datetime.today()

        b_fanlar = request.GET.get('b_fan')
        b_ism = request.GET.get('b_ism')
        b_fam = request.GET.get('b_fam')

        fanlar = request.GET.get('fan')
        oylar = request.GET.get('oy')
        ism = request.GET.get('ism')
        fam = request.GET.get('fam')
        dan = request.GET.get('dan')
        gacha = request.GET.get('gacha')
        limit = request.GET.get('limit')

        oquvchi = Oquvchi.objects.all()
        tolov = Tolov.objects.all().order_by("-sana")
        bugun = timezone.now().date()
        bugun_tolov = Tolov.objects.filter(sana__date=bugun)

        if b_fanlar:
            bugun_tolov = bugun_tolov.all().filter(fan=b_fanlar)
        if b_ism:
            bugun_tolov = bugun_tolov.all().filter(oquvchi__ism__contains=b_ism)
        if b_fam:
            bugun_tolov = bugun_tolov.all().filter(oquvchi__fam__contains=b_fam)

        if fanlar:
            tolov = tolov.all().filter(fan=fanlar)
        if oylar:
            tolov = tolov.all().filter(oy=oylar)
        if ism:
            tolov = tolov.all().filter(oquvchi__ism__contains=ism) | tolov.all().filter(
                oquvchi__familiya__contains=ism)
        # if ism:
        #     tolov = tolov.all().filter()
        if dan:
            tolov = tolov.all().filter(sana__gte=dan)
        if gacha:
            tolov = tolov.all().filter(sana__lte=gacha)

        if limit and limit.isdigit():
            tolov = tolov[:int(limit)]

        jami_summa = tolov.all().aggregate(a=Sum('summa'))
        jami_gurux_summa = tolov.all().aggregate(a=Sum("guruh__narx"))

        bugun_jami_summa = bugun_tolov.all().aggregate(a=Sum('summa'))
        bugun_jami_gurux_summa = bugun_tolov.all().aggregate(a=Sum("guruh__narx"))
        data = {
            "oquvchi": oquvchi,
            'fan': Fan.objects.all(),
            'guruh': Guruh.objects.all(),
            'tolov': tolov,
            'bugun': bugun,
            'bugun_tolov': bugun_tolov,
            'oylar': oy_lugat,
            'bugun_jami_summa': bugun_jami_summa,
            'bugun_jami_gurux_summa': bugun_jami_gurux_summa,
            'jami_summa': jami_summa,
            'jami_gurux_summa': jami_gurux_summa,
        }
        return render(request, 'stat_tolov.html', data)

class TolovEditView(View):
    def get(self, request, tolov, oquvch):
        tolov = Tolov.objects.get(id=tolov)
        oquvchi = Oquvchi.objects.filter(id=oquvch)
        guruh = Guruh.objects.filter(oquvchi__in=oquvchi)
        fan = Fan.objects.filter(guruh__in=guruh)
        oqituvchi = Oqituvchi.objects.filter(fani__in=fan)
        data = {
            'tolov': tolov,
            'guruh': guruh,
            'fan': fan,
            'oqituvchi': oqituvchi,
            'xozirgi_oy': oy_lugat2[datetime.now().month - 1],
        }
        return render(request, 'tolov_edit.html', data)

    def post(self, request, tolov, oquvch):

        try:
            tolov = Tolov.objects.get(id=tolov)
            tolov.summa = int(request.POST.get('summa'))
            tolov.guruh = Guruh.objects.get(id=request.POST.get("guruh"))
            tolov.fan = Fan.objects.get(id=request.POST.get("fan"))
            tolov.oqituvchi = Oqituvchi.objects.get(id=request.POST.get("oqituvchi"))
            tolov.oy = request.POST.get('oy')
            tolov.save()
            messages.success(request, "Tolov muvaffaqiyatli tahrirlandi!")
            return redirect('/statistika/')

        except Exception as e:
            messages.error(request, "Xatolik yuz berdi: {}".format(str(e)))
        return redirect('/statistika/')

def export_tolov(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="tolovlar.csv"'

    response.write('\ufeff')

    writer = csv.writer(response)
    writer.writerow([
        smart_str('ID'),
        smart_str('O‘quvchi'),
        smart_str('To‘lov miqdori'),
        smart_str('O‘qituvchi'),
        smart_str('Guruh'),
        smart_str('Fan'),
        smart_str('Oy'),
        smart_str('Sana'),
    ])

    for tolov in Tolov.objects.all():
        writer.writerow([
            tolov.id,
            smart_str(tolov.oquvchi.ism),
            tolov.summa,
            smart_str(tolov.oqituvchi.ism),
            smart_str(tolov.guruh.nomi),
            smart_str(tolov.fan.nomi),
            smart_str(tolov.oy),
            tolov.sana.strftime('%Y-%m-%d %H:%M'),
        ])

    return response

def export_statistika(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statistika"

    fields = [field.name for field in Tolov._meta.fields]
    ws.append(fields)

    persons = Tolov.objects.all()
    for person in persons:
        row = []
        for field in fields:
            value = getattr(person, field)  # Maydon qiymatini olish

            if hasattr(value, "__str__"):
                value = str(value)

            row.append(value)

        ws.append(row)


    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="Statistika.xlsx"'
    wb.save(response)

    return response

def export_bugun(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statistika"
    bugun = timezone.now().date()

    fields = [field.name for field in Tolov._meta.fields]
    ws.append(fields)

    persons = Tolov.objects.filter(sana__date=bugun)
    for person in persons:
        row = []
        for field in fields:
            value = getattr(person, field)

            if hasattr(value, "__str__"):
                value = str(value)

            row.append(value)

        ws.append(row)

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="Statistika_{bugun}.xlsx"'
    wb.save(response)

    return response

def tolov_chart_view(request):
    return render(request, 'chart.html')

def tolov_chart_data(request):
    current_year = now().year

    oylik_tushum = (
        Tolov.objects.filter(sana__year=current_year)
        .values('oy')
        .annotate(total_summa=Sum('summa'))
        .order_by('oy')
    )

    fan_tushum = Tolov.objects.values('fan__nomi').annotate(total_summa=Sum('summa'))

    oqituvchi_tushum = Tolov.objects.values('oqituvchi__ism').annotate(total_summa=Sum('summa'))

    guruh_tushum = Tolov.objects.values('guruh__nomi').annotate(total_summa=Sum('summa'))

    oquvchi_tushum = Tolov.objects.values('oquvchi__ism').annotate(total_summa=Sum('summa'))

    return JsonResponse({
        'oylik_labels': [item['oy'] for item in oylik_tushum],
        'oylik_data': [item['total_summa'] for item in oylik_tushum],
        'fan_labels': [item['fan__nomi'] for item in fan_tushum],
        'fan_data': [item['total_summa'] for item in fan_tushum],
        'oqituvchi_labels': [item['oqituvchi__ism'] for item in oqituvchi_tushum],
        'oqituvchi_data': [item['total_summa'] for item in oqituvchi_tushum],
        'guruh_labels': [item['guruh__nomi'] for item in guruh_tushum],
        'guruh_data': [item['total_summa'] for item in guruh_tushum],
        'oquvchi_labels': [item['oquvchi__ism'] for item in oquvchi_tushum],
        'oquvchi_data': [item['total_summa'] for item in oquvchi_tushum],
    })

def export_guruh(request):
    import pandas as pd
    from django.http import HttpResponse

    guruhlar = Guruh.objects.all()
    data = []

    for g in guruhlar:
        oquvchi_ids = g.oquvchi.values_list('id', flat=True)
        oquvchi_ids_str = ",".join(str(i) for i in oquvchi_ids) if oquvchi_ids else ""

        data.append({
            'id': g.id,
            'nomi': g.nomi,
            'daraja': g.daraja,
            'narx': g.narx,
            'kutish': 'True' if g.kutish else 'False',
            'oquvchilar': oquvchi_ids_str
        })

    df = pd.DataFrame(data)
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="guruhlar.xlsx"'
    with pd.ExcelWriter(response, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Guruhlar')

    return response


def import_guruh(request):
    if request.method == 'POST' and request.FILES.get('file'):
        file = request.FILES['file']

        try:
            df = pd.read_excel(file)
        except Exception as e:
            return render(request, 'import_guruh.html', {'error': f'Faylni o‘qishda xato: {e}'})

        for index, row in df.iterrows():
            try:
                nomi = row.get('Nomi')
                daraja = row.get('Daraja')
                narx = row.get('Narx', 0) if pd.notna(row.get('Narx')) else 0
                kutish_val = str(row.get('Kutish')).strip().lower()
                kutish = True if kutish_val == 'true' else False

                guruh, created = Guruh.objects.get_or_create(
                    nomi=nomi,
                    defaults={
                        'daraja': daraja,
                        'narx': narx,
                        'kutish': kutish,
                    }
                )

                if 'Oquvchilar' in df.columns and pd.notna(row.get('Oquvchilar')):
                    oquvchi_ids_str = row.get('Oquvchilar')
                    oquvchi_ids = []
                    for i in oquvchi_ids_str.split(','):
                        i = i.strip()
                        if i.isdigit():
                            oquvchi_ids.append(int(i))
                    oquvchilar = Oquvchi.objects.filter(id__in=oquvchi_ids)
                    guruh.oquvchi.set(oquvchilar)
            except Exception as e:
                print(f"Xatolik {index}-qatorda: {e}")
                continue

        return redirect('guruh_list')

    return render(request, 'import_guruh.html')

def chek(request,id):
    tolov = Tolov.objects.get(id=id)
    data = {
        "tolov":tolov
    }
    return render(request, 'chek.html',data)

def custom_404_view(request, exception):
    return render(request, '404.html', status=404)