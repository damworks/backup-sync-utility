from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath

from backup_sync_utility.config import AppConfig
from backup_sync_utility.sync.ftp_handler import FTPHandler
from backup_sync_utility.sync.sftp_handler import SFTPHandler
from backup_sync_utility.sync.google_drive_handler import GoogleDriveHandler

log = logging.getLogger("backup_sync_utility.sync")


def run_sync(config: AppConfig, dump_files: list[Path]) -> bool:
    if not dump_files:
        log.info("No files to sync")
        return False

    has_errors = False

    if config.sync.ftp.enabled:
        has_errors |= _sync_ftp(config, dump_files)

    if config.sync.sftp.enabled:
        has_errors |= _sync_sftp(config, dump_files)

    if config.sync.google_drive.enabled:
        has_errors |= _sync_google_drive(config, dump_files)

    return has_errors


def _sync_ftp(config: AppConfig, dump_files: list[Path]) -> bool:
    has_errors = False
    try:
        handler = FTPHandler(config.sync.ftp)
        with handler:
            for local_path in dump_files:
                remote_path = str(
                    PurePosixPath(config.sync.ftp.path) / local_path.parent.name / local_path.name
                )
                if config.dry_run:
                    log.info("[DRY-RUN] Would upload %s to FTP:%s", local_path.name, remote_path)
                    continue
                try:
                    handler.upload(local_path, remote_path)
                except Exception:
                    log.exception("Failed to upload %s via FTP", local_path.name)
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to FTP")
        has_errors = True
    return has_errors


def _sync_sftp(config: AppConfig, dump_files: list[Path]) -> bool:
    has_errors = False
    try:
        handler = SFTPHandler(config.sync.sftp)
        with handler:
            for local_path in dump_files:
                remote_path = str(
                    PurePosixPath(config.sync.sftp.path) / local_path.parent.name / local_path.name
                )
                if config.dry_run:
                    log.info("[DRY-RUN] Would upload %s to SFTP:%s", local_path.name, remote_path)
                    continue
                try:
                    handler.upload(local_path, remote_path)
                except Exception:
                    log.exception("Failed to upload %s via SFTP", local_path.name)
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to SFTP")
        has_errors = True
    return has_errors


def _sync_google_drive(config: AppConfig, dump_files: list[Path]) -> bool:
    has_errors = False
    try:
        handler = GoogleDriveHandler(config.sync.google_drive)
        with handler:
            for local_path in dump_files:
                if config.dry_run:
                    log.info("[DRY-RUN] Would upload %s to Google Drive", local_path.name)
                    continue
                try:
                    handler.upload(local_path, "")
                except Exception:
                    log.exception("Failed to upload %s to Google Drive", local_path.name)
                    has_errors = True
    except Exception:
        log.exception("Failed to connect to Google Drive")
        has_errors = True
    return has_errors
