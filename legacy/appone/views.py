import os
from datetime import date, datetime
from django.contrib.auth import authenticate, login
from django.core.paginator import Paginator
from django.http import JsonResponse, FileResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.template.loader import render_to_string
from django.utils.timezone import now
from django.db.models import ProtectedError, Sum, RestrictedError
from django.views import View
from appone.models import Oqituvchi,Fan,Chiqimlar,Oquvchi
from pyexpat.errors import messages
from django.contrib import messages
from apptwo.models import Tolov
from appone.forms import OquvchiForm
from apptwo.models import Guruh
from django.forms.models import model_to_dict
import pandas as pd
from django.http import HttpResponse
import re

from django.conf import settings


class OqituvchiView(View):
    def get(self, request):
        hamma = Oqituvchi.objects.all()

        oqituvchi = request.GET.get("qidirish")
        if oqituvchi:
            hamma = hamma.filter(ism__icontains=oqituvchi)

        limit = request.GET.get("limit")
        if limit and limit != "all":
            try:
                limit = int(limit)
                hamma = hamma[:limit]
            except ValueError:
                pass

        data = {
            'oqituvchilar': hamma,
            'fanlar': Fan.objects.all()
        }
        return render(request, "oqituvchilar.html", data)

class OqituvchiQoshishView(View):
    def get(self, request):
        data = {
            'fanlar': Fan.objects.all(),
        }
        return render(request, 'oqituvchi_qoshish.html', data)

    def post(self, request):
        ism = request.POST.get("nom")
        tel = request.POST.get("phone")
        foiz = request.POST.get("foiz")
        fanlar = request.POST.getlist("chek")

        oqituvchi = Oqituvchi.objects.create(
            ism=ism,
            tel=tel,
            foiz=float(foiz) if foiz else None
        )

        if fanlar:
            oqituvchi.fani.set(fanlar)

        return redirect("/oqituvchilar/")

class ExportView(View):
    def get(self, request, model_type):
        if model_type == "oquvchi":
            queryset = Oquvchi.objects.all()
        elif model_type == "oqituvchi":
            queryset = Oqituvchi.objects.all()
        else:
            return HttpResponse("Noto'g'ri model turi!", status=400)

        data = [model_to_dict(obj) for obj in queryset]

        df = pd.DataFrame(data)

        response = HttpResponse(content_type='application/vnd.ms-excel')
        response['Content-Disposition'] = f'attachment; filename="{model_type}_export.xlsx"'
        df.to_excel(response, index=False)

        return response

class ImportView(View):
    def post(self, request, model_type):
        file = request.FILES.get('file')
        if not file:
            messages.error(request, "Fayl topilmadi. Iltimos, faylni yuklang.")
            return redirect('/import/')

        df = pd.read_excel(file)

        if model_type == 'oqituvchi':
            for _, row in df.iterrows():
                oqituvchi = Oqituvchi.objects.create(
                    ism=row.get('ism', ''),
                    tel=row.get('tel', ''),
                    maosh=row.get('maosh', 0),
                    foiz=row.get('foiz', 0)
                )

                if 'fani' in row and pd.notna(row['fani']):
                    fan_nomi_list = re.findall(r"Fan: (\w+)", row['fani'])
                    fanlar = Fan.objects.filter(nomi__in=fan_nomi_list)
                    oqituvchi.fani.set(fanlar)

        messages.success(request, "Ma'lumotlar muvaffaqiyatli import qilindi.")

        return redirect('/oqituvchilar/')
class ImporttView(View):
    def get(self, request):
        return render(request, "import.html")

class FanView(View):
    def get(self, request):
        data = {
            'fanlar': Fan.objects.all()
        }
        return render(request, "fanlar.html", data)

