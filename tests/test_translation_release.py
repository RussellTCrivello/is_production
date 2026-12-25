import json
import tempfile
import unittest
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.mofile import read_mo
from babel.messages.pofile import write_po

from tools.validate_translation_catalog import audit_catalog, compile_release


class TestTranslationReleaseGate(unittest.TestCase):
    def _write_catalog(self, root, messages, fuzzy=()):
        catalog = Catalog(locale="ar", project="is_production")
        for source, target in messages:
            message = catalog.add(source, target)
            if source in fuzzy:
                message.flags.add("fuzzy")
        path = root / "ar.po"
        with path.open("wb") as stream:
            write_po(stream, catalog)
        return path, catalog

    def test_complete_reviewed_catalog_compiles_and_contains_every_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            po_path, catalog = self._write_catalog(root, [
                ("Hello {0}", "مرحبا {0}"),
                ("CAD Entity", "CAD Entity"),
            ])
            inventory = [{"msgid": "Hello {0}"}, {"msgid": "CAD Entity"}]
            inventory_path = root / "inventory.json"
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            report = audit_catalog(catalog, inventory)
            self.assertTrue(report["release_ready"], report["errors"])
            mo_path = root / "is_production.mo"
            compiled_report, written = compile_release(po_path, mo_path, inventory_path)
            self.assertTrue(compiled_report["release_ready"], compiled_report["errors"])
            self.assertEqual(written, mo_path)
            with mo_path.open("rb") as stream:
                compiled = read_mo(stream)
            self.assertEqual(
                {message.id for message in compiled if message.id},
                {"Hello {0}", "CAD Entity"},
            )

    def test_context_is_preserved_in_the_compiled_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = Catalog(locale="ar", project="is_production")
            catalog.add("Open", "افتح", context="menu")
            po_path = root / "ar.po"
            with po_path.open("wb") as stream:
                write_po(stream, catalog)
            inventory_path = root / "inventory.json"
            inventory_path.write_text(json.dumps([{"msgid": "Open", "context": "menu"}]), encoding="utf-8")
            report, written = compile_release(po_path, root / "context.mo", inventory_path)
            self.assertTrue(report["release_ready"], report["errors"])
            with written.open("rb") as stream:
                compiled = read_mo(stream)
            message = next(message for message in compiled if message.id)
            context = message.context.decode() if isinstance(message.context, bytes) else message.context
            self.assertEqual(context, "menu")

    def test_fuzzy_and_incomplete_catalogs_are_not_compiled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            po_path, _ = self._write_catalog(root, [
                ("Hello", "مرحبا"),
                ("Missing", ""),
            ], fuzzy=("Hello",))
            output = root / "should-not-exist.mo"
            report, written = compile_release(po_path, output)
            self.assertFalse(report["release_ready"])
            self.assertIsNone(written)
            self.assertFalse(output.exists())
            self.assertGreaterEqual(report["fuzzy_entries"], 1)
            self.assertGreaterEqual(report["untranslated_entries"], 1)

    def test_formatting_mismatch_blocks_compilation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            po_path, _ = self._write_catalog(root, [("Hello {0}", "مرحبا")])
            report, written = compile_release(po_path, root / "bad.mo")
            self.assertFalse(report["release_ready"])
            self.assertIsNone(written)
            self.assertEqual(report["token_mismatches"], 1)

    def test_inventory_missing_and_extra_messages_block_compilation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            po_path, catalog = self._write_catalog(root, [("Hello", "مرحبا")])
            inventory_path = root / "inventory.json"
            inventory_path.write_text(json.dumps([{"msgid": "Hello"}, {"msgid": "Missing"}]), encoding="utf-8")
            report, written = compile_release(po_path, root / "bad.mo", inventory_path)
            self.assertFalse(report["release_ready"])
            self.assertIsNone(written)
            self.assertEqual(report["missing_from_po"], 1)
            self.assertEqual(report["extra_in_po"], 0)


if __name__ == "__main__":
    unittest.main()
