"""Thin HTTP client for Dodo Payments.

Handles creating a hosted checkout session for a credit pack, and verifying
the authenticity of inbound webhook deliveries.

IMPORTANT — webhook signature scheme assumed (verify against real Dodo docs
before going live):
    - Header name: ``X-Dodo-Signature``
    - Construction: ``hex(hmac_sha256(secret=DODO_WEBHOOK_SECRET, message=raw_request_body))``
      i.e. a hex-encoded HMAC-SHA256 digest of the exact raw (undecoded) request
      body bytes, using the webhook secret as the HMAC key. No timestamp
      component, prefix, or delimiter is assumed. This is a common pattern
      (similar to Stripe/GitHub-style signing) but is a placeholder until
      Dodo's actual webhook documentation is consulted — update
      ``verify_webhook_signature`` and the header name read in
      ``routers/billing.py`` if Dodo uses a different scheme (e.g. a
      ``t=...,v1=...`` timestamped format).
"""

import hashlib
import hmac
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

DODO_API_BASE_URL = "https://api.dodopayments.com"

# Maps our internal pack identifiers to whatever Dodo needs to identify the
# product/price being purchased. Adjust once real product IDs are known.
PACK_PRODUCT_IDS: dict[str, str] = {
    "starter_60min": "starter_60min",
    "pro_300min": "pro_300min",
    "studio_1000min": "studio_1000min",
}


async def create_checkout_session(user_id: int, pack: str) -> str:
    """Create a hosted checkout session with Dodo Payments and return its URL.

    Raises ``httpx.HTTPStatusError`` if Dodo rejects the request, and
    ``ValueError`` if the pack identifier is unknown.
    """

    if pack not in PACK_PRODUCT_IDS:
        raise ValueError(f"Unknown credit pack: {pack}")

    headers = {
        "Authorization": f"Bearer {settings.DODO_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "product_id": PACK_PRODUCT_IDS[pack],
        "metadata": {"user_id": str(user_id), "pack": pack},
    }

    async with httpx.AsyncClient(base_url=DODO_API_BASE_URL, timeout=15.0) as client:
        response = await client.post("/checkouts", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    checkout_url = data.get("checkout_url") or data.get("url")
    if not checkout_url:
        logger.error("Dodo checkout response missing checkout_url: %s", data)
        raise ValueError("Dodo Payments did not return a checkout URL")

    return checkout_url


def verify_webhook_signature(payload_bytes: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify a Dodo webhook delivery using constant-time HMAC-SHA256 comparison.

    Assumes ``signature_header`` is a hex-encoded HMAC-SHA256 digest of the raw
    request body, keyed with ``secret``. See module docstring for the exact
    scheme assumed. Returns False (never raises) on any malformed input.
    """

    if not signature_header or not secret:
        return False

    expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    try:
        return hmac.compare_digest(expected, signature_header.strip())
    except (TypeError, ValueError):
        return False
