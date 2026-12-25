import unittest

from is_production.production.controllers.fuel import litres


class TestFuelUnits(unittest.TestCase):
    def test_literal_and_short_litre_units(self):
        for unit in ("L", "litre", "litres", "liter", "liters", " L "):
            with self.subTest(unit=unit):
                self.assertEqual(litres("12.5", unit), 12.5)

    def test_zero_is_valid(self):
        self.assertEqual(litres(0, "L"), 0.0)

    def test_invalid_values_are_rejected(self):
        for value, unit in ((True, "L"), (-1, "L"), ("NaN", "L"), ("inf", "L"), ("abc", "L"), (10, "gal"), (10, "")):
            with self.subTest(value=value, unit=unit):
                with self.assertRaises(ValueError):
                    litres(value, unit)


if __name__ == "__main__":
    unittest.main()
