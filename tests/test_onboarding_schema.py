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
