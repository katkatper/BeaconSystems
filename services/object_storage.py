import hashlib
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError

from config.aws_config import get_s3_client
from config.settings import (
    OBJECT_STORAGE_BACKEND,
    OBJECT_STORAGE_BUCKET,
    OBJECT_STORAGE_EXPECTED_OWNER,
    OBJECT_STORAGE_KMS_KEY_ID,
    OBJECT_STORAGE_LOCAL_ROOT,
    OBJECT_STORAGE_PREFIX,
    OBJECT_STORAGE_SIGNED_URL_TTL_SECONDS,
)

_SAFE_SEGMENT = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class StoredObject:
    key: str
    sha256: str
    size_bytes: int


def fingerprint_stream(stream: BinaryIO) -> tuple[str, int]:
    """Hash a seekable upload without changing its caller-visible position."""
    position = stream.tell()
    stream.seek(0)
    digest = hashlib.sha256()
    size_bytes = 0
    while chunk := stream.read(1024 * 1024):
        digest.update(chunk)
        size_bytes += len(chunk)
    stream.seek(position)
    return digest.hexdigest(), size_bytes


class ObjectStorage:
    """Tenant-scoped storage with a local development and S3 production backend."""

    def __init__(self):
        self.backend = OBJECT_STORAGE_BACKEND
        self.local_root = Path(OBJECT_STORAGE_LOCAL_ROOT).resolve()
        self.bucket = OBJECT_STORAGE_BUCKET
        self.prefix = OBJECT_STORAGE_PREFIX
        self.kms_key_id = OBJECT_STORAGE_KMS_KEY_ID
        self.expected_owner = OBJECT_STORAGE_EXPECTED_OWNER
        self._s3 = get_s3_client() if self.backend == "s3" else None

    @staticmethod
    def _segment(value: str | int) -> str:
        cleaned = _SAFE_SEGMENT.sub("-", str(value)).strip(".-")
        if not cleaned:
            raise ValueError("Storage key segment cannot be empty")
        return cleaned

    def create_key(self, agency_id: int, category: str, file_name: str) -> str:
        safe_name = Path(file_name).name
        extension = Path(safe_name).suffix.lower()
        parts = [
            self.prefix,
            f"agency-{self._segment(agency_id)}",
            self._segment(category),
            f"{uuid4().hex}{extension}",
        ]
        return "/".join(part for part in parts if part)

    @property
    def is_encrypted(self) -> bool:
        return self.backend == "s3" and bool(self.kms_key_id)

    @property
    def encryption_key_id(self) -> str | None:
        return self.kms_key_id if self.is_encrypted else None

    def validate_production_access(self) -> None:
        if self.backend != "s3" or self._s3 is None:
            raise RuntimeError("Production object storage is not configured for S3")
        params = {"Bucket": self.bucket}
        if self.expected_owner:
            params["ExpectedBucketOwner"] = self.expected_owner
        try:
            self._s3.head_bucket(**params)
            public_access = self._s3.get_public_access_block(**params)[
                "PublicAccessBlockConfiguration"
            ]
            required_public_blocks = (
                "BlockPublicAcls",
                "IgnorePublicAcls",
                "BlockPublicPolicy",
                "RestrictPublicBuckets",
            )
            if not all(public_access.get(name) is True for name in required_public_blocks):
                raise RuntimeError(
                    "Production evidence bucket must block every form of public access"
                )

            versioning = self._s3.get_bucket_versioning(**params)
            if versioning.get("Status") != "Enabled":
                raise RuntimeError(
                    "Production evidence bucket versioning must be enabled"
                )

            encryption = self._s3.get_bucket_encryption(**params)
            rules = encryption.get("ServerSideEncryptionConfiguration", {}).get(
                "Rules", []
            )
            defaults = [
                rule.get("ApplyServerSideEncryptionByDefault", {}) for rule in rules
            ]
            if not any(
                item.get("SSEAlgorithm") == "aws:kms"
                and item.get("KMSMasterKeyID") == self.kms_key_id
                for item in defaults
            ):
                raise RuntimeError(
                    "Production evidence bucket default encryption must use the configured KMS key"
                )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(
                "Production evidence bucket is unavailable or owned by another account"
            ) from exc

    def put(self, stream: BinaryIO, key: str, content_type: str | None = None) -> StoredObject:
        digest = hashlib.sha256()
        size_bytes = 0

        if self.backend == "s3":
            from tempfile import SpooledTemporaryFile

            with SpooledTemporaryFile(max_size=8 * 1024 * 1024) as buffered:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    size_bytes += len(chunk)
                    buffered.write(chunk)
                buffered.seek(0)
                extra = {
                    "Body": buffered,
                    "Bucket": self.bucket,
                    "Key": key,
                    "ServerSideEncryption": "aws:kms",
                    "SSEKMSKeyId": self.kms_key_id,
                    "IfNoneMatch": "*",
                    "Metadata": {"sha256": digest.hexdigest()},
                }
                if self.expected_owner:
                    extra["ExpectedBucketOwner"] = self.expected_owner
                if content_type:
                    extra["ContentType"] = content_type
                try:
                    self._s3.put_object(**extra)
                except ClientError as exc:
                    if exc.response.get("Error", {}).get("Code") in {"PreconditionFailed", "412"}:
                        raise FileExistsError(f"Object already exists: {key}") from exc
                    raise
        elif self.backend == "local":
            target = self.local_path(key)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    size_bytes += len(chunk)
                    output.write(chunk)
        else:
            raise RuntimeError(f"Unsupported object storage backend: {self.backend}")

        return StoredObject(
            key=key,
            sha256=digest.hexdigest(),
            size_bytes=size_bytes,
        )

    def read_verified(self, key: str, expected_sha256: str, limit: int) -> bytes:
        """Read a bounded object and verify its actual bytes before serving it."""
        if self.backend == "s3":
            params = {"Bucket": self.bucket, "Key": key}
            if self.expected_owner:
                params["ExpectedBucketOwner"] = self.expected_owner
            body = self._s3.get_object(**params)["Body"]
        elif self.backend == "local":
            body = self.local_path(key).open("rb")
        else:
            raise RuntimeError("Unsupported evidence storage backend")
        try:
            content = body.read(limit + 1)
        finally:
            body.close()
        if len(content) > limit or hashlib.sha256(content).hexdigest() != expected_sha256.lower():
            raise ValueError("Evidence bytes failed verification or exceeded delivery limit")
        return content

    def verify(self, key: str, expected_sha256: str) -> bool:
        """Verify immutable-object identity without exposing object contents."""
        if self.backend == "s3":
            params = {"Bucket": self.bucket, "Key": key}
            if self.expected_owner:
                params["ExpectedBucketOwner"] = self.expected_owner
            response = self._s3.head_object(**params)
            actual = response.get("Metadata", {}).get("sha256", "")
            return bool(actual) and actual.lower() == expected_sha256.lower()
        if self.backend == "local":
            path = self.local_path(key)
            if not path.is_file():
                return False
            with path.open("rb") as stream:
                actual, _ = fingerprint_stream(stream)
            return actual.lower() == expected_sha256.lower()
        raise RuntimeError(f"Unsupported object storage backend: {self.backend}")

    def archive(self, key: str, sha256: str) -> None:
        """Transition an immutable S3 object to the lowest-cost archival tier."""
        if self.backend == "local":
            return
        params = {
            "Bucket": self.bucket,
            "Key": key,
            "CopySource": {"Bucket": self.bucket, "Key": key},
            "StorageClass": "DEEP_ARCHIVE",
            "MetadataDirective": "REPLACE",
            "Metadata": {"sha256": sha256},
            "ServerSideEncryption": "aws:kms",
            "SSEKMSKeyId": self.kms_key_id,
        }
        if self.expected_owner:
            params["ExpectedBucketOwner"] = self.expected_owner
            params["ExpectedSourceBucketOwner"] = self.expected_owner
        self._s3.copy_object(**params)

    def request_restore(self, key: str, days: int = 7) -> None:
        if self.backend == "local":
            return
        params = {
            "Bucket": self.bucket,
            "Key": key,
            "RestoreRequest": {
                "Days": days,
                "GlacierJobParameters": {"Tier": "Standard"},
            },
        }
        if self.expected_owner:
            params["ExpectedBucketOwner"] = self.expected_owner
        self._s3.restore_object(**params)

    def restore_ready(self, key: str) -> bool:
        if self.backend == "local":
            return True
        params = {"Bucket": self.bucket, "Key": key}
        if self.expected_owner:
            params["ExpectedBucketOwner"] = self.expected_owner
        restore = self._s3.head_object(**params).get("Restore", "")
        return 'ongoing-request="false"' in restore

    def local_path(self, key: str) -> Path:
        target = (self.local_root / key).resolve()
        if self.local_root != target and self.local_root not in target.parents:
            raise ValueError("Storage key escapes the configured local root")
        return target

    def signed_url(self, key: str, download_name: str | None = None) -> str:
        if self.backend != "s3":
            raise RuntimeError("Signed URLs are available only for S3 storage")
        params = {"Bucket": self.bucket, "Key": key}
        if self.expected_owner:
            # Check ownership server-side. Signing this header into the URL
            # would require browsers to supply it on every download request.
            self._s3.head_bucket(
                Bucket=self.bucket, ExpectedBucketOwner=self.expected_owner
            )
        if download_name:
            content_type = mimetypes.guess_type(download_name)[0] or "application/octet-stream"
            params["ResponseContentType"] = content_type
            params["ResponseContentDisposition"] = f'inline; filename="{Path(download_name).name}"'
        return self._s3.generate_presigned_url(
            "get_object",
            Params=params,
            ExpiresIn=OBJECT_STORAGE_SIGNED_URL_TTL_SECONDS,
        )


object_storage = ObjectStorage()
