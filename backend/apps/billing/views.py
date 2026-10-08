import logging

import stripe
from django.conf import settings
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness, IsOwnerOrReadOnly

from .plans import PLANS, access
from .services import BillingNotConfigured, checkout_url, configured, handle_event, portal_url

logger = logging.getLogger(__name__)

NOT_CONFIGURED = {"detail": "Billing isn't set up yet. Please contact support."}


def billing_payload(business) -> dict:
    return {
        **access(business).as_dict(),
        "subscription_tier": business.subscription_tier,
        "subscription_status": business.subscription_status,
        "trial_ends_at": business.trial_ends_at,
        "current_period_end": business.current_period_end,
        "has_subscription": bool(business.stripe_subscription_id),
        "active_staff": business.staff_members.filter(is_active=True).count(),
        "stripe_configured": configured(),
        "billing_enabled": settings.BILLING_ENABLED,
        "plans": [{"key": p.key, "name": p.name, "price_gbp": p.price_gbp, "staff_limit": p.staff_limit} for p in PLANS.values()],
    }


class BillingView(APIView):
    permission_classes = [HasBusiness]

    def get(self, request):
        return Response(billing_payload(request.user.business))


class CheckoutView(APIView):
    permission_classes = [HasBusiness, IsOwnerOrReadOnly]

    class Input(serializers.Serializer):
        plan = serializers.ChoiceField(choices=list(PLANS))

    def post(self, request):
        if not settings.BILLING_ENABLED:
            return Response({"detail": "Paid plans aren't available yet — ShiftBrain is free during early access."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        s = self.Input(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            url = checkout_url(request.user.business, request.user.email, s.validated_data["plan"])
        except BillingNotConfigured:
            return Response(NOT_CONFIGURED, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except stripe.StripeError:
            logger.exception("Stripe checkout failed")
            return Response({"detail": "Couldn't reach our payment provider. Please try again."}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"url": url})


class PortalView(APIView):
    permission_classes = [HasBusiness, IsOwnerOrReadOnly]

    def post(self, request):
        business = request.user.business
        if not business.stripe_customer_id:
            return Response({"detail": "There's no subscription to manage yet."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            return Response({"url": portal_url(business)})
        except BillingNotConfigured:
            return Response(NOT_CONFIGURED, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except stripe.StripeError:
            logger.exception("Stripe portal failed")
            return Response({"detail": "Couldn't reach our payment provider. Please try again."}, status=status.HTTP_502_BAD_GATEWAY)


class StripeWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            event = stripe.Webhook.construct_event(
                request.body, request.headers.get("Stripe-Signature", ""), settings.STRIPE_WEBHOOK_SECRET
            )
        except (ValueError, stripe.SignatureVerificationError):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            handle_event(event)
        except stripe.StripeError:
            logger.exception("Stripe webhook %s failed", event.get("id"))
            return Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)  # Stripe retries
        return Response(status=status.HTTP_200_OK)
