"""Unit tests for onboarding service logic with an isolated Frappe API double.

These tests do not require or claim a Frappe site/database.  Real installation
and permission integration tests remain a separate requirement.
"""

import importlib
import json
import sys
import types
import unittest
from types import SimpleNamespace


class DoesNotExistError(Exception):
    pass


class PermissionError(Exception):
    pass


class ValidationError(Exception):
    pass


class FakeRow:
    def __init__(self, values):
        self.__dict__.update(values)

    def get(self, key, default=None):
        return self.__dict__.get(key, default)

    def set(self, key, value):
        self.__dict__[key] = value


class FakeDoc(FakeRow):
    def __init__(self, fake, values):
        values = dict(values)
        self.fake = fake
        self.doctype = values.pop("doctype")
        self.name = values.pop("name", None)
        super().__init__(values)
        for field in ("roles", "steps"):
            rows = self.__dict__.get(field) or []
            converted = []
            for index, row in enumerate(rows, 1):
                if isinstance(row, FakeDoc):
                    converted.append(row)
                else:
                    child = FakeDoc(fake, {"doctype": "Onboarding Lesson Role" if field == "roles" else "Onboarding Lesson Step", **row})
                    child.name = child.name or f"{field}-row-{index}"
                    child.parent = self.name
                    child.parenttype = self.doctype
                    converted.append(child)
            self.__dict__[field] = converted

    def insert(self, ignore_permissions=False, set_name=None, **kwargs):
        if set_name:
            self.name = set_name
        if not self.name:
            self.name = self.doctype if self.doctype == "Onboarding Settings" else f"{self.doctype}-{self.fake.counter}"
            self.fake.counter += 1
        self.fake.store.setdefault(self.doctype, {})[self.name] = self
        return self

    def save(self, ignore_permissions=False, **kwargs):
        self.fake.store.setdefault(self.doctype, {})[self.name] = self
        return self

    def required_steps_done(self):
        if self.doctype == "Module Onboarding":
            return bool(self.get("required_done", 0))
        raise AssertionError("Only native Module Onboarding uses this fake method")


class FakeDB:
    def __init__(self, fake):
        self.fake = fake

    def exists(self, doctype, name=None, **kwargs):
        if doctype == "DocType":
            return name in self.fake.known_doctypes
        if isinstance(name, dict):
            for doc in self.fake.store.get(doctype, {}).values():
                if all(doc.get(key) == value for key, value in name.items()):
                    return doc.name
            return None
        if doctype == name and doctype == "Onboarding Settings":
            return doctype if doctype in self.fake.store else None
        return name if name in self.fake.store.get(doctype, {}) else None

    def get_value(self, doctype, name, field=None, **kwargs):
        if doctype == "DocType" and field == "istable":
            return 0
        doc = self.fake.store.get(doctype, {}).get(name)
        return doc.get(field) if doc else None


class FakeFrappe(types.ModuleType):
    def __init__(self):
        super().__init__("frappe")
        self.DoesNotExistError = DoesNotExistError
        self.PermissionError = PermissionError
        self.ValidationError = ValidationError
        self._ = lambda value: value
        self.session = SimpleNamespace(user="user@example.com")
        self.local = SimpleNamespace(lang="en")
        self.known_doctypes = {
            "Onboarding Lesson", "Onboarding Progress", "Onboarding User Preference", "Onboarding Settings",
            "Hourly Production", "Location", "DocType", "Role",
        }
        self.role_map = {
            "user@example.com": ["Production User"],
            "manager@example.com": ["System Manager"],
            "other@example.com": ["Production Supervisor"],
            "Administrator": ["Administrator", "System Manager"],
        }
        self.reset()

    def reset(self):
        self.store = {}
        self.counter = 1
        self.system_settings = {}
        self.db = FakeDB(self)

    def get_system_settings(self, key):
        return self.system_settings.get(key, 0)

    def get_roles(self, user=None):
        user = user or self.session.user
        return list(self.role_map.get(user, []))

    def get_doc(self, doctype, name=None, **kwargs):
        if isinstance(doctype, dict):
            return FakeDoc(self, doctype)
        if name is None and doctype == "Onboarding Settings":
            name = doctype
        doc = self.store.get(doctype, {}).get(name)
        if doc is None:
            raise DoesNotExistError(f"{doctype} {name}")
        return doc

    def get_single(self, doctype):
        return self.get_doc(doctype, doctype)

    def get_all(self, doctype, filters=None, fields=None, pluck=None, order_by=None, limit_page_length=None, **kwargs):
        filters = filters or {}
        docs = [doc for doc in self.store.get(doctype, {}).values() if all(doc.get(key) == value for key, value in filters.items())]
        if order_by and "sequence" in order_by:
            docs.sort(key=lambda doc: (doc.get("sequence") or 0, doc.name))
        if limit_page_length:
            docs = docs[:limit_page_length]
        if pluck:
            return [doc.get(pluck) for doc in docs]
        if fields:
            return [FakeRow({field: doc.get(field) for field in fields}) for doc in docs]
        return docs

    def throw(self, message, exc=Exception, *args, **kwargs):
        if isinstance(exc, type) and issubclass(exc, Exception):
            raise exc(message)
        raise Exception(message)

    def whitelist(self, *args, **kwargs):
        def decorator(function):
            return function
        return decorator


