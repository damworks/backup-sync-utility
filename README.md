# backup-sync-utility

CLI utility for automated MySQL/MariaDB database backups with multi-protocol sync and rotation.

## Features

- **Database dump** -- `mysqldump` with gzip compression, multi-database support
- **Multi-protocol sync** -- FTP, SFTP, Google Drive (Service Account)
- **Automatic rotation** -- local and remote, configurable keep count per target
- **Telegram notifications** -- optional, on success and failure
- **Structured logging** -- console (stderr) + rotating file handler
- **Dry-run mode** -- simulate without executing
- **YAML configuration** -- with `${VAR}` placeholders resolved from `.env`
- **Retry with exponential backoff** -- on mysqldump and uploads (FTP, SFTP)
- **Graceful degradation** -- a single database or sync target failure does not block the rest
- **Secure credential handling** -- database password never exposed in process list (`--defaults-extra-file`)
- **SFTP host key verification** -- uses `~/.ssh/known_hosts` with `RejectPolicy` by default

## Requirements

- Python 3.10+
- `mysqldump` (provided by `default-mysql-client` on Debian/Ubuntu)
- Dependencies listed in `requirements.txt`

## Project Structure

```
backup-sync-utility/
  main.py                                  # entry point
  requirements.txt
  config.yaml.example                      # YAML config template
  .env.example                             # environment variables template
  Dockerfile
  docker-compose.yaml
  run_cron.sh                              # cron wrapper with flock and log rotation
  backup_sync_utility/
    __init__.py
    config.py                              # YAML + .env loader
    logger.py                              # logging setup
    backup/
      backup_manager.py                    # orchestrates database dumps
      database_dumper.py                   # mysqldump execution
    sync/
      base_handler.py                      # abstract sync handler (ABC)
      ftp_handler.py                       # FTP sync
      sftp_handler.py                      # SFTP sync (paramiko)
      google_drive_handler.py              # Google Drive sync
      sync_manager.py                      # orchestrates sync targets
    rotate/
      rotate_manager.py                    # rotation for all targets
    notify/
      telegram_notifier.py                 # Telegram notifications
```

## Installation

```bash
git clone <repository-url>
cd backup-sync-utility
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration

### Environment variables

Copy `.env.example` to `.env` and fill in the values:

```bash
cp .env.example .env
```

The `.env` file holds secrets (database passwords, API tokens) and is never committed.

### YAML configuration

Copy `config.yaml.example` to `config.yaml`:

```bash
cp config.yaml.example config.yaml
```

Edit `config.yaml` to configure databases, sync targets, rotation, and notifications.
Placeholders like `${DB_PASSWORD}` are resolved from the `.env` file at load time.

## Usage

### Python

```bash
# Standard run
python main.py

# Custom config path
python main.py --config /path/to/config.yaml

# Dry-run mode (simulate without executing)
python main.py --dry-run

# Debug logging
python main.py --debug
```

### Docker

Build and run:

```bash
docker compose build
docker compose run --rm backup-db
```

With options:

```bash
docker compose run --rm backup-db --dry-run
docker compose run --rm backup-db --debug
```

### Cron

Use `run_cron.sh` for scheduled execution. It provides:

- **flock** -- prevents concurrent runs on the same host
- **log rotation** -- daily log files in `log/`, older files cleaned automatically

Add to crontab:

```
# Daily at 02:00
0 2 * * * /path/to/backup-sync-utility/run_cron.sh

# Every 6 hours
0 */6 * * * /path/to/backup-sync-utility/run_cron.sh
```

Configure `CRON_LOG_RETENTION_DAYS` in `.env` to control how many days of logs to keep
(default: 30, set to 0 to keep everything).

## Exit Codes

| Code | Meaning |
|------|---------|
| 0    | All operations completed successfully |
| 1    | At least one operation failed |
| 2    | Configuration error (missing file, invalid YAML) |

## Google Drive Setup

1. Create a project in the Google Cloud Console
2. Enable the Google Drive API
3. Create a Service Account and download the JSON key file
4. Save the key as `credentials.json` in the project root (or the path configured in `config.yaml`)
5. Share the target Google Drive folder with the Service Account email address
6. Set `GDRIVE_FOLDER_ID` in `.env` to the folder ID (from the folder URL)

## License

MIT License. Author: damworks.
