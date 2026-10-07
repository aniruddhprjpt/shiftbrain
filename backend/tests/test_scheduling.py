import time as timer
from collections import Counter
from datetime import date, datetime, time, timedelta

from django.test import SimpleTestCase

from apps.availability.models import Availability, TimeOffRequest, default_days, monday_of
from apps.scheduling import engine
from apps.scheduling.engine import Candidate, Slot, bounds
from apps.scheduling.models import Schedule, Shift, ShiftTemplate
from apps.staff.models import StaffMember

from .helpers import BaseAPITest, make_owner

MON = date(2026, 10, 12)  # a Monday


def week(**overrides):
    """A candidate's 7 days, all free with no preference unless overridden: week(tue={"available": False})."""
    keys = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    out = {}
    for i, k in enumerate(keys):
        out[MON + timedelta(days=i)] = {"available": True, "start": None, "end": None, "preference": 2, **overrides.get(k, {})}
    return out


def cand(id, roles=("barista",), max_hours=48, seniority=1, past=0.0, **days):
    return Candidate(id=id, roles=frozenset(roles), max_hours=max_hours, seniority=seniority, past_weekly_hours=past, days=week(**days))


def slot(key, day_offset=0, start="09:00", end="17:00", role="barista"):
    d = MON + timedelta(days=day_offset)
    return Slot(key, *bounds(d, time.fromisoformat(start), time.fromisoformat(end)), role)


def who(result):
    return {k: v[0] for k, v in result.items()}


class EngineHardRulesTests(SimpleTestCase):
    def test_respects_role(self):
        res = engine.generate([slot(0, role="chef")], [cand(1, roles=["barista"]), cand(2, roles=["chef"])])
        self.assertEqual(who(res), {0: 2})

    def test_anyone_slot_takes_any_role(self):
        res = engine.generate([slot(0, role="")], [cand(1, roles=["chef"])])
        self.assertEqual(who(res), {0: 1})

    def test_respects_unavailable_days(self):
        res = engine.generate([slot(0, day_offset=1)], [cand(1, tue={"available": False}), cand(2)])
        self.assertEqual(who(res), {0: 2})

    def test_respects_time_windows(self):
        morning_only = cand(1, mon={"start": "07:00", "end": "13:00"})
        res = engine.generate([slot(0, start="07:00", end="12:00"), slot(1, start="14:00", end="20:00")], [morning_only])
        self.assertEqual(who(res), {0: 1, 1: None})

    def test_never_exceeds_weekly_limit(self):
        slots = [slot(i, day_offset=i, start="09:00", end="17:00") for i in range(5)]  # 5 × 8h
        res = engine.generate(slots, [cand(1, max_hours=24)])
        self.assertEqual(sum(1 for s in res.values() if s[0] == 1), 3)

    def test_eleven_hour_rest_between_shifts(self):
        # Close at 23:00, open at 07:00 next day = 8h rest → illegal for one person.
        slots = [slot(0, 0, "15:00", "23:00"), slot(1, 1, "07:00", "15:00")]
        res = engine.generate(slots, [cand(1)])
        self.assertEqual(sorted(v[0] for v in res.values() if v[0]), [1])
        self.assertEqual(sum(1 for v in res.values() if v[0] is None), 1)
        # With a second person both get filled, by different people.
        res = engine.generate(slots, [cand(1), cand(2)])
        self.assertEqual(sorted(v[0] for v in res.values()), [1, 2])

    def test_overnight_shift_counts_for_rest(self):
        late = slot(0, 0, "18:00", "02:00")  # Mon 18:00 → Tue 02:00, 8h
        self.assertEqual(late.hours, 8)
        res = engine.generate([late, slot(1, 1, "10:00", "16:00")], [cand(1)])  # only 8h rest
        self.assertEqual(sum(1 for v in res.values() if v[0] == 1), 1)

    def test_no_double_booking_same_time(self):
        res = engine.generate([slot(0), slot(1)], [cand(1)])
        self.assertEqual(Counter(v[0] for v in res.values()), Counter({1: 1, None: 1}))

    def test_fixed_shifts_count_towards_limits(self):
        fixed = {1: [bounds(MON, time(9), time(17))]}
        res = engine.generate([slot(0, 0, "18:00", "22:00")], [cand(1), cand(2)], fixed)
        self.assertEqual(who(res), {0: 2})  # person 1 would have no rest and clash with nothing, but 1h gap < 11h

    def test_impossible_slot_left_unfilled(self):
        res = engine.generate([slot(0, role="sommelier")], [cand(1), cand(2)])
        self.assertEqual(res, {0: (None, None)})


