import unittest

from is_production.production.onboarding.core import (
    normalize_internal_route,
    normalize_language,
    parse_step_keys,
    progress_summary,
    role_matches,
    validate_target_selector,
)
from is_production.production.onboarding.default_content import DEFAULT_LESSONS


class OnboardingRuleTests(unittest.TestCase):
    def test_language_normalization_and_direction(self):
        self.assertEqual(normalize_language("ar_SA"), "ar")
        self.assertEqual(normalize_language("ar-EG"), "ar")
        self.assertEqual(normalize_language("en-GB"), "en")
        self.assertEqual(normalize_language(None), "en")

    def test_internal_routes_are_canonicalized(self):
        self.assertEqual(normalize_internal_route("desk/hourly-production"), "/desk/hourly-production")
        self.assertEqual(normalize_internal_route("/desk/%68ourly-production"), "/desk/hourly-production")
        self.assertEqual(normalize_internal_route("/app/location?status=Open"), "/app/location?status=Open")
        self.assertEqual(normalize_internal_route(""), "")

    def test_external_and_traversal_routes_are_rejected(self):
        for route in (
            "https://example.com/desk/production",
            "javascript:alert(1)",
            "//example.com/desk/production",
            "/desk/../admin",
            "/desk//production",
            "/desk/%2e%2e/admin",
            "/desk/%2E%2E/admin",
            "/desk/%5c%5cevil",
            "/desk/production%3Fadmin=1",
            "/other/production",
            "/desk/production\nSet-Cookie: x",
        ):
            with self.subTest(route=route), self.assertRaises(ValueError):
                normalize_internal_route(route)

    def test_target_selectors_cannot_contain_markup(self):
        self.assertEqual(validate_target_selector("[data-fieldname='location']"), "[data-fieldname='location']")
        self.assertEqual(validate_target_selector(""), "")
        for selector in ("<script>alert(1)</script>", "div>script", "div\nscript"):
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                validate_target_selector(selector)

    def test_role_visibility(self):
        self.assertTrue(role_matches(["Production User"], []))
        self.assertTrue(role_matches(["Production User"], ["All"]))
        self.assertTrue(role_matches(["Production User"], ["Production Manager", "Production User"]))
        self.assertFalse(role_matches(["Production User"], ["System Manager"]))
        self.assertFalse(role_matches([], ["System Manager"]))

    def test_progress_parser_is_defensive(self):
        self.assertEqual(parse_step_keys('["a", "a", 2, "b"]'), ["a", "b"])
        self.assertEqual(parse_step_keys("not-json"), [])
        self.assertEqual(parse_step_keys({"a": 1}), [])

    def test_progress_summary_ignores_stale_step_keys(self):
        steps = [{"name": "one"}, {"name": "two"}, {"name": "three"}]
        result = progress_summary(steps, '["one", "removed"]', '["two"]', "In progress")
        self.assertEqual(result["completed_steps"], 1)
        self.assertEqual(result["skipped_steps"], 1)
        self.assertEqual(result["outstanding_steps"], 1)
        self.assertEqual(result["percentage"], 33)
        self.assertEqual(result["completed_keys"], ["one"])
        self.assertEqual(result["status"], "In progress")

    def test_progress_summary_completion_and_skip_are_distinct(self):
        steps = [{"name": "one"}, {"name": "two"}]
        completed = progress_summary(steps, ["one", "two"], [], "In progress")
        self.assertEqual(completed["status"], "Completed")
        self.assertEqual(completed["percentage"], 100)
        skipped = progress_summary(steps, [], ["one", "two"], "Skipped")
        self.assertEqual(skipped["status"], "Skipped")
        self.assertEqual(skipped["completed_steps"], 0)
        self.assertEqual(skipped["outstanding_steps"], 0)
        mixed = progress_summary(steps, ["one"], ["two"], "In progress")
        self.assertEqual(mixed["status"], "Completed")
        self.assertEqual(mixed["completed_steps"], 1)
        self.assertEqual(mixed["skipped_steps"], 1)
        self.assertEqual(mixed["outstanding_steps"], 0)
        self.assertEqual(mixed["percentage"], 50)

    def test_starter_content_is_bilingual_and_routable(self):
        names = set()
        for lesson in DEFAULT_LESSONS:
            self.assertNotIn(lesson["name"], names)
            names.add(lesson["name"])
            normalize_internal_route(lesson["route"])
            self.assertTrue(lesson["title_en"].strip())
            self.assertTrue(lesson["title_ar"].strip())
            sequences = set()
            for step in lesson["steps"]:
                self.assertNotIn(step["sequence"], sequences)
                sequences.add(step["sequence"])
                for field in ("title_en", "title_ar", "body_en", "body_ar"):
                    self.assertTrue(step[field].strip(), (lesson["name"], field))
                self.assertEqual(bool(step.get("action_label_en")), bool(step.get("action_label_ar")))
                self.assertEqual(bool(step.get("example_en")), bool(step.get("example_ar")))
                validate_target_selector(step.get("target_selector"))
                normalize_internal_route(step.get("action_route"))


if __name__ == "__main__":
    unittest.main()
