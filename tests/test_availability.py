import unittest

from is_production.production.controllers import availability


class TestApplicationOwnedAvailability(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "required_hours": 10, "availability_available_hours": 8,
                "utilisation_available_hours": 8, "work_hours": 4, "actual_hours": 4,
                "planned_downtime": 1, "pbm_elapsed_time": 2,
                "pbm_startup_fatigue_time": 0, "pbm_sunday_time": 0,
                "planned_maintenance_hours": 1, "breakdown_hours": 1, "pbm_total_downtime": 2,
            },
            {
                "required_hours": 30, "availability_available_hours": 30,
                "utilisation_available_hours": 30, "work_hours": 15, "actual_hours": 15,
                "planned_downtime": 2, "pbm_elapsed_time": 3,
                "pbm_startup_fatigue_time": 1, "pbm_sunday_time": 0,
                "planned_maintenance_hours": 2, "breakdown_hours": 1, "pbm_total_downtime": 3,
            },
            {
                "required_hours": 10, "availability_available_hours": 0,
                "utilisation_available_hours": 0, "work_hours": 0, "actual_hours": 0,
                "invalid_pre_use": True,
            },
        ]

    def test_summary_is_hour_weighted_and_excludes_invalid_preuse_hours(self):
        summary = availability.build_summary_row(self.rows, indent=0)
        self.assertEqual(summary["required_hours"], 40)
        self.assertEqual(summary["availability_percentage"], 95)
        self.assertEqual(summary["utilisation_percentage"], 50)
        self.assertEqual(summary["invalid_pre_use_status"], "")

    def test_all_invalid_rows_have_no_valid_preuse_status(self):
        summary = availability.build_summary_row([self.rows[-1]], indent=0)
        self.assertEqual(summary["invalid_pre_use_status"], "No valid Pre-Use")
        self.assertIsNone(summary["availability_percentage"])
        self.assertIsNone(summary["utilisation_percentage"])

    def test_percentage_basis_preserves_none_and_rounds_to_three_decimals(self):
        rows = [{"availability_percentage": 95, "utilisation_percentage": None}]
        availability.apply_au_percentage_basis(rows, "85% A & U")
        self.assertEqual(rows, [{"availability_percentage": 80.75, "utilisation_percentage": None}])
        availability.apply_au_percentage_basis(rows, "100% A & U")
        self.assertEqual(rows[0]["availability_percentage"], 80.75)

    def test_pbm_hours_are_aggregated_in_whole_minutes(self):
        rows = [dict(self.rows[0], pbm_elapsed_time=1 / 60), dict(self.rows[1], pbm_elapsed_time=1 / 60)]
        summary = availability.build_summary_row(rows, indent=0)
        self.assertEqual(summary["pbm_elapsed_time"], round(2 / 60, 3))

    def test_rounding_preserves_missing_percentages(self):
        row = {"required_hours": "1,234.56789", "availability_percentage": None}
        availability.round_engine_row(row)
        self.assertEqual(row["required_hours"], 1234.568)
        self.assertIsNone(row["availability_percentage"])


if __name__ == "__main__":
    unittest.main()
