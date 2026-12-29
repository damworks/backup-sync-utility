from __future__ import annotations

import argparse
import logging
import sys

from backup_sync_utility.config import load_config
from backup_sync_utility.logger import setup_logging
from backup_sync_utility.backup.backup_manager import run_backups
from backup_sync_utility.sync.sync_manager import run_sync
from backup_sync_utility.rotate.rotate_manager import run_rotation
from backup_sync_utility.notify.telegram_notifier import TelegramNotifier

log = logging.getLogger("backup_sync_utility")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automated MySQL/MariaDB backup with multi-protocol sync and rotation",
    )
    parser.add_argument(
        "--config", default="config.yaml",
        help="path to YAML configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="simulate all operations without making changes",
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="force DEBUG log level",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    config = load_config(args.config, dry_run=args.dry_run, debug=args.debug)

    setup_logging(
        level=config.logging.level,
        file_path=config.logging.file,
        max_bytes=config.logging.max_bytes,
        backup_count=config.logging.backup_count,
    )

    notifier = TelegramNotifier(config.telegram, dry_run=config.dry_run)
    has_errors = False

    if config.dry_run:
        log.info("[DRY-RUN] Dry-run mode enabled")

    log.info("Backup process started")

    try:
        dump_files, backup_errors = run_backups(config)
        has_errors |= backup_errors

        if dump_files and not config.dry_run:
            sync_errors = run_sync(config, dump_files)
            has_errors |= sync_errors
        elif config.dry_run:
            run_sync(config, dump_files)

        rotation_errors = run_rotation(config)
        has_errors |= rotation_errors

    except Exception:
        log.exception("Unexpected error during backup process")
        notifier.send_failure("Unexpected error - check logs for details")
        return 1

    if has_errors:
        log.warning("Backup process completed with errors")
        notifier.send_partial(dump_files, ["One or more operations failed - check logs"])
        return 1

    log.info("Backup process completed successfully")
    notifier.send_success(dump_files)
    return 0


if __name__ == "__main__":
    sys.exit(main())
