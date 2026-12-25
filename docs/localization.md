# Arabic localization workflow

## Current status — 2026-12-25

The application interface is being activated in Arabic through Frappe's
Babel/gettext workflow. The refreshed source inventory contains **7,937
msgids** (13,481 extraction records; ignored build/dependency directories are
excluded). The activation files are:

- `is_production/locale/main.pot`: refreshed source template.
- `is_production/locale/ar.po`: separate, non-fuzzy Arabic activation PO.
- `is_production/translations/ar.csv`: headerless Frappe CSV with the same
  activation values.
- `is_production/locale/review/ar-interface-overrides.json`: explicit Arabic
  values for the 303 audited Workspace/Sidebar/Dock labels, including HTML
  headings and descriptions, plus 11 Frappe placeholder repairs.
- `tools/build_arabic_interface.py`: reproducible activation builder.

The activation audit contains **7,937 entries**, **6,381 Arabic-containing
entries**, **314 overrides across 318 PO entries** (303 visible labels across
307 entries, including four whitespace variants, plus 11 compiler fixes),
**1,267 source-text fallbacks**, zero fuzzy entries, zero checked formatting
or Frappe placeholder mismatches, and zero missing/extra source identities. The
independent structural audit reports `release_ready:
true`; this is not a linguistic or professional approval. In particular, the
remaining source fallbacks and unchanged technical values still need language
review when time permits.

All 303 audited interface labels have Arabic values in the activation PO,
including Production, Survey Data, Technical Mine Planning, Master Data,
Mining Planning, Geo Planning, CAD/GIS workspaces, hourly production, HOD, ADT,
and Onboarding & Knowledge Center. Protected onboarding, portal routes, and
Vue workstation implementations were not changed.

No authenticated Arabic UI/RTL test has been performed in this workspace, and
no MO has been installed on the user's bench. The temporary MO in
`/tmp/is-production-ar-current/` is only a compilation check. Do not infer
professional translation approval from the structural result.

## Activation and bench commands

From the app checkout, with Babel available in the bench Python environment:

```bash
cd ~/frappe-bench/apps/is_production
BENCH_PYTHON="$PWD/../../env/bin/python"
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  "$BENCH_PYTHON" tools/extract_translations.py

"$BENCH_PYTHON" tools/build_arabic_interface.py \
  --inventory /tmp/tr-current/msgids.json \
  --review-csv is_production/locale/review/ar-machine-review.csv \
  --overrides is_production/locale/review/ar-interface-overrides.json \
  --output-dir is_production/locale \
  --csv-output is_production/translations/ar.csv \
  --mo-output /tmp/tr-current/is_production.mo \
  --report /tmp/tr-current/activation-summary.json

"$BENCH_PYTHON" tools/validate_translation_catalog.py \
  is_production/locale/ar.po \
  --inventory /tmp/tr-current/msgids.json \
  --report /tmp/tr-current/activation-audit.json \
  --compile /tmp/tr-current/validated-is_production.mo
```

After deploying the source files to the configured bench, use Frappe's normal
compilation and asset/restart steps:

```bash
cd ~/frappe-bench
bench compile-po-to-mo --app is_production --locale ar
bench build --app is_production --force --production
bench restart
```

Frappe 16.68.0 loads translations from `translations/ar.csv` and the compiled
MO under `sites/assets/locale/ar/LC_MESSAGES/`. The commands above were not
executed against `site1.local`; the user separately handled that site's
migration. No site migration is needed merely to validate the translation
catalog, and this runbook does not repeat it. Frappe caches merged translations;
if the old values remain after restart, an optional cache clear (not a
migration) is `bench --site site1.local clear-cache`, followed by `bench restart`.

## Review draft and provenance

The files under `is_production/locale/review/ar-machine-draft.*` remain an
untouched **historical machine-assisted review draft** for the older 7,888-entry
inventory. Every one of those draft PO entries is `fuzzy`; the draft is not the
activation catalog and must not be compiled as though it were reviewed. Its
CSV is a headerless `msgid,msgstr,msgctxt` review export. The review CSV also
contains provenance, issues, comments, and source locations.

