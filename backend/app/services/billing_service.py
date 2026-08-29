"""Business logic for credit-pack billing via Dodo Payments.

The webhook is the single source of truth for any credit or subscription
status mutation — client-reported checkout results are never trusted.
"""

import logging

from sqlalchemy.orm import Session

from app.models import Subscription, SubscriptionStatus

logger = logging.getLogger(__name__)

#: Free-tier defaults used when a user has never purchased a pack.
FREE_PLAN_NAME = "free"
FREE_PLAN_CREDITS = 0

#: Credit amount (in processing minutes) granted per pack identifier.
#: Keep in sync with app.services.dodo_service.PACK_PRODUCT_IDS.
PACK_CREDITS: dict[str, int] = {
    "starter_60min": 60,
    "pro_300min": 300,
    "studio_1000min": 1000,
}


def get_or_create_subscription(db: Session, user_id: int) -> Subscription:
    """Fetch the user's subscription row, creating a default free-tier one if absent."""

    subscription = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if subscription is not None:
        return subscription

    subscription = Subscription(
        user_id=user_id,
        plan=FREE_PLAN_NAME,
        status=SubscriptionStatus.active,
        credits_remaining=FREE_PLAN_CREDITS,
        renews_at=None,
    )
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    logger.info("Created default free-tier subscription for user_id=%s", user_id)
    return subscription


def add_credits(db: Session, user_id: int, amount: int, plan: str | None = None) -> Subscription:
    """Add processing-minute credits to a user's subscription.

    Also (re)activates the subscription and updates the plan label when a
    successful purchase names one. Called only from verified webhook events.
    """

    if amount < 0:
        raise ValueError("amount must be non-negative")

    subscription = get_or_create_subscription(db, user_id)
    subscription.credits_remaining += amount
    subscription.status = SubscriptionStatus.active
    if plan:
        subscription.plan = plan

    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    logger.info(
        "Added %s credits to user_id=%s (new balance=%s)",
        amount,
        user_id,
        subscription.credits_remaining,
    )
    return subscription


def set_subscription_status(db: Session, user_id: int, status: SubscriptionStatus) -> Subscription:
    """Set the lifecycle status of a user's subscription (e.g. canceled, past_due)."""

    subscription = get_or_create_subscription(db, user_id)
    subscription.status = status
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    logger.info("Set subscription status=%s for user_id=%s", status.value, user_id)
    return subscription


def _extract_user_id(event_data: dict) -> int | None:
    """Best-effort extraction of the internal user id from a Dodo event payload.

    Dodo is expected to echo back the ``metadata`` set at checkout creation
    time (see dodo_service.create_checkout_session). Adjust this once the
    real payload shape is confirmed.
    """

    metadata = event_data.get("metadata") or {}
    raw_user_id = metadata.get("user_id") or event_data.get("user_id")
    if raw_user_id is None:
        return None
    try:
        return int(raw_user_id)
    except (TypeError, ValueError):
        return None


def handle_webhook_event(db: Session, event: dict) -> None:
    """Dispatch a verified Dodo webhook event to the appropriate handler.

    Unknown event types are logged and ignored rather than raising, so that
    Dodo does not retry indefinitely for events we intentionally don't act on.
    """

    event_type = event.get("type")
    data = event.get("data") or {}

    if event_type == "payment.succeeded":
        user_id = _extract_user_id(data)
        if user_id is None:
            logger.error("payment.succeeded webhook missing resolvable user_id: %s", event)
            return

        pack = (data.get("metadata") or {}).get("pack")
        amount = data.get("credits") or PACK_CREDITS.get(pack, 0)
        if amount <= 0:
            logger.error("payment.succeeded webhook could not resolve credit amount: %s", event)
            return

        add_credits(db, user_id=user_id, amount=amount, plan=pack)

    elif event_type == "subscription.canceled":
        user_id = _extract_user_id(data)
        if user_id is None:
            logger.error("subscription.canceled webhook missing resolvable user_id: %s", event)
            return

        set_subscription_status(db, user_id=user_id, status=SubscriptionStatus.canceled)

    elif event_type == "payment.failed":
        user_id = _extract_user_id(data)
        if user_id is None:
            logger.error("payment.failed webhook missing resolvable user_id: %s", event)
            return

        set_subscription_status(db, user_id=user_id, status=SubscriptionStatus.past_due)

    else:
        logger.info("Ignoring unhandled Dodo webhook event type=%s", event_type)
