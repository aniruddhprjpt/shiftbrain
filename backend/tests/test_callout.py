from datetime import time, timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from apps.availability.models import Availability, default_days, monday_of
from apps.callout import services
from apps.callout.models import Callout, CalloutRequest
from apps.notifications.models import Notification
from apps.scheduling.models import Schedule, Shift
from apps.staff.models import StaffMember
from config.celery import app as celery_app

from .helpers import BaseAPITest, make_owner


def setUpModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = True


def tearDownModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = False


class CalloutTestBase(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.owner.phone = "+447700900000"
        self.owner.save()
        self.business = self.owner.business
        self.day = self.business.today() + timedelta(days=1)
        self.schedule = Schedule.objects.create(business=self.business, week_start_date=monday_of(self.day), status=Schedule.Status.PUBLISHED)
        self.ana = self.person("Ana Caller", "01")
        self.ben = self.person("Ben", "02")
        self.cat = self.person("Cat", "03")
        self.dan = self.person("Dan", "04")
        self.eve = self.person("Eve", "05")
        self.shift = self.add_shift(self.ana, time(14), time(20))

    def person(self, name, n, roles=("barista",), **kw):
        return StaffMember.objects.create(business=self.business, name=name, phone=f"+4477009001{n}", role_tags=list(roles), **kw)

    def add_shift(self, staff, start, end, day=None, role="barista"):
        return Shift.objects.create(schedule=self.schedule, staff=staff, date=day or self.day, start_time=start, end_time=end, role_required=role)

    def call_out(self, staff=None, shift=None):
        staff, shift = staff or self.ana, shift or self.shift
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"/api/portal/{staff.magic_token}/callouts/", {"shift": shift.id, "reason": "Flu"})

    def asked(self):
        return list(CalloutRequest.objects.order_by("id").values_list("staff__name", flat=True))

    def answer(self, staff, yes=True):
        req = CalloutRequest.objects.get(staff=staff)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"/api/portal/{staff.magic_token}/cover-requests/{req.id}/", {"answer": "yes" if yes else "no"}).data

    def texts_to(self, to):
        return list(Notification.objects.filter(to=to).order_by("id").values_list("content", flat=True))


class RankingTests(CalloutTestBase):
    def test_only_legal_candidates_best_first(self):
        self.person("Chef Only", "06", roles=["kitchen"])
        Availability.submit(self.eve, {**default_days(), self.day.strftime("%a").lower(): {"available": False, "start": None, "end": None, "preference": 2}}, week_start=monday_of(self.day))
        self.add_shift(self.cat, time(7), time(12))  # 2h before → less than 11h rest
        self.add_shift(self.ben, time(9), time(17), day=self.day - timedelta(days=2) if self.day.weekday() >= 2 else self.day + timedelta(days=2))  # more hours this week
        keen = {**default_days(), self.day.strftime("%a").lower(): {"available": True, "start": None, "end": None, "preference": 3}}
        Availability.submit(self.dan, keen, week_start=monday_of(self.day))
        callout = Callout.objects.create(shift=self.shift, staff=self.ana)
        ranked = [s.name for s in services._ranked(callout, {self.ana.id})]
        self.assertEqual(ranked, ["Dan", "Ben"])  # no Ana, Chef, Eve (off), Cat (rest); Dan keen & fewer hours

    def test_fairness_before_preference(self):
        self.add_shift(self.dan, time(7), time(12), day=self.day + timedelta(days=3) if self.day.weekday() <= 3 else self.day - timedelta(days=3))
        callout = Callout.objects.create(shift=self.shift, staff=self.ana)
        ranked = [s.name for s in services._ranked(callout, {self.ana.id})]
        self.assertEqual(ranked[-1], "Dan")


class StartCalloutTests(CalloutTestBase):
    def test_magic_link_callout_frees_shift_and_asks_first_wave(self):
        res = self.call_out()
        self.assertEqual(res.status_code, 201, res.data)
        self.shift.refresh_from_db()
        self.assertIsNone(self.shift.staff)
        callout = Callout.objects.get()
        self.assertEqual((callout.status, callout.reason, callout.staff), ("covering", "Flu", self.ana))
        self.assertEqual(len(self.asked()), services.WAVE_SIZE)
        request = Notification.objects.filter(type="cover_request").first()
        self.assertIn("can you cover", request.content)
        self.assertIn("Reply YES or NO", request.content)
        self.assertEqual(request.status, "sent")

    def test_calling_out_twice_is_harmless(self):
        self.call_out()
        self.assertEqual(self.call_out().status_code, 404)  # no longer their shift — already handed over
        self.assertEqual(Callout.objects.count(), 1)
        self.assertEqual(len(self.asked()), services.WAVE_SIZE)

    def test_cannot_call_out_others_or_unpublished_shifts(self):
        self.assertEqual(self.call_out(staff=self.ben).status_code, 404)
        Schedule.objects.update(status=Schedule.Status.DRAFT)
        res = self.call_out()
        self.assertEqual(res.status_code, 400)
        self.assertIn("published", res.data["detail"])

    def test_urgent_shift_asks_everyone_eligible(self):
        soon = self.add_shift(self.ana, time(0), time(0, 30), day=self.business.today() + timedelta(days=1))
        Shift.objects.filter(pk=self.shift.pk).update(staff=None)
        with mock.patch.object(services, "URGENT_WITHIN", timedelta(days=3)):
            self.call_out(shift=soon)
        self.assertEqual(len(self.asked()), 4)

    def test_nobody_eligible_goes_straight_to_owner(self):
        StaffMember.objects.exclude(pk=self.ana.pk).update(is_active=False)
        self.call_out()
        callout = Callout.objects.get()
        self.assertEqual(callout.status, "escalated")
        alert = self.texts_to("+447700900000")[0]
        self.assertIn("no cover yet for Ana's shift", alert)
        self.assertIn("Nobody else can take it", alert)


