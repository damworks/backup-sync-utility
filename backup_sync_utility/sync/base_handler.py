from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class BaseSyncHandler(ABC):
    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def upload(self, local_path: Path, remote_path: str) -> None: ...

    @abstractmethod
    def list_files(self, remote_dir: str) -> list[str]: ...

    @abstractmethod
    def delete(self, remote_path: str) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    def __enter__(self) -> BaseSyncHandler:
        self.connect()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
