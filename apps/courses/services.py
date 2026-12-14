"""Kurslar bo'yicha biznes qoidalar: fan, guruh va yozilish (o'quvchining guruhdagi hayoti).

Servislar ORM'ni bilmaydi: ular konstruktor orqali `interfaces.py` dagi kontraktga mos
repository oladi (testda — soxta). Tranzaksiya va xatolar shu yerda `DomainError` bo'ladi.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.exceptions import DomainError
from apps.core.money import MONEY_MAX_DIGITS, round_money
from apps.core.validators import validate_percent

from .exceptions import DuplicateEnrollment
from .interfaces import FanStore, GuruhStore, YozilishStore
from .models import Guruh, Yozilish
from .repositories import FanRepository, GuruhRepository, YozilishRepository

if TYPE_CHECKING:
    from .models import Fan

NOMI_MAX_LENGTH = 100
OPEN_HOLATLAR = (Yozilish.Holat.FAOL, Yozilish.Holat.TOXTATILGAN)


# --- Umumiy tozalash funksiyalari (bir xil qoida — bitta joyda) ---------------------------
def _clean_name(value, *, label: str, is_taken: Callable[[str], bool]) -> str:
    """Nomni qirqadi, bo'shlik/uzunlik/takrorlanishni (katta-kichik harfsiz) tekshiradi."""
    nomi = (value or "").strip()
    if not nomi:
        raise DomainError(f"{label} nomi kiritilmagan.")
    if len(nomi) > NOMI_MAX_LENGTH:
        raise DomainError(f"{label} nomi {NOMI_MAX_LENGTH} belgidan oshmasligi kerak.")
    if is_taken(nomi):
        raise DomainError(f"«{nomi}» nomli {label.lower()} allaqachon mavjud.")
    return nomi


def _require(value, message: str):
    if value is None:
        raise DomainError(message)
    return value


def _clean_daraja(value) -> str:
    if value not in Guruh.Daraja.values:
        raise DomainError("Daraja noto'g'ri tanlangan.")
    return value


def _clean_narx(value) -> Decimal:
    message = "Narx 0 yoki undan katta son bo'lishi kerak."
    try:
        narx = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise DomainError(message) from None
    if not narx.is_finite() or narx < 0:
        raise DomainError(message)
    narx = round_money(narx)
    if narx >= Decimal(10) ** MONEY_MAX_DIGITS:
        raise DomainError("Narx juda katta.")
    return narx


def _clean_percent(value) -> Decimal:
    """0–100 oralig'idagi foiz (2 xonali kasrgacha)."""
    try:
        number = Decimal(0) if value in (None, "") else Decimal(str(value))
        validate_percent(number)
    except (InvalidOperation, ValidationError) as exc:
        message = exc.messages[0] if isinstance(exc, ValidationError) else None
        raise DomainError(message or "Chegirma son bo'lishi kerak.") from exc
    return number.quantize(Decimal("0.01"))


# --- Fan ------------------------------------------------------------------------------------
class FanService:
    def __init__(self, repository: FanStore | None = None):
        self.repository = repository or FanRepository()

    def create(self, data: Mapping) -> Fan:
        return self.repository.create(nomi=self._clean_nomi(data.get("nomi")))

    def update(self, fan: Fan, data: Mapping) -> Fan:
        fan.nomi = self._clean_nomi(data.get("nomi"), exclude_pk=fan.pk)
        self.repository.save(fan, update_fields=["nomi", "updated_at"])
        return fan

    def delete(self, fan: Fan) -> None:
        """Guruhi bor fan o'chirilmaydi (bazada ham PROTECT) — guruhlar jimgina yo'qolmaydi."""
        if self.repository.has_groups(fan):
            raise DomainError(
                f"«{fan.nomi}» fanida guruhlar bor — avval ularni boshqa fanga o'tkazing."
            )
        self.repository.delete(fan)

    def _clean_nomi(self, value, exclude_pk: int | None = None) -> str:
        return _clean_name(
            value,
            label="Fan",
            is_taken=lambda nomi: self.repository.name_taken(nomi, exclude_pk),
        )


