#!/usr/bin/env python3
"""Build a source POT and an explicitly incomplete Arabic review draft.

The Arabic draft uses exact source matches from the supplied Frappe/ERPNext
PO-derived maps, but marks every reused translation fuzzy. Empty translations
are intentional: this command never represents partial localization as done.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.pofile import write_po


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


def protected_tokens(value):
    """Return placeholders and HTML tags that a translation must preserve."""
    placeholders = re.findall(r"\{[^{}]*\}|%\d*\$?[a-zA-Z]|%%", value or "")
    tags = re.findall(r"</?[A-Za-z][^>]*>", value or "")
    return sorted(placeholders), sorted(tags)


def build(inventory_path, output_dir, frappe_tm=None, erpnext_tm=None):
    with Path(inventory_path).open(encoding="utf-8") as stream:
        inventory = json.load(stream)
    if not isinstance(inventory, list):
        raise ValueError("The extraction inventory must be a list")
    msgids = [item["msgid"] for item in inventory]
    if len(msgids) != len(set(msgids)):
        raise ValueError("The extraction inventory contains duplicate msgids")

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
        )
    pot_path = output / "main.pot"
    with pot_path.open("wb") as stream:
        write_po(stream, pot, include_lineno=True, width=100)
    # Babel terminates PO files with a blank line. Keep one final newline so
    # generated catalogs also pass Git's whitespace checks.
    pot_path.write_bytes(pot_path.read_bytes().rstrip(b"\n") + b"\n")

    # The draft is deliberately not a release catalog. Fuzzy matches require
    # review in their actual app context; unmatched strings remain empty.
    memory = load_json(frappe_tm)
    memory.update(load_json(erpnext_tm))
    arabic = Catalog(
        locale="ar_SA", project="is_production", version="1.0", creation_date=now,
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
        if translation and protected_tokens(source) != protected_tokens(translation):
            rejected.add(source)
            translation = ""
        status = "fuzzy-review" if translation else "rejected-mismatch" if source in rejected else "untranslated"
        draft_rows.append((source, translation, status))
        message = arabic.add(
            source, translation,
            locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []),
        )
        if translation:
            exact += 1
            message.flags.add("fuzzy")
    with (output / "ar-draft.po").open("wb") as stream:
        write_po(stream, arabic, include_lineno=True, width=100)
    with (output / "ar-draft.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["msgid", "msgstr", "status"])
        writer.writerows(draft_rows)
    print(json.dumps({
        "msgids": len(inventory),
        "translation_memory_matches": exact,
        "rejected_translation_memory_matches": len(rejected),
        "untranslated": len(inventory) - exact,
        "pot": str(output / "main.pot"),
        "arabic_draft": str(output / "ar-draft.po"),
        "arabic_draft_csv": str(output / "ar-draft.csv"),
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
