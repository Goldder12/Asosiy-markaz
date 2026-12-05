"""Eksport/import rollari (SEC-03). O'zgartirish kerak bo'lsa — faqat shu yerda.

Shaxsiy ma'lumot (telefon, manzil — ko'pchiligi voyaga yetmaganlar) va pul hisobotlari
kuzatuvchiga berilmaydi. Yozish huquqi qaysi app'dagi bilan bir xil bo'lsa, import ham shunday.
"""

from apps.billing.permissions import VIEW_ROLES
from apps.core.permissions import Role

EXPORT_PERSONAL_ROLES = (Role.ADMIN, Role.KASSIR)  # o'quvchilar, guruhlar
EXPORT_TEACHER_ROLES = (Role.ADMIN,)  # o'qituvchilar (foiz, telefon)
EXPORT_FINANCE_ROLES = VIEW_ROLES  # to'lov, statistika, maosh

IMPORT_STUDENT_ROLES = (Role.ADMIN, Role.KASSIR)  # students.WRITE_ROLES bilan bir xil
IMPORT_TEACHER_ROLES = (Role.ADMIN,)  # teachers.WRITE_ROLES bilan bir xil
IMPORT_GROUP_ROLES = (Role.ADMIN,)  # courses.STRUCTURE_ROLES bilan bir xil
