#!/usr/bin/env python3
"""Build the Arabic interface activation catalogs from a refreshed inventory.

The review draft remains untouched.  This command creates a separate, non-fuzzy
PO and an optional headerless Frappe CSV.  Explicit interface overrides take
precedence over the machine draft.  Entries with no Arabic value retain their
source text as an explicit fallback so the activation catalog is complete and
can be compiled; this is a structural activation, not linguistic approval.

Example:
    python3 tools/build_arabic_interface.py \
        --inventory /tmp/is-production-ar-current/msgids.json \
        --review-csv is_production/locale/review/ar-machine-review.csv \
        --overrides is_production/locale/review/ar-interface-overrides.json \
        --output-dir is_production/locale \
        --csv-output is_production/translations/ar.csv \
        --mo-output /tmp/is-production-ar-current/is_production.mo \
        --report /tmp/is-production-ar-current/activation-summary.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from string import Formatter

from babel.messages.catalog import Catalog
from babel.messages.mofile import read_mo, write_mo
from babel.messages.pofile import write_po

try:  # Support both package imports and direct script execution.
    from .translation_safety import translation_issues
    from .validate_translation_catalog import audit_catalog
except ImportError:  # pragma: no cover - exercised by direct CLI use
    from translation_safety import translation_issues
    from validate_translation_catalog import audit_catalog


ARABIC_RE = re.compile(r"[\u0600-\u06ff]")


def _frappe_placeholder_fields(text):
    """Match Frappe 16.68's compiler placeholder parser."""
    fields = [field for _, field, _, _ in Formatter().parse(text) if field is not None]
    automatic = iter(range(len(fields)))
    names = [re.split(r"[.\[]", field, maxsplit=1)[0] for field in fields]
    return {
        name or str(next(automatic))
        for name in names
        if not name or name.isdigit() or name.isidentifier()
    }


def _frappe_placeholder_issue(source, target):
    """Return an issue when Frappe would mark this message fuzzy."""
    try:
        allowed = _frappe_placeholder_fields(source)
    except ValueError:
        # Frappe deliberately accepts a source it cannot parse.
        return None
    try:
        if _frappe_placeholder_fields(target) <= allowed:
            return None
    except ValueError:
        if not allowed:
            return None
    return "Frappe placeholder mismatch; the bench compiler would mark this entry fuzzy"


def locations(value):
    result = []
    for location in value:
        path, separator, line = location.rpartition(":")
        if separator and line.isdigit():
            result.append((path, int(line)))
        else:
            result.append((location, 0))
    return result


def read_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, (list, dict)):
        raise ValueError(f"Expected JSON in {path}")
    return value


def read_inventory(path):
    inventory = read_json(path)
    if not isinstance(inventory, list) or not all(
        isinstance(item, dict) and isinstance(item.get("msgid"), str)
        for item in inventory
    ):
        raise ValueError("The extraction inventory must be a list of objects with string msgids")
    identities = [(item["msgid"], item.get("context")) for item in inventory]
    if len(identities) != len(set(identities)):
        raise ValueError("The extraction inventory contains duplicate source/context identities")
    return inventory


