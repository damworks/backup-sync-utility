from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath

from backup_sync_utility.config import AppConfig
from backup_sync_utility.sync.ftp_handler import FTPHandler
from backup_sync_utility.sync.sftp_handler import SFTPHandler
from backup_sync_utility.sync.google_drive_handler import GoogleDriveHandler

log = logging.getLogger("backup_sync_utility.rotate")


def run_rotation(config: AppConfig) -> bool:
    has_errors = False

    if config.rotation.local.enabled:
        has_errors |= _rotate_local(config)

    if config.rotation.ftp.enabled and config.sync.ftp.enabled:
        has_errors |= _rotate_ftp(config)

    if config.rotation.sftp.enabled and config.sync.sftp.enabled:
        has_errors |= _rotate_sftp(config)

    if config.rotation.google_drive.enabled and config.sync.google_drive.enabled:
        has_errors |= _rotate_google_drive(config)

    return has_errors


def _rotate_local(config: AppConfig) -> bool:
    has_errors = False
    backup_dir = Path(config.backup.path)
    keep = config.rotation.local.keep_count

    for db_name in config.database.names:
        db_dir = backup_dir / db_name
        if not db_dir.is_dir():
            log.info("Local rotation: no directory for '%s', nothing to rotate", db_name)
            continue
        try:
            files = sorted(db_dir.iterdir(), key=lambda f: f.stat().st_mtime)
            to_delete = files[:-keep] if len(files) > keep else []
            if not to_delete:
                log.info("Local rotation for '%s': %d file(s), nothing to delete (keep %d)", db_name, len(files), keep)
            for f in to_delete:
                if config.dry_run:
                    log.info("[DRY-RUN] Would delete local %s", f)
                else:
                    f.unlink()
                    log.info("Deleted local %s", f)
        except Exception:
            log.exception("Failed to rotate local files for '%s'", db_name)
            has_errors = True
    return has_errors


def _rotate_ftp(config: AppConfig) -> bool:
    has_errors = False
    keep = config.rotation.ftp.keep_count
    try:
        handler = FTPHandler(config.sync.ftp)
        with handler:
            for db_name in config.database.names:
                remote_dir = str(PurePosixPath(config.sync.ftp.path) / db_name)
                try:
                    files = handler.list_files(remote_dir)
                    to_delete = files[:-keep] if len(files) > keep else []
                    if not to_delete:
                        log.info("FTP rotation for '%s': %d file(s), nothing to delete (keep %d)", db_name, len(files), keep)
                    for f in to_delete:
                        if config.dry_run:
                            log.info("[DRY-RUN] Would delete FTP:%s", f)
                        else:
                            handler.delete(f)
                except Exception:
                    log.exception("Failed to rotate FTP files for '%s'", db_name)
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to FTP for rotation")
        has_errors = True
    return has_errors


def _rotate_sftp(config: AppConfig) -> bool:
    has_errors = False
    keep = config.rotation.sftp.keep_count
    try:
        handler = SFTPHandler(config.sync.sftp)
        with handler:
            for db_name in config.database.names:
                remote_dir = str(PurePosixPath(config.sync.sftp.path) / db_name)
                try:
                    files = handler.list_files(remote_dir)
                    to_delete = files[:-keep] if len(files) > keep else []
                    if not to_delete:
                        log.info("SFTP rotation for '%s': %d file(s), nothing to delete (keep %d)", db_name, len(files), keep)
                    for f in to_delete:
                        if config.dry_run:
                            log.info("[DRY-RUN] Would delete SFTP:%s", f)
                        else:
                            handler.delete(f)
                except Exception:
                    log.exception("Failed to rotate SFTP files for '%s'", db_name)
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to SFTP for rotation")
        has_errors = True
    return has_errors


def _rotate_google_drive(config: AppConfig) -> bool:
    has_errors = False
    keep = config.rotation.google_drive.keep_count
    try:
        handler = GoogleDriveHandler(config.sync.google_drive)
        with handler:
            for db_name in config.database.names:
                try:
                    file_ids = handler.list_files(db_name)
                    to_delete = file_ids[:-keep] if len(file_ids) > keep else []
                    if not to_delete:
                        log.info("Google Drive rotation for '%s': %d file(s), nothing to delete (keep %d)", db_name, len(file_ids), keep)
                    for file_id in to_delete:
                        if config.dry_run:
                            log.info("[DRY-RUN] Would delete Google Drive file %s", file_id)
                        else:
                            handler.delete(file_id)
                except Exception:
                    log.exception(
                        "Failed to rotate Google Drive files for '%s'", db_name,
                    )
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to Google Drive for rotation")
        has_errors = True
    return has_errors
