"""Tests for /api/v1/billing: checkout, webhook, and subscription status.

`dodo_service` (real HTTP calls to Dodo Payments) and `billing_service`'s
webhook handling are mocked where the point of the test is the router's own
behavior (auth, signature verification, dispatch) rather than the service
logic itself, which is covered separately.
"""

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

from app.models import Subscription, SubscriptionStatus

API = "/api/v1/billing"
WEBHOOK_SECRET = "test-dodo-webhook-secret"


def _sign(body: bytes, secret: str = WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_checkout_returns_url_from_dodo_service(client, auth_headers):
    with patch(
        "app.routers.billing.dodo_service.create_checkout_session",
        new_callable=AsyncMock,
        return_value="https://checkout.dodopayments.com/session/abc",
    ) as mock_checkout:
        response = client.post(
            f"{API}/checkout",
            headers=auth_headers,
            json={"pack": "starter_60min"},
        )

    assert response.status_code == 200
    assert response.json()["checkout_url"] == "https://checkout.dodopayments.com/session/abc"
    mock_checkout.assert_called_once()


def test_checkout_requires_authentication(client):
    response = client.post(f"{API}/checkout", json={"pack": "starter_60min"})
    assert response.status_code == 401


def test_checkout_rejects_unknown_pack(client, auth_headers):
    with patch(
        "app.routers.billing.dodo_service.create_checkout_session",
        new_callable=AsyncMock,
        side_effect=ValueError("Unknown credit pack: bogus"),
    ):
        response = client.post(f"{API}/checkout", headers=auth_headers, json={"pack": "bogus"})

    assert response.status_code == 400


def test_webhook_valid_signature_processes_event(client):
    event = {"type": "payment.succeeded", "data": {"metadata": {"user_id": "1", "pack": "starter_60min"}}}
    raw_body = json.dumps(event).encode("utf-8")
    signature = _sign(raw_body)

    with patch("app.routers.billing.billing_service.handle_webhook_event") as mock_handle:
        response = client.post(
            f"{API}/webhook",
            content=raw_body,
            headers={"content-type": "application/json", "x-dodo-signature": signature},
        )

    assert response.status_code == 200
    assert response.json() == {"received": True}
    mock_handle.assert_called_once()
    called_event = mock_handle.call_args.args[1]
    assert called_event == event


def test_webhook_invalid_signature_rejected_without_processing(client):
    event = {"type": "payment.succeeded", "data": {"metadata": {"user_id": "1"}}}
    raw_body = json.dumps(event).encode("utf-8")

    with patch("app.routers.billing.billing_service.handle_webhook_event") as mock_handle:
        response = client.post(
            f"{API}/webhook",
            content=raw_body,
            headers={"content-type": "application/json", "x-dodo-signature": "not-the-real-signature"},
        )

    assert response.status_code == 401
    mock_handle.assert_not_called()


def test_webhook_missing_signature_rejected_without_processing(client):
    event = {"type": "payment.succeeded", "data": {}}
    raw_body = json.dumps(event).encode("utf-8")

    with patch("app.routers.billing.billing_service.handle_webhook_event") as mock_handle:
        response = client.post(
            f"{API}/webhook",
            content=raw_body,
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 401
    mock_handle.assert_not_called()


def test_get_subscription_auto_creates_free_tier(client, auth_headers, test_user, db_session):
    response = client.get(f"{API}/subscription", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["plan"] == "free"
    assert body["status"] == "active"
    assert body["credits_remaining"] == 0

    stored = db_session.query(Subscription).filter(Subscription.user_id == test_user.id).first()
    assert stored is not None
    assert stored.status == SubscriptionStatus.active


def test_get_subscription_requires_authentication(client):
    response = client.get(f"{API}/subscription")
    assert response.status_code == 401
