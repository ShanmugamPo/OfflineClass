"""Unit tests for app.services.dodo_service.

No real network calls: `httpx.AsyncClient` is mocked for the checkout path.
"""

import hashlib
import hmac
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import dodo_service


def test_verify_webhook_signature_accepts_valid_signature():
    body = b'{"type": "payment.succeeded"}'
    secret = "shh"
    signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    assert dodo_service.verify_webhook_signature(body, signature, secret) is True


def test_verify_webhook_signature_rejects_wrong_signature():
    body = b'{"type": "payment.succeeded"}'
    assert dodo_service.verify_webhook_signature(body, "deadbeef", "shh") is False


def test_verify_webhook_signature_rejects_missing_signature():
    assert dodo_service.verify_webhook_signature(b"{}", None, "shh") is False


def test_verify_webhook_signature_rejects_missing_secret():
    body = b"{}"
    signature = hmac.new(b"shh", body, hashlib.sha256).hexdigest()
    assert dodo_service.verify_webhook_signature(body, signature, "") is False


def test_verify_webhook_signature_tampered_body_fails():
    secret = "shh"
    signature = hmac.new(secret.encode("utf-8"), b"original", hashlib.sha256).hexdigest()
    assert dodo_service.verify_webhook_signature(b"tampered", signature, secret) is False


@pytest.mark.asyncio
async def test_create_checkout_session_returns_url():
    fake_response = MagicMock()
    fake_response.raise_for_status = MagicMock()
    fake_response.json = MagicMock(return_value={"checkout_url": "https://pay.example.com/abc"})

    fake_client = MagicMock()
    fake_client.post = AsyncMock(return_value=fake_response)
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.dodo_service.httpx.AsyncClient", return_value=fake_client):
        url = await dodo_service.create_checkout_session(user_id=1, pack="starter_60min")

    assert url == "https://pay.example.com/abc"


@pytest.mark.asyncio
async def test_create_checkout_session_rejects_unknown_pack():
    with pytest.raises(ValueError):
        await dodo_service.create_checkout_session(user_id=1, pack="does-not-exist")


@pytest.mark.asyncio
async def test_create_checkout_session_raises_when_url_missing():
    fake_response = MagicMock()
    fake_response.raise_for_status = MagicMock()
    fake_response.json = MagicMock(return_value={})

    fake_client = MagicMock()
    fake_client.post = AsyncMock(return_value=fake_response)
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.dodo_service.httpx.AsyncClient", return_value=fake_client):
        with pytest.raises(ValueError):
            await dodo_service.create_checkout_session(user_id=1, pack="starter_60min")
