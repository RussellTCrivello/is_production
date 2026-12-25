import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from babel.messages.pofile import read_po

from tools.build_translation_catalog import build, protected_tokens


class TestTranslationCatalogTools(unittest.TestCase):
    def test_protected_tokens_include_placeholders_and_html(self):
        placeholders, tags = protected_tokens('<b>{0}</b> %s')
        self.assertCountEqual(placeholders, ['{0}', '%s'])
        self.assertCountEqual(tags, ['<b>', '</b>'])

    def test_catalog_marks_matches_fuzzy_and_rejects_mismatches(self):
        inventory = [
            {"msgid": "Hello {0}", "locations": ["example.py:1"], "comments": ["test"]},
            {"msgid": "06:00-07:00", "locations": ["example.json:2"], "comments": []},
            {"msgid": "{0} total", "locations": ["example.py:3"], "comments": []},
        ]
        memory = {
            "Hello {0}": "مرحبا {0}",
            "06:00-07:00": "06:00-07:00",
            "{0} total": "إجمالي",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory_path = root / "inventory.json"
            memory_path = root / "memory.json"
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            memory_path.write_text(json.dumps(memory), encoding="utf-8")
            with redirect_stdout(StringIO()):
                build(inventory_path, root / "out", memory_path)
            pot_bytes = (root / "out/main.pot").read_bytes()
            self.assertFalse(pot_bytes.endswith(b"\n\n"))
            with (root / "out/main.pot").open("rb") as stream:
                pot = read_po(stream)
            with (root / "out/ar-draft.po").open("rb") as stream:
                arabic = read_po(stream)
            messages = {message.id: message for message in arabic if message.id}
            self.assertEqual(len([message for message in pot if message.id]), 3)
            self.assertIn("fuzzy", messages["Hello {0}"].flags)
            self.assertEqual(messages["{0} total"].string, "")
            self.assertEqual(messages["06:00-07:00"].string, "06:00-07:00")


if __name__ == "__main__":
    unittest.main()