# --- Guruh ----------------------------------------------------------------------------------
REQUIRED_GURUH_FIELDS = {
    "nomi": "Guruh nomi",
    "fan": "Fan",
    "oqituvchi": "O'qituvchi",
    "daraja": "Daraja",
    "narx": "Narx",
}


def _ensure_oqituvchi_faol(oqituvchi) -> None:
    if not oqituvchi.faol:
        raise DomainError(
            f"O'qituvchi «{oqituvchi.ism}» arxivda — faol o'qituvchi tanlang "
            "yoki uni arxivdan qaytaring."
        )


class GuruhService:
    def __init__(self, repository: GuruhStore | None = None):
        self.repository = repository or GuruhRepository()

    def create(self, data: Mapping) -> Guruh:
        fields = self._clean(data)
        for name, label in REQUIRED_GURUH_FIELDS.items():
            if name not in fields:
                raise DomainError(f"{label} kiritilmagan.")
        _ensure_oqituvchi_faol(fields["oqituvchi"])
        return self.repository.create(**fields)

    def update(self, guruh: Guruh, data: Mapping) -> Guruh:
        fields = self._clean(data, exclude_pk=guruh.pk)
        oqituvchi = fields.get("oqituvchi")
        if oqituvchi is not None and oqituvchi.pk != guruh.oqituvchi_id:
            _ensure_oqituvchi_faol(oqituvchi)  # arxivdagi o'qituvchi YANGI tayinlanmaydi
        for name, value in fields.items():
            setattr(guruh, name, value)
        self.repository.save(guruh)
        return guruh

    def archive(self, guruh: Guruh) -> Guruh:
        if not guruh.faol:
            raise DomainError("Guruh allaqachon arxivda.")
        if self.repository.open_enrollment_count(guruh):
            raise DomainError(
                "Guruhda o'quvchilar bor — avval ularni guruhdan chiqaring (yozilishni tugating)."
            )
        guruh.faol = False
        self.repository.save(guruh, update_fields=["faol", "updated_at"])
        return guruh

    def restore(self, guruh: Guruh) -> Guruh:
        if guruh.faol:
            raise DomainError("Guruh arxivda emas.")
        _ensure_oqituvchi_faol(guruh.oqituvchi)
        guruh.faol = True
        self.repository.save(guruh, update_fields=["faol", "updated_at"])
        return guruh

    def _clean(self, data: Mapping, exclude_pk: int | None = None) -> dict:
        """Faqat ruxsat etilgan maydonlar; berilmaganlari o'tkazib yuboriladi."""
        cleaners = {
            "nomi": lambda value: _clean_name(
                value,
                label="Guruh",
                is_taken=lambda nomi: self.repository.name_taken(nomi, exclude_pk),
            ),
            "fan": lambda value: _require(value, "Fan tanlanmagan."),
            "oqituvchi": lambda value: _require(value, "O'qituvchi tanlanmagan."),
            "daraja": _clean_daraja,
            "narx": _clean_narx,
            "kutish": bool,
        }
        return {name: clean(data[name]) for name, clean in cleaners.items() if name in data}


# --- Yozilish -------------------------------------------------------------------------------
@dataclass
class EnrollResult:
    """Ommaviy qo'shish natijasi: nima qo'shildi, nima va nega o'tkazib yuborildi."""

    added: list[Yozilish] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    not_found: int = 0


