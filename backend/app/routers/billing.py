"""Dodo Payments billing endpoints: checkout, webhook, and subscription status.

The webhook endpoint is intentionally public (no `get_current_user` dependency)
since Dodo Payments — not an authenticated end user — calls it. Authenticity is
established solely via `dodo_service.verify_webhook_signature`; client-reported
payment status is never trusted for crediting an account.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.billing import CheckoutRequest, CheckoutResponse, SubscriptionResponse
from app.services import billing_service, dodo_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/billing", tags=["billing"])

# Header name assumed for the Dodo webhook signature. See dodo_service module
# docstring for the exact HMAC scheme assumed — correct this once Dodo's real
# webhook documentation is consulted.
DODO_SIGNATURE_HEADER = "x-dodo-signature"


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    payload: CheckoutRequest,
    user: User = Depends(get_current_user),
) -> CheckoutResponse:
    """Start a Dodo Payments checkout session for a credit pack."""

    try:
        checkout_url = await dodo_service.create_checkout_session(user_id=user.id, pack=payload.pack)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return CheckoutResponse(checkout_url=checkout_url)


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def dodo_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, bool]:
    """Receive and process a Dodo Payments webhook delivery.

    No auth dependency: authenticity is verified via the HMAC signature
    header instead of a bearer token. Returns 401 (without processing the
    event) if the signature is missing or invalid.
    """

    raw_body = await request.body()
    signature = request.headers.get(DODO_SIGNATURE_HEADER)

    if not dodo_service.verify_webhook_signature(raw_body, signature, settings.DODO_WEBHOOK_SECRET):
        logger.warning("Rejected Dodo webhook with invalid or missing signature")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")

    try:
        event = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed JSON body") from exc

    billing_service.handle_webhook_event(db, event)
    return {"received": True}


@router.get("/subscription", response_model=SubscriptionResponse)
async def read_subscription(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionResponse:
    """Return the current user's subscription/credit-pack state.

    Creates a default free-tier subscription row on first access.
    """

    subscription = billing_service.get_or_create_subscription(db, user_id=user.id)
    return SubscriptionResponse.model_validate(subscription)