class EngineScoringTests(SimpleTestCase):
    def test_prefers_keen_over_rather_not(self):
        res = engine.generate([slot(0)], [cand(1, mon={"preference": 1}), cand(2, mon={"preference": 3})])
        self.assertEqual(who(res), {0: 2})

    def test_spreads_hours_fairly(self):
        slots = [slot(i, day_offset=i, start="09:00", end="17:00") for i in range(6)]
        res = engine.generate(slots, [cand(1), cand(2), cand(3)])
        self.assertEqual(sorted(Counter(v[0] for v in res.values()).values()), [2, 2, 2])

    def test_fairness_uses_recent_history(self):
        res = engine.generate([slot(0)], [cand(1, past=35), cand(2, past=10)])
        self.assertEqual(who(res), {0: 2})

    def test_fairness_is_relative_to_each_persons_limit(self):
        # Part-timer (16h max) already at 8h this week is "fuller" than a full-timer at 16h of 40.
        slots = [slot(0, 0, "09:00", "17:00"), slot(1, 1, "09:00", "17:00"), slot(2, 2, "09:00", "17:00")]
        res = engine.generate(slots, [cand(1, max_hours=16), cand(2, max_hours=40, past=16)])
        self.assertEqual(Counter(v[0] for v in res.values()), Counter({2: 2, 1: 1}))

    def test_deterministic(self):
        slots = [slot(i, day_offset=i % 7, start=f"{8 + i % 3:02d}:00", end="16:00") for i in range(14)]
        cands = [cand(i) for i in range(1, 6)]
        self.assertEqual(engine.generate(slots, cands), engine.generate(slots, cands))

    def test_confidence_bounded(self):
        res = engine.generate([slot(0)], [cand(1, seniority=5, mon={"preference": 3})])
        self.assertLessEqual(res[0][1], engine.MAX_SCORE)
        self.assertGreater(res[0][1], 0)


class EngineBacktrackingTests(SimpleTestCase):
    def test_hardest_slot_first_avoids_rest_conflict(self):
        # Only Ana can do Saturday's late chef shift; she can't then open Sunday (7.5h rest).
        ana = cand(1, roles=["chef", "barista"], seniority=5)
        ben = cand(2, roles=["barista"])
        sun = slot(0, 6, "07:00", "12:00", "barista")
        sat_late = slot(1, 5, "17:00", "23:30", "chef")
        self.assertEqual(who(engine.generate([sun, sat_late], [ana, ben])), {0: 2, 1: 1})
        # Without Ben it's genuinely impossible to fill both — exactly one stays empty.
        res = engine.generate([sun, sat_late], [ana, cand(2, roles=["barista"], sun={"available": False})])
        self.assertEqual(sorted(v[0] for v in res.values() if v[0]), [1])

    def test_repair_when_greedy_paints_itself_into_a_corner(self):
        # Both slots look equally easy up front (2 people each), so ordering can't save us.
        # Greedy gives Ana (senior) the day barista shift; then the evening chef shift has no one:
        # Ana lacks rest, Cat is already at her limit from a hand-set shift. Repair moves the day
        # shift to Ben so Ana can take the evening.
        ana = cand(1, roles=["chef", "barista"], seniority=5)
        ben = cand(2, roles=["barista"])
        cat = cand(3, roles=["chef"], max_hours=8)
        day = slot(0, 0, "09:00", "17:00", "barista")
        evening = slot(1, 0, "18:00", "23:00", "chef")
        fixed = {3: [bounds(MON + timedelta(days=3), time(9), time(17))]}  # Cat's 8h, set by the owner
        res = engine.generate([day, evening], [ana, ben, cat], fixed)
        self.assertEqual(who(res), {0: 2, 1: 1})


