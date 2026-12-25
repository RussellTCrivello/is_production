# Arabic localization workflow

## Current status — 2026-12-25

The application UI and documentation are in scope for Arabic through the
existing Frappe/Babel/gettext workflow. The regenerated source catalog contains
**7,888 msgids** from the current tracked tree (ignored build/dependency
directories are excluded). The latest native onboarding regeneration added six
messages and replaced one over-length report description; the floating checklist
and guided-tour presentation added 17 source messages. The earlier
6,726-to-7,846 and 7,846-to-7,866 regenerations remain historical snapshots. The
regenerated temporary review draft contains:

- **508** exact Frappe/ERPNext translation-memory matches, all marked `fuzzy`;
- **7,380** untranslated entries;
- **0** rejected memory matches under the expanded formatting checks.

This is a review draft, **not a completed Arabic release**. There is no approved
`is_production/locale/ar.po`, release `ar.mo`, or release `translations/ar.csv`.
No professional translation review or authenticated Arabic GIS/CAD workstation
validation has been completed. Disposable core-page RTL checks do not approve
the application catalog or its workstation layouts.

Normalized matches, fuzzy candidates, and offline-model suggestions are not
automatically imported. In particular, the temporary Argos model output is an
unapproved review experiment and is not used to populate the catalog; its
license/attribution and linguistic quality remain unresolved. Technical
identifiers, placeholders, HTML, entities, and numeric/time values must be
preserved during human review.

## Source and draft commands

The extractor uses the pinned Frappe source only; it does not need a site or
database. It excludes `dist`, `node_modules`, and `build` directories so local
bench artifacts cannot change the source inventory. Set `FRAPPE_SOURCE` to that
source tree and choose a temporary output directory:

```bash
FRAPPE_SOURCE=/tmp/frappe_ref TR_OUT=/tmp/tr-current \
  python3 tools/extract_translations.py

python3 tools/build_translation_catalog.py /tmp/tr-current/msgids.json /tmp/tr-current/catalog \
  --frappe-tm /tmp/tr/frappe_ar.json \
  --erpnext-tm /tmp/tr/erpnext_ar.json
```

The builder writes:

- `main.pot`: the source template;
- `ar-draft.po`: exact memory matches marked fuzzy and all other entries empty;
- `ar-draft.csv`: headerless `msgid,msgstr,msgctxt` rows for review/export;
- `ar-review.csv`: the same review data plus a header, status, comments, and locations.

The CSV files are **review artifacts, not import-ready release files**. Do not
copy either one into `translations/` while any row is fuzzy or untranslated.
In particular, the review status belongs only in `ar-review.csv`; Frappe's old
CSV importer interprets its third column as `msgctxt`.

## Formatting and fuzzy safety

`tools/translation_safety.py` checks the following without attempting to judge
linguistic quality:

- brace placeholders such as `{0}` and named placeholders;
- JavaScript placeholders such as `${location}`;
- printf/mapping placeholders such as `%s` and `%(name)s`;
- literal percent signs, including `100%` and `%%`;
- HTML tag/comment order and HTML entities.

A damaged memory match is left empty and reported as `rejected-mismatch` in the
review CSV. Exact memory matches remain fuzzy until a translator reviews them in
the actual application context. Unchanged Latin text can be intentional for a
technical value, but it is listed as a human-review warning by the release
auditor.

Babel's MO writer omits fuzzy messages. Therefore the draft must never be
compiled as though it were a release: doing so would silently produce a partial
MO. `tools/validate_translation_catalog.py` makes that behavior fail closed.

## Audit and release gate

Audit the current draft and save the complete report:

```bash
python3 tools/validate_translation_catalog.py /tmp/tr-current/catalog/ar-draft.po \
  --inventory /tmp/tr-current/msgids.json \
  --report /tmp/tr-current/catalog/audit.json
```

The command exits nonzero for the current incomplete draft. Its summary should
show 7,888 entries, 508 translated/fuzzy entries, 7,380 untranslated entries,
zero formatting mismatches, and `release_ready: false`.

Only after a human has filled every entry, reviewed every memory match, cleared
fuzzy flags, and confirmed intentional unchanged technical values may the release
PO be compiled:

```bash
python3 tools/validate_translation_catalog.py is_production/locale/ar.po \
  --inventory /tmp/tr-current/msgids.json \
  --compile /tmp/is_production-ar-review.mo
```

The optional `--compile` argument writes an MO only after the complete audit
passes and verifies that the compiled MO contains every reviewed entry. It does
not replace Frappe's normal installation step. After the validated PO is in
`is_production/locale/ar.po`, use the Frappe command in a configured bench:

```bash
bench compile-po-to-mo --app is_production --locale ar
```

That step writes the runtime MO under the bench's `sites/assets/locale` tree;
generated assets are not a substitute for reviewing and committing the source
PO. Release approval additionally requires Arabic/RTL browser checks on the
actual application workstations and a record of the translator/reviewer.

## Tests

```bash
python3 -m unittest discover -s tests -p 'test_translation*.py' -v
```

The tests cover protected tokens, rejected formatting damage, fuzzy and empty
entries, source-inventory mismatches, context preservation, and MO completeness.
They do not establish translation quality or production readiness.
