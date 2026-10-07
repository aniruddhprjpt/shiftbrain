from datetime import datetime, time, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.core import mail
from django.core.cache import cache
from django.test import override_settings

from apps.availability.models import monday_of
from apps.notifications.models import Notification
from apps.notifications.senders import PermanentError, TransientError, deliver, valid_twilio_signature
from apps.notifications.services import notify, pick_route, sms_safe
from apps.scheduling.models import Schedule, Shift
from apps.scheduling.notify import send_rota_message
from apps.scheduling.tasks import send_shift_reminders
from apps.staff.models import StaffMember
from config.celery import app as celery_app

from .helpers import BaseAPITest, make_owner

TWILIO = dict(
    SMS_BACKEND="twilio",
    TWILIO_ACCOUNT_SID="ACtest",
    TWILIO_AUTH_TOKEN="secret",
    TWILIO_FROM_NUMBER="+447700900000",
    TWILIO_MESSAGING_SERVICE_SID="",
    TWILIO_WHATSAPP_FROM="+447700900001",
    PUBLIC_API_URL="https://api.example.com",
)


# Run Celery tasks inline. Config is namespaced from Django settings, so the CELERY_ key is the one that counts.
def setUpModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = True


def tearDownModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = False


class NotificationTestBase(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.ana = StaffMember.objects.create(
            business=self.business, name="Ana Li", phone="+447700900011", email="ana@example.com", role_tags=["barista"]
        )

    def send(self, staff=None, key="k1", body="Hello", **kw):
        with self.captureOnCommitCallbacks(execute=True):
            return notify(staff or self.ana, Notification.Type.REMINDER, body, key, **kw)


class RoutingTests(NotificationTestBase):
    def test_sms_safe_swaps_unicode_punctuation(self):
        self.assertEqual(sms_safe("Mon 12: 7am–3pm — it’s “fine”…"), "Mon 12: 7am-3pm - it's \"fine\"...")

    def test_preferred_channel_with_fallbacks(self):
        s = StaffMember(phone="+447700900012", email="x@example.com", preferred_channel="whatsapp")
        self.assertEqual(pick_route(s), ("whatsapp", "+447700900012"))
        s.preferred_channel, s.email = "email", ""
        self.assertEqual(pick_route(s), ("sms", "+447700900012"))
        s.preferred_channel, s.phone, s.email = "sms", "", "x@example.com"
        self.assertEqual(pick_route(s), ("email", "x@example.com"))
        s.email = ""
        self.assertIsNone(pick_route(s))

    def test_unreachable_staff_get_nothing_queued(self):
        nobody = StaffMember.objects.create(business=self.business, name="No Contact", preferred_channel="email", email="")
        nobody.phone = ""
        self.assertIsNone(self.send(staff=nobody))
        self.assertFalse(Notification.objects.exists())


class DeliveryTests(NotificationTestBase):
    def test_console_backend_sends_and_dedupes(self):
        n = self.send(body="Mon: 7am–3pm")
        n.refresh_from_db()
        self.assertEqual(n.status, "sent")
        self.assertEqual(n.channel, "sms")
        self.assertEqual(n.content, "Mon: 7am-3pm")
        self.assertTrue(n.provider_id.startswith("console-"))
        self.assertIsNone(self.send(body="Mon: 7am–3pm"))  # same key
        self.assertEqual(Notification.objects.count(), 1)

    def test_email_channel(self):
        self.ana.preferred_channel = "email"
        n = self.send(body="Your shifts – see link")
        n.refresh_from_db()
        self.assertEqual((n.status, n.to), ("sent", "ana@example.com"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("–", mail.outbox[0].body)  # email keeps proper punctuation

    def test_transient_error_retries_then_succeeds(self):
        with mock.patch("apps.notifications.tasks.deliver", side_effect=[TransientError("timeout"), "SM123"]):
            n = self.send()
        n.refresh_from_db()
        self.assertEqual((n.status, n.provider_id, n.attempts, n.error), ("sent", "SM123", 2, ""))

    def test_permanent_error_marks_failed_without_retry(self):
        with mock.patch("apps.notifications.tasks.deliver", side_effect=PermanentError("21211: invalid number")) as d:
            n = self.send()
        n.refresh_from_db()
        self.assertEqual(n.status, "failed")
        self.assertIn("invalid number", n.error)
        self.assertEqual(d.call_count, 1)

    def test_already_sent_is_not_sent_again(self):
        n = self.send()
        from apps.notifications.tasks import send_notification

        with mock.patch("apps.notifications.tasks.deliver") as d:
            send_notification.delay(n.id)
        d.assert_not_called()

    def test_whatsapp_failure_falls_back_to_sms(self):
        self.ana.preferred_channel = "whatsapp"
        with mock.patch("apps.notifications.tasks.deliver", side_effect=[PermanentError("63016: template required"), "SM1"]):
            with self.captureOnCommitCallbacks(execute=True):
                self.send()
        rows = {n.channel: n.status for n in Notification.objects.all()}
        self.assertEqual(rows, {"whatsapp": "failed", "sms": "sent"})


@override_settings(**TWILIO)
class TwilioTests(NotificationTestBase):
    def notification(self, channel="sms"):
        return Notification.objects.create(business=self.business, staff=self.ana, channel=channel, type="reminder", to="+447700900011", content="Hi")

    def test_sms_request(self):
        with mock.patch("apps.notifications.senders.twilio_request", return_value=(201, {"sid": "SM1"})) as req:
            self.assertEqual(deliver(self.notification()), "SM1")
        path, data = req.call_args.args
        self.assertEqual(path, "Accounts/ACtest/Messages.json")
        self.assertEqual(data["From"], "+447700900000")
        self.assertEqual(data["To"], "+447700900011")
        self.assertEqual(data["StatusCallback"], "https://api.example.com/api/notifications/twilio/status/")

    def test_whatsapp_request(self):
        with mock.patch("apps.notifications.senders.twilio_request", return_value=(201, {"sid": "SM2"})) as req:
            deliver(self.notification("whatsapp"))
        data = req.call_args.args[1]
        self.assertEqual((data["To"], data["From"]), ("whatsapp:+447700900011", "whatsapp:+447700900001"))

    def test_error_classification(self):
        cases = [((400, {"code": 21211, "message": "Invalid"}), PermanentError), ((429, {}), TransientError), ((503, {}), TransientError)]
        for response, exc in cases:
            with self.subTest(response[0]), mock.patch("apps.notifications.senders.twilio_request", return_value=response):
                with self.assertRaises(exc):
                    deliver(self.notification())

    def test_status_callback(self):
        n = self.notification()
        n.provider_id, n.status = "SM9", "sent"
        n.save()
        url = "https://api.example.com/api/notifications/twilio/status/"
        params = {"MessageSid": "SM9", "MessageStatus": "delivered"}
        import hmac
        from base64 import b64encode
        from hashlib import sha1

        payload = url + "".join(k + params[k] for k in sorted(params))
        sig = b64encode(hmac.new(b"secret", payload.encode(), sha1).digest()).decode()
        self.assertTrue(valid_twilio_signature(url, params, sig))

        res = self.client.post("/api/notifications/twilio/status/", params, HTTP_X_TWILIO_SIGNATURE="forged")
        self.assertEqual(res.status_code, 403)
        res = self.client.post("/api/notifications/twilio/status/", params, HTTP_X_TWILIO_SIGNATURE=sig)
        self.assertEqual(res.status_code, 204)
        n.refresh_from_db()
        self.assertEqual(n.status, "delivered")


class RotaMessageTests(NotificationTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.owner)
        self.ben = StaffMember.objects.create(business=self.business, name="Ben Ode", phone="+447700900022", role_tags=["barista"])
        self.next_monday = monday_of(self.business.today()) + timedelta(weeks=1)
        for weekday in (0, 1):
            self.client.post(
                "/api/scheduling/templates/", {"weekday": weekday, "start_time": "07:00", "end_time": "15:30", "role": "barista", "headcount": 2}
            )
        self.schedule = self.client.post("/api/scheduling/schedules/generate/", {"week_start": self.next_monday.isoformat()}).data

    def publish(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"/api/scheduling/schedules/{self.schedule['id']}/publish/").data

    def test_generating_and_draft_edits_send_nothing(self):
        shift_id = self.schedule["shifts"][0]["id"]
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/scheduling/shifts/{shift_id}/", {"staff": None}, format="json")
        self.assertFalse(Notification.objects.exists())

    def test_publish_sends_one_batched_message_per_person(self):
        data = self.publish()
        self.assertEqual(data["notified"], 2)
        ana = Notification.objects.get(staff=self.ana)
        self.assertEqual((ana.type, ana.status), ("schedule_published", "sent"))
        d = self.next_monday
        self.assertIn(f"{d:%a} {d.day}: 7am-3:30pm barista", ana.content)
        self.assertIn(f"{(d + timedelta(days=1)):%a} {(d + timedelta(days=1)).day}: 7am-3:30pm barista", ana.content)
        self.assertIn(self.ana.magic_link, ana.content)
        self.assertTrue(ana.content.isascii(), ana.content)

        self.assertEqual(self.publish()["notified"], 0)  # publishing again sends nothing
        self.assertEqual(Notification.objects.count(), 2)

    def test_staff_without_shifts_not_texted(self):
        StaffMember.objects.create(business=self.business, name="Cat", phone="+447700900033", role_tags=["chef"])
        self.assertEqual(self.publish()["notified"], 2)

    def test_published_edit_texts_old_and_new_person(self):
        self.publish()
        cat = StaffMember.objects.create(business=self.business, name="Cat Ray", phone="+447700900033", role_tags=["barista"])
        ana_shift = next(s for s in self.schedule["shifts"] if s["staff_id"] == self.ana.id)
        cache.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/scheduling/shifts/{ana_shift['id']}/", {"staff": cat.id})
        ana_update = Notification.objects.filter(staff=self.ana).order_by("-id").first()
        self.assertEqual(ana_update.type, "schedule_updated")
        self.assertIn("have changed", ana_update.content)
        self.assertEqual(Notification.objects.get(staff=cat).type, "schedule_published")  # first time hearing about this rota
        self.assertFalse(Notification.objects.filter(staff=self.ben, type="schedule_updated").exists())

    def test_change_then_undo_sends_nothing(self):
        self.publish()
        schedule = Schedule.objects.get(pk=self.schedule["id"])
        shift = schedule.shifts.filter(staff=self.ana).first()
        shift.staff = None
        shift.save()
        shift.staff = self.ana
        shift.save()
        self.assertIsNone(send_rota_message(schedule, self.ana))

    def test_removed_from_rota(self):
        self.publish()
        schedule = Schedule.objects.get(pk=self.schedule["id"])
        schedule.shifts.filter(staff=self.ana).update(staff=None)
        with self.captureOnCommitCallbacks(execute=True):
            n = send_rota_message(schedule, self.ana)
        self.assertIn("no longer on the rota", n.content)


class ReminderTests(NotificationTestBase):
    def setUp(self):
        super().setUp()
        london = ZoneInfo("Europe/London")
        self.at_six = datetime.combine(self.business.today(), time(18), tzinfo=london)
        self.tomorrow = self.at_six.date() + timedelta(days=1)
        schedule = Schedule.objects.create(
            business=self.business, week_start_date=monday_of(self.tomorrow), status=Schedule.Status.PUBLISHED
        )
        Shift.objects.create(schedule=schedule, staff=self.ana, date=self.tomorrow, start_time=time(7), end_time=time(12))
        Shift.objects.create(schedule=schedule, staff=self.ana, date=self.tomorrow, start_time=time(17), end_time=time(21))

    def remind(self, when):
        with self.captureOnCommitCallbacks(execute=True):
            return send_shift_reminders(when)

    def test_one_reminder_per_person_at_six_local(self):
        self.assertEqual(self.remind(self.at_six), 1)
        n = Notification.objects.get()
        self.assertEqual(n.type, "reminder")
        self.assertIn("7am-12pm, 5pm-9pm", n.content)
        self.assertEqual(self.remind(self.at_six + timedelta(minutes=30)), 0)  # already reminded

    def test_not_at_other_hours_or_when_turned_off(self):
        self.assertEqual(self.remind(self.at_six - timedelta(hours=1)), 0)
        self.business.shift_reminders = False
        self.business.save()
        self.assertEqual(self.remind(self.at_six), 0)

    def test_draft_rota_shifts_not_reminded(self):
        Schedule.objects.update(status=Schedule.Status.DRAFT)
        self.assertEqual(self.remind(self.at_six), 0)


class NotificationListTests(NotificationTestBase):
    def test_owner_sees_own_messages_only(self):
        self.send()
        self.client.force_authenticate(self.owner)
        self.assertEqual(len(self.client.get("/api/notifications/").data), 1)
        self.client.force_authenticate(make_owner("other@x.co.uk", "Other"))
        self.assertEqual(self.client.get("/api/notifications/").data, [])
