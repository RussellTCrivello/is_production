"""Prevent app replacements from silently taking over existing DocTypes.

Frappe DocType names and module ownership are site-global.  The owned-replacement
files in this working tree are a draft, not a migration.  Before Frappe
synchronizes this app's schema, compare every shipped DocType with the existing
site metadata and stop on a module mismatch.  No records are changed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping


def _app_path(app_path: str | Path | None) -> Path:
    if app_path is not None:
        return Path(app_path)
    import frappe

    return Path(frappe.get_app_path("is_production"))


def local_doctype_modules(app_path: str | Path | None = None) -> dict[str, str]:
    """Return shipped DocType names and their declared Frappe modules."""
    root = _app_path(app_path)
    result: dict[str, str] = {}
    # DocTypes live in several modules in this app (Production, master data,
    # GIS and CAD).  Restricting the scan to production/doctype would let an
    # existing Asset/Company/Employee collision bypass the guard.
    for path in root.rglob("*.json"):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(document, dict) or document.get("doctype") != "DocType":
            continue
        name = document.get("name")
        module = document.get("module")
        if isinstance(name, str) and name and isinstance(module, str) and module:
            result[name] = module
    return result


def local_doctype_names(app_path: str | Path | None = None) -> list[str]:
    """Return DocType names shipped by this app, without importing Frappe."""
    return sorted(local_doctype_modules(app_path))


def ownership_collisions(
    rows: Iterable[Any], expected_modules: Mapping[str, str]
) -> list[str]:
    """Return shipped names whose existing DocType has a different module.

    Rows may be Frappe dictionaries or objects.  This pure function keeps the
    safety rule testable without a database or a Frappe installation.
    """
    collisions = []
    for row in rows:
        if isinstance(row, dict):
            name = row.get("name")
            module = row.get("module")
        else:
            name = getattr(row, "name", None)
            module = getattr(row, "module", None)
        if name in expected_modules and module != expected_modules[name]:
            collisions.append(name)
    return sorted(set(collisions))


def guard_doctype_ownership() -> None:
    """Abort installation/migration before a cross-app DocType collision."""
    import frappe

    expected = local_doctype_modules()
    if not expected:
        return
    rows = frappe.get_all(
        "DocType",
        filters={"name": ["in", sorted(expected)]},
        fields=["name", "module"],
    )
    collisions = ownership_collisions(rows, expected)
    if not collisions:
        return
    frappe.throw(
        "This app contains draft replacements for existing DocTypes owned by "
        "another module: " + ", ".join(collisions) + ". No records were migrated. "
        "Export the existing schemas and approve an ownership/migration plan "
        "before installing or migrating this replacement.",
        title="DocType ownership conflict",
    )