The historical draft audit contains 7,888 populated entries, 6,247
Arabic-containing entries, 1,349 exact-source rows, 17 explicit source
fallbacks, and `release_ready: false`. The refreshed inventory has 49 additional
identities, so the old draft cannot be compared to the new POT as a complete
catalog. The activation builder uses its values only where the refreshed
inventory has a matching source/context identity.

Review artifacts include:

- `ar-machine-draft.po`: fuzzy PO review catalog; no release MO is written.
- `ar-machine-draft.csv`: headerless review/export rows.
- `ar-machine-review.csv`: rows plus status, origin, issues, comments, and
  source locations.
- `ar-machine-audit-summary.json`: historical structural counts.
- `ar-machine-draft.README.md`: provenance and safety notice.
- `ar-interface-overrides.json`: explicit activation values for the audited
  visible labels and 11 Frappe placeholder repairs; this file is separate from
  the fuzzy draft.

The draft combines exact/normalized Frappe or ERPNext translation-memory
matches, intentionally unchanged technical values, and output from the offline
Argos `translate-en_ar` 1.0 model. The model README attributes OpenSubtitles,
UNPC, and Stanza sources. Its reuse license/attribution and linguistic quality
remain review items; no professional translator approval is claimed. Unsafe or
empty model results are retained as explicit source fallbacks rather than
released with damaged placeholders, HTML, entities, percent signs, bare
ampersands, or layout.

## Source and draft regeneration

The extractor uses the pinned Frappe source only; it does not need a site or
database. Set `FRAPPE_SOURCE` to that source tree and choose a temporary output
directory. Use the bench environment's Python, not the plain system Python:

```bash
cd ~/frappe-bench
BENCH_PYTHON="$PWD/env/bin/python"
cd apps/is_production
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  "$BENCH_PYTHON" tools/extract_translations.py
```

The original memory-only builder remains available for comparison:

```bash
"$BENCH_PYTHON" tools/build_translation_catalog.py /tmp/tr-current/msgids.json \
  /tmp/tr-current/catalog \
  --frappe-tm /tmp/tr/frappe_ar.json \
  --erpnext-tm /tmp/tr/erpnext_ar.json
```

It writes `main.pot`, `ar-draft.po`, `ar-draft.csv`, and `ar-review.csv` in the
chosen temporary directory. Those are review artifacts, not import-ready
release files.

To regenerate the machine-assisted draft, use an environment with Babel,
`ctranslate2`, `sentencepiece`, and a converted Argos English/Arabic model:

```bash
"$BENCH_PYTHON" tools/build_arabic_machine_draft.py /tmp/tr-current/msgids.json \
  /tmp/tr-current/machine-catalog \
  --model-root /path/to/argos-en-ar/en_ar \
  --frappe-tm /tmp/tr/frappe_ar.json \
  --erpnext-tm /tmp/tr/erpnext_ar.json \
  --audit-report /tmp/tr-current/machine-catalog/audit.json
```

The model and temporary translation-memory JSON files are not committed source
artifacts. The builder tries whole messages first, then uses protected segments
for rejected results. Every output row is checked again before the PO is
written.

## Formatting and fuzzy safety

`tools/translation_safety.py` checks brace and JavaScript placeholders,
printf/mapping placeholders, literal percent signs, HTML tag/comment order,
and HTML entities without judging linguistic quality. The machine-draft builder
also checks newline/layout preservation and literal ampersands.

Babel's MO writer omits fuzzy messages. Therefore the historical fuzzy draft
must never be compiled as though it were a release. The activation builder
creates a separate PO, clears fuzzy flags only in that copy, checks every
source/translation pair, and verifies that its temporary MO contains every
inventory entry. The independent `validate_translation_catalog.py` gate remains
available for structural validation.

## Tests

```bash
"$BENCH_PYTHON" -m unittest discover -s tests -p 'test_translation*.py' -v
"$BENCH_PYTHON" -m unittest tests.test_arabic_machine_draft \
  tests.test_translation_interface -v
```

The tests cover protected tokens, rejected formatting damage, fuzzy and empty
entries, source-inventory mismatches, context preservation, MO completeness,
activation overrides, and literal ampersand preservation. They do not establish
translation quality, RTL correctness, or production readiness.
