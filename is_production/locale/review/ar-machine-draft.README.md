# Arabic machine-assisted draft — unapproved review artifact

This directory contains a draft for the current `main.pot` inventory. It is not
an approved Arabic translation and must not be installed as a release.

Frappe 16.68.0 discovers direct `locale/*.po` files only. Keeping the draft in
this `review/` subdirectory prevents `bench build` from treating it as a locale
or compiling a partial MO. Keep `main.pot` in the parent `locale/` directory.

- `ar-machine-draft.po`: every source entry has a populated review value and is
  marked `fuzzy`.
- `ar-machine-draft.csv`: headerless `msgid,msgstr,msgctxt` rows for review; do
  not copy this file into Frappe's release `translations/ar.csv`.
- `ar-machine-review.csv`: the same rows plus status, origin, issues, comments,
  and source locations.
- `ar-machine-audit-summary.json`: structural coverage and fallback counts.

The final audit contains 7,888 populated entries, 6,247 Arabic-containing
entries, 1,349 exact source-text rows, and 17 explicit source fallbacks. All
7,888 entries are fuzzy; `release_ready` is `false`.

The draft combines valid exact/normalized Frappe or ERPNext translation-memory
matches, intentionally unchanged technical values, and output from the offline
Argos `translate-en_ar` 1.0 model. The model README attributes OpenSubtitles,
UNPC, and Stanza sources. Its reuse license/attribution and the linguistic
quality of the output require review; no professional translator approval is
claimed. Unsafe or empty model results are retained as explicit source
fallbacks rather than being released with damaged placeholders, HTML, entities,
percent signs, or layout.

No `ar.po`, release `ar.mo`, or release `translations/ar.csv` is included. Review
every entry in the actual application, replace fallbacks and unsuitable model
wording, clear fuzzy flags only after review, and pass
`tools/validate_translation_catalog.py` before compiling an MO. See
`docs/localization.md` and `docs/local-development.md` for commands.
