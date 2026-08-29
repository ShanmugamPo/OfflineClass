"""Unit tests for app.services.billing_service (pure DB business logic)."""

import pytest

from app.models import Subscription, SubscriptionStatus
from app.services import billing_service


def test_get_or_create_subscription_creates_free_tier(db_session, test_user):
    subscription = billing_service.get_or_create_subscription(db_session, test_user.id)

    assert subscription.plan == billing_service.FREE_PLAN_NAME
    assert subscription.status == SubscriptionStatus.active
    assert subscription.credits_remaining == billing_service.FREE_PLAN_CREDITS


def test_get_or_create_subscription_returns_existing_row(db_session, test_user):
    first = billing_service.get_or_create_subscription(db_session, test_user.id)
    second = billing_service.get_or_create_subscription(db_session, test_user.id)
    assert first.id == second.id


def test_add_credits_increments_balance_and_sets_plan(db_session, test_user):
    subscription = billing_service.add_credits(
        db_session, user_id=test_user.id, amount=60, plan="starter_60min"
    )
    assert subscription.credits_remaining == 60
    assert subscription.plan == "starter_60min"
    assert subscription.status == SubscriptionStatus.active


def test_add_credits_accumulates_across_calls(db_session, test_user):
    billing_service.add_credits(db_session, user_id=test_user.id, amount=60)
    subscription = billing_service.add_credits(db_session, user_id=test_user.id, amount=40)
    assert subscription.credits_remaining == 100


def test_add_credits_rejects_negative_amount(db_session, test_user):
    with pytest.raises(ValueError):
        billing_service.add_credits(db_session, user_id=test_user.id, amount=-10)


def test_set_subscription_status_updates_status(db_session, test_user):
    subscription = billing_service.set_subscription_status(
        db_session, user_id=test_user.id, status=SubscriptionStatus.past_due
    )
    assert subscription.status == SubscriptionStatus.past_due


def test_extract_user_id_from_metadata():
    event_data = {"metadata": {"user_id": "42"}}
    assert billing_service._extract_user_id(event_data) == 42


def test_extract_user_id_from_top_level():
    event_data = {"user_id": "7"}
    assert billing_service._extract_user_id(event_data) == 7


def test_extract_user_id_missing_returns_none():
    assert billing_service._extract_user_id({}) is None


def test_extract_user_id_non_numeric_returns_none():
    assert billing_service._extract_user_id({"user_id": "not-a-number"}) is None


def test_handle_webhook_event_payment_succeeded_adds_credits(db_session, test_user):
    event = {
        "type": "payment.succeeded",
        "data": {"metadata": {"user_id": str(test_user.id), "pack": "starter_60min"}},
    }
    billing_service.handle_webhook_event(db_session, event)

    subscription = (
        db_session.query(Subscription).filter(Subscription.user_id == test_user.id).first()
    )
    assert subscription.credits_remaining == 60
    assert subscription.plan == "starter_60min"


def test_handle_webhook_event_payment_succeeded_uses_explicit_credits(db_session, test_user):
    event = {
        "type": "payment.succeeded",
        "data": {"metadata": {"user_id": str(test_user.id)}, "credits": 15},
    }
    billing_service.handle_webhook_event(db_session, event)

    subscription = (
        db_session.query(Subscription).filter(Subscription.user_id == test_user.id).first()
    )
    assert subscription.credits_remaining == 15


def test_handle_webhook_event_payment_succeeded_missing_user_id_is_noop(db_session):
    event = {"type": "payment.succeeded", "data": {}}
    billing_service.handle_webhook_event(db_session, event)
    assert db_session.query(Subscription).count() == 0


def test_handle_webhook_event_payment_succeeded_unresolvable_amount_is_noop(db_session, test_user):
    event = {
        "type": "payment.succeeded",
        "data": {"metadata": {"user_id": str(test_user.id), "pack": "unknown_pack"}},
    }
    billing_service.handle_webhook_event(db_session, event)
    assert db_session.query(Subscription).count() == 0


def test_handle_webhook_event_subscription_canceled(db_session, test_user):
    billing_service.get_or_create_subscription(db_session, test_user.id)
    event = {
        "type": "subscription.canceled",
        "data": {"metadata": {"user_id": str(test_user.id)}},
    }
    billing_service.handle_webhook_event(db_session, event)

    subscription = (
        db_session.query(Subscription).filter(Subscription.user_id == test_user.id).first()
    )
    assert subscription.status == SubscriptionStatus.canceled


def test_handle_webhook_event_subscription_canceled_missing_user_id_is_noop(db_session):
    event = {"type": "subscription.canceled", "data": {}}
    billing_service.handle_webhook_event(db_session, event)
    assert db_session.query(Subscription).count() == 0


def test_handle_webhook_event_payment_failed(db_session, test_user):
    billing_service.get_or_create_subscription(db_session, test_user.id)
    event = {
        "type": "payment.failed",
        "data": {"metadata": {"user_id": str(test_user.id)}},
    }
    billing_service.handle_webhook_event(db_session, event)

    subscription = (
        db_session.query(Subscription).filter(Subscription.user_id == test_user.id).first()
    )
    assert subscription.status == SubscriptionStatus.past_due


def test_handle_webhook_event_payment_failed_missing_user_id_is_noop(db_session):
    event = {"type": "payment.failed", "data": {}}
    billing_service.handle_webhook_event(db_session, event)
    assert db_session.query(Subscription).count() == 0


def test_handle_webhook_event_unknown_type_is_ignored(db_session):
    event = {"type": "something.unhandled", "data": {}}
    billing_service.handle_webhook_event(db_session, event)
    assert db_session.query(Subscription).count() == 0
