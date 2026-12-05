#!/bin/sh
# Zaxiradan tiklash. DIQQAT: maqsadli bazadagi ma'lumot ALMASHTIRILADI.
# Foydalanish: scripts/restore_postgres.sh backups/db/markaz-YYYYMMDD-HHMMSS.dump [--yes]
# Avval BO'SH/yangi bazada sinab ko'ring (DATABASE_URL ni shunga yo'naltiring).
set -eu
FILE="${1:?Zaxira fayli yo'li kerak}"
[ -f "$FILE" ] || { echo "Fayl topilmadi: $FILE" >&2; exit 1; }
cd "$(dirname "$0")/.."
if [ -z "${DATABASE_URL:-}" ] && [ -f .env ]; then
  DATABASE_URL=$(grep -E '^DATABASE_URL=' .env | head -n1 | cut -d= -f2-)
fi
: "${DATABASE_URL:?DATABASE_URL topilmadi}"
if [ "${2:-}" != "--yes" ]; then
  printf "Baza TO'LIQ almashtiriladi. Davom etasizmi? [yes/NO] "
  read -r answer
  [ "$answer" = "yes" ] || { echo "Bekor qilindi."; exit 1; }
fi
pg_restore --clean --if-exists --no-owner --single-transaction --dbname="$DATABASE_URL" "$FILE"
echo "Tiklandi: $FILE. Tekshiring: python manage.py check && python manage.py showmigrations"
