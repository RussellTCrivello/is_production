import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools import audit_dependencies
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

    def test_cli_emits_one_parseable_json_document_with_blocker_status(self):
        result = {
            "required_apps": ["external/app"],
            "pyproject_external_dependencies": [],
            "external_imports": [],
            "textual_references": [],
        }
        output = io.StringIO()
        with patch.object(audit_dependencies, "audit", return_value=result), patch.object(
            sys, "argv", ["audit_dependencies.py"]
        ), redirect_stdout(output):
            audit_dependencies.main()

        payload = json.loads(output.getvalue())
        self.assertTrue(payload["blockers_detected"])
        self.assertEqual(payload["required_apps"], ["external/app"])


if __name__ == "__main__":
    unittest.main()
