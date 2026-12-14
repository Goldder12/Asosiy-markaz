"""Kirish urinishlarini cheklash (SEC-04): foydalanuvchi nomi + IP bo'yicha.

Eslatma: sanagich Django cache'ida saqlanadi. Standart `LocMemCache` har bir jarayon uchun
alohida, ya'ni bir nechta gunicorn worker bo'lsa cheklov taxminiy bo'ladi; qat'iy cheklov
uchun 6-qismda umumiy cache (DB/Redis) ulanadi.
"""

import hashlib
import math
import time

from django.conf import settings
from django.core.cache import cache


def client_ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


class LoginThrottle:
    def __init__(self, username: str, ip: str):
        digest = hashlib.sha256(f"{username.strip().lower()}|{ip}".encode()).hexdigest()
        self._key = f"login-fail:{digest}"

    @property
    def _state(self) -> dict | None:
        return cache.get(self._key)

    def is_locked(self) -> bool:
        state = self._state
        return bool(state) and state["count"] >= settings.LOGIN_MAX_ATTEMPTS

    def minutes_left(self) -> int:
        state = self._state
        if not state:
            return 0
        left = state["first"] + settings.LOGIN_LOCKOUT_SECONDS - time.time()
        return max(1, math.ceil(left / 60))

    def register_failure(self) -> None:
        state = self._state
        if not state:
            state = {"count": 0, "first": time.time()}
        state["count"] += 1
        remaining = max(1, int(state["first"] + settings.LOGIN_LOCKOUT_SECONDS - time.time()))
        cache.set(self._key, state, timeout=remaining)

    def reset(self) -> None:
        cache.delete(self._key)
