import random
import time as timer
from datetime import date, time, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from apps.availability.models import monday_of
from apps.prediction import ml
from apps.prediction.csv_import import CsvImportError, parse_demand_csv
from apps.prediction.holidays import bank_holidays, easter_sunday
from apps.prediction.models import DemandData, DemandModel
from apps.prediction.services import import_csv, recommendations, train_for
from apps.scheduling import engine
from apps.scheduling.models import ShiftTemplate
from apps.staff.models import StaffMember
from config.celery import app as celery_app

from .helpers import BaseAPITest, make_owner
from .test_scheduling import cand, slot


def setUpModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = True


def tearDownModule():
    celery_app.conf.CELERY_TASK_ALWAYS_EAGER = False


def cafe_demand(d: date, hour: int, noise: random.Random | None = None) -> float:
    """A believable cafe: open 7–19, breakfast & lunch peaks, busier weekends, very busy Friday evening."""
    shape = {7: 20, 8: 45, 9: 35, 10: 25, 11: 30, 12: 50, 13: 45, 14: 25, 15: 20, 16: 20, 17: 25, 18: 30}
    v = shape[hour]
    if d.weekday() >= 5:
        v *= 1.5
    if d.weekday() == 4 and hour >= 16:
        v *= 2.0
    if noise:
        v *= noise.uniform(0.9, 1.1)
    return round(v, 1)


