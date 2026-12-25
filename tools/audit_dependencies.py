#!/usr/bin/env python3
"""Audit this app's direct external runtime and test dependencies.

This is an inventory, not proof of transitive independence. In particular,
required apps must also be inspected for their own required_apps declarations.
Use --strict in CI only after every reported blocker has been removed.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import runpy
import tomllib
from pathlib import Path


EXTERNAL_ROOTS = {"erpnext", "engineering", "frappe_whatsapp"}
TEXT_SUFFIXES = {".py", ".js", ".ts", ".vue", ".html", ".json"}


def python_imports(root):
    findings = []
    for path in sorted(root.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeError) as error:
            findings.append({"file": str(path), "error": str(error)})
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.split(".", 1)[0] in EXTERNAL_ROOTS:
                    findings.append({
                        "file": str(path), "line": node.lineno, "module": name,
                    })
    return findings


def textual_references(root):
    findings = []
    pattern = re.compile(r"\b(?:engineering|erpnext|frappe_whatsapp)\b", re.IGNORECASE)
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES or "__pycache__" in path.parts:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeError, OSError):
            continue
        for lineno, line in enumerate(lines, 1):
            if pattern.search(line):
                findings.append({"file": str(path), "line": lineno, "text": line.strip()[:300]})
    return findings


def audit(root):
    root = Path(root).resolve()
    app = root / "is_production"
    hooks = runpy.run_path(str(app / "hooks.py"))
    with (root / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)
    dependencies = project.get("project", {}).get("dependencies", [])
    external_imports = python_imports(app) + python_imports(root / "tests")
    return {
        "required_apps": hooks.get("required_apps", []),
        "pyproject_external_dependencies": [
            value for value in dependencies
            if any(name in value.lower() for name in ("erpnext", "engineering", "whatsapp"))
        ],
        "external_imports": external_imports,
        # Textual matches are deliberately separate: comments and documentation
        # need human review and are not automatically runtime imports.
        "textual_references": textual_references(app),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--strict", action="store_true", help="Fail if any external import/required app remains")
    args = parser.parse_args()
    result = audit(args.root)
    blockers = bool(result["required_apps"] or result["pyproject_external_dependencies"] or result["external_imports"])
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps({"blockers_detected": blockers}, indent=2))
    if args.strict and blockers:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
