#!/usr/bin/env bash
# Catalog-only snapshot of the BBT database, written to database/archive/.
#
# Dumps the eight catalog tables and nothing else, then refuses to keep the
# file if any user or order table name appears in it. Credentials come from
# the same BBT_DB_* variables as scripts/export_catalog.py.
#
# Usage (from the repository root):
#   scripts/snapshot_catalog.sh
#
# Output: database/archive/catalog-snapshot-YYYY-MM-DD.sql (UTC date).
# Existing snapshots are never overwritten.
#
# After the snapshot, restore it into a SCRATCH server (never production)
# and run scripts/catalog_counts.sql on both to compare the counts.

set +x
set -euo pipefail
umask 077
unset MYSQL_PWD
export -n BBT_DB_PASSWORD

: "${BBT_DB_HOST:?set BBT_DB_HOST}"
: "${BBT_DB_NAME:?set BBT_DB_NAME}"
: "${BBT_DB_USER:?set BBT_DB_USER}"
: "${BBT_DB_PASSWORD:?set BBT_DB_PASSWORD}"
: "${BBT_DB_SSL_CA:?set BBT_DB_SSL_CA}"
PORT="${BBT_DB_PORT:-3306}"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARCHIVE_DIR="$ROOT/database/archive"
DATE="$(date -u +%F)"
OUT="$ARCHIVE_DIR/catalog-snapshot-$DATE.sql"

CATALOG_TABLES=(alergenos bubbletea bubbletea_alergeno bubbletea_tamano categoria tamano tipo_leche topping)

if [[ -e "$OUT" || -L "$OUT" ]]; then
  echo "refusing to overwrite $OUT" >&2
  exit 1
fi
if ! command -v mysqldump >/dev/null 2>&1; then
  echo "mysqldump is not installed" >&2
  exit 1
fi

[[ -r "$BBT_DB_SSL_CA" && -f "$BBT_DB_SSL_CA" ]] || { echo "invalid CA file" >&2; exit 1; }
mkdir -p "$ARCHIVE_DIR"
# Require a writable Linux tmpfs. Never fall back to a disk-backed /tmp.
if [[ ! -d /dev/shm || ! -w /dev/shm || "$(stat -f -c %T /dev/shm)" != tmpfs ]]; then
  echo "a writable /dev/shm tmpfs is required for MySQL credentials" >&2
  exit 1
fi
OPTIONS="$(mktemp /dev/shm/bbt-client.XXXXXXXX)"
trap 'rm -f -- "$OPTIONS"' EXIT
chmod 600 "$OPTIONS"
PARTIAL="$(mktemp "$OUT.partial.XXXXXXXX")"
trap 'rm -f -- "$OPTIONS" "$PARTIAL"' EXIT
trap 'exit 1' HUP INT TERM

# Escape MySQL option-file values, including literal backslashes and quotes.
password="${BBT_DB_PASSWORD//\\/\\\\}"
password="${password//\"/\\\"}"
password="${password//$'\n'/\\n}"
password="${password//$'\r'/\\r}"
printf '[client]\npassword="%s"\n' "$password" > "$OPTIONS"
unset password BBT_DB_PASSWORD
if ! mysqldump \
  --defaults-file="$OPTIONS" \
  --protocol=TCP \
  --host="$BBT_DB_HOST" \
  --port="$PORT" \
  --user="$BBT_DB_USER" \
  --ssl-ca="$BBT_DB_SSL_CA" \
  --ssl-mode=VERIFY_IDENTITY \
  --single-transaction \
  --skip-triggers \
  --no-tablespaces \
  --set-gtid-purged=OFF \
  -- "$BBT_DB_NAME" "${CATALOG_TABLES[@]}" > "$PARTIAL" 2>/dev/null; then
  echo "mysqldump failed; snapshot discarded (client diagnostics withheld)" >&2
  exit 1
fi
rm -f -- "$OPTIONS"

# 1. The dump must contain exactly the catalog tables, in any order.
ACTUAL_TABLES="$(grep -oE '^CREATE TABLE `[^`]+`' "$PARTIAL" | sed -E 's/^CREATE TABLE `([^`]+)`/\1/' | sort | tr '\n' ' ')"
EXPECTED_TABLES="$(printf '%s\n' "${CATALOG_TABLES[@]}" | sort | tr '\n' ' ')"
if [[ "$ACTUAL_TABLES" != "$EXPECTED_TABLES" ]]; then
  echo "table set mismatch. expected: $EXPECTED_TABLES got: $ACTUAL_TABLES" >&2
  exit 1
fi

# 2. No user or order identifiers may appear anywhere in the file.
if grep -qiE 'usuario|perfil|entity_user|pedido' "$PARTIAL"; then
  echo "forbidden user or order identifier found in dump; snapshot discarded" >&2
  exit 1
elif [[ $? -ne 1 ]]; then
  echo "could not check forbidden identifiers; snapshot discarded" >&2
  exit 1
fi

# Hard-link publication fails atomically if another run already published today.
ln -T -- "$PARTIAL" "$OUT"
echo "snapshot written: database/archive/$(basename "$OUT")"
sha256sum "$OUT" 2>/dev/null || shasum -a 256 "$OUT"
echo "next: restore into a scratch server and compare scripts/catalog_counts.sql with production"
