from __future__ import annotations

import logging
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from backup_sync_utility.config import GoogleDriveConfig
from backup_sync_utility.sync.base_handler import BaseSyncHandler

log = logging.getLogger("backup_sync_utility.sync")

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_MIME = "application/vnd.google-apps.folder"


class GoogleDriveHandler(BaseSyncHandler):
    def __init__(self, config: GoogleDriveConfig) -> None:
        self._config = config
        self._service = None

    def connect(self) -> None:
        credentials = service_account.Credentials.from_service_account_file(
            self._config.credentials_file, scopes=SCOPES,
        )
        self._service = build(
            "drive", "v3", credentials=credentials, cache_discovery=False,
        )
        log.info("Connected to Google Drive")

    def upload(self, local_path: Path, remote_path: str) -> None:
        subfolder_name = local_path.parent.name
        folder_id = self._get_or_create_folder(subfolder_name)
        media = MediaFileUpload(str(local_path), resumable=True)
        self._service.files().create(
            body={"name": local_path.name, "parents": [folder_id]},
            media_body=media,
            fields="id",
        ).execute()
        log.info("Uploaded %s to Google Drive/%s", local_path.name, subfolder_name)

    def list_files(self, remote_dir: str) -> list[str]:
        folder_id = self._find_folder(remote_dir)
        if not folder_id:
            return []
        results = self._service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="files(id, name)",
            orderBy="createdTime",
        ).execute()
        return [f["id"] for f in results.get("files", [])]

    def delete(self, file_id: str) -> None:
        self._service.files().delete(fileId=file_id).execute()
        log.info("Deleted Google Drive file %s", file_id)

    def close(self) -> None:
        self._service = None

    def get_folder_id_for_db(self, db_name: str) -> str | None:
        return self._find_folder(db_name)

    def _get_or_create_folder(self, name: str) -> str:
        folder_id = self._find_folder(name)
        if folder_id:
            return folder_id
        body = {
            "name": name,
            "mimeType": FOLDER_MIME,
            "parents": [self._config.folder_id],
        }
        folder = self._service.files().create(body=body, fields="id").execute()
        log.info("Created Google Drive folder '%s'", name)
        return folder["id"]

    def _find_folder(self, name: str) -> str | None:
        escaped_name = name.replace("'", "\\'")
        query = (
            f"'{self._config.folder_id}' in parents "
            f"and name='{escaped_name}' "
            f"and mimeType='{FOLDER_MIME}' "
            f"and trashed = false"
        )
        results = self._service.files().list(
            q=query, fields="files(id)", pageSize=1,
        ).execute()
        files = results.get("files", [])
        return files[0]["id"] if files else None
