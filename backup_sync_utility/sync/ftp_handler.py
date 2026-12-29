from __future__ import annotations

import ftplib
import logging
import time
from pathlib import Path, PurePosixPath

from backup_sync_utility.config import FTPConfig
from backup_sync_utility.sync.base_handler import BaseSyncHandler

log = logging.getLogger("backup_sync_utility.sync")

MAX_RETRIES = 3
TIMEOUT = 30


class FTPHandler(BaseSyncHandler):
    def __init__(self, config: FTPConfig) -> None:
        self._config = config
        self._ftp: ftplib.FTP | None = None

    def connect(self) -> None:
        self._ftp = ftplib.FTP(timeout=TIMEOUT)
        self._ftp.connect(self._config.host, self._config.port)
        self._ftp.login(self._config.user, self._config.password)
        log.info("Connected to FTP %s:%d", self._config.host, self._config.port)

    def upload(self, local_path: Path, remote_path: str) -> None:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                self._ensure_remote_dirs(str(PurePosixPath(remote_path).parent))
                with open(local_path, "rb") as fh:
                    self._ftp.storbinary(f"STOR {remote_path}", fh)
                log.info("Uploaded %s to FTP:%s", local_path.name, remote_path)
                return
            except ftplib.all_errors as exc:
                log.warning(
                    "FTP upload attempt %d/%d failed: %s", attempt, MAX_RETRIES, exc,
                )
                if attempt < MAX_RETRIES:
                    delay = 2 ** attempt
                    log.info("Retrying in %ds...", delay)
                    time.sleep(delay)
                else:
                    raise RuntimeError(
                        f"FTP upload failed after {MAX_RETRIES} attempts: {exc}"
                    ) from exc

    def list_files(self, remote_dir: str) -> list[str]:
        try:
            entries = self._ftp.nlst(remote_dir)
            return sorted(
                e for e in entries
                if e not in (f"{remote_dir}/.", f"{remote_dir}/..", ".", "..")
            )
        except ftplib.error_perm:
            return []

    def delete(self, remote_path: str) -> None:
        self._ftp.delete(remote_path)
        log.info("Deleted FTP:%s", remote_path)

    def close(self) -> None:
        if self._ftp:
            try:
                self._ftp.quit()
            except ftplib.all_errors:
                self._ftp.close()
            self._ftp = None

    def _ensure_remote_dirs(self, remote_dir: str) -> None:
        parts = PurePosixPath(remote_dir).parts
        for i in range(1, len(parts) + 1):
            path = str(PurePosixPath(*parts[:i]))
            try:
                self._ftp.cwd(path)
            except ftplib.error_perm:
                self._ftp.mkd(path)
        self._ftp.cwd("/")
