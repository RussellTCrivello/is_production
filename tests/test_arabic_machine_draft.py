import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from babel.messages.pofile import read_po

from tools import build_arabic_machine_draft as machine


class FakeTranslator:
    """Deterministic model double; no offline model is needed for these tests."""

    responses = {}

    def __init__(self, *args, **kwargs):
        pass

    def translate_many(self, texts):
        return [self.responses.get(text, text) for text in texts]


class TestArabicMachineDraft(unittest.TestCase):
    def setUp(self):
        FakeTranslator.responses = {
            "Hello": "مرحبا",
            "Step {0} of {1}": "الخطوة {0} من {1}",
            "<b>Hello</b> {0}": "<b>مرحبا</b> {0}",
        }

    def _inventory(self, root, msgids):
        path = root / "inventory.json"
        path.write_text(json.dumps([
            {"msgid": value, "context": None, "locations": [], "comments": []}
            for value in msgids
        ]), encoding="utf-8")
        return path

    def _build(self, root, msgids):
        inventory = self._inventory(root, msgids)
        with patch.object(machine, "Translator", FakeTranslator):
            summary = machine.build(inventory, root / "out", "unused")
        return summary, root / "out"

    def test_complete_draft_is_fuzzy_and_preserves_formatting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary, output = self._build(root, [
                "Hello", "Step {0} of {1}", "100% A & U",
                "<b>Hello</b> {0}", "06:00-07:00",
            ])
            self.assertEqual(summary["entries"], 5)
            self.assertEqual(summary["translated_entries"], 5)
            self.assertEqual(summary["untranslated_entries"], 0)
            self.assertEqual(summary["fuzzy_entries"], 5)
            self.assertEqual(summary["token_mismatches"], 0)
            self.assertFalse(summary["release_ready"])
            self.assertIsNone(summary["mo"])
            self.assertFalse((output / "ar-machine-draft.mo").exists())
            with (output / "ar-machine-draft.po").open("rb") as stream:
                catalog = read_po(stream)
            messages = [message for message in catalog if message.id]
            self.assertTrue(all("fuzzy" in message.flags for message in messages))
            by_id = {message.id: message for message in messages}
            self.assertEqual(by_id["Step {0} of {1}"].string, "الخطوة {0} من {1}")
            with (output / "ar-machine-draft.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(len(rows), 5)
            self.assertTrue(all(len(row) == 3 for row in rows))

    def test_segmented_pass_repairs_a_damaged_whole_message(self):
        FakeTranslator.responses = {
            "Hello {0}": "مرحبا",  # missing placeholder: reject whole result
            "Hello": "مرحبا",       # segmented result can preserve it
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary, output = self._build(root, ["Hello {0}"])
            self.assertEqual(summary["token_mismatches"], 0)
            with (output / "ar-machine-draft.po").open("rb") as stream:
                catalog = read_po(stream)
            message = next(message for message in catalog if message.id)
            self.assertEqual(message.string, "مرحبا {0}")
            with (output / "ar-machine-review.csv").open(encoding="utf-8", newline="") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row["origin"], "offline-argos-segmented")

    def test_bare_ampersand_cannot_be_dropped_by_whole_message(self):
        FakeTranslator.responses = {
            # The whole result has Arabic but drops the source ampersand.
            "Drill & Blast": "تصميم الموافقة",
            # Segmented translation retains the preserved ampersand.
            "Drill": "حفر",
            "Blast": "انفجار",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary, output = self._build(root, ["Drill & Blast"])
            self.assertEqual(summary["token_mismatches"], 0)
            with (output / "ar-machine-draft.po").open("rb") as stream:
                catalog = read_po(stream)
            message = next(message for message in catalog if message.id)
            self.assertEqual(message.string, "حفر & انفجار")

    def test_unsafe_output_uses_nonempty_fuzzy_source_fallback(self):
        FakeTranslator.responses = {
            # Reject the whole result because it dropped {0}.
            "Hello {0}": "مرحبا",
            # Introduce an extra placeholder in the segmented result too.
            "Hello": "مرحبا {9}",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary, output = self._build(root, ["Hello {0}"])
            self.assertEqual(summary["token_mismatches"], 0)
            self.assertEqual(summary["source_fallbacks"], 1)
            with (output / "ar-machine-draft.po").open("rb") as stream:
                catalog = read_po(stream)
            message = next(message for message in catalog if message.id)
            self.assertEqual(message.string, "Hello {0}")
            self.assertIn("fuzzy", message.flags)
            with (output / "ar-machine-review.csv").open(encoding="utf-8", newline="") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row["status"], "source-fallback")
            self.assertTrue(row["issues"])


if __name__ == "__main__":
    unittest.main()