class FanQoshishView(View):
    def get(self, request):
        data = {
            'guruh': Guruh.objects.all(),
        }
        return render(request, 'fan_qoshish.html', data)

    def post(self, request):
        fan = Fan.objects.create(
            nomi=request.POST.get('nom')
        )

        guruhlar = request.POST.getlist('chek')
        mos_guruhlar = []

        for guruh_id in guruhlar:
            guruh = Guruh.objects.get(id=guruh_id)

            if Fan.objects.filter(guruh=guruh).exists():
                messages.warning(request,
                                 f"⚠️ '{guruh.nomi}' guruhi allaqachon boshqa fanga biriktirilgan va qo‘shilmadi.")
                continue

            mos_guruhlar.append(guruh)

        fan.guruh.set(mos_guruhlar)
        fan.save()

        messages.success(request, "✅ Fan muvaffaqiyatli qo‘shildi.")
        return redirect('/fanlar/')

class FanTahrirView(View):
    def get(self, request,id):
        data = {
            "fan": Fan.objects.get(id =id),
            'guruh': Guruh.objects.all(),
        }
        return render(request, 'fan_tahrir.html', data)

    def post(self, request, id):
        try:
            fan = Fan.objects.get(id=id)
            fan.nomi = request.POST.get('nom')

            guruhlar = request.POST.getlist('chek')
            mos_guruhlar = []

            for guruh_id in guruhlar:
                guruh = Guruh.objects.get(id=guruh_id)

                # Shu guruh boshqa fanga tegishlimi? (bu fan emas)
                boshqa_fanlar = Fan.objects.filter(guruh=guruh).exclude(id=fan.id)
                if boshqa_fanlar.exists():
                    messages.warning(request,
                                     f"⚠️ '{guruh.nomi}' guruhi allaqachon boshqa fanga biriktirilgan va qo‘shilmadi.")
                    continue

                mos_guruhlar.append(guruh)

            fan.guruh.set(mos_guruhlar)
            fan.save()
            messages.success(request, "✅ Fan muvaffaqiyatli tahrirlandi.")
            return redirect('/fanlar/')

        except Exception as e:
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
            return redirect('/fanlar/')

class ChiqimView(View):
    def get(self, request, id):
        hamma = Chiqimlar.objects.filter(oqituvchi__id=id).order_by("-sana")
        oy = request.GET.get("oy")
        if oy:
            hamma = hamma.filter(oy=oy)
        jami_summa = hamma.aggregate(Sum('summa'))['summa__sum'] or 0

        oylar = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
                 "Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"]
        xozirgi_oy2 = datetime.now().strftime('%B').lower()
        data = {
            'chiqimlar': hamma,
            'oqituvchi': Oqituvchi.objects.get(id=id),
            "oylar": oylar,
            "xozirgi_oy2":xozirgi_oy2,
            "jami_summa": jami_summa
        }
        return render(request, "oqituvchilar_maoshi.html", data)

    def post(self, request, id):
        oqituvchi = get_object_or_404(Oqituvchi, id=id)
        summa = request.POST.get("summa")
        oy = request.POST.get("oy")
        errors = []

        if not summa:
            errors.append("Xatolik: Summani kiriting!")
        else:
            try:
                summa = int(summa)
                if summa <= 0:
                    errors.append("Xatolik: Summani to‘g‘ri kiriting!")
                elif oqituvchi.maosh < summa:
                    errors.append("Xatolik: O‘qituvchining maoshi yetarli emas!")
            except ValueError:
                errors.append("Xatolik: Summani faqat raqam bilan kiriting!")

        if errors:
            return render(request, "oqituvchilar_maoshi.html", {"errors": errors, "oqituvchi": oqituvchi})

        Chiqimlar.objects.create(
            oqituvchi=oqituvchi,
            summa=summa,
            oy=oy,
            sana=now()
        )

        messages.success(request, "To‘lov muvaffaqiyatli amalga oshirildi!")
        return redirect("chiqim_olish", id=oqituvchi.id)

