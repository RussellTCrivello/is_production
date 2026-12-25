import json
import runpy
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from is_production.production.controllers import ownership_guard


class OwnershipGuardTests(unittest.TestCase):
    def test_only_different_existing_modules_are_collisions(self):
        expected = {
            "Plant Breakdown or Maintenance": "Production",
            "Asset Movement": "Production",
            "Local Model": "Production",
        }
        rows = [
            {"name": "Plant Breakdown or Maintenance", "module": "Engineering"},
            {"name": "Asset Movement", "module": "Assets"},
            {"name": "Local Model", "module": "Production"},
            {"name": "Not Shipped", "module": "Engineering"},
            {"name": "Plant Breakdown or Maintenance", "module": "Engineering"},
        ]
        self.assertEqual(
            ownership_guard.ownership_collisions(rows, expected),
            ["Asset Movement", "Plant Breakdown or Maintenance"],
        )

    def test_local_names_and_modules_are_read_from_doctype_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "production" / "doctype"
            (root / "example").mkdir(parents=True)
            (root / "example" / "example.json").write_text(
                json.dumps(
                    {
                        "doctype": "DocType",
                        "name": "Example Model",
                        "module": "Production",
                    }
                ),
                encoding="utf-8",
            )
            (root / "example" / "notes.json").write_text(
                json.dumps({"doctype": "Note", "name": "Not a DocType"}),
                encoding="utf-8",
            )
            self.assertEqual(
                ownership_guard.local_doctype_names(directory), ["Example Model"]
            )
            self.assertEqual(
                ownership_guard.local_doctype_modules(directory),
                {"Example Model": "Production"},
            )

    def test_hooks_register_guard_and_local_dashboard_css(self):
        root = Path(__file__).resolve().parents[1]
        hooks = runpy.run_path(str(root / "is_production" / "hooks.py"))
        handler = (
            "is_production.production.controllers.ownership_guard."
            "guard_doctype_ownership"
        )
        self.assertIn(handler, hooks["before_install"])
        self.assertIn(handler, hooks["before_migrate"])
        self.assertIn(
            "/assets/is_production/css/engineering.css", hooks["app_include_css"]
        )
        self.assertTrue((root / "is_production/public/css/engineering.css").is_file())

    def test_guard_stops_before_schema_sync_when_collision_exists(self):
        calls = []

        class FakeFrappe(types.SimpleNamespace):
            def get_all(self, *args, **kwargs):
                calls.append((args, kwargs))
                return [{"name": "Existing Model", "module": "Assets"}]

            def throw(self, message, title=None):
                raise RuntimeError(f"{title}: {message}")

        fake = FakeFrappe()
        with patch.dict(sys.modules, {"frappe": fake}), patch.object(
            ownership_guard,
            "local_doctype_modules",
            return_value={"Existing Model": "Production"},
        ):
            with self.assertRaisesRegex(RuntimeError, "ownership/migration plan"):
                ownership_guard.guard_doctype_ownership()
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
