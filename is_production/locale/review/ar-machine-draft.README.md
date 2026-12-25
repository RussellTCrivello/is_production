# Arabic machine-assisted draft — unapproved historical review artifact

This directory contains the historical fuzzy review draft for the older
7,888-entry `main.pot` inventory. It is not an approved Arabic translation and
must not be installed as a release. The separate activation files are
`../ar.po`, `../main.pot`, and `../../translations/ar.csv`.

Frappe 16.68.0 discovers direct `locale/*.po` files only. Keeping the fuzzy
draft in this `review/` subdirectory prevents `bench build` from treating it as
a locale or compiling a partial MO. Keep the refreshed `main.pot` and the
non-fuzzy activation `ar.po` in the parent `locale/` directory.

- `ar-machine-draft.po`: every source entry has a populated historical review
  value and is marked `fuzzy`.
- `ar-machine-draft.csv`: headerless `msgid,msgstr,msgctxt` rows for review; do
  not copy this file into Frappe's release `translations/ar.csv`.
- `ar-machine-review.csv`: the same rows plus status, origin, issues, comments,
  and source locations.
- `ar-machine-audit-summary.json`: historical structural coverage and fallback
  counts.
- `ar-interface-overrides.json`: explicit Arabic activation values for the 303
  audited visible labels, including HTML headings and descriptions, plus 11
  Frappe placeholder repairs.

The historical draft audit contains 7,888 populated entries, 6,247
Arabic-containing entries, 1,349 exact-source rows, and 17 explicit source
fallbacks. All 7,888 draft entries are fuzzy; its `release_ready` is `false`.
The refreshed inventory has 7,937 identities, so this old draft is a value
source for the activation builder, not a complete current catalog.

The draft combines valid exact/normalized Frappe or ERPNext translation-memory
matches, intentionally unchanged technical values, and output from the offline
Argos `translate-en_ar` 1.0 model. The model README attributes OpenSubtitles,
UNPC, and Stanza sources. Its reuse license/attribution and the linguistic
quality of the output require review; no professional translator approval is
claimed. Unsafe or empty model results are retained as explicit source
fallbacks rather than being released with damaged placeholders, HTML, entities,
percent signs, or layout.

The activation builder creates a separate non-fuzzy `ar.po` and CSV, applies the
interface overrides, retains source fallbacks where no Arabic value exists, and
checks formatting and MO completeness. This is machine-assisted activation, not
linguistic certification. Review the actual Arabic/RTL screens on the user's
bench before claiming professional approval. See `docs/localization.md` and
`docs/local-development.md` for commands.
