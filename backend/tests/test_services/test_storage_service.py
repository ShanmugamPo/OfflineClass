"""Unit tests for app.services.storage_service.

`boto3.client` is always mocked - this suite never talks to a real S3-
compatible endpoint.
"""

from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from app.services import storage_service
from app.services.storage_service import StorageError


@pytest.fixture(autouse=True)
def _reset_cached_client():
    storage_service._client = None
    storage_service._public_client = None
    yield
    storage_service._client = None
    storage_service._public_client = None


def _client_error(operation: str) -> ClientError:
    return ClientError({"Error": {"Code": "500", "Message": "boom"}}, operation)


def test_get_client_is_cached(monkeypatch):
    fake_client = MagicMock()
    with patch("app.services.storage_service.boto3.client", return_value=fake_client) as mock_boto:
        first = storage_service.get_client()
        second = storage_service.get_client()

    assert first is second
    mock_boto.assert_called_once()


def test_upload_file_success():
    fake_client = MagicMock()
    with patch.object(storage_service, "get_client", return_value=fake_client):
        key = storage_service.upload_file("/tmp/video.mp4", "videos/1/source.mp4")

    assert key == "videos/1/source.mp4"
    fake_client.upload_file.assert_called_once_with(
        "/tmp/video.mp4", storage_service.settings.S3_BUCKET_NAME, "videos/1/source.mp4"
    )


def test_upload_file_raises_storage_error_on_failure():
    fake_client = MagicMock()
    fake_client.upload_file.side_effect = _client_error("PutObject")
    with patch.object(storage_service, "get_client", return_value=fake_client):
        with pytest.raises(StorageError):
            storage_service.upload_file("/tmp/video.mp4", "videos/1/source.mp4")


def test_generate_presigned_url_success():
    fake_client = MagicMock()
    fake_client.generate_presigned_url.return_value = "https://s3.example.com/signed"
    with patch.object(storage_service, "get_public_client", return_value=fake_client):
        url = storage_service.generate_presigned_url("renders/1/1.mp4")

    assert url == "https://s3.example.com/signed"


def test_generate_presigned_url_raises_storage_error_on_failure():
    fake_client = MagicMock()
    fake_client.generate_presigned_url.side_effect = _client_error("GetObject")
    with patch.object(storage_service, "get_public_client", return_value=fake_client):
        with pytest.raises(StorageError):
            storage_service.generate_presigned_url("renders/1/1.mp4")


def test_get_public_client_falls_back_to_internal_endpoint(monkeypatch):
    monkeypatch.setattr(storage_service.settings, "S3_PUBLIC_ENDPOINT_URL", "")
    monkeypatch.setattr(storage_service.settings, "S3_ENDPOINT_URL", "http://minio:9000")
    fake_client = MagicMock()
    with patch("app.services.storage_service.boto3.client", return_value=fake_client) as mock_boto:
        storage_service.get_public_client()

    assert mock_boto.call_args.kwargs["endpoint_url"] == "http://minio:9000"


def test_get_public_client_uses_public_endpoint_when_set(monkeypatch):
    monkeypatch.setattr(storage_service.settings, "S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setattr(
        storage_service.settings, "S3_PUBLIC_ENDPOINT_URL", "https://storage.example.com"
    )
    fake_client = MagicMock()
    with patch("app.services.storage_service.boto3.client", return_value=fake_client) as mock_boto:
        storage_service.get_public_client()

    assert mock_boto.call_args.kwargs["endpoint_url"] == "https://storage.example.com"


def test_download_file_success():
    fake_client = MagicMock()
    with patch.object(storage_service, "get_client", return_value=fake_client):
        result = storage_service.download_file("videos/1/source.mp4", "/tmp/local.mp4")

    assert result == "/tmp/local.mp4"
    fake_client.download_file.assert_called_once()


def test_download_file_raises_storage_error_on_failure():
    fake_client = MagicMock()
    fake_client.download_file.side_effect = _client_error("GetObject")
    with patch.object(storage_service, "get_client", return_value=fake_client):
        with pytest.raises(StorageError):
            storage_service.download_file("videos/1/source.mp4", "/tmp/local.mp4")


def test_delete_file_success():
    fake_client = MagicMock()
    with patch.object(storage_service, "get_client", return_value=fake_client):
        storage_service.delete_file("videos/1/source.mp4")

    fake_client.delete_object.assert_called_once_with(
        Bucket=storage_service.settings.S3_BUCKET_NAME, Key="videos/1/source.mp4"
    )


def test_delete_file_raises_storage_error_on_failure():
    fake_client = MagicMock()
    fake_client.delete_object.side_effect = _client_error("DeleteObject")
    with patch.object(storage_service, "get_client", return_value=fake_client):
        with pytest.raises(StorageError):
            storage_service.delete_file("videos/1/source.mp4")
