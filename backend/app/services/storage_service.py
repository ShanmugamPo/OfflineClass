"""Thin wrapper around boto3's S3 client for object storage.

Configuration is sourced from `app.config.settings` (S3_* env vars). Works
against any S3-compatible endpoint (AWS S3, MinIO, R2, etc.) via
S3_ENDPOINT_URL.
"""

from __future__ import annotations

import logging
from typing import Any

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.exceptions import AppException

logger = logging.getLogger(__name__)

_client: Any = None
_public_client: Any = None


class StorageError(AppException):
    """Raised when an object storage operation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, "STORAGE_ERROR", 502)


def _build_client(endpoint_url: str) -> Any:
    kwargs: dict[str, Any] = {
        "config": BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": "path" if settings.S3_USE_PATH_STYLE else "auto"},
        ),
    }
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    if settings.S3_ACCESS_KEY_ID:
        kwargs["aws_access_key_id"] = settings.S3_ACCESS_KEY_ID
    if settings.S3_SECRET_ACCESS_KEY:
        kwargs["aws_secret_access_key"] = settings.S3_SECRET_ACCESS_KEY

    return boto3.client("s3", **kwargs)


def get_client() -> Any:
    """Return a lazily-initialized, module-cached boto3 S3 client for actual
    upload/download traffic (internal endpoint, e.g. http://minio:9000)."""

    global _client
    if _client is None:
        _client = _build_client(settings.S3_ENDPOINT_URL)
    return _client


def get_public_client() -> Any:
    """Return a boto3 S3 client configured for the publicly-reachable
    endpoint, used only to sign presigned URLs handed to a browser.

    Falls back to the same endpoint as get_client() when
    S3_PUBLIC_ENDPOINT_URL is unset (correct for a real S3/R2 provider
    where one endpoint is reachable from everywhere).
    """

    global _public_client
    if _public_client is None:
        endpoint = settings.S3_PUBLIC_ENDPOINT_URL or settings.S3_ENDPOINT_URL
        _public_client = _build_client(endpoint)
    return _public_client


def upload_file(local_path: str, key: str, bucket: str | None = None) -> str:
    """Upload a local file to S3 under `key`. Returns the object key.

    Raises StorageError on failure.
    """

    target_bucket = bucket or settings.S3_BUCKET_NAME
    client = get_client()

    try:
        client.upload_file(local_path, target_bucket, key)
    except (BotoCoreError, ClientError) as exc:
        logger.exception("Failed to upload %s to s3://%s/%s", local_path, target_bucket, key)
        raise StorageError(f"Failed to upload file to storage: {exc}") from exc

    logger.info("Uploaded %s -> s3://%s/%s", local_path, target_bucket, key)
    return key


def generate_presigned_url(
    key: str,
    bucket: str | None = None,
    expires_in: int = 3600,
) -> str:
    """Generate a presigned GET URL for an object. Raises StorageError on failure."""

    target_bucket = bucket or settings.S3_BUCKET_NAME
    client = get_public_client()

    try:
        url: str = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": target_bucket, "Key": key},
            ExpiresIn=expires_in,
        )
    except (BotoCoreError, ClientError) as exc:
        logger.exception("Failed to generate presigned URL for s3://%s/%s", target_bucket, key)
        raise StorageError(f"Failed to generate download URL: {exc}") from exc

    return url


def download_file(key: str, local_path: str, bucket: str | None = None) -> str:
    """Download an object from S3 to `local_path`. Returns the local path.

    Raises StorageError on failure.
    """

    target_bucket = bucket or settings.S3_BUCKET_NAME
    client = get_client()

    try:
        client.download_file(target_bucket, key, local_path)
    except (BotoCoreError, ClientError) as exc:
        logger.exception("Failed to download s3://%s/%s to %s", target_bucket, key, local_path)
        raise StorageError(f"Failed to download file from storage: {exc}") from exc

    return local_path


def delete_file(key: str, bucket: str | None = None) -> None:
    """Delete an object from S3. Raises StorageError on failure."""

    target_bucket = bucket or settings.S3_BUCKET_NAME
    client = get_client()

    try:
        client.delete_object(Bucket=target_bucket, Key=key)
    except (BotoCoreError, ClientError) as exc:
        logger.exception("Failed to delete s3://%s/%s", target_bucket, key)
        raise StorageError(f"Failed to delete file from storage: {exc}") from exc
