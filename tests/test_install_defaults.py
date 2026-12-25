import json
import runpy
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "is_production"


class InstallDefaultTests(unittest.TestCase):
    def test_map_services_are_initialized_after_singles(self):
        hooks = runpy.run_path(str(APP / "hooks.py"))
        self.assertIn(
            "is_production.geo_planning.services.gis_map_service.initialize_map_services",
            hooks["after_install"],
        )
        settings = json.loads(
            (APP / "geo_planning/doctype/gis_settings/gis_settings.json").read_text()
        )
        basemap = next(field for field in settings["fields"] if field["fieldname"] == "basemap")
        self.assertIn(basemap.get("default"), (None, ""))

    def test_gis_schema_does_not_use_show_columns_for_sqlite(self):
        source = (APP / "geo_planning/services/gis_storage_service.py").read_text()
        sqlite_branch = source.split('if frappe.db.db_type == "sqlite":', 1)[1]
        self.assertIn("BLOB", sqlite_branch)
        self.assertNotIn("SHOW COLUMNS", sqlite_branch.split("def get_geometry_schema_status", 1)[0])


if __name__ == "__main__":
    unittest.main()
