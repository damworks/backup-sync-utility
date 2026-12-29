from __future__ import annotations

import logging
from pathlib import Path

from backup_sync_utility.config import AppConfig
from backup_sync_utility.backup.database_dumper import dump_database

log = logging.getLogger("backup_sync_utility.backup")


def run_backups(config: AppConfig) -> tuple[list[Path], bool]:
    backup_dir = Path(config.backup.path)
    dump_files: list[Path] = []
    has_errors = False

    for db_name in config.database.names:
        output_dir = backup_dir / db_name
        try:
            path = dump_database(
                db_config=config.database,
                db_name=db_name,
                output_dir=output_dir,
                compress=config.backup.compress,
                dry_run=config.dry_run,
            )
            dump_files.append(path)
        except Exception:
            log.exception("Failed to dump database '%s'", db_name)
            has_errors = True

    return dump_files, has_errors
