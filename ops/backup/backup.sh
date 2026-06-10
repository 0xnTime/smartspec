#!/bin/sh
set -eu

BACKUP_HOUR="${BACKUP_HOUR:-03}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"

PGHOST="${PGHOST:-db}"
PGUSER="${PGUSER:-postgres}"
PGDATABASE="${POSTGRES_DB:-plataforma}"
export PGHOST PGUSER PGDATABASE
export PGPASSWORD="${PGPASSWORD:-postgres}"

log() {
  echo "[backup $(date -u '+%Y-%m-%dT%H:%M:%SZ')] $*"
}

trap 'log "ERROR: aborted on signal/exit"; exit 1' INT TERM

do_backup() {
  mkdir -p "$BACKUP_DIR"
  ts="$(date -u '+%Y%m%d-%H%M%S')"
  out="$BACKUP_DIR/${PGDATABASE}-${ts}.sql.gz"
  tmp="${out}.partial"

  log "dumping database '${PGDATABASE}' from '${PGHOST}' -> ${out}"
  if pg_dump --no-owner --no-privileges | gzip -c > "$tmp"; then
    mv "$tmp" "$out"
    log "wrote $(du -h "$out" | cut -f1) -> ${out}"
  else
    rm -f "$tmp"
    log "ERROR: pg_dump failed; left no backup for ${ts}"
    return 1
  fi

  log "pruning *.sql.gz older than ${BACKUP_RETENTION_DAYS} day(s)"
  find "$BACKUP_DIR" -name '*.sql.gz' -type f -mtime "+${BACKUP_RETENTION_DAYS}" -print -delete 2>/dev/null || true
}

if [ "${RUN_ONCE:-0}" = "1" ]; then
  do_backup
  exit $?
fi

log "scheduler started: daily at ${BACKUP_HOUR}:00 (container time), keeping ${BACKUP_RETENTION_DAYS} day(s) in ${BACKUP_DIR}"

while true; do
  now_secs=$(( $(date '+%H' | sed 's/^0*//;s/^$/0/') * 3600 \
             + $(date '+%M' | sed 's/^0*//;s/^$/0/') * 60 \
             + $(date '+%S' | sed 's/^0*//;s/^$/0/') ))
  target_secs=$(( $(echo "$BACKUP_HOUR" | sed 's/^0*//;s/^$/0/') * 3600 ))

  if [ "$target_secs" -gt "$now_secs" ]; then
    sleep_for=$(( target_secs - now_secs ))
  else
    sleep_for=$(( target_secs - now_secs + 86400 ))
  fi

  log "next run in ${sleep_for}s (at ${BACKUP_HOUR}:00)"
  sleep "$sleep_for"

  do_backup || log "WARNING: backup attempt failed; will retry on next schedule"
done
