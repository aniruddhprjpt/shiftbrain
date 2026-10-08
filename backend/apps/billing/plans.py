"""What each plan includes, and what a business can use right now. The single source of truth for limits.

  Starter £19/mo — up to 15 staff, AI scheduling, availability portal, email notifications
  Pro     £49/mo — up to 50 staff, + SMS/WhatsApp, demand prediction, sick cover agent, PDF export
  Trial   14 days of Pro, no card
"""

import math
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

SMS = "sms"
PREDICTION = "prediction"
SICK_COVER = "sick_cover"
PDF = "pdf"


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    price_gbp: int
    staff_limit: int
    features: frozenset


STARTER = Plan("starter", "Starter", 19, 15, frozenset())
PRO = Plan("pro", "Pro", 49, 50, frozenset({SMS, PREDICTION, SICK_COVER, PDF}))
PLANS = {p.key: p for p in (STARTER, PRO)}

# Stripe statuses that still get the service. past_due = card failed, Stripe is retrying: don't lock people out.
PAYING = {"active", "trialing", "past_due"}


@dataclass(frozen=True)
class Access:
    plan: Plan | None  # None = trial over and no subscription
    is_trial: bool
    days_left_in_trial: int | None
    early_access: bool = False  # billing switched off: everything free, nothing expires

    @property
    def active(self) -> bool:
        return self.plan is not None

    @property
    def staff_limit(self) -> int:
        return self.plan.staff_limit if self.plan else STARTER.staff_limit

    def has(self, feature: str) -> bool:
        return self.plan is not None and feature in self.plan.features

    def as_dict(self) -> dict:
        return {
            "plan": self.plan.key if self.plan else None,
            "plan_name": self.plan.name if self.plan else None,
            "is_trial": self.is_trial,
            "days_left_in_trial": self.days_left_in_trial,
            "active": self.active,
            "staff_limit": self.staff_limit,
            "features": sorted(self.plan.features) if self.plan else [],
            "early_access": self.early_access,
        }


def access(business) -> Access:
    if not settings.BILLING_ENABLED:
        return Access(PRO, is_trial=False, days_left_in_trial=None, early_access=True)
    if business.subscription_tier in PLANS and business.subscription_status in PAYING:
        return Access(PLANS[business.subscription_tier], is_trial=False, days_left_in_trial=None)
    if business.trial_ends_at and timezone.now() < business.trial_ends_at:
        # Round up: an account created a minute ago has "14 days left", not 13.
        days = max(0, math.ceil((business.trial_ends_at - timezone.now()).total_seconds() / 86400))
        return Access(PRO, is_trial=True, days_left_in_trial=days)
    return Access(None, is_trial=False, days_left_in_trial=0)


def has(business, feature: str) -> bool:
    return access(business).has(feature)
