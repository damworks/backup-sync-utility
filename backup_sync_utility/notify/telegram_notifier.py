from __future__ import annotations

import logging
from pathlib import Path

from backup_sync_utility.config import TelegramConfig

log = logging.getLogger("backup_sync_utility.notify")


class TelegramNotifier:
    def __init__(self, config: TelegramConfig, dry_run: bool = False) -> None:
        self._config = config
        self._dry_run = dry_run

    @property
    def enabled(self) -> bool:
        return self._config.enabled and bool(self._config.bot_token) and bool(self._config.chat_id)

    def send_success(self, dump_files: list[Path]) -> None:
        if not self.enabled:
            return
        prefix = "[DRY-RUN] " if self._dry_run else ""
        file_list = "\n".join(f"- {f.name}" for f in dump_files)
        message = (
            f"<b>{prefix}Backup completed successfully</b>\n\n"
            f"Files:\n<pre>{file_list}</pre>"
        )
        self._send(message)

    def send_failure(self, error: str) -> None:
        if not self.enabled:
            return
        prefix = "[DRY-RUN] " if self._dry_run else ""
        message = (
            f"<b>{prefix}Backup failed</b>\n\n"
            f"Error:\n<code>{error}</code>"
        )
        self._send(message)

    def send_partial(self, dump_files: list[Path], errors: list[str]) -> None:
        if not self.enabled:
            return
        prefix = "[DRY-RUN] " if self._dry_run else ""
        file_list = "\n".join(f"- {f.name}" for f in dump_files) if dump_files else "None"
        error_list = "\n".join(f"- {e}" for e in errors)
        message = (
            f"<b>{prefix}Backup completed with errors</b>\n\n"
            f"Files:\n<pre>{file_list}</pre>\n\n"
            f"Errors:\n<code>{error_list}</code>"
        )
        self._send(message)

    def _send(self, text: str) -> None:
        try:
            import requests
        except ImportError:
            log.warning("requests library not installed, skipping Telegram notification")
            return

        url = f"https://api.telegram.org/bot{self._config.bot_token}/sendMessage"
        payload = {
            "chat_id": self._config.chat_id,
            "text": text,
            "parse_mode": "HTML",
        }
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.ok:
                log.info("Telegram notification sent")
            else:
                log.warning("Telegram API returned %d: %s", resp.status_code, resp.text)
        except Exception as exc:
            log.warning("Failed to send Telegram notification: %s", exc)
