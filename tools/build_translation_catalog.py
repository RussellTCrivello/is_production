#!/usr/bin/env python3
"""Build a source POT and an explicitly incomplete Arabic review draft.

The Arabic draft uses exact source matches from the supplied Frappe/ERPNext
PO-derived maps, but marks every reused translation fuzzy. Empty translations
are intentional: this command never represents partial localization as done.

The CSV written as ``ar-draft.csv`` uses Frappe's ``msgid,msgstr,msgctxt``
column order. Review status and source locations are kept separately in
``ar-review.csv`` so the draft cannot be mistaken for a ready import file.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.pofile import write_po

try:  # Support both ``python -m tools...`` and direct script execution.
    from .translation_safety import protected_tokens, translation_issues
except ImportError:  # pragma: no cover - exercised by the command-line workflow
    from translation_safety import protected_tokens, translation_issues


def locations(value):
    result = []
    for location in value:
        path, separator, line = location.rpartition(":")
        if separator and line.isdigit():
            result.append((path, int(line)))
        else:
            result.append((location, 0))
    return result


def load_json(path):
    if not path:
        return {}
    with Path(path).open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def _write_po(path: Path, catalog: Catalog):
    with path.open("wb") as stream:
        write_po(stream, catalog, include_lineno=True, width=100)
    # Babel terminates PO files with a blank line. Keep one final newline so
    # generated catalogs also pass Git's whitespace checks.
    path.write_bytes(path.read_bytes().rstrip(b"\n") + b"\n")


def build(inventory_path, output_dir, frappe_tm=None, erpnext_tm=None):
    with Path(inventory_path).open(encoding="utf-8") as stream:
        inventory = json.load(stream)
    if not isinstance(inventory, list):
        raise ValueError("The extraction inventory must be a list")
    identities = [(item["msgid"], item.get("context")) for item in inventory]
    if len(identities) != len(set(identities)):
        raise ValueError("The extraction inventory contains duplicate source/context identities")

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    pot = Catalog(
        project="is_production",
        version="1.0",
        copyright_holder="Isambane Mining (Pty) Ltd",
        msgid_bugs_address="developers@isambane.co.za",
        creation_date=now, fuzzy=False,
    )
    pot.header_comment = "# Source catalog generated from the application tree; review before release."
    for item in inventory:
        pot.add(
            item["msgid"],
            "",
            locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []),
            context=item.get("context"),
        )
    pot_path = output / "main.pot"
    _write_po(pot_path, pot)

    # The draft is deliberately not a release catalog. Fuzzy matches require
    # review in their actual app context; unmatched strings remain empty.
    memory = load_json(frappe_tm)
    memory.update(load_json(erpnext_tm))
    arabic = Catalog(
        locale="ar", project="is_production", version="1.0", creation_date=now,
        revision_date=now, language_team="Arabic", charset="UTF-8", fuzzy=False,
        msgid_bugs_address="developers@isambane.co.za",
    )
    arabic.header_comment = "# DRAFT: fuzzy translation-memory matches and untranslated strings; not complete."
    exact = 0
    rejected = set()
    draft_rows = []
    for item in inventory:
        source = item["msgid"]
        translation = memory.get(source, "")
        issues = translation_issues(source, translation) if translation else []
        if translation and (not isinstance(translation, str) or issues):
            rejected.add(source)
            translation = ""
        status = "fuzzy-review" if translation else "rejected-mismatch" if source in rejected else "untranslated"
        context = item.get("context") or ""
        draft_rows.append({
            "msgid": source,
            "msgstr": translation,
            "msgctxt": context,
            "status": status,
            "comments": item.get("comments", []),
            "locations": item.get("locations", []),
        })
        message = arabic.add(
            source, translation,
            locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []),
            context=item.get("context"),
        )
        if translation:
            exact += 1
            # Babel's MO writer omits fuzzy messages. Keeping every reused
            # match fuzzy makes the draft safe to inspect and prevents an
            # accidental partial release from looking complete.
            message.flags.add("fuzzy")
    _write_po(output / "ar-draft.po", arabic)

    # This file intentionally follows Frappe's csv_to_po input format. It has
    # no header because Frappe reads every row; do not add a status column:
    # Frappe treats the third column as msgctxt. This remains a review artifact,
    # not an approved import file while any row is fuzzy or empty.
    with (output / "ar-draft.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        for row in draft_rows:
            writer.writerow([row["msgid"], row["msgstr"], row["msgctxt"]])
    with (output / "ar-review.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["msgid", "msgstr", "msgctxt", "status", "comments", "locations"])
        for row in draft_rows:
            writer.writerow([
                row["msgid"], row["msgstr"], row["msgctxt"], row["status"],
                json.dumps(row["comments"], ensure_ascii=False),
                json.dumps(row["locations"], ensure_ascii=False),
            ])
    print(json.dumps({
        "msgids": len(inventory),
        "translation_memory_matches": exact,
        "rejected_translation_memory_matches": len(rejected),
        "untranslated": len(inventory) - exact,
        "pot": str(pot_path),
        "arabic_draft": str(output / "ar-draft.po"),
        "arabic_draft_csv": str(output / "ar-draft.csv"),
        "arabic_review_csv": str(output / "ar-review.csv"),
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", help="JSON inventory produced by extract_translations.py")
    parser.add_argument("output_dir", help="Directory for main.pot and explicitly draft Arabic files")
    parser.add_argument("--frappe-tm", help="JSON msgid-to-Arabic map derived from Frappe ar.po")
    parser.add_argument("--erpnext-tm", help="JSON msgid-to-Arabic map derived from ERPNext ar.po")
    args = parser.parse_args()
    build(args.inventory, args.output_dir, args.frappe_tm, args.erpnext_tm)


if __name__ == "__main__":
    main()
