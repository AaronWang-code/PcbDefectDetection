from io import BytesIO
from pathlib import Path
from uuid import uuid4

from minio import Minio

from app.config.settings import settings


class ObjectStore:
    def __init__(self):
        self.client = None
        if not settings.storage_is_local:
            self.client = Minio(
                settings.minio_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                secure=False,
            )
            self.public_client = Minio(
                settings.minio_public_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                secure=False,
                region="us-east-1",
            )
        else:
            self.public_client = None

    def ensure_bucket(self):
        if settings.storage_is_local:
            settings.local_storage_path.mkdir(parents=True, exist_ok=True)
            return
        if not self.client.bucket_exists(settings.minio_bucket):
            self.client.make_bucket(settings.minio_bucket)

    def put(self, prefix: str, content: bytes, content_type: str, suffix: str) -> str:
        key = f"{prefix}/{uuid4().hex}{suffix}"
        if settings.storage_is_local:
            path = self._local_path(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            return key
        self.client.put_object(
            settings.minio_bucket,
            key,
            BytesIO(content),
            len(content),
            content_type=content_type,
        )
        return key

    def get(self, key: str) -> bytes:
        if settings.storage_is_local:
            return self._local_path(key).read_bytes()
        response = self.client.get_object(settings.minio_bucket, key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def signed_url(self, key: str | None) -> str | None:
        if not key:
            return None
        if settings.storage_is_local:
            return f"/api/v1/assets/{key}"
        from datetime import timedelta

        return self.public_client.presigned_get_object(
            settings.minio_bucket,
            key,
            expires=timedelta(hours=1),
        )

    def _local_path(self, key: str) -> Path:
        path = (settings.local_storage_path / key).resolve()
        if not path.is_relative_to(settings.local_storage_path):
            raise ValueError("Invalid object key")
        return path


store = ObjectStore()
