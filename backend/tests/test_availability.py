import copy
from datetime import timedelta

from apps.availability.models import (
    DAY_KEYS,
    PREF_KEEN,
    PREF_RATHER_NOT,
    Availability,
    TimeOffRequest,
    default_days,
    monday_of,
    week_availability,
)
from apps.staff.models import StaffMember

from .helpers import BaseAPITest, make_owner


def days_with(**overrides):
    """default_days() with some days replaced, e.g. days_with(mon={"available": False})."""
    days = default_days()
    for key, patch in overrides.items():
        days[key] = {**days[key], **patch}
    return days


class AvailabilityTestBase(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.staff = StaffMember.objects.create(business=self.business, name="Priya Shah", phone="+447700900123")
        self.this_monday = monday_of(self.business.today())
        self.next_monday = self.this_monday + timedelta(weeks=1)

    def portal(self, path=""):
        return f"/api/portal/{self.staff.magic_token}/{path}"


class EffectiveWeekTests(AvailabilityTestBase):
    def test_default_when_nothing_submitted(self):
        eff = week_availability([self.staff], self.next_monday)[self.staff.id]
        self.assertEqual(eff.source, "none")
        self.assertTrue(all(eff.days[k]["available"] for k in DAY_KEYS))
        self.assertEqual(eff.days["mon"]["date"], self.next_monday.isoformat())
        self.assertEqual(eff.days["sun"]["date"], (self.next_monday + timedelta(days=6)).isoformat())

    def test_specific_week_beats_pattern_beats_default(self):
        Availability.submit(self.staff, days_with(mon={"available": False}))  # usual week: never Mondays
        eff = week_availability([self.staff], self.next_monday)[self.staff.id]
        self.assertEqual(eff.source, "pattern")
        self.assertFalse(eff.days["mon"]["available"])

        Availability.submit(self.staff, days_with(tue={"available": False}), week_start=self.next_monday)
        eff = week_availability([self.staff], self.next_monday)[self.staff.id]
        self.assertEqual(eff.source, "week")
        self.assertTrue(eff.days["mon"]["available"])
        self.assertFalse(eff.days["tue"]["available"])

        # The pattern still applies to other weeks.
        later = week_availability([self.staff], self.next_monday + timedelta(weeks=1))[self.staff.id]
        self.assertEqual(later.source, "pattern")

    def test_approved_time_off_blocks_days_pending_only_flags(self):
        Availability.submit(self.staff, days_with(wed={"start": "09:00", "end": "17:00"}), week_start=self.next_monday)
        wed = self.next_monday + timedelta(days=2)
        approved = TimeOffRequest.objects.create(staff=self.staff, start_date=wed, end_date=wed + timedelta(days=1), reason="Wedding")
        approved.decide(True, self.owner)
        sat = self.next_monday + timedelta(days=5)
        TimeOffRequest.objects.create(staff=self.staff, start_date=sat, end_date=sat, reason="Exam")

        days = week_availability([self.staff], self.next_monday)[self.staff.id].days
        self.assertEqual(days["wed"], {**days["wed"], "available": False, "start": None, "end": None, "time_off": "approved"})
        self.assertFalse(days["thu"]["available"])
        self.assertTrue(days["sat"]["available"])
        self.assertEqual(days["sat"]["time_off"], "pending")
        self.assertIsNone(days["mon"]["time_off"])

    def test_declined_time_off_ignored(self):
        mon = self.next_monday
        TimeOffRequest.objects.create(staff=self.staff, start_date=mon, end_date=mon, reason="x").decide(False, self.owner)
        days = week_availability([self.staff], mon)[self.staff.id].days
        self.assertTrue(days["mon"]["available"])
        self.assertIsNone(days["mon"]["time_off"])

    def test_query_count_independent_of_team_size(self):
        team = [self.staff] + [
            StaffMember.objects.create(business=self.business, name=f"S{i}", phone=f"+4477009002{i:02d}") for i in range(20)
        ]
        for s in team[:10]:
            Availability.submit(s, default_days(), week_start=self.next_monday)
        with self.assertNumQueries(2):
            week_availability(team, self.next_monday)


class PortalAvailabilityTests(AvailabilityTestBase):
    def put(self, **body):
        payload = {"week_start": self.next_monday.isoformat(), "days": default_days(), **body}
        return self.client.put(self.portal("availability/"), payload, format="json")

    def test_get_defaults_to_next_week(self):
        res = self.client.get(self.portal("availability/"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["week_start"], self.next_monday)
        self.assertEqual(res.data["source"], "none")
        self.assertEqual(res.data["weeks"][0], self.this_monday)
        self.assertEqual(len(res.data["weeks"]), 6)
        self.assertIsNone(res.data["pattern"])

    def test_get_snaps_any_date_to_its_monday(self):
        wed = self.next_monday + timedelta(days=2)
        res = self.client.get(self.portal(f"availability/?week={wed.isoformat()}"))
        self.assertEqual(res.data["week_start"], self.next_monday)
        self.assertEqual(self.client.get(self.portal("availability/?week=nope")).status_code, 400)

    def test_submit_week_then_resubmit_replaces(self):
        days = days_with(mon={"available": False}, fri={"preference": PREF_KEEN, "start": "17:00", "end": "23:00"})
        res = self.put(days=days, notes="  Uni on Mondays ")
        self.assertEqual(res.status_code, 200, res.data)
        row = Availability.objects.get()
        self.assertEqual(row.week_start_date, self.next_monday)
        self.assertEqual(row.notes, "Uni on Mondays")
        self.assertEqual(row.days["fri"], {"available": True, "start": "17:00", "end": "23:00", "preference": PREF_KEEN})

        self.assertEqual(self.put(days=default_days()).status_code, 200)
        self.assertEqual(Availability.objects.count(), 1)
        self.assertTrue(Availability.objects.get().days["mon"]["available"])

    def test_save_as_pattern_also_writes_usual_week(self):
        res = self.put(days=days_with(mon={"available": False}), save_as_pattern=True)
        self.assertEqual(res.status_code, 200, res.data)
        pattern = Availability.objects.get(recurring=True)
        self.assertIsNone(pattern.week_start_date)
        self.assertFalse(pattern.days["mon"]["available"])
        self.assertFalse(self.client.get(self.portal("availability/")).data["pattern"]["mon"]["available"])

    def test_submit_recurring_pattern_directly(self):
        res = self.client.put(
            self.portal("availability/"), {"recurring": True, "days": days_with(sun={"available": False})}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(Availability.objects.get().recurring)

    def test_week_must_be_valid(self):
        for week, reason in [
            (None, "missing"),
            (self.next_monday + timedelta(days=1), "not a Monday"),
            (self.this_monday - timedelta(weeks=1), "past"),
            (self.this_monday + timedelta(weeks=6), "too far ahead"),
        ]:
            with self.subTest(reason):
                res = self.put(week_start=week.isoformat() if week else None)
                self.assertEqual(res.status_code, 400)
                self.assertIn("week_start", res.data)
        self.assertEqual(self.put(week_start=self.this_monday.isoformat()).status_code, 200)

    def test_days_validation(self):
        days = default_days()
        del days["sun"]
        self.assertIn("days", self.put(days=days).data)

        cases = {
            "only start": {"start": "09:00"},
            "bad format": {"start": "9am", "end": "5pm"},
            "end before start": {"start": "17:00", "end": "09:00"},
            "bad preference": {"preference": 7},
            "available not bool": {"available": "yes"},
        }
        for label, patch in cases.items():
            with self.subTest(label):
                res = self.put(days=days_with(tue=patch))
                self.assertEqual(res.status_code, 400)
                self.assertIn("tue", res.data["days"])

    def test_unavailable_day_drops_hours_and_extra_keys(self):
        days = days_with(thu={"available": False, "start": "09:00", "end": "12:00", "date": "x", "time_off": "approved"})
        self.assertEqual(self.put(days=days).status_code, 200)
        self.assertEqual(Availability.objects.get().days["thu"], {"available": False, "start": None, "end": None, "preference": 2})

    def test_inactive_staff_cannot_submit(self):
        self.staff.deactivate()
        self.assertEqual(self.put().status_code, 404)


class PortalTimeOffTests(AvailabilityTestBase):
    def request_off(self, start_offset=7, length=2, reason="Family wedding"):
        start = self.business.today() + timedelta(days=start_offset)
        return self.client.post(
            self.portal("time-off/"),
            {"start_date": start.isoformat(), "end_date": (start + timedelta(days=length - 1)).isoformat(), "reason": reason},
        )

    def test_request_and_list(self):
        res = self.request_off()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "pending")
        listed = self.client.get(self.portal("time-off/")).data
        self.assertEqual([r["id"] for r in listed], [res.data["id"]])

    def test_validation(self):
        self.assertIn("start_date", self.request_off(start_offset=-1).data)
        self.assertIn("end_date", self.request_off(length=0).data)
        self.assertIn("end_date", self.request_off(length=61).data)
        self.assertIn("reason", self.request_off(reason="   ").data)

    def test_overlap_rejected_unless_previous_declined(self):
        first = self.request_off(start_offset=7, length=3).data
        self.assertIn("start_date", self.request_off(start_offset=9, length=2).data)
        TimeOffRequest.objects.get(pk=first["id"]).decide(False, self.owner)
        self.assertEqual(self.request_off(start_offset=9, length=2).status_code, 201)

    def test_cancel_only_while_pending(self):
        pending = self.request_off(start_offset=7).data
        answered = self.request_off(start_offset=20).data
        TimeOffRequest.objects.get(pk=answered["id"]).decide(True, self.owner)

        self.assertEqual(self.client.delete(self.portal(f"time-off/{pending['id']}/")).status_code, 204)
        self.assertEqual(self.client.delete(self.portal(f"time-off/{answered['id']}/")).status_code, 409)

    def test_cannot_touch_someone_elses_request(self):
        other = StaffMember.objects.create(business=self.business, name="Tom", phone="+447700900999")
        req = TimeOffRequest.objects.create(
            staff=other, start_date=self.next_monday, end_date=self.next_monday, reason="x"
        )
        self.assertEqual(self.client.delete(self.portal(f"time-off/{req.id}/")).status_code, 404)
        self.assertTrue(TimeOffRequest.objects.filter(pk=req.id).exists())


class OwnerAvailabilityTests(AvailabilityTestBase):
    def setUp(self):
        super().setUp()
        self.tom = StaffMember.objects.create(business=self.business, name="Tom", phone="+447700900124")
        self.client.force_authenticate(self.owner)

    def test_overview_shows_every_active_staff_member(self):
        Availability.submit(self.staff, days_with(mon={"available": False}), notes="Uni", week_start=self.next_monday)
        StaffMember.objects.create(business=self.business, name="Gone", phone="+447700900125", is_active=False)

        res = self.client.get(f"/api/availability/?week={self.next_monday.isoformat()}")
        self.assertEqual(res.status_code, 200)
        rows = {r["name"]: r for r in res.data["staff"]}
        self.assertEqual(set(rows), {"Priya Shah", "Tom"})
        self.assertEqual(rows["Priya Shah"]["source"], "week")
        self.assertEqual(rows["Priya Shah"]["notes"], "Uni")
        self.assertFalse(rows["Priya Shah"]["days"]["mon"]["available"])
        self.assertEqual(rows["Tom"]["source"], "none")
        self.assertIsNone(rows["Tom"]["submitted_at"])

    def test_overview_isolated_per_business(self):
        self.client.force_authenticate(make_owner("other@shop.co.uk", "Other"))
        self.assertEqual(self.client.get("/api/availability/").data["staff"], [])

    def test_approve_and_decline(self):
        req = TimeOffRequest.objects.create(staff=self.staff, start_date=self.next_monday, end_date=self.next_monday, reason="x")
        pending = self.client.get("/api/availability/time-off/?status=pending").data
        self.assertEqual([r["id"] for r in pending], [req.id])
        self.assertEqual(pending[0]["staff_name"], "Priya Shah")

        res = self.client.post(f"/api/availability/time-off/{req.id}/approve/")
        self.assertEqual(res.status_code, 200)
        req.refresh_from_db()
        self.assertEqual((req.status, req.decided_by), ("approved", self.owner))
        self.assertEqual(self.client.get("/api/availability/time-off/?status=pending").data, [])

        self.client.post(f"/api/availability/time-off/{req.id}/decline/")
        req.refresh_from_db()
        self.assertEqual(req.status, "declined")

    def test_other_business_cannot_decide(self):
        req = TimeOffRequest.objects.create(staff=self.staff, start_date=self.next_monday, end_date=self.next_monday, reason="x")
        self.client.force_authenticate(make_owner("other@shop.co.uk", "Other"))
        self.assertEqual(self.client.post(f"/api/availability/time-off/{req.id}/approve/").status_code, 404)
        req.refresh_from_db()
        self.assertEqual(req.status, "pending")

    def test_past_time_off_not_listed(self):
        yesterday = self.business.today() - timedelta(days=1)
        TimeOffRequest.objects.create(staff=self.staff, start_date=yesterday, end_date=yesterday, reason="x")
        self.assertEqual(self.client.get("/api/availability/time-off/").data, [])

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/availability/").status_code, 401)
        self.assertEqual(self.client.get(f"/api/availability/staff/{self.staff.id}/").status_code, 401)

    def test_owner_edits_staff_week_and_pattern(self):
        url = f"/api/availability/staff/{self.staff.id}/"
        res = self.client.put(
            url, {"week_start": self.next_monday.isoformat(), "days": days_with(mon={"available": False})}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        res = self.client.put(url, {"recurring": True, "days": days_with(sun={"available": False})}, format="json")
        self.assertEqual(res.status_code, 200, res.data)

        data = self.client.get(f"{url}?week={self.next_monday.isoformat()}").data
        self.assertEqual(data["source"], "week")
        self.assertFalse(data["days"]["mon"]["available"])
        self.assertFalse(data["pattern"]["sun"]["available"])
        # Same validation as the staff side.
        res = self.client.put(url, {"week_start": (self.this_monday - timedelta(weeks=1)).isoformat(), "days": default_days()}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_owner_cannot_edit_other_business_or_inactive_staff(self):
        body = {"recurring": True, "days": default_days()}
        self.tom.deactivate()
        self.assertEqual(self.client.put(f"/api/availability/staff/{self.tom.id}/", body, format="json").status_code, 404)
        self.client.force_authenticate(make_owner("other@shop.co.uk", "Other"))
        self.assertEqual(self.client.put(f"/api/availability/staff/{self.staff.id}/", body, format="json").status_code, 404)
        self.assertFalse(Availability.objects.exists())