class YozilishService:
    """O'quvchining guruhdagi holatlari: qo'shish, to'xtatish, davom ettirish, tugatish, chegirma.

    Hech qachon yozuv o'chirilmaydi va hech kim jimgina yo'qolmaydi: guruhdan chiqarish =
    `tugatish` (tarix saqlanadi). `today` — soat (testda almashtiriladi).
    """

    def __init__(
        self,
        repository: YozilishStore | None = None,
        today: Callable[[], date] = timezone.localdate,
    ):
        self.repository = repository or YozilishRepository()
        self._today = today

    # -- qo'shish
    def enroll(self, guruh: Guruh, oquvchi) -> Yozilish:
        self._ensure_guruh_faol(guruh)
        if oquvchi.is_archived:
            raise DomainError(f"{oquvchi.full_name} arxivda — avval arxivdan qaytaring.")
        existing = self.repository.find_open(oquvchi, guruh)
        if existing is not None:
            if existing.holat == Yozilish.Holat.TOXTATILGAN:
                raise DomainError(
                    f"{oquvchi.full_name} yozilishi to'xtatilgan — uni davom ettiring."
                )
            raise DuplicateEnrollment(oquvchi.full_name)
        return self.repository.add(oquvchi=oquvchi, guruh=guruh, boshlangan=self._today())

    def enroll_many(self, guruh: Guruh, oquvchi_ids: Iterable[int]) -> EnrollResult:
        """Faqat berilgan o'quvchilarni QO'SHADI; guruhdagi boshqalarga tegmaydi (BIZ-07)."""
        self._ensure_guruh_faol(guruh)
        ids = list(dict.fromkeys(oquvchi_ids))  # takrorlarsiz, tartibi saqlanadi
        found = self.repository.find_oquvchilar(ids)
        result = EnrollResult(not_found=len(ids) - len(found))
        for oquvchi in found:
            try:
                result.added.append(self.enroll(guruh, oquvchi))
            except DomainError as exc:
                result.skipped.append(str(exc))
        return result

    # -- holat o'zgarishlari
    def pause(self, yozilish: Yozilish) -> Yozilish:
        return self._change(
            yozilish,
            Yozilish.Holat.TOXTATILGAN,
            allowed_from=(Yozilish.Holat.FAOL,),
            error="Faqat faol yozilishni to'xtatish mumkin.",
        )

    def resume(self, yozilish: Yozilish) -> Yozilish:
        self._ensure_guruh_faol(yozilish.guruh)
        if yozilish.oquvchi.is_archived:
            raise DomainError(f"{yozilish.oquvchi.full_name} arxivda — avval arxivdan qaytaring.")
        return self._change(
            yozilish,
            Yozilish.Holat.FAOL,
            allowed_from=(Yozilish.Holat.TOXTATILGAN,),
            error="Faqat to'xtatilgan yozilishni davom ettirish mumkin.",
        )

    def finish(self, yozilish: Yozilish) -> Yozilish:
        return self._change(
            yozilish,
            Yozilish.Holat.TUGAGAN,
            allowed_from=OPEN_HOLATLAR,
            error="Yozilish allaqachon tugagan.",
            tugagan=max(self._today(), yozilish.boshlangan),
        )

    def set_discount(self, yozilish: Yozilish, chegirma) -> Yozilish:
        if yozilish.holat == Yozilish.Holat.TUGAGAN:
            raise DomainError("Tugagan yozilish uchun chegirmani o'zgartirib bo'lmaydi.")
        yozilish.chegirma = _clean_percent(chegirma)
        self.repository.save(yozilish, update_fields=["chegirma", "updated_at"])
        return yozilish

    # -- ichki
    @staticmethod
    def _ensure_guruh_faol(guruh: Guruh) -> None:
        if not guruh.faol:
            raise DomainError("Arxivdagi guruhda o'quvchilar bilan ishlab bo'lmaydi.")

    def _change(self, yozilish: Yozilish, holat, *, allowed_from, error: str, **extra) -> Yozilish:
        """Bitta holat o'tishi: ruxsat etilgan holatdan bo'lsa — o'zgartirib saqlaydi."""
        if yozilish.holat not in allowed_from:
            raise DomainError(error)
        yozilish.holat = holat
        for name, value in extra.items():
            setattr(yozilish, name, value)
        self.repository.save(yozilish, update_fields=["holat", *extra, "updated_at"])
        return yozilish
