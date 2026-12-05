"""Billing rollari. Pul bilan ishlash — faqat administrator va kassir; kuzatuvchi ko'rmaydi
(to'lov, maosh, chek). O'zgartirish kerak bo'lsa — faqat shu yerda."""

from apps.core.permissions import Role

VIEW_ROLES = (Role.ADMIN, Role.KASSIR)  # to'lovlar ro'yxati, chek, qarzdorlik, maosh sahifasi
PAYMENT_ROLES = (Role.ADMIN, Role.KASSIR)  # to'lov qabul qilish
CANCEL_ROLES = (Role.ADMIN, Role.KASSIR)  # to'lovni bekor qilish
PAYOUT_ROLES = (Role.ADMIN, Role.KASSIR)  # o'qituvchiga maosh to'lash
