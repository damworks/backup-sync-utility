from __future__ import annotations

import logging
import stat
import time
from pathlib import Path, PurePosixPath

import paramiko

from backup_sync_utility.config import SFTPConfig
from backup_sync_utility.sync.base_handler import BaseSyncHandler

log = logging.getLogger("backup_sync_utility.sync")

MAX_RETRIES = 3
TIMEOUT = 30


class SFTPHandler(BaseSyncHandler):
    def __init__(self, config: SFTPConfig) -> None:
        self._config = config
        self._client: paramiko.SSHClient | None = None
        self._sftp: paramiko.SFTPClient | None = None

    def connect(self) -> None:
        self._client = paramiko.SSHClient()
        self._client.load_system_host_keys()

        known_hosts = Path.home() / ".ssh" / "known_hosts"
        if known_hosts.is_file():
            self._client.load_host_keys(str(known_hosts))

        if self._config.accept_unknown_hosts:
            self._client.set_missing_host_key_policy(paramiko.WarningPolicy())
            log.warning("SFTP: accepting unknown host keys (WarningPolicy)")
        else:
            self._client.set_missing_host_key_policy(paramiko.RejectPolicy())

        connect_kwargs: dict = {
            "hostname": self._config.host,
            "port": self._config.port,
            "username": self._config.user,
            "timeout": TIMEOUT,
        }
        if self._config.key_path:
            connect_kwargs["key_filename"] = self._config.key_path
        else:
            connect_kwargs["password"] = self._config.password

        self._client.connect(**connect_kwargs)
        self._sftp = self._client.open_sftp()
        log.info("Connected to SFTP %s:%d", self._config.host, self._config.port)

    def upload(self, local_path: Path, remote_path: str) -> None:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                self._ensure_remote_dirs(str(PurePosixPath(remote_path).parent))
                self._sftp.put(str(local_path), remote_path)
                log.info("Uploaded %s to SFTP:%s", local_path.name, remote_path)
                return
            except (OSError, paramiko.SSHException) as exc:
                log.warning(
                    "SFTP upload attempt %d/%d failed: %s", attempt, MAX_RETRIES, exc,
                )
                if attempt < MAX_RETRIES:
                    delay = 2 ** attempt
                    log.info("Retrying in %ds...", delay)
                    time.sleep(delay)
                else:
                    raise RuntimeError(
                        f"SFTP upload failed after {MAX_RETRIES} attempts: {exc}"
                    ) from exc

    def list_files(self, remote_dir: str) -> list[str]:
        try:
            entries = self._sftp.listdir_attr(remote_dir)
            return sorted(
                f"{remote_dir}/{entry.filename}"
                for entry in entries
                if stat.S_ISREG(entry.st_mode)
            )
        except FileNotFoundError:
            return []

    def delete(self, remote_path: str) -> None:
        self._sftp.remove(remote_path)
        log.info("Deleted SFTP:%s", remote_path)

    def close(self) -> None:
        if self._sftp:
            self._sftp.close()
            self._sftp = None
        if self._client:
            self._client.close()
            self._client = None

    def _ensure_remote_dirs(self, remote_dir: str) -> None:
        parts = PurePosixPath(remote_dir).parts
        for i in range(1, len(parts) + 1):
            path = str(PurePosixPath(*parts[:i]))
            try:
                self._sftp.stat(path)
            except FileNotFoundError:
                self._sftp.mkdir(path)
