import csv
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from babel.messages.pofile import read_po

from tools.build_translation_catalog import build, protected_tokens
from tools.source_paths import directory_filter
from tools.translation_safety import formatting_tokens, translation_issues


class TestTranslationCatalogTools(unittest.TestCase):
    def test_protected_tokens_include_placeholders_and_html(self):
        placeholders, tags = protected_tokens('<b>{0}</b> %s')
        self.assertCountEqual(placeholders, ['{0}', '%s'])
        self.assertCountEqual(tags, ['<b>', '</b>'])
        self.assertEqual(protected_tokens('%% 100%'), (['%%'], []))

    def test_extractor_ignores_generated_and_dependency_directories(self):
        root = Path('/application')
        self.assertTrue(directory_filter(root / 'public' / 'js', root))
        self.assertFalse(directory_filter(root / 'public' / 'dist', root))
        self.assertFalse(directory_filter(root / 'public' / 'node_modules', root))
        self.assertFalse(directory_filter(root / 'build', root))
        self.assertFalse(directory_filter(root / '.git', root))

    def test_formatting_checks_cover_all_supported_tokens(self):
        source = '<b>${location}</b> {0} %s 100% &amp; &#x41;'
        target = 'النص <b>${location}</b> {0} %s 100% &amp; &#x41;'
        self.assertEqual(translation_issues(source, target), [])
        tokens = formatting_tokens(source)
        self.assertIn('${location}', tokens['placeholders'])
        self.assertIn('{0}', tokens['placeholders'])
        self.assertIn('%s', tokens['printf'])
        self.assertIn('%', tokens['percent'])
        self.assertIn('&amp;', tokens['entities'])

    def test_formatting_damage_is_rejected(self):
        cases = [
            ('Hello {0}', 'مرحبا'),
            ('${location} is here', 'الموقع هو'),
            ('%s hours', 'ساعات'),
            ('100% complete', '100٪ مكتمل'),
            ('A & U', 'A &quot; U'),
            ('<b>Hello</b>', '<b>Hello</i>'),
            ('&nbsp;Value', 'Value'),
        ]
        for source, target in cases:
            with self.subTest(source=source, target=target):
                self.assertTrue(translation_issues(source, target))

    def test_same_msgid_with_distinct_contexts_is_preserved(self):
        inventory = [
            {"msgid": "Open", "context": "menu", "locations": [], "comments": []},
            {"msgid": "Open", "context": "dialog", "locations": [], "comments": []},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory_path = root / "inventory.json"
            memory_path = root / "memory.json"
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            memory_path.write_text(json.dumps({"Open": "افتح"}), encoding="utf-8")
            with redirect_stdout(StringIO()):
                build(inventory_path, root / "out", memory_path)
            with (root / "out/ar-draft.po").open("rb") as stream:
                catalog = read_po(stream)
            messages = [message for message in catalog if message.id]
            self.assertEqual({message.context for message in messages}, {"menu", "dialog"})
            self.assertTrue(all("fuzzy" in message.flags for message in messages))

    def test_catalog_marks_matches_fuzzy_and_rejects_mismatches(self):
        inventory = [
            {"msgid": "Hello {0}", "locations": ["example.py:1"], "comments": ["test"], "context": None},
            {"msgid": "06:00-07:00", "locations": ["example.json:2"], "comments": [], "context": None},
            {"msgid": "{0} total", "locations": ["example.py:3"], "comments": [], "context": None},
            {"msgid": "A & U", "locations": ["example.py:4"], "comments": [], "context": None},
        ]
        memory = {
            "Hello {0}": "مرحبا {0}",
            "06:00-07:00": "06:00-07:00",
            "{0} total": "إجمالي",
            "A & U": "A &quot; U",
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
            self.assertEqual(len([message for message in pot if message.id]), 4)
            self.assertIn("fuzzy", messages["Hello {0}"].flags)
            self.assertEqual(messages["{0} total"].string, "")
            self.assertEqual(messages["A & U"].string, "")
            self.assertEqual(messages["06:00-07:00"].string, "06:00-07:00")
            with (root / "out/ar-draft.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(rows[0], ["Hello {0}", "مرحبا {0}", ""])
            self.assertTrue(all(len(row) == 3 for row in rows))
            with (root / "out/ar-review.csv").open(encoding="utf-8", newline="") as stream:
                review_rows = list(csv.DictReader(stream))
            statuses = {row["msgid"]: row["status"] for row in review_rows}
            self.assertEqual(statuses["Hello {0}"], "fuzzy-review")
            self.assertEqual(statuses["A & U"], "rejected-mismatch")


if __name__ == "__main__":
    unittest.main()
