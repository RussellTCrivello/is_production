import sys
import types
import unittest
from unittest.mock import patch

from is_production.production.owned.controllers import schema_utils


class FakeDB:
    def __init__(self, db_type, columns):
        self.db_type = db_type
        self.columns = columns
        self.ddl = []

    def get_table_columns_description(self, table_name):
        return self.columns

    def sql_ddl(self, query):
        self.ddl.append(query)


class FakeField:
    fieldtype = "Float"
    precision = None
    length = None
    options = None


class FakeMeta:
    def get_field(self, fieldname):
        return FakeField()


def fake_frappe(db):
    module = types.ModuleType("frappe")
    module.db = db
    module.get_meta = lambda doctype: FakeMeta()
    return module


class SchemaUtilsTests(unittest.TestCase):
    def test_sqlite_nullability_uses_schema_rebuild_not_show_columns(self):
        db = FakeDB(
            "sqlite",
            [{"name": "fuel_consumed", "not_nullable": True, "default": 0}],
        )
        with patch.dict(sys.modules, {"frappe": fake_frappe(db)}), patch.object(
            schema_utils, "_field_definition", return_value="real"
        ), patch.object(schema_utils, "_rebuild_sqlite_column") as rebuild:
            changed = schema_utils.ensure_nullable_column(
                "Bell Equipment Fuel Consumption", "fuel_consumed"
            )
        self.assertTrue(changed)
        rebuild.assert_called_once_with(
            "tabBell Equipment Fuel Consumption", "fuel_consumed", "real"
        )
        self.assertEqual(db.ddl, [])

    def test_already_nullable_column_is_unchanged(self):
        db = FakeDB(
            "sqlite",
            [{"name": "operating_hours", "not_nullable": False, "default": None}],
        )
        with patch.dict(sys.modules, {"frappe": fake_frappe(db)}), patch.object(
            schema_utils, "_rebuild_sqlite_column"
        ) as rebuild:
            changed = schema_utils.ensure_nullable_column(
                "Bell Operating Hours Reading", "operating_hours"
            )
        self.assertFalse(changed)
        rebuild.assert_not_called()

    def test_mariadb_uses_metadata_and_nullable_modify(self):
        db = FakeDB(
            "mariadb",
            [
                types.SimpleNamespace(
                    name="operating_hours", not_nullable=True, default=0
                )
            ],
        )
        with patch.dict(sys.modules, {"frappe": fake_frappe(db)}), patch.object(
            schema_utils, "_field_definition", return_value="float(21,9)"
        ):
            changed = schema_utils.ensure_nullable_column(
                "Bell Operating Hours Reading", "operating_hours"
            )
        self.assertTrue(changed)
        self.assertEqual(len(db.ddl), 1)
        self.assertIn("MODIFY COLUMN `operating_hours`", db.ddl[0])
        self.assertIn("NULL DEFAULT NULL", db.ddl[0])
        self.assertNotIn("SHOW COLUMNS", db.ddl[0])


if __name__ == "__main__":
    unittest.main()