class EnginePerformanceTests(SimpleTestCase):
    def test_fifty_staff_full_week_under_two_seconds(self):
        roles = ["barista", "cashier", "chef", "floor"]
        cands = [
            cand(i, roles=[roles[i % 4], roles[(i + 1) % 4]], max_hours=[16, 24, 40, 48][i % 4], seniority=1 + i % 5, past=i % 30)
            for i in range(1, 51)
        ]
        slots, key = [], 0
        for d in range(7):
            for start, end in [("06:00", "14:00"), ("10:00", "18:00"), ("14:00", "22:00"), ("17:00", "01:00")]:
                for role in roles:
                    for _ in range(2):
                        slots.append(slot(key, d, start, end, role))
                        key += 1
        t0 = timer.perf_counter()
        res = engine.generate(slots, cands)
        elapsed = timer.perf_counter() - t0
        self.assertLess(elapsed, 2.0, f"took {elapsed:.2f}s for {len(slots)} slots")
        self.assertEqual(len(res), len(slots))


# ---------- API ----------


class SchedulingAPITestBase(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.client.force_authenticate(self.owner)
        self.next_monday = monday_of(self.business.today()) + timedelta(weeks=1)
        self.ana = StaffMember.objects.create(
            business=self.business, name="Ana", phone="+447700900001", role_tags=["barista"], hourly_rate="12.00", seniority_level=3
        )
        self.ben = StaffMember.objects.create(
            business=self.business, name="Ben", phone="+447700900002", role_tags=["barista", "cashier"], hourly_rate="11.50"
        )

    def template(self, weekday=0, start="08:00", end="16:00", role="barista", headcount=1):
        res = self.client.post(
            "/api/scheduling/templates/", {"weekday": weekday, "start_time": start, "end_time": end, "role": role, "headcount": headcount}
        )
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def generate(self):
        return self.client.post("/api/scheduling/schedules/generate/", {"week_start": self.next_monday.isoformat()})


class TemplateTests(SchedulingAPITestBase):
    def test_create_normalises_and_validates(self):
        t = self.template(role="  Barista ")
        self.assertEqual(t["role"], "barista")
        self.assertEqual(t["start_time"], "08:00")
        res = self.client.post("/api/scheduling/templates/", {"weekday": 7, "start_time": "08:00", "end_time": "08:00"})
        self.assertIn("weekday", res.data)
        self.assertIn("end_time", self.client.post("/api/scheduling/templates/", {"weekday": 1, "start_time": "08:00", "end_time": "08:00"}).data)

    def test_overnight_template_allowed(self):
        self.template(start="18:00", end="01:00")

    def test_copy_day_replaces_targets(self):
        self.template(weekday=0, start="07:00", end="15:00", headcount=2)
        self.template(weekday=0, start="15:00", end="23:00", role="cashier")
        self.template(weekday=2, start="09:00", end="10:00")  # will be replaced
        res = self.client.post("/api/scheduling/templates/copy-day/", {"from_weekday": 0, "to_weekdays": [1, 2, 0]}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        by_day = Counter(t.weekday for t in ShiftTemplate.objects.all())
        self.assertEqual(by_day, Counter({0: 2, 1: 2, 2: 2}))
        self.assertFalse(ShiftTemplate.objects.filter(weekday=2, start_time=time(9)).exists())

    def test_isolated_per_business(self):
        t = self.template()
        self.client.force_authenticate(make_owner("other@x.co.uk", "Other"))
        self.assertEqual(self.client.get("/api/scheduling/templates/").data, [])
        self.assertEqual(self.client.delete(f"/api/scheduling/templates/{t['id']}/").status_code, 404)


class GenerateTests(SchedulingAPITestBase):
    def test_needs_templates(self):
        self.assertEqual(self.generate().status_code, 400)

    def test_generates_from_templates_with_costs(self):
        self.template(weekday=0, headcount=2)  # Mon 08-16 × 2 baristas
        self.template(weekday=1, role="cashier")  # Tue 08-16 cashier → only Ben
        res = self.generate()
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data
        self.assertEqual(data["status"], "draft")
        self.assertEqual(data["generated_by"], "ai")
        self.assertEqual(data["totals"]["shifts"], 3)
        self.assertEqual(data["totals"]["unfilled"], 0)
        mon = [s["staff_id"] for s in data["shifts"] if s["date"] == self.next_monday]
        self.assertEqual(sorted(mon), sorted([self.ana.id, self.ben.id]))
        tue = [s for s in data["shifts"] if s["date"] == self.next_monday + timedelta(days=1)]
        self.assertEqual(tue[0]["staff_id"], self.ben.id)
        # Ana 8h × £12 + Ben 16h × £11.50 = 96 + 184
        self.assertEqual(data["totals"]["cost"], "280.00")
        self.assertEqual(data["totals"]["hours"], 24)

    def test_uses_availability_and_time_off(self):
        self.template(weekday=0)
        Availability.submit(self.ana, {**default_days(), "mon": {"available": False, "start": None, "end": None, "preference": 2}}, week_start=self.next_monday)
        TimeOffRequest.objects.create(staff=self.ben, start_date=self.next_monday, end_date=self.next_monday, reason="x").decide(True, self.owner)
        data = self.generate().data
        self.assertEqual(data["totals"]["unfilled"], 1)
        self.assertEqual(data["shifts"][0]["warnings"], ["Nobody assigned"])

    def test_regenerate_keeps_overrides(self):
        self.template(weekday=0, headcount=2)
        first = self.generate().data
        shift_id = first["shifts"][0]["id"]
        self.client.patch(f"/api/scheduling/shifts/{shift_id}/", {"staff": self.ben.id})
        second = self.generate().data
        self.assertEqual(second["totals"]["shifts"], 2)  # override covers one template slot; not duplicated
        kept = [s for s in second["shifts"] if s["id"] == shift_id]
        self.assertEqual(kept[0]["staff_id"], self.ben.id)
        self.assertTrue(kept[0]["is_override"])
        other = [s for s in second["shifts"] if s["id"] != shift_id][0]
        self.assertEqual(other["staff_id"], self.ana.id)

    def test_published_week_cannot_be_regenerated(self):
        self.template()
        schedule_id = self.generate().data["id"]
        self.assertEqual(self.client.post(f"/api/scheduling/schedules/{schedule_id}/publish/").data["status"], "published")
        self.assertEqual(self.generate().status_code, 409)

    def test_past_week_rejected(self):
        self.template()
        res = self.client.post("/api/scheduling/schedules/generate/", {"week_start": (self.next_monday - timedelta(weeks=2)).isoformat()})
        self.assertEqual(res.status_code, 400)

    def test_list_returns_null_until_generated(self):
        res = self.client.get("/api/scheduling/schedules/")
        self.assertEqual(res.data["week_start"], self.next_monday)
        self.assertIsNone(res.data["schedule"])
        self.assertFalse(res.data["has_templates"])

    def test_fairness_uses_published_history(self):
        self.template(weekday=0)
        last_week = Schedule.objects.create(
            business=self.business, week_start_date=self.next_monday - timedelta(weeks=1), status=Schedule.Status.PUBLISHED
        )
        for d in range(5):
            Shift.objects.create(
                schedule=last_week, staff=self.ana, date=last_week.week_start_date + timedelta(days=d), start_time=time(8), end_time=time(16)
            )
        data = self.generate().data
        self.assertEqual(data["shifts"][0]["staff_id"], self.ben.id)  # Ana worked 40h last week


class OverrideTests(SchedulingAPITestBase):
    def setUp(self):
        super().setUp()
        self.template(weekday=0)
        self.schedule = self.generate().data

    def test_override_flags_problems_but_is_allowed(self):
        shift = self.schedule["shifts"][0]
        Availability.submit(self.ben, {**default_days(), "mon": {"available": False, "start": None, "end": None, "preference": 2}}, week_start=self.next_monday)
        res = self.client.patch(f"/api/scheduling/shifts/{shift['id']}/", {"staff": self.ben.id})
        self.assertEqual(res.status_code, 200, res.data)
        row = res.data["shifts"][0]
        self.assertEqual(row["staff_id"], self.ben.id)
        self.assertTrue(row["is_override"])
        self.assertEqual(row["warnings"], ["Unavailable that day"])
        self.assertEqual(res.data["totals"]["with_warnings"], 1)

    def test_unassign_and_add_and_delete(self):
        shift_id = self.schedule["shifts"][0]["id"]
        res = self.client.patch(f"/api/scheduling/shifts/{shift_id}/", {"staff": None}, format="json")
        self.assertEqual(res.data["totals"]["unfilled"], 1)

        res = self.client.post(
            "/api/scheduling/shifts/",
            {"schedule": self.schedule["id"], "date": self.next_monday.isoformat(), "start_time": "17:00", "end_time": "22:00", "staff": self.ana.id},
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["totals"]["shifts"], 2)

        res = self.client.delete(f"/api/scheduling/shifts/{shift_id}/")
        self.assertEqual(res.data["totals"]["shifts"], 1)

    def test_rest_and_clash_warnings(self):
        res = self.client.post(
            "/api/scheduling/shifts/",
            {"schedule": self.schedule["id"], "date": self.next_monday.isoformat(), "start_time": "20:00", "end_time": "23:00", "staff": self.schedule["shifts"][0]["staff_id"]},
        )
        late = [s for s in res.data["shifts"] if s["start_time"] == "20:00"][0]
        self.assertIn("Less than 11h rest between shifts", late["warnings"])

    def test_shift_must_be_in_week(self):
        res = self.client.post(
            "/api/scheduling/shifts/",
            {"schedule": self.schedule["id"], "date": (self.next_monday + timedelta(days=7)).isoformat(), "start_time": "08:00", "end_time": "12:00"},
        )
        self.assertIn("date", res.data)

    def test_cannot_assign_other_business_staff_or_touch_their_shifts(self):
        other_owner = make_owner("other@x.co.uk", "Other")
        stranger = StaffMember.objects.create(business=other_owner.business, name="Zed", phone="+447700900099")
        shift_id = self.schedule["shifts"][0]["id"]
        res = self.client.patch(f"/api/scheduling/shifts/{shift_id}/", {"staff": stranger.id})
        self.assertIn("staff", res.data)

        self.client.force_authenticate(other_owner)
        self.assertEqual(self.client.patch(f"/api/scheduling/shifts/{shift_id}/", {"staff": None}, format="json").status_code, 404)
        self.assertEqual(self.client.post(f"/api/scheduling/schedules/{self.schedule['id']}/publish/").status_code, 404)

    def test_candidates_ranked_with_reasons(self):
        shift = self.schedule["shifts"][0]
        url = f"/api/scheduling/schedules/{self.schedule['id']}/candidates/"
        res = self.client.get(url, {"date": shift["date"], "start": "08:00", "end": "16:00", "role": "cashier", "exclude": shift["id"]})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data[0]["staff_id"], self.ben.id)
        self.assertEqual(res.data[0]["problems"], [])
        self.assertEqual(res.data[1]["problems"], ["Not set up as cashier"])
        self.assertEqual(self.client.get(url).status_code, 400)


class PortalShiftsTests(SchedulingAPITestBase):
    def test_staff_see_only_their_published_shifts(self):
        self.template(weekday=0, headcount=2)
        schedule = self.generate().data
        url = f"/api/portal/{self.ana.magic_token}/shifts/"
        self.assertEqual(self.client.get(url).data, [])  # draft is private
        self.client.post(f"/api/scheduling/schedules/{schedule['id']}/publish/")
        self.client.force_authenticate(None)
        data = self.client.get(url).data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["start_time"], "08:00")
