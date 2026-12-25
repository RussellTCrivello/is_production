from datetime import datetime, time, timedelta
import unittest

from is_production.production.controllers import adt_hourly_productivity as report


class TestAppOwnedADTHourlyProductivity(unittest.TestCase):
    def setUp(self):
        self.assets = [
            {"name": "ADT04", "asset_name": "ADT04", "location": "Koppie"},
            {"name": "ADT05", "asset_name": "ADT05", "location": "Koppie"},
        ]

    def build(self, shift="Day", breakdowns=(), production=(), excavators=(), planned=(), factors=()):
        return report.build_report(
            "2026-09-28", shift, "Koppie", self.assets, breakdowns, production,
            excavators, planned, factors,
        )

    def test_shift_buckets_and_midnight(self):
        day = self.build()["hours"]
        self.assertEqual(len(day), 12)
        self.assertEqual((day[0]["label"], day[-1]["label"]), ("06:00–07:00", "17:00–18:00"))
        night = self.build("Night")["hours"]
        self.assertEqual((night[0]["label"], night[6]["label"], night[-1]["label"]),
                         ("18:00–19:00", "00:00–01:00", "05:00–06:00"))
        self.assertEqual(night[6]["start"], "2026-09-29 00:00:00")

    def test_current_shift_boundaries(self):
        self.assertEqual(report.current_shift(datetime(2026, 9, 29, 2)),
                         {"date": "2026-09-28", "shift": "Night"})
        self.assertEqual(report.current_shift(datetime(2026, 9, 29, 6)),
                         {"date": "2026-09-29", "shift": "Day"})
        self.assertEqual(report.current_shift(datetime(2026, 9, 29, 18)),
                         {"date": "2026-09-29", "shift": "Night"})

    def test_clock_values_accept_frappe_time_and_timedelta(self):
        self.assertEqual(report._clock_time("06:23:00"), time(6, 23))
        self.assertEqual(report._clock_time(timedelta(hours=6, minutes=23)), time(6, 23))
        self.assertIsNone(report._clock_time("not-a-time"))
        self.assertIsNone(report._clock_time(timedelta(days=1)))

    def test_production_hour_rejects_invalid_slots(self):
        self.assertEqual(report._production_hour("06:00-07:00", "Day"), 0)
        self.assertEqual(report._production_hour("0:00-1:00", "Night"), 6)
        self.assertIsNone(report._production_hour("06:00-08:00", "Day"))
        self.assertIsNone(report._production_hour("18:00-19:00", "Day"))

    def test_full_availability_and_load_aggregation(self):
        production = [
            {"hour_slot": "06:00-07:00", "asset_name_truck": "ADT04", "loads": 15},
            {"hour_slot": "6:00-7:00", "asset_name_truck": "ADT04", "loads": 2},
            {"hour_slot": "06:00-07:00", "asset_name_truck": "ADT05", "loads": 1},
        ]
        data = self.build(production=production)
        self.assertEqual(data["hours"][0]["available"], 2)
        self.assertEqual(data["hours"][0]["loads"], 18)
        self.assertEqual(data["hours"][0]["utilised"], 2)
        self.assertEqual(data["summary"]["adts_utilised"], 2)

    def test_overlapping_breakdowns_are_merged_not_double_counted(self):
        breakdowns = [
            {"asset_name": "ADT04", "breakdown_start_datetime": "2026-09-28 06:00:00",
             "resolved_datetime": "2026-09-28 06:40:00"},
            {"asset_name": "ADT04", "breakdown_start_datetime": "2026-09-28 06:20:00",
             "resolved_datetime": "2026-09-28 07:00:00"},
        ]
        data = self.build(breakdowns=breakdowns)
        self.assertEqual(data["hours"][0]["available"], 1)
        self.assertEqual(data["details"][0]["availability_status"], "unavailable")

    def test_breakdown_spans_buckets(self):
        breakdowns = [{"asset_name": "ADT04", "breakdown_start_datetime": "2026-09-28 06:20:00",
                       "resolved_datetime": "2026-09-28 08:40:00"}]
        rows = self.build(breakdowns=breakdowns)["hours"]
        self.assertAlmostEqual(rows[0]["available"], 1 + 20 / 60)
        self.assertEqual(rows[1]["available"], 1)
        self.assertAlmostEqual(rows[2]["available"], 1 + 20 / 60)
        self.assertEqual(self.build(breakdowns=breakdowns)["details"][0]["availability_status"], "partial")

    def test_unavailable_seconds_is_capped_at_one_hour(self):
        start = datetime(2026, 9, 28, 6)
        end = start + timedelta(hours=1)
        intervals = [(start - timedelta(hours=1), end + timedelta(hours=1))]
        self.assertEqual(report._unavailable_seconds(intervals, start, end), 3600)

    def test_other_site_assets_are_excluded(self):
        assets = self.assets + [{"name": "ADT99", "asset_name": "ADT99", "location": "Gwab"}]
        production = [{"hour_slot": "06:00-07:00", "asset_name_truck": "ADT99", "loads": 9}]
        data = report.build_report("2026-09-28", "Day", "Koppie", assets, [], production)
        self.assertEqual(data["summary"]["adts_at_site"], 2)
        self.assertEqual(data["hours"][0]["loads"], 0)

    def test_excavator_events_are_deduplicated_and_bucketed(self):
        production = [
            {"hour_slot": "06:00-07:00", "asset_name_shoval": "EX019", "asset_name_truck": "ADT04",
             "loads": 0, "exc_start_load_time": "06:23:00", "exc_end_load_time": "17:14:00"},
            {"hour_slot": "07:00-08:00", "asset_name_shoval": "EX019", "asset_name_truck": "ADT04",
             "loads": 0, "exc_start_load_time": "06:23:00", "exc_end_load_time": "17:14:00"},
        ]
        data = self.build(production=production)
        self.assertEqual(data["excavators"], [{
            "excavator": "EX019", "first_load_time": "06:23", "first_load_hour": "06:00–07:00",
            "last_load_time": "17:14", "last_load_hour": "17:00–18:00",
        }])
        self.assertEqual(sum(len(h["first_load_events"]) for h in data["hours"]), 1)
        self.assertEqual(sum(len(h["last_load_events"]) for h in data["hours"]), 1)

    def test_target_factors_average_materials_and_report_missing_models(self):
        planned = [{"name": "ADT04", "item_name": "Model A"},
                   {"name": "ADT05", "item_name": "Model Missing"}]
        factors = [{"item_name": "Model A", "mat_type": "Softs", "tub_factor": 14},
                   {"item_name": "Model A", "mat_type": "Hards", "tub_factor": 16},
                   {"item_name": "Model Missing", "mat_type": "Coal", "tub_factor": 0}]
        data = self.build(planned=planned, factors=factors)
        self.assertEqual(data["hours"][0]["target_loads"], round(55 / 15, 1))
        self.assertEqual(data["missing_tub_factors"], ["ADT05"])
        self.assertEqual([data["hours"][i]["target_bcm"] for i in (0, 1, 11)], [55, 220, 165])

    def test_conflicting_factors_make_model_unavailable(self):
        planned = [{"name": "ADT04", "asset_name": "ADT04", "item_name": "Model A"}]
        factors = [{"item_name": "Model A", "mat_type": "Softs", "tub_factor": 14},
                   {"item_name": "Model A", "mat_type": "Hards", "tub_factor": 15},
                   {"item_name": "Model A", "mat_type": "Coal", "tub_factor": 16},
                   {"item_name": "Model A", "mat_type": "Coal", "tub_factor": 17}]
        data = self.build(planned=planned, factors=factors)
        self.assertIsNone(data["hours"][0]["target_loads"])
        self.assertEqual(data["missing_tub_factors"], ["ADT04"])


if __name__ == "__main__":
    unittest.main()
