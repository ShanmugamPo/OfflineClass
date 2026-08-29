"""Pydantic schemas for the Dodo Payments billing endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.subscription import SubscriptionStatus


class CheckoutRequest(BaseModel):
    """Payload for starting a Dodo Payments checkout session."""

    pack: str = Field(min_length=1, max_length=100, description="Credit-pack identifier, e.g. 'starter_60min'")


class CheckoutResponse(BaseModel):
    """URL the client should redirect the user to in order to complete payment."""

    checkout_url: str


class SubscriptionResponse(BaseModel):
    """Public representation of a user's credit-pack/subscription state."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    plan: str
    status: SubscriptionStatus
    credits_remaining: int
    renews_at: datetime | None
