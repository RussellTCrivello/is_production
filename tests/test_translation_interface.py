import csv
import json
import re
import tempfile
import unittest
from pathlib import Path

from babel.messages.mofile import read_mo
from babel.messages.pofile import read_po

from tools.build_arabic_interface import build
from tools.translation_safety import translation_issues


APP = Path(__file__).resolve().parents[1] / "is_production"
VISIBLE_KEYS = {"label", "title", "text", "card_name", "shortcut_name"}


def navigation_strings(value):
    """Collect the user-visible fields from navigation fixture JSON."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in VISIBLE_KEYS and isinstance(child, str):
                yield child
            yield from navigation_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from navigation_strings(child)
    elif isinstance(value, str) and value.lstrip().startswith(("[", "{")):
        try:
            yield from navigation_strings(json.loads(value))
        except (TypeError, ValueError):
            return


class TestArabicInterfaceActivation(unittest.TestCase):
    def _inputs(self, root):
        inventory = [
            {"msgid": "Production", "context": None, "locations": ["workspace.json:1"], "comments": []},
            {"msgid": "Hello {0}", "context": None, "locations": [], "comments": []},
            {"msgid": "New Technical Value", "context": None, "locations": [], "comments": []},
        ]
        inventory_path = root / "inventory.json"
        inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
        review_path = root / "review.csv"
        with review_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["msgid", "msgstr", "msgctxt"])
            writer.writeheader()
            writer.writerows([
                {"msgid": "Production", "msgstr": "الإنتاج", "msgctxt": ""},
                {"msgid": "Hello {0}", "msgstr": "مرحبا {0}", "msgctxt": ""},
            ])
        overrides_path = root / "overrides.json"
        overrides_path.write_text(json.dumps({"Production": "إنتاج المصنع"}, ensure_ascii=False), encoding="utf-8")
        return inventory_path, review_path, overrides_path

    def test_activation_is_complete_non_fuzzy_and_compilable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, review, overrides = self._inputs(root)
            summary = build(
                inventory,
                review,
                overrides,
                root / "locale",
                root / "translations/ar.csv",
                root / "is_production.mo",
            )
            self.assertEqual(summary["inventory_messages"], 3)
            self.assertEqual(summary["po_messages"], 3)
            self.assertEqual(summary["interface_overrides"], 1)
            self.assertEqual(summary["source_fallbacks"], 1)
            self.assertEqual(summary["fuzzy_entries"], 0)
            self.assertTrue(summary["release_ready_structurally"])
            with (root / "locale/ar.po").open("rb") as stream:
                catalog = read_po(stream)
            messages = {message.id: message for message in catalog if message.id}
            self.assertEqual(messages["Production"].string, "إنتاج المصنع")
            self.assertEqual(messages["Hello {0}"].string, "مرحبا {0}")
            self.assertEqual(messages["New Technical Value"].string, "New Technical Value")
            self.assertTrue(all("fuzzy" not in message.flags for message in messages.values()))
            with (root / "is_production.mo").open("rb") as stream:
                compiled = read_mo(stream)
            self.assertEqual({message.id for message in compiled if message.id}, set(messages))
            with (root / "translations/ar.csv").open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.reader(stream))), 3)

    def test_frappe_placeholder_damage_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, review, overrides = self._inputs(root)
            overrides.write_text(
                json.dumps({"Hello {0}": "مرحبا {0}}"}, ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Frappe placeholder"):
                build(inventory, review, overrides, root / "locale")

    def test_whitespace_variant_preserves_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, review, overrides = self._inputs(root)
            values = json.loads(inventory.read_text(encoding="utf-8"))
            values.append({"msgid": " Production ", "context": None, "locations": [], "comments": []})
            inventory.write_text(json.dumps(values), encoding="utf-8")
            summary = build(inventory, review, overrides, root / "locale")
            self.assertEqual(summary["override_entries"], 2)
            with (root / "locale/ar.po").open("rb") as stream:
                catalog = read_po(stream)
            messages = {message.id: message for message in catalog if message.id}
            self.assertEqual(messages[" Production "].string, " إنتاج المصنع ")

    def test_damaged_override_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, review, overrides = self._inputs(root)
            overrides.write_text(json.dumps({"Production": "إنتاج {0}"}, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                build(inventory, review, overrides, root / "locale")

    def test_every_visible_navigation_field_has_an_arabic_activation_value(self):
        paths = list(APP.glob("*/workspace/*/*.json"))
        paths += list(APP.glob("*/sidebar/*/*.json"))
        paths += list(APP.glob("dock/*/*.json"))
        strings = {
            value
            for path in paths
            for value in navigation_strings(json.loads(path.read_text(encoding="utf-8")))
        }
        self.assertGreaterEqual(len(strings), 303)
        with (APP / "locale/ar.po").open("rb") as stream:
            catalog = read_po(stream)
        messages = {message.id: message for message in catalog if message.id}
        for source in strings:
            message = messages.get(source) or messages.get(source.strip())
            self.assertIsNotNone(message, source)
            self.assertRegex(message.string, re.compile(r"[\u0600-\u06ff]"), source)

    def test_shipped_overrides_are_present_and_unchanged_in_activation_po(self):
        overrides = json.loads((APP / "locale/review/ar-interface-overrides.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(overrides), 303)
        for source, target in overrides.items():
            self.assertEqual(translation_issues(source, target), [], source)
        with (APP / "locale/ar.po").open("rb") as stream:
            catalog = read_po(stream)
        messages = {message.id: message for message in catalog if message.id}
        for source, target in overrides.items():
            self.assertIn(source, messages, source)
            self.assertEqual(messages[source].string, target, source)
            self.assertNotIn("fuzzy", messages[source].flags, source)
        self.assertEqual(messages["Production"].string, "الإنتاج")
        self.assertEqual(messages["Hourly Capture"].string, "التسجيل الساعي")
        self.assertEqual(
            messages['<span style="font-size:16px">Technical Mine Planning</span>'].string,
            '<span style="font-size:16px">التخطيط التقني للتعدين</span>',
        )


if __name__ == "__main__":
    unittest.main()
