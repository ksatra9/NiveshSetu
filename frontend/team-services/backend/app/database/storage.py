"""Private Supabase Storage service for voice recordings, generated audio, and reports.

Enforces:
- Private buckets only: voice-recordings, generated-audio, financial-reports
- Strict path convention: {user_id}/{conversation_id}/{file_id}
- MIME type and file size validation (max 10 MiB)
- User ownership verification and short-lived signed URLs
"""

import re
import uuid
from typing import Any
from app.core.exceptions import InvalidInputError, ResourceNotFoundError
from app.database.supabase_client import ForbiddenAccessError, get_supabase_gateway

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MiB

ALLOWED_BUCKET_MIMES: dict[str, set[str]] = {
    "voice-recordings": {"audio/wav", "audio/mpeg", "audio/webm", "audio/ogg", "audio/mp4", "audio/aac"},
    "generated-audio": {"audio/wav", "audio/mpeg", "audio/ogg"},
    "financial-reports": {"application/pdf", "application/json", "text/csv"},
}

_SAFE_SEGMENT = re.compile(r"^[a-zA-Z0-9._-]+$")


class StorageService:
    """Manages private user-scoped objects without storing raw audio in PostgreSQL."""

    def __init__(self) -> None:
        self.gateway = get_supabase_gateway()

    def build_object_path(self, user_id: str, conversation_id: str, filename: str) -> str:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
        file_id = f"{uuid.uuid4().hex}.{ext}"
        for seg in (user_id, conversation_id, file_id):
            if not _SAFE_SEGMENT.match(seg):
                raise InvalidInputError(f"Unsafe storage path segment: {seg!r}")
        return f"{user_id}/{conversation_id}/{file_id}"

    def _assert_bucket_and_ownership(self, bucket: str, path: str, actor_id: str) -> None:
        if bucket not in ALLOWED_BUCKET_MIMES:
            raise InvalidInputError(f"Bucket '{bucket}' is not an allowed private bucket.")
        parts = path.split("/")
        if len(parts) < 3 or parts[0] != actor_id:
            raise ForbiddenAccessError("Storage access denied: object path does not belong to user.")

    def upload_bytes(
        self,
        *,
        bucket: str,
        user_id: str,
        conversation_id: str,
        filename: str,
        content_type: str,
        data: bytes,
    ) -> dict[str, Any]:
        if bucket not in ALLOWED_BUCKET_MIMES:
            raise InvalidInputError(f"Bucket '{bucket}' is not allowed.")
        if content_type not in ALLOWED_BUCKET_MIMES[bucket]:
            raise InvalidInputError(f"MIME type '{content_type}' is not allowed in '{bucket}'.")
        if len(data) == 0 or len(data) > MAX_FILE_BYTES:
            raise InvalidInputError(f"File size must be between 1 byte and {MAX_FILE_BYTES} bytes.")

        path = self.build_object_path(user_id, conversation_id, filename)
        if self.gateway.is_live:
            self.gateway.raw_client.storage.from_(bucket).upload(
                path=path,
                file=data,
                file_options={"content-type": content_type, "upsert": "false"},
            )
            return {"bucket": bucket, "path": path, "size_bytes": len(data), "content_type": content_type}

        self.gateway.memory_store.storage_buckets[bucket][path] = {
            "owner_id": user_id,
            "content_type": content_type,
            "data": data,
            "size_bytes": len(data),
        }
        return {"bucket": bucket, "path": path, "size_bytes": len(data), "content_type": content_type}

    def create_signed_url(self, *, bucket: str, path: str, actor_id: str, expires_in: int = 300) -> str:
        self._assert_bucket_and_ownership(bucket, path, actor_id)
        if self.gateway.is_live:
            res = self.gateway.raw_client.storage.from_(bucket).create_signed_url(path, expires_in)
            return res.get("signedURL", "")

        obj = self.gateway.memory_store.storage_buckets.get(bucket, {}).get(path)
        if obj is None:
            raise ResourceNotFoundError(f"Storage object '{path}' not found.")
        return f"https://local-storage.niveshsetu.invalid/{bucket}/{path}?expires_in={expires_in}"

    def delete_object(self, *, bucket: str, path: str, actor_id: str) -> bool:
        self._assert_bucket_and_ownership(bucket, path, actor_id)
        if self.gateway.is_live:
            self.gateway.raw_client.storage.from_(bucket).remove([path])
            return True

        store = self.gateway.memory_store.storage_buckets.get(bucket, {})
        if path not in store:
            return False
        del store[path]
        return True
