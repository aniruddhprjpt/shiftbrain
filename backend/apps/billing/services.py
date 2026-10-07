"""Stripe subscriptions. Stripe is the source of truth: we never trust what the browser says about
payment — only webhooks, and even then we re-fetch the subscription so event order doesn't matter."""

import logging
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone

import stripe
from django.conf import settings
from django.utils import timezone

from apps.accounts.models import Business

from .plans import PLANS

logger = logging.getLogger(__name__)

STRIPE_MIN_TRIAL = timedelta(hours=48)  # Stripe rejects a trial_end sooner than this


class BillingNotConfigured(Exception):
    pass


def configured() -> bool:
    return bool(settings.STRIPE_SECRET_KEY)


def _price_ids() -> dict[str, str]:
    return {"starter": settings.STRIPE_PRICE_STARTER, "pro": settings.STRIPE_PRICE_PRO}


def _tier_for_price(price_id: str) -> str | None:
    return next((tier for tier, pid in _price_ids().items() if pid and pid == price_id), None)


def _billing_url(**params) -> str:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"{settings.FRONTEND_URL}/settings/billing" + (f"?{query}" if query else "")


def ensure_customer(business: Business, email: str) -> str:
    if not business.stripe_customer_id:
        customer = stripe.Customer.create(
            api_key=settings.STRIPE_SECRET_KEY, email=email, name=business.name, metadata={"business_id": str(business.id)}
        )
        business.stripe_customer_id = customer["id"]
        business.save(update_fields=["stripe_customer_id", "updated_at"])
    return business.stripe_customer_id


def checkout_url(business: Business, email: str, tier: str) -> str:
    if tier not in PLANS:
        raise ValueError("Unknown plan.")
    if not configured():
        if settings.DEBUG:  # stub mode: lets the whole flow be exercised locally without Stripe keys
            business.subscription_tier, business.subscription_status = tier, "active"
            business.current_period_end = timezone.now() + timedelta(days=30)
            business.save(update_fields=["subscription_tier", "subscription_status", "current_period_end", "updated_at"])
            return _billing_url(checkout="success", stub=1)
        raise BillingNotConfigured()

    subscription_data = {"metadata": {"business_id": str(business.id)}}
    # Subscribing during the free trial doesn't cut it short: the first charge waits until it ends.
    if business.trial_ends_at and business.trial_ends_at - timezone.now() > STRIPE_MIN_TRIAL:
        subscription_data["trial_end"] = int(business.trial_ends_at.timestamp())
    session = stripe.checkout.Session.create(
        api_key=settings.STRIPE_SECRET_KEY,
        mode="subscription",
        customer=ensure_customer(business, email),
        client_reference_id=str(business.id),
        line_items=[{"price": _price_ids()[tier], "quantity": 1}],
        subscription_data=subscription_data,
        allow_promotion_codes=True,
        success_url=_billing_url(checkout="success"),
        cancel_url=_billing_url(checkout="cancelled"),
    )
    return session["url"]


def portal_url(business: Business) -> str:
    """Stripe's hosted page for changing plan, card, invoices, or cancelling."""
    if not configured():
        raise BillingNotConfigured()
    session = stripe.billing_portal.Session.create(
        api_key=settings.STRIPE_SECRET_KEY, customer=business.stripe_customer_id, return_url=_billing_url()
    )
    return session["url"]


def sync_subscription(subscription_id: str) -> Business | None:
    sub = stripe.Subscription.retrieve(subscription_id, api_key=settings.STRIPE_SECRET_KEY)
    business = Business.objects.filter(stripe_customer_id=sub["customer"]).first()
    if business is None and sub.get("metadata", {}).get("business_id"):
        business = Business.objects.filter(pk=sub["metadata"]["business_id"]).first()
    if business is None:
        logger.warning("Stripe subscription %s for unknown customer %s", subscription_id, sub["customer"])
        return None
    item = sub["items"]["data"][0]
    # Newer Stripe API versions keep the period on the item, older ones on the subscription.
    period_end = item.get("current_period_end") or sub.get("current_period_end")
    business.subscription_tier = _tier_for_price(item["price"]["id"]) or business.subscription_tier
    business.subscription_status = sub["status"]
    business.stripe_customer_id = sub["customer"]
    business.stripe_subscription_id = sub["id"]
    business.current_period_end = datetime.fromtimestamp(period_end, tz=dt_timezone.utc) if period_end else None
    business.save()
    return business


def handle_event(event) -> None:
    kind, obj = event["type"], event["data"]["object"]
    if kind == "checkout.session.completed" and obj.get("subscription"):
        sync_subscription(obj["subscription"])
    elif kind.startswith("customer.subscription."):
        sync_subscription(obj["id"])