def read_review(path):
    if not path:
        return {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    required = {"msgid", "msgstr"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("The review CSV must contain msgid and msgstr columns")
    result = {}
    for row in rows:
        key = (row["msgid"], row.get("msgctxt") or None)
        if key in result:
            raise ValueError(f"Duplicate review identity: {key!r}")
        result[key] = row["msgstr"]
    # The supplied draft has no contexts.  Also accept a source-only map for
    # small hand-built inventories and older review exports.
    for row in rows:
        result.setdefault((row["msgid"], None), row["msgstr"])
    return result


def read_overrides(path):
    if not path:
        return {}
    value = read_json(path)
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(target, str) and target.strip()
        for key, target in value.items()
    ):
        raise ValueError("Overrides must be a JSON object of non-empty source/translation strings")
    return value


def _write_po(path: Path, catalog: Catalog):
    with path.open("wb") as stream:
        write_po(stream, catalog, include_lineno=True, width=100, sort_output=True)
    path.write_bytes(path.read_bytes().rstrip(b"\n") + b"\n")


def _new_catalog(locale, now):
    return Catalog(
        locale=locale,
        project="is_production",
        version="1.0",
        copyright_holder="Isambane Mining (Pty) Ltd",
        msgid_bugs_address="developers@isambane.co.za",
        creation_date=now,
        revision_date=now,
        language_team="Arabic" if locale == "ar" else "English",
        last_translator="Isambane Mining (Pty) Ltd",
        charset="UTF-8",
        fuzzy=False,
    )


def build(inventory_path, review_csv, overrides_path, output_dir, csv_output=None, mo_output=None):
    inventory = read_inventory(inventory_path)
    review = read_review(review_csv)
    overrides = read_overrides(overrides_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)

    pot = _new_catalog(None, now)
    pot.header_comment = "# Source catalog generated from the application tree; review before release."
    arabic = _new_catalog("ar", now)
    arabic.header_comment = (
        "# Machine-assisted Arabic interface activation; unreviewed and not "
        "linguistically certified. Source fallbacks are intentional."
    )

    rows = []
    applied_override_labels = set()
    override_entries = 0
    source_fallbacks = 0
    arabic_entries = 0
    frappe_placeholder_errors = 0
    for item in inventory:
        source = item["msgid"]
        context = item.get("context")
        key = (source, context)
        pot.add(
            source,
            "",
            locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []),
            context=context,
        )
        override_label = source if source in overrides else source.strip()
        if override_label in overrides:
            target = overrides[override_label]
            if override_label != source:
                # Workspace/page extractors sometimes preserve significant
                # leading or trailing whitespace in the msgid. Keep that
                # layout while translating the label itself.
                prefix = source[: len(source) - len(source.lstrip())]
                suffix = source[len(source.rstrip()) :]
                target = prefix + target + suffix
            applied_override_labels.add(override_label)
            override_entries += 1
        else:
            target = review.get(key) or review.get((source, None)) or source
        if not isinstance(target, str) or not target.strip():
            raise ValueError(f"Empty activation translation for {source!r}")
        issues = translation_issues(source, target)
        if issues:
            raise ValueError(f"Formatting damage for {source!r}: {issues}")
        frappe_issue = _frappe_placeholder_issue(source, target)
        if frappe_issue:
            frappe_placeholder_errors += 1
            raise ValueError(f"{frappe_issue} for {source!r}")
        if target == source:
            source_fallbacks += 1
        if ARABIC_RE.search(target):
            arabic_entries += 1
        message = arabic.add(
            source,
            target,
            locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []),
            context=context,
        )
        # Never inherit fuzzy flags from a review catalog or a translation
        # memory match.  This is a separate activation copy by design.
        message.flags.discard("fuzzy")
        rows.append([source, target, context or ""])

    unused_overrides = sorted(set(overrides) - applied_override_labels)
    if unused_overrides:
        raise ValueError(f"Overrides absent from the refreshed inventory: {unused_overrides}")

    report = audit_catalog(arabic, inventory)
    if not report["release_ready"]:
        raise ValueError(f"Activation catalog failed its structural audit: {report['errors'][:3]}")

    _write_po(output / "main.pot", pot)
    _write_po(output / "ar.po", arabic)
    if csv_output:
        csv_path = Path(csv_output)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
    else:
        csv_path = None

    mo_path = None
    if mo_output:
        mo_path = Path(mo_output)
        mo_path.parent.mkdir(parents=True, exist_ok=True)
        with mo_path.open("wb") as stream:
            write_mo(stream, arabic)
        with mo_path.open("rb") as stream:
            compiled = read_mo(stream)
        expected = {(item["msgid"], item.get("context")) for item in inventory}
        actual = {
            (
                message.id.decode("utf-8") if isinstance(message.id, bytes) else message.id,
                message.context.decode("utf-8") if isinstance(message.context, bytes) else message.context,
            )
            for message in compiled
            if message.id
        }
        if actual != expected:
            raise ValueError("Compiled MO does not contain every activation entry")

    summary = {
        "inventory_messages": len(inventory),
        "po_messages": len([message for message in arabic if message.id]),
        "arabic_entries": arabic_entries,
        "source_fallbacks": source_fallbacks,
        "interface_overrides": len(applied_override_labels),
        "override_entries": override_entries,
        "fuzzy_entries": report["fuzzy_entries"],
        "formatting_errors": report["token_mismatches"],
        "frappe_placeholder_errors": frappe_placeholder_errors,
        "unchanged_source_warnings": report["unchanged_source_warnings"],
        "release_ready_structurally": report["release_ready"],
        "pot": str(output / "main.pot"),
        "po": str(output / "ar.po"),
        "csv": str(csv_path) if csv_path else None,
        "mo": str(mo_path) if mo_path else None,
        "certification": "machine-assisted; no linguistic or professional approval claimed",
    }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--review-csv", required=True)
    parser.add_argument("--overrides", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--csv-output")
    parser.add_argument("--mo-output")
    parser.add_argument("--report")
    args = parser.parse_args()
    summary = build(
        args.inventory,
        args.review_csv,
        args.overrides,
        args.output_dir,
        args.csv_output,
        args.mo_output,
    )
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