class ResponseTests(CalloutTestBase):
    def setUp(self):
        super().setUp()
        self.call_out()
        self.first_wave = [StaffMember.objects.get(name=n) for n in self.asked()]

    def test_first_yes_wins(self):
        winner, slow = self.first_wave[0], self.first_wave[1]
        res = self.answer(winner)
        self.assertEqual(res["outcome"], "yes")
        self.assertIn("You're on", res["message"])
        self.shift.refresh_from_db()
        self.assertEqual(self.shift.staff, winner)
        self.assertTrue(self.shift.is_override)
        callout = Callout.objects.get()
        self.assertEqual((callout.status, callout.replacement), ("covered", winner))
        self.assertIn(f"{winner.name} is covering Ana's shift", self.texts_to("+447700900000")[-1])
        self.assertIn("is covering your shift", self.texts_to(self.ana.phone)[-1])

        late = self.answer(slow)
        self.assertEqual(late["outcome"], "late")
        self.shift.refresh_from_db()
        self.assertEqual(self.shift.staff, winner)

    def test_everyone_says_no_next_wave_goes_out(self):
        for s in self.first_wave[:-1]:
            self.assertEqual(self.answer(s, yes=False)["outcome"], "no")
        self.assertEqual(len(self.asked()), 3)
        self.answer(self.first_wave[-1], yes=False)
        self.assertEqual(len(self.asked()), 4)  # only one person left

    def test_yes_that_would_break_a_rule_is_refused(self):
        person = self.first_wave[0]
        self.add_shift(person, time(16), time(22))  # picked up a clashing shift meanwhile
        res = self.answer(person)
        self.assertEqual(res["outcome"], "blocked")
        self.shift.refresh_from_db()
        self.assertIsNone(self.shift.staff)

    def test_answering_twice(self):
        self.answer(self.first_wave[0], yes=False)
        self.assertEqual(self.answer(self.first_wave[0])["outcome"], "already")

    def test_cover_requests_listed_on_magic_link_until_covered(self):
        person = self.first_wave[1]
        url = f"/api/portal/{person.magic_token}/cover-requests/"
        self.assertEqual(len(self.client.get(url).data), 1)
        self.answer(self.first_wave[0])
        self.assertEqual(self.client.get(url).data, [])


