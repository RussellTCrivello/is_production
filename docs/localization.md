# Arabic localization workflow

## Current status — 2026-12-25

The application UI and documentation are in scope for Arabic through the
existing Frappe/Babel/gettext workflow. The regenerated source catalog contains
**7,888 msgids** from the current tracked tree (ignored build/dependency
directories are excluded). The latest native onboarding regeneration added six
messages and replaced one over-length report description; the floating checklist
and guided-tour presentation added 17 source messages. Earlier regeneration
counts remain historical snapshots.

The uploaded `is_production/locale/review/ar-machine-draft.*` files are a complete
**machine-assisted review draft**: every one of the 7,888 source identities has
a populated review value. This does **not** mean the Arabic is approved or
linguistically complete. Every PO entry is marked `fuzzy`; the audit summary and
review CSV identify Arabic coverage, unchanged source text, and source fallbacks.
There is no approved `is_production/locale/ar.po`, release `ar.mo`, or release
`translations/ar.csv`. No professional translation review or authenticated
Arabic GIS/CAD workstation validation has been completed. Disposable core-page
RTL checks do not approve the application catalog or its workstation layouts.

The review artifacts live in `is_production/locale/review/`, not directly in
`locale/`. Frappe 16.68.0 discovers direct `locale/*.po` files, so this placement
keeps the fuzzy draft out of `bench build` locale discovery and MO compilation.
`main.pot` remains in `locale/`; no release Arabic PO/MO/CSV is produced by the
review builder.

### Final draft audit

| Metric | Result |
|---|---:|
| Source identities / populated review values | 7,888 / 7,888 |
| Entries containing Arabic | 6,247 |
| Exact source-text rows in the review CSV | 1,349 |
| Auditor unchanged-source warnings | 1,289 |
| Explicit source fallbacks | 17 |
| Fuzzy entries | 7,888 |
| Empty entries / token mismatches | 0 / 0 |
| Missing / extra source identities | 0 / 0 |
| `release_ready` | `false` |

The review statuses are **507** exact memory matches, **94** normalized memory
matches, **124** technical values, **5,940** model translations, **1,206**
unchanged model results, and **17** source fallbacks. These are review provenance
counts, not approval counts.

The earlier memory-only temporary draft had **508 fuzzy matches and 7,380
untranslated entries**. It is not the uploaded machine draft and is not a
release catalog.

## Draft artifacts and provenance

- `is_production/locale/review/ar-machine-draft.po`: PO review catalog; all entries are
  fuzzy and no MO is written by the builder.
- `is_production/locale/review/ar-machine-draft.csv`: headerless
  `msgid,msgstr,msgctxt` rows for review/export.
- `is_production/locale/review/ar-machine-review.csv`: the same rows plus status,
  origin, issues, comments, and source locations.
- `is_production/locale/review/ar-machine-audit-summary.json`: structural counts and
  release-gate result.
- `is_production/locale/review/ar-machine-draft.README.md`: provenance and safety
  notice.

The builder combines valid exact/normalized Frappe or ERPNext translation-memory
matches, intentionally unchanged technical values, and output from the offline
Argos `translate-en_ar` 1.0 model. The model README attributes OpenSubtitles,
UNPC, and Stanza sources. Its reuse license/attribution and the linguistic
quality of the output remain review items; no professional translator approval
is claimed. Unsafe or empty model results are retained as explicit source
fallbacks rather than being released with damaged placeholders, HTML, entities,
percent signs, bare ampersands, or layout.

Normalized matches and model suggestions are review candidates, not approved
translations. Technical identifiers, placeholders, HTML, entities, numeric/time
values, and literal punctuation must be preserved during human review.

## Source and draft commands

The extractor uses the pinned Frappe source only; it does not need a site or
database. It excludes `dist`, `node_modules`, and `build` directories so local
bench artifacts cannot change the source inventory. Set `FRAPPE_SOURCE` to that
source tree and choose a temporary output directory. Use the bench environment's
Python, not the plain system `python`:

```bash
cd ~/frappe-bench
BENCH_PYTHON="$PWD/env/bin/python"
cd apps/is_production
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  "$BENCH_PYTHON" tools/extract_translations.py
```

The original memory-only builder can still be used for comparison:

```bash
"$BENCH_PYTHON" tools/build_translation_catalog.py /tmp/tr-current/msgids.json \
  /tmp/tr-current/catalog \
  --frappe-tm /tmp/tr/frappe_ar.json \
  --erpnext-tm /tmp/tr/erpnext_ar.json
```

It writes `main.pot`, `ar-draft.po`, `ar-draft.csv`, and `ar-review.csv`. Its
CSV files are review artifacts, not import-ready release files. Do not copy
either one into `translations/` while any row is fuzzy or untranslated.

To regenerate the machine-assisted draft, use an environment with Babel,
`ctranslate2`, and `sentencepiece`, and a converted Argos English/Arabic model:

```bash
"$BENCH_PYTHON" tools/build_arabic_machine_draft.py /tmp/tr-current/msgids.json \
  /tmp/tr-current/machine-catalog \
  --model-root /path/to/argos-en-ar/en_ar \
  --frappe-tm /tmp/tr/frappe_ar.json \
  --erpnext-tm /tmp/tr/erpnext_ar.json \
  --audit-report /tmp/tr-current/machine-catalog/audit.json
```

The model and temporary translation-memory JSON files are not committed source
artifacts. The supplied draft can be reviewed without installing the model.
The builder tries whole messages first, then uses protected segments for
rejected results. Every output row is checked again before the PO is written.

## Formatting and fuzzy safety

`tools/translation_safety.py` checks the following without attempting to judge
linguistic quality:

- brace placeholders such as `{0}` and named placeholders;
- JavaScript placeholders such as `${location}`;
- printf/mapping placeholders such as `%s` and `%(name)s`;
- literal percent signs, including `100%` and `%%`;
- HTML tag/comment order and HTML entities.

The machine-draft builder additionally checks newline/layout preservation and
literal ampersands. A damaged candidate is not accepted: it is retried with
protected segments or retained as an explicit fuzzy source fallback.

Babel's MO writer omits fuzzy messages. Therefore the draft must never be
compiled as though it were a release: doing so would silently produce a partial
MO. `tools/validate_translation_catalog.py` makes that behavior fail closed.

## Audit and release gate

Audit the uploaded draft and save the complete report:

```bash
"$BENCH_PYTHON" tools/validate_translation_catalog.py \
  is_production/locale/review/ar-machine-draft.po \
  --inventory /tmp/tr-current/msgids.json \
  --report /tmp/tr-current/machine-catalog/audit.json
```

The command is expected to exit nonzero while fuzzy entries remain. Its summary
should show 7,888 entries, zero untranslated entries, zero checked formatting
mismatches, zero missing/extra identities, and `release_ready: false`. The
summary also reports unchanged-source warnings; those are human-review items,
not proof of correct Arabic.

Only after a human has filled or corrected every entry, reviewed every memory
and model match, cleared fuzzy flags, and confirmed intentional unchanged
technical values may a separate release PO be compiled:

```bash
"$BENCH_PYTHON" tools/validate_translation_catalog.py is_production/locale/ar.po \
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
"$BENCH_PYTHON" -m unittest discover -s tests -p 'test_translation*.py' -v
"$BENCH_PYTHON" -m unittest tests.test_arabic_machine_draft -v
```

The tests cover protected tokens, rejected formatting damage, fuzzy and empty
entries, source-inventory mismatches, context preservation, MO completeness,
whole-message/segmented fallback, and literal ampersand preservation. They do
not establish translation quality or production readiness.
