import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path

from app.config import settings


class StorageBackend(ABC):
    @abstractmethod
    async def save(self, path: str, data: bytes) -> str:
        """Save data to storage. Returns the storage path."""
        ...

    @abstractmethod
    async def load(self, path: str) -> bytes:
        """Load data from storage."""
        ...

    @abstractmethod
    async def delete(self, path: str) -> None:
        """Delete data from storage."""
        ...

    @abstractmethod
    async def exists(self, path: str) -> bool:
        """Check if path exists in storage."""
        ...


class LocalFileStorage(StorageBackend):
    def __init__(self, base_path: str | None = None):
        self.base_path = Path(base_path or settings.storage_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    async def save(self, path: str, data: bytes) -> str:
        full_path = self.base_path / path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(data)
        return str(full_path)

    async def load(self, path: str) -> bytes:
        full_path = self.base_path / path
        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        return full_path.read_bytes()

    async def delete(self, path: str) -> None:
        full_path = self.base_path / path
        if full_path.exists():
            full_path.unlink()

    async def exists(self, path: str) -> bool:
        return (self.base_path / path).exists()


class S3Storage(StorageBackend):
    """S3-compatible storage (AWS S3, MinIO, etc.)."""

    def __init__(self):
        import boto3

        session_kwargs = {}
        if settings.s3_endpoint_url:
            session_kwargs["endpoint_url"] = settings.s3_endpoint_url
        if settings.s3_access_key:
            session_kwargs["aws_access_key_id"] = settings.s3_access_key
            session_kwargs["aws_secret_access_key"] = settings.s3_secret_key

        self.client = boto3.client("s3", **session_kwargs)
        self.bucket = settings.s3_bucket

    async def save(self, path: str, data: bytes) -> str:
        self.client.put_object(Bucket=self.bucket, Key=path, Body=data)
        return f"s3://{self.bucket}/{path}"

    async def load(self, path: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=path)
        return response["Body"].read()

    async def delete(self, path: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=path)

    async def exists(self, path: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=path)
            return True
        except self.client.exceptions.ClientError:
            return False


def get_storage() -> StorageBackend:
    """Factory function to get the configured storage backend."""
    if settings.storage_backend == "s3":
        return S3Storage()
    return LocalFileStorage()