class SweepTests(CalloutTestBase):
    def sweep(self, minutes):
        with self.captureOnCommitCallbacks(execute=True):
            services.sweep(timezone.now() + timedelta(minutes=minutes))

    def test_waves_then_escalation(self):
        self.call_out()
        self.sweep(5)
        self.assertEqual(len(self.asked()), 3)  # too soon for another wave
        self.sweep(11)
        self.assertEqual(len(self.asked()), 4)  # next wave (the one remaining person)
        self.sweep(31)
        callout = Callout.objects.get()
        self.assertEqual(callout.status, "escalated")
        self.assertEqual(len(callout.options), 3)
        alert = self.texts_to("+447700900000")[-1]
        self.assertIn("Reply with a number", alert)
        self.assertIn("1 ", alert)
        self.assertIn("no reply", alert)
        self.sweep(45)
        self.assertEqual(Notification.objects.filter(type="owner_alert").count(), 1)  # told once

    def test_late_yes_after_escalation_still_covers(self):
        self.call_out()
        self.sweep(31)
        person = StaffMember.objects.get(name=self.asked()[0])
        req = CalloutRequest.objects.get(staff=person)
        with self.captureOnCommitCallbacks(execute=True):
            outcome, _ = services.respond(req.id, True)
        self.assertEqual(outcome, "yes")
        self.assertEqual(Callout.objects.get().status, "covered")

    def test_owner_filling_the_shift_in_the_editor_closes_the_callout(self):
        self.call_out()
        self.client.force_authenticate(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/scheduling/shifts/{self.shift.id}/", {"staff": self.eve.id})
        callout = Callout.objects.get()
        self.assertEqual((callout.status, callout.replacement), ("covered", self.eve))


@override_settings(SMS_BACKEND="console", TWILIO_AUTH_TOKEN="secret", PUBLIC_API_URL="https://api.example.com")
class InboundTextTests(CalloutTestBase):
    def text(self, sender, body, sid="SM1"):
        with self.captureOnCommitCallbacks(execute=True):
            return services.handle_inbound(sender, body, sid)

    def test_yes_by_text(self):
        self.call_out()
        person = StaffMember.objects.get(name=self.asked()[0])
        self.assertEqual(self.text(person.phone, " Yes please!"), "cover-yes")
        self.shift.refresh_from_db()
        self.assertEqual(self.shift.staff, person)
        self.assertIn("You're on", self.texts_to(person.phone)[-1])

    def test_twilio_retry_doesnt_double_reply(self):
        self.call_out()
        person = StaffMember.objects.get(name=self.asked()[0])
        self.text(person.phone, "no", sid="SM9")
        self.text(person.phone, "no", sid="SM9")
        self.assertEqual(Notification.objects.filter(type="reply").count(), 1)

    def test_sick_by_text(self):
        self.assertEqual(self.text(self.ana.phone, "sick, sorry"), "sick")
        callout = Callout.objects.get()
        self.assertEqual((callout.via, callout.shift), ("sms", self.shift))
        self.assertIn("finding cover", self.texts_to(self.ana.phone)[0])

    def test_sick_with_no_shift_soon(self):
        self.assertEqual(self.text(self.ben.phone, "SICK"), "sick-no-shift")

    def test_other_text_gets_help_and_strangers_get_nothing(self):
        self.assertEqual(self.text(self.ben.phone, "what time do I start?"), "help")
        self.assertEqual(self.text("+447700999999", "YES"), "ignored")
        self.assertFalse(Notification.objects.filter(to="+447700999999").exists())

    def test_owner_replies_with_option_number(self):
        self.call_out()
        with self.captureOnCommitCallbacks(execute=True):
            services.sweep(timezone.now() + timedelta(minutes=31))
        callout = Callout.objects.get()
        chosen = StaffMember.objects.get(pk=callout.options[1])
        self.assertEqual(self.text("+447700900000", "2"), "owner-assigned")
        self.shift.refresh_from_db()
        self.assertEqual(self.shift.staff, chosen)
        self.assertIn("you've been put on", self.texts_to(chosen.phone)[-1])
        self.assertIn(f"Done - {chosen.name}", self.texts_to("+447700900000")[-1])
        self.assertEqual(self.text("+447700900000", "9", sid="SM2"), "owner-ambiguous")  # nothing left waiting

    def test_twilio_webhook_checks_signature(self):
        res = self.client.post("/api/notifications/twilio/inbound/", {"From": self.ana.phone, "Body": "SICK", "MessageSid": "SM5"}, HTTP_X_TWILIO_SIGNATURE="nope")
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Callout.objects.exists())

        import hmac
        from base64 import b64encode
        from hashlib import sha1

        params = {"From": self.ana.phone, "Body": "SICK", "MessageSid": "SM5"}
        url = "https://api.example.com/api/notifications/twilio/inbound/"
        sig = b64encode(hmac.new(b"secret", (url + "".join(k + params[k] for k in sorted(params))).encode(), sha1).digest()).decode()
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post("/api/notifications/twilio/inbound/", params, HTTP_X_TWILIO_SIGNATURE=sig)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"<Response>", res.content)
        self.assertTrue(Callout.objects.exists())

    @override_settings(DEBUG=True)
    def test_dev_simulator(self):
        self.client.force_authenticate(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post("/api/notifications/dev/inbound/", {"from": "07700 900101", "body": "sick"})
        self.assertEqual(res.data["result"], "sick")

    def test_dev_simulator_off_outside_debug(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post("/api/notifications/dev/inbound/", {"from": "07700900101", "body": "x"}).status_code, 404)


class OwnerCalloutAPITests(CalloutTestBase):
    def test_list_and_assign(self):
        self.call_out()
        self.client.force_authenticate(self.owner)
        data = self.client.get("/api/callouts/").data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["staff"]["name"], "Ana Caller")
        self.assertEqual(len(data[0]["requests"]), 3)

        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(f"/api/callouts/{data[0]['id']}/assign/", {"staff": self.eve.id})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "covered")
        self.assertIn("you've been put on", self.texts_to(self.eve.phone)[-1])
        self.assertEqual(self.client.post(f"/api/callouts/{data[0]['id']}/assign/", {"staff": self.ben.id}).status_code, 409)

    def test_isolated_per_business(self):
        self.call_out()
        callout = Callout.objects.get()
        self.client.force_authenticate(make_owner("other@x.co.uk", "Other"))
        self.assertEqual(self.client.get("/api/callouts/").data, [])
        self.assertEqual(self.client.post(f"/api/callouts/{callout.id}/assign/", {"staff": self.eve.id}).status_code, 404)
