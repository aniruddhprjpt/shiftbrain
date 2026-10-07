from django.urls import path

from .views import BillingView, CheckoutView, PortalView, StripeWebhookView

urlpatterns = [
    path("", BillingView.as_view(), name="billing"),
    path("checkout/", CheckoutView.as_view(), name="billing-checkout"),
    path("portal/", PortalView.as_view(), name="billing-portal"),
    path("webhook/", StripeWebhookView.as_view(), name="stripe-webhook"),
]
