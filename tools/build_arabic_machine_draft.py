#!/usr/bin/env python3
"""Build a complete, explicitly unapproved Arabic machine-translation draft.

This command is intentionally different from ``build_translation_catalog.py``:
it uses an offline English-to-Arabic model to fill review entries, while the
latter only imports exact translation memory.  Every generated message is
marked fuzzy, including technical values and source fallbacks.  The command
never writes an MO and never describes the result as professionally reviewed.

The model is optional at import time so the structural helpers and existing
translation tests remain usable without the model dependencies.  Install
``ctranslate2`` and ``sentencepiece`` in the environment used to run this
command, and supply a converted Argos English/Arabic model with ``--model-root``.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.pofile import write_po

try:  # Support both package imports and direct script execution.
    from .translation_safety import translation_issues
    from .validate_translation_catalog import audit_catalog
except ImportError:  # pragma: no cover - exercised by direct CLI use
    from translation_safety import translation_issues
    from validate_translation_catalog import audit_catalog


# Keep formatting out of the model's input.  The segment reassembly below puts
# the original tokens back verbatim; translation_issues then checks the final
# result as a second, independent guard.
PROTECTED_RE = re.compile(
    r"<!--[\s\S]*?-->"                 # HTML comment
    r"|</?[A-Za-z][^>]*>"               # HTML tag
    r"|&(?:[A-Za-z][A-Za-z0-9]+|#[0-9]+|#[xX][0-9A-Fa-f]+);"
    r"|\$\{[^{}]*\}"                    # JavaScript placeholder
    r"|\{[^{}]*\}"                      # Python/ICU placeholder
    r"|%\([^)]*\)[a-zA-Z]"              # mapping printf placeholder
    r"|%(?:\d+\$)?[-+0]?\d*(?:\.\d+)?[a-zA-Z]"
    r"|%%"                              # escaped percent
    r"|%"                               # literal percent (after printf forms)
    r"|&"                               # literal ampersand (after entities)
)
LAYOUT_OR_PROTECTED_RE = re.compile(PROTECTED_RE.pattern + r"|\r\n|\r|\n")
TOKEN_RE = re.compile(r"[A-Za-z]")
ARABIC_RE = re.compile(r"[\u0600-\u06ff]")

# These are identifiers, file formats, units, or other values which should not
# be forced through a general-purpose prose model.  Mixed prose is still
# translated; only the technical-only whole-string case is retained verbatim.
TECHNICAL_WORDS = {
    "adt", "adts", "bcm", "bcms", "cad", "crs", "dxf", "e57", "gis",
    "gml", "ifc", "iso", "kml", "las", "laz", "ldv", "obj", "qgis",
    "rgb", "srid", "stl", "step", "wms", "xyz", "api", "html", "json",
    "pdf", "csv", "xml", "svg", "png", "jpeg", "jpg", "wkb", "wkt",
    "ok", "en", "ar", "ws", "cat", "dsa", "tlb", "seq", "calc", "topo",
    "rom", "sag", "a", "u",
}


def norm(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"\s+", " ", value)
    return re.sub(r"^[^\w]+|[^\w]+$", "", value)


def technical_only(value: str) -> bool:
    """Return true for values that are safer to retain as source text."""
    text = PROTECTED_RE.sub(" ", value or "")
    text = re.sub(r"https?://\S+", " ", text)
    words = re.findall(r"[A-Za-z]+", text)
    if not words:
        return True
    # Single uppercase letters are common in labels such as "A & U".
    if all(
        word.lower() in TECHNICAL_WORDS
        or (len(word) <= 2 and word.isupper())
        for word in words
    ):
        return True
    # Preserve compact numeric/technical identifiers such as 2x12Hour when
    # there is no ordinary prose to translate.
    if re.search(r"\d", value) and re.fullmatch(r"[\dA-Za-z_.#/+:-]+", value.strip()):
        return True
    return False


def locations(value):
    result = []
    for location in value or []:
        path, separator, line = location.rpartition(":")
        if separator and line.isdigit():
            result.append((path, int(line)))
        else:
            result.append((location, 0))
    return result


def _write_po(path: Path, catalog: Catalog):
    with path.open("wb") as stream:
        write_po(stream, catalog, include_lineno=True, width=100)
    path.write_bytes(path.read_bytes().rstrip(b"\n") + b"\n")


def load_memory(paths):
    memory = {}
    origins = {}
    for path in paths or []:
        if not path:
            continue
        with Path(path).open(encoding="utf-8") as stream:
            values = json.load(stream)
        if not isinstance(values, dict):
            raise ValueError(f"Expected a JSON object in {path}")
        for source, target in values.items():
            if isinstance(target, str) and target and source not in memory:
                memory[source] = target
                origins[source] = Path(path).stem
    return memory, origins


class Translator:
    """Small batch wrapper around a converted CTranslate2/SentencePiece model."""

    def __init__(self, model_root: str, batch_size: int = 32):
        try:
            import ctranslate2
            import sentencepiece as spm
        except ImportError as exc:  # pragma: no cover - environment-specific
            raise SystemExit(
                "The offline model dependencies are missing. Install "
                "ctranslate2 and sentencepiece, or use the supplied draft "
                "without regenerating it."
            ) from exc
        root = Path(model_root)
        self.sp = spm.SentencePieceProcessor(model_file=str(root / "sentencepiece.model"))
        self.model = ctranslate2.Translator(
            str(root / "model"), device="cpu", compute_type="default",
            inter_threads=1, intra_threads=1,
        )
        self.batch_size = batch_size

    def decode(self, tokens):
        value = self.sp.decode_pieces(tokens).replace("▁", " ").replace("_", " ")
        return value[1:] if value.startswith(" ") else value

    def translate_many(self, texts):
        if not texts:
            return []
        tokenized = [self.sp.encode(text, out_type=str) for text in texts]
        output = []
        for start in range(0, len(tokenized), self.batch_size):
            batch = tokenized[start:start + self.batch_size]
            results = self.model.translate_batch(
                batch, beam_size=4, num_hypotheses=1, replace_unknowns=True,
                max_batch_size=self.batch_size, batch_type="tokens",
                length_penalty=0.2, return_scores=True,
            )
            output.extend(self.decode(result.hypotheses[0]) for result in results)
        return output


def make_plan(source: str):
    """Split a source into preserved tokens/layout and translatable cores."""
    pieces = []
    last = 0
    for match in LAYOUT_OR_PROTECTED_RE.finditer(source):
        if match.start() > last:
            pieces.append((False, source[last:match.start()]))
        # Layout and formatting are both copied verbatim.
        pieces.append((True, match.group(0)))
        last = match.end()
    if last < len(source):
        pieces.append((False, source[last:]))
    if not pieces:
        pieces = [(False, source)]

    cores = []
    for is_protected, value in pieces:
        if is_protected:
            continue
        core = value.strip()
        if core and TOKEN_RE.search(core) and not technical_only(core):
            cores.append(core)
    return pieces, cores


def assemble(pieces, translations):
    result = []
    for is_protected, value in pieces:
        if is_protected:
            result.append(value)
            continue
        core = value.strip()
        if core not in translations:
            result.append(value)
            continue
        leading = value[:len(value) - len(value.lstrip())]
        trailing = value[len(value.rstrip()):]
        translated = translations[core] or core
        result.append(leading + translated + trailing)
    return "".join(result)


def layout_signature(value):
    return [match.group(0) for match in re.finditer(r"\r\n|\r|\n", value or "")]


def restore_outer_whitespace(source, target):
    if not target or not target.strip():
        return ""
    leading = source[:len(source) - len(source.lstrip())]
    trailing = source[len(source.rstrip()):]
    return leading + target.strip() + trailing


def candidate_issues(source, target):
    issues = translation_issues(source, target)
    if not target or not target.strip():
        issues.append("empty model output")
    if layout_signature(source.strip()) != layout_signature(target.strip()):
        issues.append("newline/layout mismatch")
    # translation_safety checks HTML entities, but a bare ampersand in prose
    # is not an entity. Preserve it here as well; otherwise "A & U" could
    # silently become "A U" while passing the release gate's token checks.
    if (source or "").count("&") != (target or "").count("&"):
        issues.append("literal ampersand mismatch")
    return issues


def run_batches(translator, texts, batch_size, label):
    """Translate unique inputs in deterministic batches and return a map."""
    ordered = sorted(set(texts))
    values = {}
    started = time.time()
    for start in range(0, len(ordered), batch_size):
        chunk = ordered[start:start + batch_size]
        try:
            translated = translator.translate_many(chunk)
            if len(translated) != len(chunk):
                raise ValueError(
                    f"model returned {len(translated)} rows for {len(chunk)} inputs"
                )
        except Exception as exc:
            print(f"{label} batch error at {start}: {exc!r}", flush=True)
            translated = [""] * len(chunk)
        values.update(zip(chunk, translated))
        if start and start % (batch_size * 20) == 0:
            print(
                f"{label} progress {start}/{len(ordered)} "
                f"elapsed={time.time() - started:.1f}s", flush=True,
            )
    return values


def build(inventory_path, output_dir, model_root, frappe_tm=None, erpnext_tm=None,
          audit_report=None, batch_size=32):
    with Path(inventory_path).open(encoding="utf-8") as stream:
        inventory = json.load(stream)
    if not isinstance(inventory, list):
        raise ValueError("The extraction inventory must be a list")
    identities = [(item["msgid"], item.get("context")) for item in inventory]
    if len(identities) != len(set(identities)):
        raise ValueError("The extraction inventory contains duplicate source/context identities")

    memory, memory_origins = load_memory([frappe_tm, erpnext_tm])
    normalized = collections.defaultdict(list)
    for source, target in memory.items():
        if not candidate_issues(source, target):
            normalized[norm(source)].append((source, target))
    for candidates in normalized.values():
        candidates.sort(key=lambda pair: pair[0])

    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    rows = []
    pending = []
    for index, item in enumerate(inventory):
        source = item["msgid"]
        target = ""
        status = ""
        origin = ""
        if source in memory and not candidate_issues(source, memory[source]):
            target = memory[source]
            status = "memory"
            origin = memory_origins[source]
        elif not technical_only(source):
            candidates = [
                (old_source, old_target) for old_source, old_target in normalized.get(norm(source), [])
                if not candidate_issues(source, old_target)
            ]
            if candidates:
                target = candidates[0][1]
                status = "normalized-memory"
                origin = "translation-memory"
            else:
                pending.append(index)
        else:
            target = source
            status = "technical"
            origin = "unchanged"
        rows.append({
            "index": index, "msgid": source, "msgstr": target, "status": status,
            "origin": origin, "issues": [],
            "comments": item.get("comments", []), "locations": item.get("locations", []),
            "context": item.get("context") or "",
        })

    print(json.dumps({
        "entries": len(inventory), "initial_memory": sum(r["status"] == "memory" for r in rows),
        "initial_normalized_memory": sum(r["status"] == "normalized-memory" for r in rows),
        "technical": sum(r["status"] == "technical" for r in rows),
        "model_entries": len(pending),
    }), flush=True)

    translator = Translator(model_root, batch_size=batch_size) if pending else None
    # Try the complete message first.  This gives the model grammatical
    # context and often preserves gettext placeholders better than translating
    # isolated words.  Only rejected whole-message results need segmentation.
    whole_inputs = {index: rows[index]["msgid"].strip() for index in pending}
    whole_values = run_batches(
        translator, whole_inputs.values(), batch_size, "whole-message",
    ) if pending else {}
    segmented = []
    for index in pending:
        row = rows[index]
        source = row["msgid"]
        target = restore_outer_whitespace(source, whole_values[whole_inputs[index]])
        issues = candidate_issues(source, target)
        # An unchanged prose result is not useful as a translation draft; try
        # the segmented pass before declaring a source fallback.
        if not issues and target != source:
            row.update({"msgstr": target, "status": "model", "origin": "offline-argos", "issues": []})
        else:
            segmented.append(index)

    plans = {}
    needed_cores = set()
    for index in segmented:
        pieces, cores = make_plan(rows[index]["msgid"])
        plans[index] = pieces
        needed_cores.update(cores)
    segment_values = run_batches(
        translator, needed_cores, batch_size, "segmented-fallback",
    ) if needed_cores else {}

    for index in segmented:
        row = rows[index]
        source = row["msgid"]
        target = assemble(plans[index], segment_values)
        issues = candidate_issues(source, target)
        if issues:
            # A source fallback is nonempty and structurally safe, but remains
            # fuzzy and is explicitly identified for human review.
            target = source
            status = "source-fallback"
            origin = "unsafe-or-empty-model-output"
        elif target == source and TOKEN_RE.search(source):
            status = "model-unchanged"
            origin = "offline-argos-segmented"
            issues = []
        else:
            status = "model"
            origin = "offline-argos-segmented"
            issues = []
        row.update({"msgstr": target, "status": status, "origin": origin, "issues": issues})

    for row in rows:
        source = row["msgid"]
        target = row["msgstr"]
        # Validate the value actually written to the PO. Keep row['issues']
        # intact for source fallbacks so the review CSV explains why the model
        # result was rejected instead of erasing that provenance.
        validation_issues = candidate_issues(source, target)
        row["valid_tokens"] = not validation_issues
        row["has_arabic"] = bool(ARABIC_RE.search(target))
        row["unchanged_latin"] = target == source and bool(TOKEN_RE.search(target))
        if validation_issues:
            raise ValueError(
                f"Unsafe translation remained for {source!r}: {validation_issues}"
            )

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    arabic = Catalog(
        locale="ar", project="is_production", version="1.0", creation_date=now,
        revision_date=now, language_team="Arabic", charset="UTF-8", fuzzy=False,
        msgid_bugs_address="developers@isambane.co.za",
    )
    arabic.header_comment = (
        "# MACHINE-ASSISTED ARABIC DRAFT — UNAPPROVED; ALL ENTRIES ARE FUZZY.\n"
        "# Review every entry in the actual application before release. No MO is written."
    )
    for item, row in zip(inventory, rows):
        message = arabic.add(
            item["msgid"], row["msgstr"], locations=locations(item.get("locations", [])),
            auto_comments=item.get("comments", []), context=item.get("context"),
        )
        # Fail closed: Babel omits fuzzy entries from MO output, and this draft
        # must not be mistaken for a reviewed release catalog.
        message.flags.add("fuzzy")
    po_path = output / "ar-machine-draft.po"
    _write_po(po_path, arabic)

    csv_path = output / "ar-machine-draft.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        for row in rows:
            writer.writerow([row["msgid"], row["msgstr"], row["context"]])
    review_path = output / "ar-machine-review.csv"
    with review_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["msgid", "msgstr", "msgctxt", "status", "origin", "issues", "comments", "locations"])
        for row in rows:
            writer.writerow([
                row["msgid"], row["msgstr"], row["context"], row["status"], row["origin"],
                json.dumps(row["issues"], ensure_ascii=False),
                json.dumps(row["comments"], ensure_ascii=False),
                json.dumps(row["locations"], ensure_ascii=False),
            ])

    with po_path.open("rb") as stream:
        from babel.messages.pofile import read_po
        catalog = read_po(stream)
    report = audit_catalog(catalog, inventory)
    if audit_report:
        Path(audit_report).write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
    summary = {key: value for key, value in report.items() if key not in {"errors", "warnings"}}
    summary.update({
        "status_counts": dict(collections.Counter(row["status"] for row in rows)),
        "arabic_entries": sum(row["has_arabic"] for row in rows),
        "source_fallbacks": sum(row["status"] == "source-fallback" for row in rows),
        "po": str(po_path), "csv": str(csv_path), "review_csv": str(review_path),
        "mo": None,
    })
    (output / "ar-machine-audit-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", help="JSON inventory produced by extract_translations.py")
    parser.add_argument("output_dir", help="Directory for the unapproved draft artifacts")
    parser.add_argument("--model-root", default="/tmp/argos-en-ar/en_ar")
    parser.add_argument("--frappe-tm")
    parser.add_argument("--erpnext-tm")
    parser.add_argument("--audit-report", help="Optional full audit JSON path")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    build(args.inventory, args.output_dir, args.model_root, args.frappe_tm,
          args.erpnext_tm, args.audit_report, args.batch_size)


if __name__ == "__main__":
    main()
