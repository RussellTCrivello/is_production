#!/usr/bin/env python3
"""Audit this app's direct and dynamically referenced external dependencies.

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


EXTERNAL_ROOTS = {"erpnext", "engineering", "frappe_whatsapp", "ir", "hrms"}
TEXT_SUFFIXES = {".py", ".js", ".ts", ".vue", ".html", ".json"}
DYNAMIC_CALLS = {
    "import_module",
    "importlib.import_module",
    "__import__",
    "frappe.get_attr",
    "frappe.enqueue",
    "frappe.enqueue_doc",
    "frappe.get_app_path",
}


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


def _external_module_value(value, *, allow_exact=True):
    """Whether a string denotes an external module/asset, not an internal path."""
    if not isinstance(value, str):
        return False
    value = value.strip()
    if value.startswith(("/assets/engineering/", "/assets/erpnext/")):
        return True
    for root in EXTERNAL_ROOTS:
        if value.startswith(root + ".") or value.startswith(root + "/"):
            return True
        if allow_exact and value == root:
            return True
    return False


def dynamic_external_references(root):
    """Find external module paths hidden in executable strings.

    Direct imports are covered by :func:`python_imports`.  This second pass is
    deliberately limited to module-loading/RPC calls, hook constants, and
    JavaScript string literals.  It does not treat arbitrary prose, comments,
    or internal ``is_production...owned.engineering`` paths as dependencies.
    """
    root = Path(root).resolve()
    app = root / "is_production"
    findings = []
    for path in sorted(app.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeError):
            continue
        for node in ast.walk(tree):
            values = []
            call_name = None
            if isinstance(node, ast.Call) and node.args:
                try:
                    call_name = ast.unparse(node.func)
                except (ValueError, TypeError):
                    call_name = None
                if call_name in DYNAMIC_CALLS:
                    argument = node.args[0]
                    if isinstance(argument, ast.Constant):
                        values = [argument.value]
                    elif isinstance(argument, ast.JoinedStr):
                        values = [
                            part.value
                            for part in argument.values
                            if isinstance(part, ast.Constant)
                            and isinstance(part.value, str)
                        ]
            # Hook values are not calls, but Frappe later resolves them as
            # module/function paths.  Other arbitrary constants are ignored.
            if path.name == "hooks.py" and isinstance(node, ast.Constant):
                values = [node.value]
                call_name = "hook"
            if not values:
                continue
            for value in values:
                is_app_path = call_name == "frappe.get_app_path"
                if _external_module_value(value, allow_exact=is_app_path):
                    findings.append({
                        "file": str(path), "line": node.lineno,
                        "module": value.strip() if isinstance(value, str) else value,
                        "kind": call_name or "dynamic",
                    })
    # JavaScript has no Python AST available here.  A small lexer is enough for
    # module-path strings and avoids treating quoted text in comments as code.
    for path in sorted(app.rglob("*.js")):
        if "__pycache__" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        for value, start in _javascript_strings(text):
            if _external_module_value(value, allow_exact=False):
                findings.append({
                    "file": str(path),
                    "line": text.count(chr(10), 0, start) + 1,
                    "module": value[:300],
                    "kind": "javascript",
                })
    return findings


def _javascript_strings(text):
    """Yield (string value, start offset), ignoring JS comments.

    This intentionally handles ordinary quoted strings and template literals;
    it is not a JavaScript parser and does not need to evaluate expressions.
    """
    index = 0
    length = len(text)
    while index < length:
        if text.startswith("//", index):
            newline = text.find(chr(10), index + 2)
            index = length if newline < 0 else newline + 1
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
            continue
        quote = text[index]
        if quote not in {'\"', "'", "`"}:
            index += 1
            continue
        start = index
        index += 1
        value = []
        while index < length:
            char = text[index]
            if char == "\\" and index + 1 < length:
                value.extend((char, text[index + 1]))
                index += 2
                continue
            if char == quote:
                index += 1
                break
            if char == chr(10) and quote != "`":
                # Invalid/unterminated ordinary string: resume at the next line.
                break
            value.append(char)
            index += 1
        yield "".join(value), start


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
        "dynamic_external_references": dynamic_external_references(root),
        # Textual matches are deliberately separate: comments and documentation
        # need human review and are not automatically runtime imports.
        "textual_references": textual_references(app),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--strict", action="store_true", help="Fail if any external import, dynamic reference, or required app remains")
    args = parser.parse_args()
    result = audit(args.root)
    blockers = bool(
        result["required_apps"]
        or result["pyproject_external_dependencies"]
        or result["external_imports"]
        or result.get("dynamic_external_references", [])
    )
    result["blockers_detected"] = blockers
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.strict and blockers:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
