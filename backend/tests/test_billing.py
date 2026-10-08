import json
import time as clock
from datetime import time, timedelta
from unittest import mock

import stripe
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import Business
from apps.availability.models import monday_of
from apps.billing.plans import access
from apps.callout.models import Callout
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.scheduling.models import Schedule, Shift, ShiftTemplate
from apps.staff.models import StaffMember
from config.celery import app as celery_app

from .helpers import BaseAPITest, make_owner

STRIPE = dict(BILLING_ENABLED=True, STRIPE_SECRET_KEY="sk_test_x", STRIPE_WEBHOOK_SECRET="whsec_test", STRIPE_PRICE_STARTER="price_starter", STRIPE_PRICE_PRO="price_pro")


def setUpModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = True


def tearDownModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = False


@override_settings(BILLING_ENABLED=True)
class BillingTestBase(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.client.force_authenticate(self.owner)

    def set_plan(self, tier="", status="", trial_days=None):
        b = self.business
        b.subscription_tier, b.subscription_status = tier or "trial", status
        if trial_days is not None:
            b.trial_ends_at = timezone.now() + timedelta(days=trial_days)
        b.save()

    def add_staff(self, n, start=0):
        for i in range(start, start + n):
            StaffMember.objects.create(business=self.business, name=f"S{i}", phone=f"+4477009{i:05d}", email=f"s{i}@x.co.uk")


class AccessTests(BillingTestBase):
    def test_trial_is_full_pro(self):
        a = access(self.business)
        self.assertTrue(a.is_trial and a.active)
        self.assertEqual(a.plan.key, "pro")
        self.assertEqual(a.days_left_in_trial, 14)

    def test_paid_plans(self):
        self.set_plan("starter", "active", trial_days=-1)
        a = access(self.business)
        self.assertEqual((a.plan.key, a.staff_limit, a.has("sms")), ("starter", 15, False))
        self.set_plan("pro", "past_due")  # card failed, Stripe retrying — keep service
        self.assertTrue(access(self.business).has("sms"))

    def test_expired(self):
        self.set_plan("pro", "canceled", trial_days=-1)
        a = access(self.business)
        self.assertFalse(a.active)
        self.assertFalse(a.has("pdf"))

    def test_exposed_on_me(self):
        data = self.client.get("/api/auth/me/").data["business"]["access"]
        self.assertEqual((data["plan"], data["is_trial"], data["staff_limit"]), ("pro", True, 50))


class LimitTests(BillingTestBase):
    def test_starter_staff_limit(self):
        self.set_plan("starter", "active", trial_days=-1)
        self.add_staff(15)
        res = self.client.post("/api/staff/", {"name": "One Too Many", "phone": "07700 900999"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("up to 15", res.data["non_field_errors"][0])

        gone = StaffMember.objects.first()
        gone.deactivate()
        self.assertEqual(self.client.post("/api/staff/", {"name": "Replacement", "phone": "07700 900999"}).status_code, 201)
        self.assertEqual(self.client.patch(f"/api/staff/{gone.id}/", {"is_active": True}).status_code, 400)  # can't sneak back over

    def test_expired_trial_blocks_generate_and_publish(self):
        ShiftTemplate.objects.create(business=self.business, weekday=0, start_time=time(9), end_time=time(17))
        week = monday_of(self.business.today()) + timedelta(weeks=1)
        schedule = Schedule.objects.create(business=self.business, week_start_date=week)
        self.set_plan(trial_days=-1)
        res = self.client.post("/api/scheduling/schedules/generate/", {"week_start": week.isoformat()})
        self.assertEqual(res.status_code, 402)
        self.assertIn("trial has ended", res.data["detail"])
        self.assertEqual(self.client.post(f"/api/scheduling/schedules/{schedule.id}/publish/").status_code, 402)
        self.assertEqual(self.client.get("/api/scheduling/schedules/").status_code, 200)  # can still look

    def test_starter_sends_email_not_texts(self):
        self.set_plan("starter", "active", trial_days=-1)
        self.add_staff(1)
        s = StaffMember.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            n = notify(s, Notification.Type.REMINDER, "Hi", "k1")
        self.assertEqual((n.channel, n.to), ("email", s.email))
        s.email = ""
        self.assertIsNone(notify(s, Notification.Type.REMINDER, "Hi", "k2"))  # no email → nothing (no texts on Starter)

    def test_starter_has_no_predictions(self):
        self.set_plan("starter", "active", trial_days=-1)
        self.assertTrue(self.client.get("/api/predict/week/").data["locked"])
        from django.core.files.uploadedfile import SimpleUploadedFile

        res = self.client.post("/api/predict/upload/", {"file": SimpleUploadedFile("s.csv", b"date,hour,sales\n2026-10-01,9,5\n")}, format="multipart")
        self.assertEqual(res.status_code, 402)
        self.assertIn("Pro plan", res.data["detail"])

    def test_starter_sick_call_goes_straight_to_owner(self):
        self.set_plan("starter", "active", trial_days=-1)
        self.add_staff(3)
        ana = StaffMember.objects.first()
        day = self.business.today() + timedelta(days=1)
        schedule = Schedule.objects.create(business=self.business, week_start_date=monday_of(day), status="published")
        shift = Shift.objects.create(schedule=schedule, staff=ana, date=day, start_time=time(14), end_time=time(20))
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(f"/api/portal/{ana.magic_token}/callouts/", {"shift": shift.id})
        self.assertEqual(res.status_code, 201)
        callout = Callout.objects.get()
        self.assertEqual((callout.status, callout.requests.count()), ("escalated", 0))
        alert = Notification.objects.get(type="owner_alert")
        self.assertEqual(alert.channel, "email")  # Starter: owner emailed, not texted


class CheckoutTests(BillingTestBase):
    @override_settings(DEBUG=True, STRIPE_SECRET_KEY="")
    def test_stub_mode_without_stripe_keys(self):
        res = self.client.post("/api/billing/checkout/", {"plan": "starter"})
        self.assertEqual(res.status_code, 200)
        self.assertIn("checkout=success", res.data["url"])
        self.business.refresh_from_db()
        self.assertEqual((self.business.subscription_tier, self.business.subscription_status), ("starter", "active"))

    @override_settings(DEBUG=False, STRIPE_SECRET_KEY="")
    def test_no_stub_in_production(self):
        self.assertEqual(self.client.post("/api/billing/checkout/", {"plan": "pro"}).status_code, 503)

    @override_settings(**STRIPE)
    def test_checkout_keeps_remaining_trial(self):
        with mock.patch("stripe.Customer.create", return_value={"id": "cus_1"}), mock.patch(
            "stripe.checkout.Session.create", return_value={"url": "https://checkout.stripe.com/c/x"}
        ) as create:
            res = self.client.post("/api/billing/checkout/", {"plan": "pro"})
        self.assertEqual(res.data["url"], "https://checkout.stripe.com/c/x")
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["line_items"], [{"price": "price_pro", "quantity": 1}])
        self.assertEqual(kwargs["customer"], "cus_1")
        self.assertEqual(kwargs["subscription_data"]["trial_end"], int(self.business.trial_ends_at.timestamp()))
        self.business.refresh_from_db()
        self.assertEqual(self.business.stripe_customer_id, "cus_1")

    @override_settings(**STRIPE)
    def test_stripe_outage(self):
        with mock.patch("stripe.Customer.create", side_effect=stripe.APIConnectionError("down")):
            self.assertEqual(self.client.post("/api/billing/checkout/", {"plan": "pro"}).status_code, 502)

    def test_only_owner_can_buy(self):
        from apps.accounts.models import User

        manager = User.objects.create_user("m@x.co.uk", "pw-123456789", business=self.business, role="manager")
        self.client.force_authenticate(manager)
        self.assertEqual(self.client.post("/api/billing/checkout/", {"plan": "pro"}).status_code, 403)
        self.assertEqual(self.client.get("/api/billing/").status_code, 200)


@override_settings(**STRIPE)
class WebhookTests(BillingTestBase):
    def subscription(self, status="active", price="price_starter", period_end=None):
        period_end = period_end or int(clock.time()) + 30 * 86400
        return {
            "id": "sub_1",
            "customer": "cus_1",
            "status": status,
            "metadata": {"business_id": str(self.business.id)},
            "items": {"data": [{"price": {"id": price}, "current_period_end": period_end}]},
        }

    def post_event(self, event, signature="valid"):
        payload = json.dumps(event).encode()
        with mock.patch("stripe.Webhook.construct_event", return_value=event) if signature == "valid" else mock.patch(
            "stripe.Webhook.construct_event", side_effect=stripe.SignatureVerificationError("bad", "sig")
        ):
            return self.client.post("/api/billing/webhook/", payload, content_type="application/json", HTTP_STRIPE_SIGNATURE="t=1,v1=x")

    def test_bad_signature_rejected(self):
        self.assertEqual(self.post_event({"type": "x", "data": {"object": {}}}, signature="bad").status_code, 400)

    def test_subscription_lifecycle(self):
        with mock.patch("stripe.Subscription.retrieve", return_value=self.subscription()):
            res = self.post_event({"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {"subscription": "sub_1"}}})
        self.assertEqual(res.status_code, 200)
        b = Business.objects.get(pk=self.business.pk)
        self.assertEqual((b.subscription_tier, b.subscription_status, b.stripe_customer_id), ("starter", "active", "cus_1"))
        self.assertIsNotNone(b.current_period_end)

        with mock.patch("stripe.Subscription.retrieve", return_value=self.subscription(price="price_pro")):
            self.post_event({"id": "evt_2", "type": "customer.subscription.updated", "data": {"object": {"id": "sub_1"}}})
        self.assertEqual(Business.objects.get(pk=self.business.pk).subscription_tier, "pro")

        b.trial_ends_at = timezone.now() - timedelta(days=1)
        b.save()
        with mock.patch("stripe.Subscription.retrieve", return_value=self.subscription(status="canceled", price="price_pro")):
            self.post_event({"id": "evt_3", "type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1"}}})
        self.assertFalse(access(Business.objects.get(pk=self.business.pk)).active)

    def test_billing_summary(self):
        data = self.client.get("/api/billing/").data
        self.assertEqual((data["plan"], data["is_trial"], data["active_staff"]), ("pro", True, 0))
        self.assertEqual([p["price_gbp"] for p in data["plans"]], [19, 49])


class OnboardingTests(BillingTestBase):
    def test_checklist_and_preset(self):
        data = self.client.get("/api/auth/onboarding/").data
        self.assertEqual(data, {"staff": 0, "shifts_set_up": False, "availability_replies": 0, "generated": False, "published": False})

        res = self.client.post("/api/scheduling/templates/preset/")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(len(res.data), 14)  # cafe: two shifts × 7 days
        self.assertTrue(self.client.get("/api/auth/onboarding/").data["shifts_set_up"])
        self.assertEqual(self.client.post("/api/scheduling/templates/preset/").status_code, 400)


@override_settings(BILLING_ENABLED=False)
class EarlyAccessTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.client.force_authenticate(self.owner)

    def test_everything_free_and_nothing_expires(self):
        self.business.trial_ends_at = timezone.now() - timedelta(days=30)
        self.business.save()
        a = access(self.business)
        self.assertTrue(a.active and a.early_access)
        self.assertEqual((a.plan.key, a.staff_limit, a.is_trial), ("pro", 50, False))
        self.assertTrue(a.has("sms") and a.has("pdf"))

    def test_checkout_closed(self):
        res = self.client.post("/api/billing/checkout/", {"plan": "pro"})
        self.assertEqual(res.status_code, 503)
        self.assertIn("early access", res.data["detail"])
        self.assertFalse(self.client.get("/api/billing/").data["billing_enabled"])
