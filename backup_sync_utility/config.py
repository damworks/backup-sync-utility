from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    names: list[str]


@dataclass(frozen=True)
class BackupConfig:
    path: str
    compress: bool = True


@dataclass(frozen=True)
class FTPConfig:
    enabled: bool = False
    host: str = ""
    port: int = 21
    user: str = ""
    password: str = ""
    path: str = "/"


@dataclass(frozen=True)
class SFTPConfig:
    enabled: bool = False
    host: str = ""
    port: int = 22
    user: str = ""
    password: str = ""
    key_path: str = ""
    path: str = "/"
    accept_unknown_hosts: bool = False


@dataclass(frozen=True)
class GoogleDriveConfig:
    enabled: bool = False
    credentials_file: str = ""
    folder_id: str = ""


@dataclass(frozen=True)
class SyncConfig:
    ftp: FTPConfig = field(default_factory=FTPConfig)
    sftp: SFTPConfig = field(default_factory=SFTPConfig)
    google_drive: GoogleDriveConfig = field(default_factory=GoogleDriveConfig)


@dataclass(frozen=True)
class RotationTarget:
    enabled: bool = False
    keep_count: int = 7


@dataclass(frozen=True)
class RotationConfig:
    local: RotationTarget = field(default_factory=RotationTarget)
    ftp: RotationTarget = field(default_factory=RotationTarget)
    sftp: RotationTarget = field(default_factory=RotationTarget)
    google_drive: RotationTarget = field(default_factory=RotationTarget)


@dataclass(frozen=True)
class TelegramConfig:
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""


@dataclass(frozen=True)
class LoggingConfig:
    level: str = "INFO"
    file: str = "logs/backup.log"
    max_bytes: int = 10_485_760
    backup_count: int = 5


@dataclass(frozen=True)
class AppConfig:
    database: DatabaseConfig
    backup: BackupConfig
    sync: SyncConfig
    rotation: RotationConfig
    telegram: TelegramConfig
    logging: LoggingConfig
    dry_run: bool = False


def _resolve_placeholders(text: str) -> str:
    def _replace(match: re.Match) -> str:
        var = match.group(1)
        value = os.getenv(var, "")
        return value
    return re.sub(r"\$\{([^}]+)}", _replace, text)


def _build_dataclass(cls: type, data: dict) -> object:
    if data is None:
        return cls()
    kwargs = {}
    for f in cls.__dataclass_fields__:
        if f not in data:
            continue
        field_type = cls.__dataclass_fields__[f].type
        value = data[f]
        if isinstance(value, dict):
            inner_cls = cls.__dataclass_fields__[f].type
            if isinstance(inner_cls, str):
                inner_cls = globals().get(inner_cls) or locals().get(inner_cls)
            kwargs[f] = _build_dataclass(inner_cls, value)
        else:
            kwargs[f] = value
    return cls(**kwargs)


def load_config(config_path: str, dry_run: bool = False, debug: bool = False) -> AppConfig:
    from dotenv import load_dotenv
    load_dotenv()

    path = Path(config_path)
    if not path.is_file():
        print(f"Configuration file not found: {config_path}", file=sys.stderr)
        raise SystemExit(2)

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Cannot read configuration file: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    resolved = _resolve_placeholders(raw)

    try:
        data = yaml.safe_load(resolved)
    except yaml.YAMLError as exc:
        print(f"Invalid YAML in configuration file: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    if not isinstance(data, dict):
        print("Configuration file must contain a YAML mapping", file=sys.stderr)
        raise SystemExit(2)

    try:
        db_data = data.get("database", {})
        config = AppConfig(
            database=DatabaseConfig(
                host=db_data["host"],
                port=int(db_data.get("port", 3306)),
                user=db_data["user"],
                password=db_data["password"],
                names=db_data["names"],
            ),
            backup=_build_dataclass(BackupConfig, data.get("backup", {})),
            sync=SyncConfig(
                ftp=_build_dataclass(FTPConfig, data.get("sync", {}).get("ftp")),
                sftp=_build_dataclass(SFTPConfig, data.get("sync", {}).get("sftp")),
                google_drive=_build_dataclass(
                    GoogleDriveConfig, data.get("sync", {}).get("google_drive"),
                ),
            ),
            rotation=RotationConfig(
                local=_build_dataclass(
                    RotationTarget, data.get("rotation", {}).get("local"),
                ),
                ftp=_build_dataclass(
                    RotationTarget, data.get("rotation", {}).get("ftp"),
                ),
                sftp=_build_dataclass(
                    RotationTarget, data.get("rotation", {}).get("sftp"),
                ),
                google_drive=_build_dataclass(
                    RotationTarget, data.get("rotation", {}).get("google_drive"),
                ),
            ),
            telegram=_build_dataclass(TelegramConfig, data.get("telegram")),
            logging=_build_dataclass(LoggingConfig, data.get("logging")),
            dry_run=dry_run,
        )
    except (KeyError, TypeError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    if debug:
        config = AppConfig(
            database=config.database,
            backup=config.backup,
            sync=config.sync,
            rotation=config.rotation,
            telegram=config.telegram,
            logging=LoggingConfig(
                level="DEBUG",
                file=config.logging.file,
                max_bytes=config.logging.max_bytes,
                backup_count=config.logging.backup_count,
            ),
            dry_run=config.dry_run,
        )

    return config