def load_service(fake):
    utils = types.ModuleType("frappe.utils")
    utils.now = lambda: "2026-12-25 12:00:00"
    old = {name: sys.modules.get(name) for name in ("frappe", "frappe.utils")}
    sys.modules["frappe"] = fake
    sys.modules["frappe.utils"] = utils
    for name in list(sys.modules):
        if name in {"is_production.production.onboarding.service", "is_production.production.onboarding.api"}:
            del sys.modules[name]
    service = importlib.import_module("is_production.production.onboarding.service")
    return service, old


class OnboardingServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = FakeFrappe()
        cls.service, cls.old_modules = load_service(cls.fake)

    @classmethod
    def tearDownClass(cls):
        for name, module in cls.old_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        for name in ("is_production.production.onboarding.service", "is_production.production.onboarding.api"):
            sys.modules.pop(name, None)

    def setUp(self):
        self.fake.reset()
        self.fake.session.user = "user@example.com"
        self.fake.local.lang = "en"
        self.service.ensure_default_content()

    def enable_native_onboarding(self, complete=0):
        self.fake.known_doctypes.update({"Module Onboarding", "Onboarding Permission"})
        self.fake.system_settings["enable_onboarding"] = 1
        self.fake.get_doc({
            "doctype": "Module Onboarding",
            "name": "Production Onboarding",
            "module": "Production",
            "is_complete": complete,
        }).insert()
        for role in ("Production Manager", "Production User"):
            self.fake.get_doc({
                "doctype": "Onboarding Permission",
                "name": f"native-{role}",
                "parent": "Production Onboarding",
                "parenttype": "Module Onboarding",
                "role": role,
            }).insert()

    def test_dashboard_filters_roles_and_localizes_arabic(self):
        result = self.service.get_dashboard("ar_SA")
        names = {lesson["name"] for lesson in result["lessons"]}
        self.assertIn("welcome-production", names)
        self.assertIn("hourly-production-basics", names)
        self.assertNotIn("administrator-guide", names)
        self.assertEqual(result["user"]["direction"], "rtl")
        self.assertTrue(all(lesson["title"] for lesson in result["lessons"]))
        self.assertTrue(result["first_time"])
        self.assertFalse(result["native_onboarding_pending"])

    def test_native_pending_onboarding_is_role_and_completion_aware(self):
        self.enable_native_onboarding()
        result = self.service.get_dashboard()
        self.assertTrue(result["native_onboarding_pending"])
        # The custom preference remains intact; the browser guard prevents a duplicate modal.
        self.assertTrue(result["first_time"])

        self.fake.session.user = "other@example.com"
        self.assertFalse(self.service.get_dashboard()["native_onboarding_pending"])

        self.fake.session.user = "user@example.com"
        native = self.fake.get_doc("Module Onboarding", "Production Onboarding")
        native.required_done = 1
        native.save()
        # Frappe hides the native panel when required work is already done,
        # even before its summary completion flag is persisted.
        self.assertFalse(self.service.get_dashboard()["native_onboarding_pending"])
        native.is_complete = 1
        native.save()
        self.assertFalse(self.service.get_dashboard()["native_onboarding_pending"])

    def test_disabled_native_onboarding_leaves_custom_intro_available(self):
        self.enable_native_onboarding()
        self.fake.system_settings["enable_onboarding"] = 0
        result = self.service.get_dashboard()
        self.assertFalse(result["native_onboarding_pending"])
        self.assertTrue(result["first_time"])

    def test_manager_can_see_administrator_guidance(self):
        self.fake.session.user = "manager@example.com"
        result = self.service.get_dashboard()
        self.assertTrue(result["can_manage"])
        self.assertIn("administrator-guide", {lesson["name"] for lesson in result["lessons"]})

    def test_progress_is_own_user_and_validates_step_membership(self):
        lesson = self.service.get_lesson("welcome-production")
        first, second = lesson["steps"][:2]
        self.service.record_progress(lesson["name"], first["key"], "start")
        result = self.service.record_progress(lesson["name"], first["key"], "complete")
        self.assertEqual(result["completed_steps"], 1)
        self.fake.session.user = "other@example.com"
        other = self.service.get_dashboard()
        self.assertNotIn(lesson["name"], other["progress"])
        with self.assertRaises(ValidationError):
            self.service.record_progress(lesson["name"], "not-a-step", "complete")

    def test_skip_does_not_count_as_completed(self):
        lesson = self.service.get_lesson("welcome-production")
        first, second = lesson["steps"][:2]
        result = self.service.record_progress(lesson["name"], first["key"], "skip")
        self.assertEqual(result["completed_steps"], 0)
        self.assertEqual(result["skipped_steps"], 1)
        result = self.service.record_progress(lesson["name"], second["key"], "complete")
        self.assertEqual(result["completed_steps"], 1)
        self.assertEqual(result["skipped_steps"], 1)

    def test_complete_reset_and_skip_lesson_states(self):
        lesson = self.service.get_lesson("welcome-production")
        for step in lesson["steps"]:
            result = self.service.record_progress(lesson["name"], step["key"], "complete")
        self.assertEqual(result["status"], "Completed")
        self.assertEqual(result["percentage"], 100)
        reset = self.service.reset_progress(lesson["name"])
        self.assertEqual(reset["progress"][lesson["name"]]["status"], "Not started")
        skipped = self.service.skip_lesson(lesson["name"])
        self.assertEqual(skipped["status"], "Skipped")
        self.assertEqual(skipped["completed_steps"], 0)
        self.assertEqual(skipped["skipped_steps"], skipped["total_steps"])
        self.assertEqual(skipped["outstanding_steps"], 0)

    def test_mixed_completed_and_skipped_steps_finish_lesson(self):
        lesson = self.service.get_lesson("welcome-production")
        first, second, third = lesson["steps"]
        self.service.record_progress(lesson["name"], first["key"], "complete")
        self.service.record_progress(lesson["name"], second["key"], "skip")
        result = self.service.record_progress(lesson["name"], third["key"], "complete")
        self.assertEqual(result["status"], "Completed")
        self.assertEqual(result["completed_steps"], 2)
        self.assertEqual(result["skipped_steps"], 1)
        self.assertEqual(result["outstanding_steps"], 0)

    def test_out_of_order_completion_wraps_to_an_outstanding_step(self):
        lesson = self.service.get_lesson("welcome-production")
        first, _, last = lesson["steps"]
        result = self.service.record_progress(lesson["name"], last["key"], "complete")
        self.assertEqual(result["current_step"], first["key"])
        self.assertEqual(result["status"], "In progress")

    def test_skipping_an_already_completed_lesson_preserves_completion(self):
        lesson = self.service.get_lesson("welcome-production")
        for step in lesson["steps"]:
            self.service.record_progress(lesson["name"], step["key"], "complete")
        result = self.service.skip_lesson(lesson["name"])
        self.assertEqual(result["status"], "Completed")
        self.assertEqual(result["completed_steps"], result["total_steps"])
        self.assertEqual(result["skipped_steps"], 0)

    def test_global_guidance_switch_disables_first_time_and_context_help(self):
        settings = self.fake.get_single("Onboarding Settings")
        settings.enabled = 0
        settings.save()
        self.assertFalse(self.service.get_dashboard()["first_time"])
        self.assertEqual(self.service.get_context_help(doctype="Hourly Production"), [])

    def test_preferences_are_per_user_and_disable_first_time(self):
        self.service.update_preferences(guidance_enabled=0, first_time_dismissed=1)
        result = self.service.get_dashboard()
        self.assertFalse(result["first_time"])
        self.assertEqual(result["preferences"]["guidance_enabled"], 0)
        self.fake.session.user = "other@example.com"
        other = self.service.get_dashboard()
        self.assertEqual(other["preferences"]["guidance_enabled"], 1)

    def test_api_validation_errors_use_frappe_validation_error(self):
        with self.assertRaises(ValidationError):
            self.service.search_content("production", content_type="unsupported")
        with self.assertRaises(ValidationError):
            self.service.record_progress("welcome-production", "step", "unsupported")
        with self.assertRaises(ValidationError):
            self.service.get_context_help(route="https://example.com/desk/production")

    def test_search_and_context_help_use_visible_content(self):
        self.assertIn("hourly-production-basics", {item["name"] for item in self.service.search_content("hourly")})
        self.assertIn("hourly-production-basics", {item["name"] for item in self.service.search_content("الإنتاج")})
        self.assertIn("hourly-production-basics", {item["name"] for item in self.service.get_context_help(doctype="Hourly Production")})
        self.assertNotIn("administrator-guide", {item["name"] for item in self.service.search_content("administrator")})

    def test_all_role_assignment_remains_general_during_initialization(self):
        original = self.service.DEFAULT_LESSONS
        self.fake.reset()
        self.service.DEFAULT_LESSONS = [dict(
            original[0],
            name="mixed-all-role",
            roles=[{"role": "All"}, {"role": "Production User"}],
        )]
        try:
            self.service.ensure_default_content()
            lesson = self.fake.get_doc("Onboarding Lesson", "mixed-all-role")
            self.assertEqual(lesson.roles, [])
        finally:
            self.service.DEFAULT_LESSONS = original

    def test_default_content_initialization_is_non_destructive(self):
        settings = self.fake.get_single("Onboarding Settings")
        self.assertEqual(settings.defaults_initialized, 1)
        lesson = self.fake.get_doc("Onboarding Lesson", "welcome-production")
        lesson.title_en = "Administrator edited title"
        lesson.save()
        self.fake.store["Onboarding Lesson"].pop("faq-progress")
        result = self.service.ensure_default_content()
        self.assertEqual(result, {"created": 0, "skipped": 0})
        self.assertEqual(self.fake.get_doc("Onboarding Lesson", "welcome-production").title_en, "Administrator edited title")
        self.assertNotIn("faq-progress", self.fake.store["Onboarding Lesson"])


if __name__ == "__main__":
    unittest.main()