def cafe_history(weeks: int, end: date, seed: int = 1, weekly_growth: float = 0.0) -> ml.History:
    rng = random.Random(seed)
    start = end - timedelta(days=7 * weeks - 1)
    return {
        (start + timedelta(days=i), h): round(cafe_demand(start + timedelta(days=i), h, rng) * (1 + weekly_growth * (i // 7)), 1)
        for i in range(7 * weeks)
        for h in range(7, 19)
    }


class BankHolidayTests(SimpleTestCase):
    def test_easter(self):
        self.assertEqual([easter_sunday(y) for y in (2024, 2025, 2026, 2027)], [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28)])

    def test_england_and_wales_2026(self):
        expected = {date(2026, m, d) for m, d in [(1, 1), (4, 3), (4, 6), (5, 4), (5, 25), (8, 31), (12, 25), (12, 28)]}
        self.assertEqual(bank_holidays(2026), expected)  # Boxing Day is a Saturday → Mon 28th

    def test_christmas_substitutes(self):
        self.assertTrue({date(2027, 12, 27), date(2027, 12, 28)} <= bank_holidays(2027))  # Sat/Sun
        self.assertTrue({date(2022, 12, 26), date(2022, 12, 27)} <= bank_holidays(2022))  # Sun/Mon
        self.assertIn(date(2022, 1, 3), bank_holidays(2022))  # New Year on Saturday


class CsvImportTests(SimpleTestCase):
    def test_hourly_iso(self):
        r = parse_demand_csv(b"date,hour,sales\n2026-10-12,9,120.50\n2026-10-12,10,80\n")
        self.assertEqual(r.hourly, {(date(2026, 10, 12), 9): 120.5, (date(2026, 10, 12), 10): 80.0})

    def test_uk_transactions_summed_per_hour(self):
        raw = "Transaction Time,Amount\n12/10/2026 09:05,£3.20\n12/10/2026 09:40,\"£1,004.80\"\n12/10/2026 10:01,£2.00\n".encode()
        r = parse_demand_csv(raw)
        self.assertEqual(r.hourly[(date(2026, 10, 12), 9)], 1008.0)  # day-first, £ and commas stripped
        self.assertEqual(r.hourly[(date(2026, 10, 12), 10)], 2.0)

    def test_counts_rows_without_a_value_column(self):
        r = parse_demand_csv(b"timestamp,item\n2026-10-12T09:01:00,latte\n2026-10-12T09:15:00,tea\n2026-10-12T11:00:00Z,cake\n")
        self.assertEqual(r.hourly[(date(2026, 10, 12), 9)], 2)
        self.assertEqual(r.hourly[(date(2026, 10, 12), 12)], 1)  # 11:00 UTC is 12:00 in London (BST)

    def test_semicolon_and_am_pm(self):
        r = parse_demand_csv(b"Date;Time;Covers\n12/10/2026;2:30 PM;14\n")
        self.assertEqual(r.hourly, {(date(2026, 10, 12), 14): 14.0})

    def test_bad_rows_reported_good_rows_kept(self):
        r = parse_demand_csv(b"date,hour,sales\n2026-10-12,9,10\nnot a date,9,5\n2026-10-12,25,5\n2026-10-12,10,abc\n")
        self.assertEqual(len(r.hourly), 1)
        self.assertEqual((r.rows_read, r.rows_skipped), (4, 3))
        self.assertEqual(len(r.errors), 3)
        self.assertIn("Row 3", r.errors[0])

    def test_unusable_files(self):
        for raw, msg in [
            (b"", "empty"),
            (b"product,price\nlatte,3\n", "date column"),
            (b"date,sales\n2026-10-12,500\n2026-10-13,600\n", "no times"),
            (b"x" * (5 * 1024 * 1024 + 1), "5 MB"),
        ]:
            with self.subTest(msg), self.assertRaisesMessage(CsvImportError, msg):
                parse_demand_csv(raw)


class ForecastTests(SimpleTestCase):
    END = date(2026, 10, 4)  # a Sunday

    def test_averages_until_four_weeks_of_data(self):
        f = ml.train(cafe_history(3, self.END))
        self.assertEqual((f.method, f.days), ("average", 21))
        preds = ml.predict(f, cafe_history(3, self.END), date(2026, 10, 5), date(2026, 10, 11))
        self.assertEqual(len(preds), 7 * 12)

    def test_learns_weekly_pattern(self):
        # A steady business is just weekly pattern + noise; plain averages may legitimately win.
        hist = cafe_history(10, self.END)
        f = ml.train(hist)
        self.assertLess(f.mae_pct, 15)
        mon = date(2026, 10, 5)
        preds = ml.predict(f, hist, mon, mon + timedelta(days=6))
        fri_evening = preds[(mon + timedelta(days=4), 17)]
        tue_afternoon = preds[(mon + timedelta(days=1), 15)]
        self.assertGreater(fri_evening, 2 * tue_afternoon)
        for key in [(mon + timedelta(days=4), 17), (mon + timedelta(days=5), 12), (mon, 8)]:
            self.assertAlmostEqual(preds[key], cafe_demand(*key), delta=cafe_demand(*key) * 0.2)

    def test_model_beats_averages_for_a_growing_business(self):
        # 4% more custom every week: averages lag behind, last-week/rolling features keep up.
        hist = cafe_history(12, self.END, weekly_growth=0.04)
        f = ml.train(hist)
        self.assertEqual(f.method, "model")
        mon = self.END + timedelta(days=1)
        preds = ml.predict(f, hist, mon, mon + timedelta(days=6))
        actual_next_week = cafe_demand(mon + timedelta(days=5), 12) * (1 + 0.04 * 12)
        self.assertGreater(preds[(mon + timedelta(days=5), 12)], f.means[(5, 12)])  # above the stale average
        self.assertAlmostEqual(preds[(mon + timedelta(days=5), 12)], actual_next_week, delta=actual_next_week * 0.2)

    def test_forecasts_weeks_ahead_and_only_open_hours(self):
        hist = cafe_history(8, self.END)
        f = ml.train(hist)
        start = self.END + timedelta(days=22)  # 3 weeks out: lags come from earlier forecasts
        preds = ml.predict(f, hist, start, start + timedelta(days=6))
        self.assertEqual({h for _, h in preds}, set(range(7, 19)))
        self.assertTrue(all(v >= 0 for v in preds.values()))

    def test_trains_fast_enough_for_a_request(self):
        hist = cafe_history(26, self.END)  # six months
        t0 = timer.perf_counter()
        f = ml.train(hist)
        ml.predict(f, hist, self.END + timedelta(days=1), self.END + timedelta(days=14))
        self.assertLess(timer.perf_counter() - t0, 10)

    def test_level_is_relative_to_a_busy_hour(self):
        f = ml.train(cafe_history(5, self.END))
        self.assertEqual(f.level(f.scale * 2), 1.0)
        self.assertAlmostEqual(f.level(f.scale / 2), 0.5)


class EngineDemandTests(SimpleTestCase):
    def test_short_staffed_leaves_the_quiet_shift_empty(self):
        # Same difficulty; the quiet one is earlier in the week so plain ordering would fill it first.
        quiet = engine.Slot(0, slot(0, 0).start, slot(0, 0).end, "barista", demand=0.2)
        busy = engine.Slot(1, slot(1, 1).start, slot(1, 1).end, "barista", demand=0.9)
        res = engine.generate([quiet, busy], [cand(1, max_hours=8)])
        self.assertEqual({k: v[0] for k, v in res.items()}, {0: None, 1: 1})


class PredictionAPITests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = make_owner()
        self.business = self.owner.business
        self.client.force_authenticate(self.owner)
        self.next_monday = monday_of(self.business.today()) + timedelta(weeks=1)

    def upload(self, hist: ml.History):
        lines = ["date,hour,sales"] + [f"{d.isoformat()},{h},{v}" for (d, h), v in sorted(hist.items())]
        f = SimpleUploadedFile("sales.csv", "\n".join(lines).encode(), content_type="text/csv")
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/predict/upload/", {"file": f}, format="multipart")

    def test_works_with_no_data(self):
        self.assertFalse(self.client.get("/api/predict/").data["has_data"])
        week = self.client.get("/api/predict/week/").data
        self.assertEqual((week["enabled"], week["hours"]), (False, []))

    def test_upload_trains_and_forecasts(self):
        res = self.upload(cafe_history(6, self.business.today() - timedelta(days=1)))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["hours_imported"], 6 * 7 * 12)
        status = self.client.get("/api/predict/").data
        self.assertEqual((status["days_of_data"], status["training"]), (42, False))
        self.assertIn(status["method"], ("model", "average"))
        self.assertTrue(DemandData.objects.filter(predicted_demand__isnull=False, actual_demand__isnull=True).exists())

        week = self.client.get(f"/api/predict/week/?week={self.next_monday.isoformat()}").data
        self.assertTrue(week["enabled"])
        self.assertEqual(len(week["hours"]), 7 * 12)
        self.assertTrue(all(0 <= h["level"] <= 1 for h in week["hours"]))

    def test_reupload_replaces_rather_than_doubles(self):
        hist = {(date(2026, 9, 1), 9): 10.0}
        self.upload(hist)
        self.upload(hist)
        self.assertEqual(DemandData.objects.get(actual_demand__isnull=False).actual_demand, 10.0)

    def test_bad_file_rejected(self):
        f = SimpleUploadedFile("x.csv", b"product,price\nlatte,3\n")
        res = self.client.post("/api/predict/upload/", {"file": f}, format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("date column", res.data["detail"])
        self.assertEqual(self.client.post("/api/predict/upload/", {}, format="multipart").status_code, 400)

    def test_delete_starts_over(self):
        self.upload(cafe_history(2, self.business.today()))
        self.assertTrue(self.client.delete("/api/predict/").data["has_data"] is False)
        self.assertFalse(DemandModel.objects.exists())

    def test_isolated_per_business(self):
        self.upload(cafe_history(2, self.business.today()))
        self.client.force_authenticate(make_owner("other@x.co.uk", "Other"))
        self.assertFalse(self.client.get("/api/predict/").data["has_data"])
        self.assertFalse(self.client.get("/api/predict/week/").data["enabled"])


class RecommendationTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.business = make_owner().business
        self.week = monday_of(self.business.today()) + timedelta(weeks=1)
        # Same staffing all week (2 people 7–19) — but Friday evening is twice as busy.
        for wd in range(7):
            ShiftTemplate.objects.create(business=self.business, weekday=wd, start_time=time(7), end_time=time(19), headcount=2)

    def test_flags_busy_friday_evening_and_quiet_spells(self):
        preds = {(self.week + timedelta(days=i), h): cafe_demand(self.week + timedelta(days=i), h) for i in range(7) for h in range(7, 19)}
        recs = recommendations(self.business, self.week, preds)
        under = [r for r in recs if r["kind"] == "under"]
        friday = self.week + timedelta(days=4)
        fri_evening = next(r for r in under if r["date"] == friday and r["start_hour"] <= 17 < r["end_hour"])
        self.assertGreaterEqual(fri_evening["needed"], 3)
        self.assertEqual(fri_evening["scheduled"], 2)
        self.assertEqual(fri_evening["source"], "usual shifts")
        # Flat staffing is too thin at every lunch peak too, and too generous mid-afternoon on weekdays.
        self.assertTrue(any(r["start_hour"] <= 12 < r["end_hour"] for r in under))
        self.assertTrue(any(r["kind"] == "over" for r in recs) or len(under) > 1)
        self.assertEqual(recs[0]["kind"], "under")  # most urgent first

    def test_nothing_when_staffing_matches_demand(self):
        preds = {(self.week + timedelta(days=i), h): 20.0 for i in range(7) for h in range(7, 19)}
        self.assertEqual(recommendations(self.business, self.week, preds), [])

    def test_generate_uses_forecast(self):
        StaffMember.objects.create(business=self.business, name="Solo", phone="+447700900001", max_hours_week=12)
        hist = cafe_history(5, self.business.today() - timedelta(days=1))
        DemandData.objects.bulk_create([DemandData(business=self.business, date=d, hour=h, actual_demand=v) for (d, h), v in hist.items()])
        train_for(self.business)
        from apps.scheduling.services import generate_schedule

        schedule = generate_schedule(self.business, self.week)
        # Only 12h available: the one 12h shift filled should be on a weekend (busiest days).
        filled = schedule.shifts.filter(staff__isnull=False)
        self.assertEqual(filled.count(), 1)
        self.assertGreaterEqual(filled.get().date.weekday(), 4)
