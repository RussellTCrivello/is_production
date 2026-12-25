from datetime import datetime
import unittest

from is_production.production.controllers.pbm import get_adt_availability_segments


class TestAppOwnedPBMsegments(unittest.TestCase):
    def setUp(self):
        self.assets = [
            {"name": "A1", "asset_name": "A1", "asset_category": "ADT"},
            {"name": "A2", "asset_name": "A2", "asset_category": "ADT"},
        ]
        self.start = datetime(2026, 10, 12, 6)
        self.end = datetime(2026, 10, 12, 7)
        self.now = datetime(2026, 10, 12, 8)

    def segments(self, breakdowns=(), **kwargs):
        return get_adt_availability_segments(
            {"A1", "A2"}, self.assets, breakdowns, self.start, self.end, self.now, **kwargs
        )

    def record(self, asset="A1", start="2026-10-12 06:00:00", end="2026-10-12 06:30:00", **values):
        return {
            "asset_name": asset,
            "downtime_type": "Breakdown",
            "breakdown_start_datetime": start,
            "resolved_datetime": end,
            "open_closed": "Closed",
            "docstatus": 0,
            "exclude_from_au": 0,
            **values,
        }

    def test_no_downtime_is_green_for_both_half_hours(self):
        segments = self.segments()
        self.assertEqual([row["category"] for row in segments], ["green", "green"])
        self.assertEqual([row["available"] for row in segments], [2, 2])

    def test_one_and_two_unavailable_assets_have_distinct_risk_levels(self):
        one = self.segments([self.record()])
        self.assertEqual([row["category"] for row in one], ["orange", "green"])
        self.assertEqual(one[0]["available"], 1)
        two = self.segments([self.record(), self.record(asset="A2")])
        self.assertEqual([row["category"] for row in two], ["red", "green"])
        self.assertEqual(two[0]["available"], 0)

    def test_open_breakdown_is_unavailable_not_unknown(self):
        row = self.record(end=None, open_closed="Open")
        segments = self.segments([row])
        self.assertEqual(segments[0]["category"], "orange")
        self.assertFalse(segments[0]["unknown"])

    def test_unresolved_record_without_open_status_is_unknown(self):
        row = self.record(end=None, open_closed="")
        segments = self.segments([row])
        self.assertEqual(segments[0]["category"], "unknown")
        self.assertIsNone(segments[0]["available"])

    def test_future_part_of_current_half_hour_is_neutral(self):
        segments = get_adt_availability_segments(
            {"A1", "A2"}, self.assets, [], self.start, self.end,
            datetime(2026, 10, 12, 6, 15),
        )
        self.assertEqual(
            [(row["start_minute"], row["end_minute"], row["category"]) for row in segments],
            [(0, 15, "green"), (15, 30, "unknown"), (30, 60, "unknown")],
        )

    def test_unknown_roster_is_neutral(self):
        segments = get_adt_availability_segments(
            None, self.assets, [], self.start, self.end, self.now,
        )
        self.assertEqual([row["category"] for row in segments], ["unknown"])

    def test_excluded_records_can_be_included_explicitly(self):
        row = self.record(exclude_from_au=1)
        self.assertEqual(self.segments([row])[0]["category"], "green")
        self.assertEqual(self.segments([row], include_excluded=True)[0]["category"], "orange")

    def test_overlapping_records_do_not_double_count_an_asset(self):
        rows = [
            self.record(start="2026-10-12 06:00:00", end="2026-10-12 06:20:00"),
            self.record(start="2026-10-12 06:10:00", end="2026-10-12 06:40:00"),
        ]
        segments = self.segments(rows)
        self.assertEqual(segments[0]["unavailable"], 1)
        self.assertEqual(segments[0]["available"], 1)

    def test_invalid_asset_category_returns_unknown(self):
        assets = [dict(self.assets[0], asset_category="Excavator"), self.assets[1]]
        segments = get_adt_availability_segments(
            {"A1", "A2"}, assets, [], self.start, self.end, self.now,
        )
        self.assertEqual([row["category"] for row in segments], ["unknown"])


if __name__ == "__main__":
    unittest.main()
