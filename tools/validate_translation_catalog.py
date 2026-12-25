#!/usr/bin/env python3
"""Audit a gettext catalog and optionally compile a reviewed release MO.

A release is accepted only when every source entry has a non-empty, non-fuzzy
translation, all checked formatting survives, and (when supplied) the PO and
source inventory contain exactly the same message identities. This is a
structural gate, not a substitute for linguistic or RTL review.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional

from babel.messages.catalog import Catalog
from babel.messages.mofile import read_mo, write_mo
from babel.messages.pofile import read_po

try:  # Support direct script execution as well as package imports in tests.
    from .translation_safety import translation_issues
except ImportError:  # pragma: no cover - exercised by the command-line workflow
    from translation_safety import translation_issues


def _values(value):
    if isinstance(value, (tuple, list)):
        return list(value)
    if isinstance(value, dict):
        return list(value.values())
    return [value]


def _text(value):
    # Babel's MO reader may expose context as bytes while PO uses text.
    return value.decode("utf-8") if isinstance(value, bytes) else value


def _message_keys(message):
    """Yield source/context identities for simple and plural messages."""

    context = _text(message.context)
    for source in _values(message.id):
        yield _text(source), context


def _inventory_keys(inventory: Iterable[dict]):
    for item in inventory:
        yield item["msgid"], item.get("context")


def audit_catalog(catalog: Catalog, inventory: Optional[Iterable[dict]] = None) -> dict:
    """Return a machine-readable release audit for a Babel catalog."""

    messages = [message for message in catalog if message.id]
    errors = []
    if not messages:
        errors.append({"issues": ["catalog contains no translatable messages"]})
    warnings = []
    translated = 0
    untranslated = 0
    fuzzy = 0
    mismatches = 0
    entries = 0

    for message in messages:
        sources = _values(message.id)
        targets = _values(message.string)
        if len(sources) != len(targets):
            errors.append({
                "msgid": message.id,
                "context": message.context,
                "issues": ["plural source/translation entry counts differ"],
            })
            continue
        if "fuzzy" in message.flags:
            fuzzy += len(sources)
            errors.append({
                "msgid": message.id,
                "context": message.context,
                "issues": ["fuzzy translation requires review"],
            })
        for source, target in zip(sources, targets):
            entries += 1
            if not isinstance(target, str) or not target.strip():
                untranslated += 1
                errors.append({
                    "msgid": source,
                    "context": message.context,
                    "issues": ["empty translation"],
                })
                continue
            translated += 1
            issues = translation_issues(source, target)
            if issues:
                mismatches += 1
                errors.append({
                    "msgid": source,
                    "context": message.context,
                    "issues": issues,
                })
            # Unchanged Latin text is not automatically wrong: CAD identifiers,
            # file formats, and other technical values must remain unchanged.
            # It is surfaced for human review without blocking a structural MO.
            if isinstance(target, str) and target == source and any(c.isalpha() for c in source):
                warnings.append({
                    "msgid": source,
                    "context": message.context,
                    "issues": ["unchanged source text; confirm this is intentional"],
                })

    missing = []
    extra = []
    duplicate_inventory = []
    if inventory is not None:
        expected = list(_inventory_keys(inventory))
        actual = [key for message in messages for key in _message_keys(message)]
        expected_counts = Counter(expected)
        actual_counts = Counter(actual)
        duplicate_inventory = [key for key, count in expected_counts.items() if count > 1]
        missing = [key for key, count in expected_counts.items() if actual_counts[key] < count]
        extra = [key for key, count in actual_counts.items() if expected_counts[key] < count]
        if duplicate_inventory:
            errors.append({"issues": ["duplicate source identities in inventory"]})
        if missing:
            errors.append({"issues": ["source messages missing from PO"], "messages": missing})
        if extra:
            errors.append({"issues": ["PO messages absent from source inventory"], "messages": extra})

    # De-duplicate repeated error records while retaining their order. This is
    # useful when a plural message has more than one damaged entry.
    unique_errors = []
    seen = set()
    for error in errors:
        marker = json.dumps(error, ensure_ascii=False, sort_keys=True, default=str)
        if marker not in seen:
            seen.add(marker)
            unique_errors.append(error)
    report = {
        "messages": len(messages),
        "entries": entries,
        "translated_entries": translated,
        "untranslated_entries": untranslated,
        "fuzzy_entries": fuzzy,
        "token_mismatches": mismatches,
        "unchanged_source_warnings": len(warnings),
        "missing_from_po": len(missing),
        "extra_in_po": len(extra),
        "release_ready": not unique_errors,
        "errors": unique_errors,
        "warnings": warnings,
    }
    return report


def _read_inventory(path):
    if not path:
        return None
    with Path(path).open(encoding="utf-8") as stream:
        inventory = json.load(stream)
    if not isinstance(inventory, list) or not all(isinstance(item, dict) and isinstance(item.get("msgid"), str) for item in inventory):
        raise ValueError("The extraction inventory must be a list of objects with string msgids")
    return inventory


def compile_release(po_path, output_mo, inventory_path=None) -> tuple[dict, Optional[Path]]:
    """Compile *po_path* only after a successful release audit.

    Returns ``(report, mo_path)``. On rejection ``mo_path`` is ``None`` and an
    existing output file is left untouched rather than replaced with a partial
    catalog.
    """

    with Path(po_path).open("rb") as stream:
        catalog = read_po(stream)
    report = audit_catalog(catalog, _read_inventory(inventory_path))
    if not report["release_ready"]:
        return report, None
    output = Path(output_mo)
    if output.resolve() == Path(po_path).resolve():
        raise ValueError("The MO output must not overwrite the source PO file")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=output.parent, prefix=f".{output.name}.", suffix=".tmp"
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with temporary.open("wb") as stream:
            write_mo(stream, catalog)
        # Verify the actual artifact, not just the pre-write catalog. In
        # particular this guards against relying on Babel's fuzzy-entry behavior.
        with temporary.open("rb") as stream:
            compiled = read_mo(stream)
        compiled_keys = {key for message in compiled if message.id for key in _message_keys(message)}
        source_keys = {key for message in catalog if message.id for key in _message_keys(message)}
        if compiled_keys != source_keys:
            return {
                **report,
                "release_ready": False,
                "errors": report["errors"] + [{"issues": ["compiled MO does not contain every reviewed entry"]}],
            }, None
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return report, output


def _summary(report):
    return {key: value for key, value in report.items() if key not in {"errors", "warnings"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("po", help="PO catalog to audit")
    parser.add_argument("--inventory", help="Optional extraction JSON used to check missing/extra msgids")
    parser.add_argument("--compile", metavar="MO", help="Write an MO only if the catalog is release-ready")
    parser.add_argument("--report", help="Write the complete audit JSON to this path")
    parser.add_argument("--details", action="store_true", help="Include errors and warnings in stdout")
    args = parser.parse_args()

    with Path(args.po).open("rb") as stream:
        catalog = read_po(stream)
    report = audit_catalog(catalog, _read_inventory(args.inventory))
    mo_path = None
    if args.compile:
        report, mo_path = compile_release(args.po, args.compile, args.inventory)
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    output = {"mo": str(mo_path) if mo_path else None, **_summary(report)}
    if args.details:
        output["errors"] = report["errors"]
        output["warnings"] = report["warnings"]
    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
    return 0 if report["release_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
