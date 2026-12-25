import ast
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "is_production"
DOCTYPES = APP / "production" / "doctype"


class OnboardingSchemaTests(unittest.TestCase):
    def test_onboarding_doctypes_have_unique_non_reserved_fields(self):
        expected = {
            "onboarding_lesson",
            "onboarding_lesson_role",
            "onboarding_lesson_step",
            "onboarding_progress",
            "onboarding_settings",
            "onboarding_user_preference",
        }
        for slug in expected:
            path = DOCTYPES / slug / f"{slug}.json"
            data = json.loads(path.read_text())
            fields = data["fields"]
            names = [field["fieldname"] for field in fields]
            self.assertEqual(len(names), len(set(names)), slug)
            self.assertNotIn("doctype", names, slug)
            self.assertEqual(data["field_order"], names, slug)
            if slug in {"onboarding_lesson_role", "onboarding_lesson_step"}:
                self.assertEqual(data.get("istable"), 1)
            else:
                roles = {permission["role"] for permission in data.get("permissions", [])}
                self.assertTrue(roles.issubset({"Administrator", "System Manager"}), slug)
                for permission in data.get("permissions", []):
                    self.assertNotEqual(permission["role"], "All")

    def test_lesson_context_field_is_not_the_document_discriminator(self):
        data = json.loads((DOCTYPES / "onboarding_lesson" / "onboarding_lesson.json").read_text())
        field = next(field for field in data["fields"] if field["label"] == "Context DocType")
        self.assertEqual(field["fieldname"], "context_doctype")
        self.assertEqual(field["options"], "DocType")

    def test_page_and_workspace_are_integrated(self):
        page = json.loads((APP / "production" / "page" / "onboarding" / "onboarding.json").read_text())
        self.assertEqual(page["page_name"], "onboarding")
        self.assertEqual(page["standard"], "Yes")
        workspace = json.loads((APP / "production" / "workspace" / "production" / "production.json").read_text())
        self.assertTrue(any(link.get("link_to") == "onboarding" and link.get("link_type") == "Page" for link in workspace["links"]))
        self.assertTrue(any(link.get("type") == "Card Break" and link.get("label") == "Onboarding & Knowledge Center" for link in workspace["links"]))
        self.assertTrue(any(link.get("link_to") == "onboarding" and link.get("type") == "Page" for link in workspace["shortcuts"]))
        content = json.loads(workspace["content"])
        self.assertEqual(len({block["id"] for block in content}), len(content))
        self.assertTrue(any(
            block.get("type") == "shortcut"
            and block.get("data", {}).get("shortcut_name") == "Onboarding & Knowledge Center"
            for block in content
        ))
        self.assertTrue(any(
            block.get("type") == "card"
            and block.get("data", {}).get("card_name") == "Onboarding & Knowledge Center"
            for block in content
        ))

    def test_native_onboarding_records_and_workspace_are_integrated(self):
        onboarding = json.loads((APP / "production/module_onboarding/production_onboarding/production_onboarding.json").read_text())
        self.assertEqual(onboarding["doctype"], "Module Onboarding")
        self.assertEqual(onboarding["name"], "Production Onboarding")
        self.assertEqual(onboarding["module"], "Production")
        self.assertEqual(
            [row["step"] for row in onboarding["steps"]],
            [
                "Configure Hourly Site Control",
                "Enter Hourly Production",
                "Review Daily Reporting",
                "Configure Hourly Productivity Settings",
                "Open Hourly Dashboard",
                "Open Onboarding & Knowledge Center",
            ],
        )
        self.assertEqual([row["is_optional"] for row in onboarding["steps"]], [0, 0, 0, 1, 1, 1])
        self.assertEqual(
            {row["role"] for row in onboarding["allow_roles"]},
            {"Production Manager", "Production User"},
        )

        workspace = json.loads((APP / "production/workspace/production/production.json").read_text())
        self.assertEqual(workspace["module_onboarding"], onboarding["name"])
        blocks = json.loads(workspace["content"])
        self.assertTrue(any(
            block.get("type") == "onboarding"
            and block.get("data", {}).get("onboarding_name") == onboarding["name"]
            for block in blocks
        ))
        self.assertEqual(len({block["id"] for block in blocks}), len(blocks))

        tour = json.loads((APP / "production/form_tour/hourly_production_form_tour/hourly_production_form_tour.json").read_text())
        self.assertEqual(tour["doctype"], "Form Tour")
        self.assertEqual(tour["reference_doctype"], "Hourly Production")
        self.assertEqual(tour["module"], "Production")
        self.assertEqual(tour["is_standard"], 1)
        self.assertEqual(tour["save_on_complete"], 0)
        production = json.loads((DOCTYPES / "hourly_production/hourly_production.json").read_text())
        fields = {field["fieldname"]: field for field in production["fields"]}
        for step in tour["steps"]:
            self.assertIn(step["fieldname"], fields)
            self.assertEqual(step["label"], fields[step["fieldname"]]["label"])
            self.assertEqual(step["fieldtype"], fields[step["fieldname"]]["fieldtype"])

        enter = json.loads((APP / "production/onboarding_step/enter_hourly_production/enter_hourly_production.json").read_text())
        self.assertEqual(enter["form_tour"], tour["name"])
        self.assertEqual(enter["show_form_tour"], 1)
        self.assertEqual(enter["show_full_form"], 1)
        knowledge = json.loads((APP / "production/onboarding_step/open_onboarding_knowledge_center/open_onboarding_knowledge_center.json").read_text())
        self.assertEqual(knowledge["path"], "/desk/onboarding")
        settings_step = json.loads((APP / "production/onboarding_step/configure_hourly_productivity_settings/configure_hourly_productivity_settings.json").read_text())
        self.assertEqual(settings_step["reference_document"], "Hourly Productivity Settings")
        self.assertEqual(settings_step["is_single"], 1)
        dashboard_step = json.loads((APP / "production/onboarding_step/open_hourly_dashboard/open_hourly_dashboard.json").read_text())
        self.assertEqual(dashboard_step["path"], "/desk/hourly-dashboard")
        report_step = json.loads((APP / "production/onboarding_step/review_daily_reporting/review_daily_reporting.json").read_text())
        self.assertLessEqual(len(report_step["report_description"]), 140)

    def test_native_onboarding_roles_can_perform_each_action(self):
        onboarding = json.loads((APP / "production/module_onboarding/production_onboarding/production_onboarding.json").read_text())
        roles = {row["role"] for row in onboarding["allow_roles"]} | {"System Manager"}
        step_slugs = {
            "Configure Hourly Site Control": "configure_hourly_site_control",
            "Enter Hourly Production": "enter_hourly_production",
            "Review Daily Reporting": "review_daily_reporting",
            "Configure Hourly Productivity Settings": "configure_hourly_productivity_settings",
            "Open Hourly Dashboard": "open_hourly_dashboard",
            "Open Onboarding & Knowledge Center": "open_onboarding_knowledge_center",
        }
        doctype_slugs = {
            "Hourly Site Control": "hourly_site_control",
            "Hourly Production": "hourly_production",
        }
        for row in onboarding["steps"]:
            slug = step_slugs[row["step"]]
            step = json.loads((APP / "production/onboarding_step" / slug / f"{slug}.json").read_text())
            self.assertEqual(step["name"], row["step"])
            if step["action"] == "Create Entry":
                doctype_slug = doctype_slugs[step["reference_document"]]
                doctype = json.loads((DOCTYPES / doctype_slug / f"{doctype_slug}.json").read_text())
                permissions = {permission["role"]: permission for permission in doctype["permissions"]}
                for role in roles:
                    self.assertTrue(permissions.get(role, {}).get("create"), (role, step["reference_document"]))
                    self.assertTrue(permissions.get(role, {}).get("write"), (role, step["reference_document"]))
            elif step["action"] == "View Report":
                report = json.loads((APP / "production/report/daily_reporting/daily_reporting.json").read_text())
                self.assertEqual(step["reference_report"], report["name"])
                self.assertEqual(step["report_reference_doctype"], report["ref_doctype"])
                self.assertEqual(step["report_type"], report["report_type"])
                self.assertTrue(roles.issubset({role["role"] for role in report["roles"]}))
            elif step["action"] == "Update Settings":
                settings_slug = step["reference_document"].lower().replace(" ", "_")
                settings = json.loads((DOCTYPES / settings_slug / f"{settings_slug}.json").read_text())
                self.assertTrue(settings["issingle"])
                self.assertEqual(step["is_single"], 1)
                self.assertTrue(row["is_optional"])
                permissions = {permission["role"]: permission for permission in settings["permissions"]}
                self.assertTrue(permissions["System Manager"]["write"])
                for role in roles - {"System Manager"}:
                    self.assertFalse(permissions.get(role, {}).get("write"), role)
            elif step["action"] == "Go to Page":
                page_slug = "onboarding" if step["path"] == "/desk/onboarding" else "hourly_dashboard"
                page = json.loads((APP / "production/page" / page_slug / f"{page_slug}.json").read_text())
                self.assertEqual(step["path"], f"/desk/{page['page_name']}")

    def test_hooks_load_assets_and_initialize_once(self):
        hooks = (APP / "hooks.py").read_text()
        self.assertIn('/assets/is_production/js/onboarding.js', hooks)
        self.assertIn('/assets/is_production/css/onboarding.css', hooks)
        self.assertEqual(hooks.count("is_production.production.onboarding.service.ensure_default_content"), 2)
        hourly = (APP / "production" / "doctype" / "hourly_production" / "hourly_production.js").read_text()
        self.assertNotIn("init_onboarding_tour", hourly)
        self.assertNotIn("onboarding tour stub", hourly)

    def test_mutating_api_methods_are_post_only(self):
        tree = ast.parse((APP / "production" / "onboarding" / "api.py").read_text())
        mutations = {"record_progress", "skip_lesson", "reset_progress", "update_preferences", "dismiss_first_time"}
        found = set()
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name not in mutations:
                continue
            found.add(node.name)
            decorators = [ast.unparse(item) for item in node.decorator_list]
            self.assertTrue(any("methods=[\"POST\"]" in item.replace("'", '"') for item in decorators), node.name)
        self.assertEqual(found, mutations)


if __name__ == "__main__":
    unittest.main()
