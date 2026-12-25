import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "is_production/geo_planning/services/gis_storage_service.py"


class FakeDB:
    def __init__(self, columns=None):
        self.db_type = "sqlite"
        self.columns = columns or []
        self.ddl = []
        self.queries = []

    def table_exists(self, doctype):
        return True

    def get_table_columns_description(self, table_name):
        return self.columns

    def sql_ddl(self, query):
        self.ddl.append(query)

    def get_value(self, doctype, name, fieldname):
        return 4326

    def sql(self, query, values=None, **kwargs):
        self.queries.append((query, values))
        return []


def load_storage_module(db):
    frappe = types.ModuleType("frappe")
    frappe.db = db
    frappe._ = lambda text: text
    frappe.has_permission = lambda *args, **kwargs: True
    frappe.whitelist = lambda *args, **kwargs: (lambda function: function)
    utils = types.ModuleType("frappe.utils")
    utils.cint = lambda value: int(value or 0)
    utils.get_datetime = lambda value: value
    utils.getdate = lambda value: value
    utils.now_datetime = lambda: "2026-12-25 00:00:00"
    spec = importlib.util.spec_from_file_location("gis_storage_sqlite_under_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"frappe": frappe, "frappe.utils": utils}):
        spec.loader.exec_module(module)
    return module


class GISStorageSQLiteTests(unittest.TestCase):
    def test_schema_uses_blob_and_does_not_claim_spatial_index(self):
        db = FakeDB()
        storage = load_storage_module(db)
        result = storage.ensure_geometry_schema()
        self.assertEqual(len(db.ddl), 1)
        self.assertIn("BLOB", db.ddl[0])
        self.assertNotIn("SHOW COLUMNS", db.ddl[0])
        self.assertFalse(result["ok"])
        self.assertTrue(result["geometry_column"])
        self.assertFalse(result["spatial_index"])

    def test_existing_blob_is_not_added_again(self):
        db = FakeDB([{"name": "geom", "type": "blob"}])
        storage = load_storage_module(db)
        storage.ensure_geometry_schema()
        self.assertEqual(db.ddl, [])

    def test_wkb_write_uses_sqlite_bytes(self):
        db = FakeDB()
        storage = load_storage_module(db)
        storage.write_feature_geometry("1", "010100000000000000000024400000000000002440", 4326)
        query, values = db.queries[0]
        self.assertIsInstance(values[0], bytes)
        self.assertNotIn("ST_GeomFromWKB", query)

    def test_bbox_query_uses_persisted_bounds(self):
        db = FakeDB()
        storage = load_storage_module(db)
        storage.features_in_bbox("validation_dataset", 0, 0, 10, 10)
        query, _ = db.queries[0]
        self.assertIn("bbox_min_x", query)
        self.assertNotIn("MBRIntersects", query)
        self.assertNotIn("ST_GeomFromText", query)


if __name__ == "__main__":
    unittest.main()
