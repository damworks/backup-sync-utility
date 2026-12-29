#!/bin/bash
# Runs backup-sync-utility via cron with flock (no concurrent runs) and log rotation.
set -uo pipefail

cd "$(dirname "$(readlink -f "$0")")"

env_get() {
  grep -E "^$1=" .env 2>/dev/null | tail -n1 | cut -d= -f2- | sed -E "s/^[\"']//; s/[\"']$//"
}

LOGDIR="${CRON_LOG_DIR:-$(env_get CRON_LOG_DIR)}"
LOGDIR="${LOGDIR:-log}"
RETENTION="${CRON_LOG_RETENTION_DAYS:-$(env_get CRON_LOG_RETENTION_DAYS)}"
RETENTION="${RETENTION:-30}"

LOGFILE="$LOGDIR/$(date +%F).log"
mkdir -p "$LOGDIR"

# Prevent concurrent runs
exec 9>/tmp/backup-sync-utility.lock
flock -n 9 || { echo "$(date '+%F %T') already running, skipping" >> "$LOGFILE"; exit 0; }

# Log rotation: delete daily logs older than RETENTION days
if [[ "$RETENTION" =~ ^[0-9]+$ ]]; then
  if [ "$RETENTION" -gt 0 ]; then
    find "$LOGDIR" -maxdepth 1 -type f -name '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].log' \
      -mtime +"$RETENTION" -delete
  fi
else
  echo "$(date '+%F %T') invalid CRON_LOG_RETENTION_DAYS '$RETENTION', logs not cleaned" >> "$LOGFILE"
fi

echo "=== $(date '+%F %T') backup started ===" >> "$LOGFILE"
.venv/bin/python main.py >> "$LOGFILE" 2>&1
rc=$?
echo "=== $(date '+%F %T') backup finished (exit $rc) ===" >> "$LOGFILE"
exit $rc