def loginn(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("/bolimlar/")
        else:
            messages.error(request, "Invalid username or password!")
            return redirect("/")
    return render(request, "login.html")

def bolimlar(request):
    return render(request, "bolimlar.html")

def tahrir_oqituvchi(request, id):
    oqituvchi = get_object_or_404(Oqituvchi, pk=id)
    fanlar = Fan.objects.all()

    if request.method == 'POST':
        try:
            nom = request.POST.get('nom')
            phone = request.POST.get('phone')
            maosh = request.POST.get('maosh')
            if maosh is None:
                maosh = oqituvchi.maosh
            foiz = request.POST.get('foiz')

            oqituvchi.ism = nom
            oqituvchi.tel = phone
            oqituvchi.maosh = maosh
            oqituvchi.foiz = foiz

            selected_fanlar = request.POST.getlist('chek')
            oqituvchi.fani.set(selected_fanlar)

            oqituvchi.save()
            messages.success(request, "O'qituvchi muvaffaqiyatli tahrirlandi!")
            return redirect('/oqituvchilar/')

        except Exception as e:
            messages.error(request, "Xatolik yuz berdi: {}".format(str(e)))
            return redirect('/oqituvchilar/')

    return render(request, 'oqituvchi_tahrir.html', {'oqituvchi': oqituvchi, 'fanlar': fanlar})

def oqituvchi_tolov(request,id):
    hamma = Tolov.objects.filter(oqituvchi__id=id)
    oy = request.GET.get("oy")
    guruh = request.GET.get("guruh")

    if oy:
        hamma = hamma.filter(oy=oy)
    if guruh:
        hamma = hamma.filter(guruh__id=guruh)

    jami_summa = hamma.aggregate(Sum('summa'))['summa__sum'] or 0
    data = {
        'tolovlar': hamma,
        'oqituvchi': Oqituvchi.objects.get(id=id),
        "jami_summa": jami_summa
    }
    return render(request, "oqituvchilarga_tolov.html", data)

def oqituvchi_ochir(request, id):
        oqituvchi = get_object_or_404(Oqituvchi, id=id)

        try:
            if oqituvchi.maosh > 0:
                raise ProtectedError("Maosh mavjud", protected_objects=None)

            oqituvchi.delete()
            messages.success(request, "O‘qituvchi muvaffaqiyatli o‘chirildi.")

        except ProtectedError:
            messages.error(request, "O‘qituvchini o‘chirib bo‘lmadi. Chunki u maosh olgan.")

        except RestrictedError:
            messages.error(request,
                           "O‘qituvchini o‘chirib bo‘lmadi. Chunki u xarajatlar (chiqimlar) jadvaliga bog‘langan.")

        return redirect("/oqituvchilar/")

class OquvchilarView(View):
    def get(self, request):
        try:
            limit = request.GET.get('limit', '20')
            if limit == 'all':
                oquvchilar = Oquvchi.objects.all()
            else:
                limit = int(limit)
                oquvchilar = Oquvchi.objects.all()[:limit]
        except ValueError:
            # Agar noto‘g‘ri son kiritsa — default 20
            oquvchilar = Oquvchi.objects.all()[:20]

        data = {
            "oquvchilar":oquvchilar,
        }

        return render(request, 'oquvchilar_royxati.html',data)

def qidiruv_oquvchi(request):
    query = request.GET.get('q', '')
    oquvchilar = Oquvchi.objects.filter(ism__icontains=query) if query else Oquvchi.objects.all()

    paginator = Paginator(oquvchilar, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    html = render_to_string('shablonlar/oquvchilar_tbody.html', {'page_obj': page_obj})
    return JsonResponse({'html': html})

class YangiOquvchiView(View):
    def get(self, request):
       return render(request, 'oquvchi_qoshish2.html')

    def post(self, request):
        try:
            oquvchi = Oquvchi.objects.create(
                ism=request.POST.get('nom'),
                familiya=request.POST.get('phone'),
                manzil=request.POST.get('manzil'),
                maktab=request.POST.get('yoshi'),
                telefon=request.POST.get('tel'),
                ota_onasi=request.POST.get('uy'),
                ota_ona_telefon=request.POST.get('tel-uy'),
                oylik_tulov=request.POST.get('oylik')
            )
            messages.success(request, "O'quvchi muvaffaqiyatli qo'shildi!")
        except Exception as e:
            messages.error(request, "Xatolik yuz berdi: {}".format(str(e)))
        return redirect('/oquvchilar/')

class Oquvchi_tahrir(View):
    def get(self, request, pk):
        data = {
            'oquvchi': Oquvchi.objects.get(id=pk),
            'guruh': Guruh.objects.all()
        }
        return render(request, 'oquvchi_tahrir.html', data)

    def post(self, request, pk):
        try:
            Oquvchi.objects.filter(id=pk).update(
                ism=request.POST.get('nom'),
                familiya=request.POST.get('phone'),
                manzil=request.POST.get('manzil'),
                maktab=request.POST.get('yoshi'),
                telefon=request.POST.get('tel'),
                ota_onasi=request.POST.get('uy'),
                ota_ona_telefon=request.POST.get('tel-uy'),
                oylik_tulov=request.POST.get('oylik')
            )
            messages.success(request, "O'quvchi muvaffaqiyatli tahrirlandi!")
        except Exception as e:
            messages.error(request, "Xatolik yuz berdi: {}".format(str(e)))
        return redirect('/oquvchilar/')

def export_oquvchi(request):
    data = list(Oquvchi.objects.values())
    df = pd.DataFrame(data)
    response = HttpResponse(content_type='application/vnd.ms-excel')
    response['Content-Disposition'] = 'attachment; filename="oquvchi_export.xlsx"'
    df.to_excel(response, index=False)
    return response

def import_oquvchi(request):
    if request.method == 'POST' and request.FILES['file']:
        excel_file = request.FILES['file']
        df = pd.read_excel(excel_file)
        for index, row in df.iterrows():
            Oquvchi.objects.update_or_create(
                ism=row['ism'],
                familiya=row['familiya'],
                defaults={
                    'manzil': row.get('manzil', ''),
                    'maktab': row.get('maktab', ''),
                    'telefon': row.get('telefon', ''),
                    'ota_onasi': row.get('ota_onasi', ''),
                    'ota_ona_telefon': row.get('ota_ona_telefon', ''),
                    'oylik_tulov': row.get('oylik_tulov', 0)
                }
            )
        return redirect('/oquvchilar/')
    return render(request, 'import_oquvchi.html')

def oquvchi_delete(request, id):
    oquvchi = get_object_or_404(Oquvchi, id=id)

    try:
        oquvchi.delete()
        messages.success(request, "O‘quvchi muvaffaqiyatli o‘chirildi.")

    except ProtectedError:
        messages.error(request, "O‘quvchini o‘chirib bo‘lmadi. Chunki u boshqa ma'lumotlarga bog‘langan.")

    except RestrictedError:
        messages.error(request, "O‘quvchini o‘chirib bo‘lmadi. Chunki unga bog‘liq cheklovlar mavjud.")

    return redirect('oquvchilar_royxati')

def yuklab_olish_shablon(request):
    fayl_yol = os.path.join(settings.BASE_DIR, 'templates', 'shablonlar', 'oqituvchi_shablon.xlsx')
    try:
        return FileResponse(open(fayl_yol, 'rb'), as_attachment=True, filename='oqituvchi_shablon.xlsx')
    except FileNotFoundError:
        raise Http404("Shablon topilmadi")

def yuklab_olish_shablon2(request):
    fayl_yol = os.path.join(settings.BASE_DIR, 'templates', 'shablonlar', 'oquvchi_shablon.xlsx')
    try:
        return FileResponse(open(fayl_yol, 'rb'), as_attachment=True, filename='oquvchi_shablon.xlsx')
    except FileNotFoundError:
        raise Http404("Shablon topilmadi")