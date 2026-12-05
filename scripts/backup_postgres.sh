#!/bin/sh
# Kunlik zaxira (pg_dump, custom format). Cron: 15 2 * * * /srv/markaz/scripts/backup_postgres.sh
# Kerak: DATABASE_URL (postgresql://...) — muhitdan yoki .env dan. Ixtiyoriy: BACKUP_DIR, KEEP_DAYS.
set -eu
cd "$(dirname "$0")/.."
if [ -z "${DATABASE_URL:-}" ] && [ -f .env ]; then
  DATABASE_URL=$(grep -E '^DATABASE_URL=' .env | head -n1 | cut -d= -f2-)
fi
: "${DATABASE_URL:?DATABASE_URL topilmadi}"
BACKUP_DIR="${BACKUP_DIR:-backups/db}"
KEEP_DAYS="${KEEP_DAYS:-30}"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
FILE="$BACKUP_DIR/markaz-$(date +%Y%m%d-%H%M%S).dump"
umask 077
pg_dump --format=custom --no-owner --file="$FILE" "$DATABASE_URL"
# yaroqliligini tekshirish: dump o'qiladimi
pg_restore --list "$FILE" > /dev/null
find "$BACKUP_DIR" -name 'markaz-*.dump' -mtime +"$KEEP_DAYS" -delete
echo "Zaxira tayyor: $FILE"
