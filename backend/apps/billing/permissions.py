from rest_framework.exceptions import APIException

from .plans import PLANS, access


class PlanRequired(APIException):
    status_code = 402
    default_code = "plan_required"


def require_active(business):
    if not access(business).active:
        raise PlanRequired("Your free trial has ended. Choose a plan to keep building rotas.")


def require_feature(business, feature: str, what: str):
    a = access(business)
    if not a.active:
        raise PlanRequired("Your free trial has ended. Choose a plan to keep building rotas.")
    if not a.has(feature):
        raise PlanRequired(f"{what} is part of the Pro plan (£{PLANS['pro'].price_gbp}/month).")
