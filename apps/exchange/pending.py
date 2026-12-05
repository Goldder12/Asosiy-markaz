"""Oldindan ko'rish (dry-run) va tasdiqlash orasida yuklangan faylni vaqtincha saqlash.

Brauzer fayl maydonini qayta yubormaydi, shuning uchun fayl serverda `token` ostida turadi.
Xavfsizlik: token — tasodifiy 32 hex (yo'l yasab bo'lmaydi); fayl faqat o'sha foydalanuvchi va o'sha
import turi uchun ochiladi; muddati o'tgani (30 daqiqa) o'chiriladi. Saqlangan bayt tasdiqlashda
QAYTA tekshiriladi (ma'lumot oradan o'zgargan bo'lishi mumkin).
"""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

TTL_SECONDS = 30 * 60
_TOKEN = re.compile(r"[0-9a-f]{32}")


class PendingUploads:
    def __init__(self, directory: Path | str | None = None, now=time.time):
        if directory is None:
            from django.conf import settings

            directory = settings.EXCHANGE_TMP_DIR
        self.directory = Path(directory)
        self._now = now

    def _paths(self, token: str) -> tuple[Path, Path]:
        return self.directory / f"{token}.bin", self.directory / f"{token}.json"

    def save(self, *, user_id: int, importer: str, filename: str, data: bytes) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        self.purge_expired()
        token = uuid.uuid4().hex
        data_path, meta_path = self._paths(token)
        data_path.write_bytes(data)
        meta = {"user": user_id, "importer": importer, "filename": filename, "at": self._now()}
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
        return token

    def load(self, token: str, *, user_id: int, importer: str) -> tuple[str, bytes] | None:
        if not _TOKEN.fullmatch(token or ""):
            return None
        data_path, meta_path = self._paths(token)
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            data = data_path.read_bytes()
        except (OSError, ValueError):
            return None
        if meta.get("user") != user_id or meta.get("importer") != importer:
            return None
        if self._now() - meta.get("at", 0) > TTL_SECONDS:
            self.delete(token)
            return None
        return str(meta.get("filename", "fayl.xlsx")), data

    def delete(self, token: str) -> None:
        if not _TOKEN.fullmatch(token or ""):
            return
        for path in self._paths(token):
            path.unlink(missing_ok=True)

    def purge_expired(self) -> None:
        if not self.directory.is_dir():
            return
        limit = self._now() - TTL_SECONDS
        for path in self.directory.glob("*.json"):
            try:
                expired = json.loads(path.read_text(encoding="utf-8")).get("at", 0) < limit
            except (OSError, ValueError):
                expired = True
            if expired:
                self.delete(path.stem)
