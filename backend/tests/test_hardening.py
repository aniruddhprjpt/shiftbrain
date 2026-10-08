from unittest import mock

from django.test import RequestFactory, override_settings

from apps.callout.services import handle_inbound
from apps.notifications.models import Notification
from apps.notifications.senders import PermanentError
from apps.notifications.services import notify
from apps.staff.models import StaffMember
from config.celery import app as celery_app
from config.views import server_error

from .helpers import PASSWORD, BaseAPITest, make_owner


def setUpModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = True


def tearDownModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = False


class HealthAndErrorTests(BaseAPITest):
    def test_health_checks_the_database(self):
        self.assertEqual(self.client.get("/api/health/").json(), {"status": "ok"})
        with mock.patch("config.views.connection.ensure_connection", side_effect=Exception("down")):
            res = self.client.get("/api/health/")
        self.assertEqual(res.status_code, 503)

    def test_api_errors_are_json(self):
        res = self.client.get("/api/does-not-exist/")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json(), {"detail": "Not found."})
        res = server_error(RequestFactory().get("/api/anything/"))
        self.assertEqual(res.status_code, 500)
        self.assertIn(b"Something went wrong", res.content)


class ThrottleTests(BaseAPITest):
    def test_login_attempts_limited_per_account_across_ips(self):
        make_owner()
        # Every attempt from a fresh IP, so the per-IP limit never kicks in — only the per-account one can.
        for i in range(20):
            res = self.client.post("/api/auth/login/", {"email": "owner@cafe.co.uk", "password": "wrong"}, REMOTE_ADDR=f"10.0.{i}.1")
            self.assertEqual(res.status_code, 401)
        res = self.client.post("/api/auth/login/", {"email": "OWNER@cafe.co.uk", "password": PASSWORD}, REMOTE_ADDR="10.9.9.9")
        self.assertEqual(res.status_code, 429)

    def test_generate_has_its_own_limit(self):
        owner = make_owner()
        self.client.force_authenticate(owner)
        codes = [self.client.post("/api/scheduling/schedules/generate/", {"week_start": "2099-01-05"}).status_code for _ in range(31)]
        self.assertEqual(codes[:30], [400] * 30)  # no shifts set up yet
        self.assertEqual(codes[30], 429)


class TextSafetyTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.business = make_owner().business
        self.staff = StaffMember.objects.create(business=self.business, name="Ana", phone="+447700900001", email="ana@x.co.uk")

    def send(self, key):
        with self.captureOnCommitCallbacks(execute=True):
            n = notify(self.staff, Notification.Type.REMINDER, "Hi", key)
        n.refresh_from_db()
        return n

    @override_settings(MAX_TEXTS_PER_BUSINESS_PER_DAY=2)
    def test_daily_text_cap(self):
        self.assertEqual([self.send("a").status, self.send("b").status], ["sent", "sent"])
        capped = self.send("c")
        self.assertEqual(capped.status, "failed")
        self.assertIn("Daily text limit", capped.error)

    def test_stop_and_start(self):
        self.assertEqual(handle_inbound(self.staff.phone, "STOP", "SM1"), "opted-out")
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.sms_opt_out)
        self.assertEqual(self.send("after-stop").channel, "email")  # still reachable, just not by text
        self.assertEqual(handle_inbound(self.staff.phone, "start", "SM2"), "opted-in")
        self.staff.refresh_from_db()
        self.assertEqual(self.send("after-start").channel, "sms")

    def test_twilio_unsubscribed_error_marks_opt_out(self):
        with mock.patch("apps.notifications.tasks.deliver", side_effect=PermanentError("Twilio 400 21610: unsubscribed")):
            self.send("x")
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.sms_opt_out)


class CronTickTests(BaseAPITest):
    URL = "/api/cron/tick/"

    def test_off_unless_configured(self):
        self.assertEqual(self.client.post(self.URL).status_code, 404)

    @override_settings(CRON_SECRET="s3cret-tick")
    def test_needs_the_secret(self):
        self.assertEqual(self.client.post(self.URL).status_code, 403)
        self.assertEqual(self.client.post(self.URL, HTTP_AUTHORIZATION="Bearer wrong").status_code, 403)
        self.assertEqual(self.client.get(self.URL, HTTP_AUTHORIZATION="Bearer s3cret-tick").status_code, 405)

    @override_settings(CRON_SECRET="s3cret-tick")
    def test_runs_jobs_and_retrains_stale_models(self):
        from datetime import date

        from apps.prediction.models import DemandData, DemandModel

        business = make_owner().business
        DemandData.objects.create(business=business, date=date(2026, 9, 1), hour=9, actual_demand=10)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(self.URL, HTTP_AUTHORIZATION="Bearer s3cret-tick")
        self.assertEqual(res.status_code, 200)
        jobs = res.json()["jobs"]
        self.assertEqual((jobs["sick_cover"], jobs["retrained"]), ("ok", 1))
        self.assertTrue(DemandModel.objects.filter(business=business).exists())
        # Fresh model → not retrained again on the next tick.
        self.assertEqual(self.client.post(self.URL, HTTP_AUTHORIZATION="Bearer s3cret-tick").json()["jobs"]["retrained"], 0)
