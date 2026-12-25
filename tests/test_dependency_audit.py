import tempfile
import unittest
from pathlib import Path

from tools.audit_dependencies import audit


class TestDependencyAudit(unittest.TestCase):
    def test_audit_separates_imports_required_apps_and_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "is_production").mkdir()
            (root / "tests").mkdir()
            (root / "is_production/hooks.py").write_text(
                'required_apps = ["Isambane-Mining/engineering"]\n', encoding="utf-8"
            )
            (root / "pyproject.toml").write_text(
                '[project]\ndependencies = ["frappe~=16.68.0"]\n', encoding="utf-8"
            )
            (root / "is_production/example.py").write_text(
                'import erpnext\n# engineering is mentioned in a comment\n', encoding="utf-8"
            )
            result = audit(root)
            self.assertEqual(result["required_apps"], ["Isambane-Mining/engineering"])
            self.assertEqual(result["pyproject_external_dependencies"], [])
            self.assertEqual(len(result["external_imports"]), 1)
            self.assertEqual(result["external_imports"][0]["module"], "erpnext")
            self.assertTrue(any("comment" in item["text"] for item in result["textual_references"]))


if __name__ == "__main__":
    unittest.main()
