# Engineering progress journal

## 2026-12-25 — Frappe 16.68 Desk navigation validation

- Added the app-owned `is_production` Dock and module Sidebar/Workspace
  fixtures for Geo Planning, CAD Engineering, and Master Data while retaining
  Production, Mining Planning, Survey Data, onboarding, portal URLs, and the
  workstation Vue implementations.
- The disposable SQLite `clean-validation-4.local` migration exited `0`.
  Boot inspection confirmed six app Dock entries with `added=0`, all four app
  Sidebars, Production roles and onboarding, and `/desk/production` at sequence
  `100`. Source-to-database business-field comparison found no differences.
- The app-only and full-bench production builds both exited `0`. The full build
  used the disposable runtime's npm registry override after Yarn's default
  registry was unavailable; no application dependency or lockfile was changed.
- With the bench Python and Frappe path, all **210 Python tests** and **27
  standalone JavaScript tests** passed. The Arabic draft remains fuzzy review
  material only; no approved app Arabic release or MO was produced.
- The minimal runtime does not install the separate Engineering app. Its
  existing external `adt-hourly-productivity` Page target is preserved and was
  confirmed in the Engineering reference; it was not replaced or invented here.
  No migration was run against the user's site or a production database.

## 2026-12-25 — fail-closed Arabic review workflow

The localization tooling separates Frappe-compatible review CSV columns from
review metadata and checks placeholders, percent signs, HTML, comments, and
entities. A release auditor rejects fuzzy, empty, formatting-damaged, or
source-incomplete catalogs instead of allowing Babel to omit fuzzy entries from
an MO. The current-source POT has **7,888 msgids**. The uploaded machine-assisted
Arabic draft now has a populated review value for every entry, but **every entry
remains fuzzy and unapproved**; its exact coverage and fallback counts are in
`is_production/locale/review/ar-machine-audit-summary.json` and
[`docs/localization.md`](localization.md). The earlier memory-only regeneration
retained all 6,726 previous msgids and added 1,120; the latest native onboarding
regeneration added six messages and replaced one intentionally shortened report
description, and the floating checklist/tour added 17 source messages. No
approved release Arabic `ar.po`/`ar.mo`/`translations/ar.csv` or authenticated
workstation RTL approval was produced. Machine-generated output is confined to
the explicitly named draft artifacts and must not be installed as a release.
This localization update did not rerun a clean installation, migration, asset
build, or browser validation; the earlier results remain separately recorded
below.

The counts in the earlier sections below are historical snapshots from before
this current-source regeneration; they are not the current POT/draft totals.

## 2026-12-25 — continuation safety audit (uploaded guarded draft)

The replacement work was uploaded to PR #2 in commit `f0612a7`, followed by
documentation commit `9270974`. It is a **guarded replacement draft, not a
completed standalone application**. The draft
removes the Engineering requirement and adds same-named DocTypes, but no
ownership transfer, data migration, or real-bench validation has been approved.
A pre-install/pre-migrate metadata guard now stops cross-app DocType module
collisions. `MPP 2` remains unresolved; no link, record, or schema mapping was
invented. The Supplier and native Asset Movement drafts also remain subject to
schema review. See `docs/erpnext-dependency-register.md` for the current audit
and required evidence.

## 2026-12-25 — standalone-app recovery, current verified state

### Pull request and branch

- PR under final integration review: https://github.com/RussellTCrivello/is_production/pull/2 (OPEN, unmerged)
- Merged PR #1: https://github.com/RussellTCrivello/is_production/pull/1
- Read directly through GitHub: **MERGED**, target `main`, head
  `arena/44f9b4d1-is-production`.
- Merged at: `2026-12-25T02:48:48Z`.
- Verified merge commit: `5512b945a5e23295acd2ff6197d40cfbd6c4a58b`.
- GitHub returned no checks in `statusCheckRollup` and no review decision. No
  additional merge, push, approval, or branch-protection bypass was attempted.
- PR diff inspected read-only: **56 files, +2,183/−477**, across commits
  `70bb985` and `095165d`. It removed the direct ERPNext requirement, added
  nine master-data DocTypes, rewrote setup/patch code, changed `/app/` links to
  `/desk/`, and wrapped UI text for translation. Key hunks were reviewed; this
  is not a clean-install certification.
- The merged content still listed engineering and WhatsApp in `required_apps`.
  Thus its “self-contained” README wording did not prove standalone operation;
  the current branch removes WhatsApp only and still has engineering blockers.
- Current development branch: `arena/0c16b09c-is-production`.
- Final PR #2 review replaced the four stale HOD client tests with coverage of
  the current recipient-grid and explicit-site-preview contract, added two
  recipient-location policy tests, and left production HOD source unchanged.
  Results: **41 scheduler Python tests passed; 134 non-browser JS tests passed**.
- The final review added **150 ADT + 150 PBM + 150 A&U differential scenarios**
  against the engineering reference; all matched. It independently matched
  **6,726 POT msgids, 0 missing/extra**, reproduced the **449 fuzzy / 6,277
  untranslated / 0 placeholder-mismatch** draft, and found **6 static engineering
  imports, 1 dynamic import, 9 external Link/Table targets, 8 workspace/report
  references, and 5 fixture references**.
- Detailed results are in `docs/erpnext-dependency-register.md` under “Final
  integration review — 2026-12-25.” PR #2 remains open and unmerged; no standalone
  or migration approval is implied.
- The recovered working tree was committed locally as `a195537`
  (`Complete standalone recovery and owned calculation ports`). The merged
  PR #1 commit remains the base; no push or additional merge followed that
  recovery commit.

### Completed in this cycle

- Repaired invalid exception syntax in `diesel_sheet_scan.py` and two invalid
  multiline f-strings in `productivity.py`; the percentage formulas are unchanged.
- Removed `shridarpatil/frappe_whatsapp` from `required_apps`. This does **not**
  make the app standalone while engineering remains required.
- Added application-owned pure ADT time/availability/production calculations in
  `production/controllers/adt_hourly_productivity.py` and rewired the existing
  ADT consumers. Five differential report cases and clock cases matched the
  engineering reference; 12 new unit tests pass.
- Added application-owned pure PBM availability segments in
  `production/controllers/pbm.py` and rewired the analysis consumer. Seven
  differential scenarios plus the future-time boundary matched the reference;
  nine new unit tests pass. Database-backed PBM loading is still unresolved.
- Added strict local fuel-litre validation in `production/controllers/fuel.py`.
  The Bell health report no longer imports engineering for this conversion;
  four new unit tests pass.
- Added pure A&U summary/percentage-basis/rounding calculations in
  `production/controllers/availability.py` and rewired the two corresponding
  calls in `build_grid_data`. Differential summary, basis, and rounding checks
  matched the reference; five new unit tests pass. The large database-backed
  A&U engine and its models are not ported by this change.
- Aligned HOD scheduler documentation and stale test doubles with the current
  explicit opt-in dispatcher and per-recipient site-selection contract. No
  recipient validation was weakened.
- Added reproducible source-only translation tools:
  `tools/extract_translations.py` and `tools/build_translation_catalog.py`.
- Added `tools/audit_dependencies.py` for static external imports, required
  apps, and separately labelled textual references. Its current non-strict audit
  reports the engineering blockers; `--strict` is reserved for the final gate.
- Corrected the audit CLI to emit one JSON document containing
  `blockers_detected`, rather than two concatenated JSON documents. The output
  now parses successfully; the audit still reports engineering as required and
  six static engineering imports. Added a CLI regression test.
- Generated and parsed `is_production/locale/main.pot`: **6,726 unique msgids**.
  Extraction reports **0 errors and 0 warnings**. An independent check found
  **0 missing messages among 1,319 multiline DocType select-option messages**.
- Built a temporary Arabic review draft with **449 exact translation-memory
  matches**, all marked fuzzy, and **6,277 untranslated strings**. A regex check
  found no placeholder/HTML mismatches in those matches. The draft is not a
  completed Arabic release and has not been copied to the app's release files.

### Verified test results

| Command / check | Result |
|---|---|
| Compile all `is_production`, `tests`, and `tools` Python files | **937 files, 0 syntax errors** |
| `python3 -m unittest discover -s tests/hod_scheduler` | **39 passed** |
| Focused ADT/PBM/fuel/A&U/weekly-HOD/singleton/translation/audit suite | **61 passed** |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | **131 run; 2 import errors** |
| Bell data-health tests | **24 passed** |
| HOD availability-grid tests with lightweight Frappe stubs | **10 passed** (not a real-Frappe integration run) |
| Source extraction | **6,726 unique msgids; 0 errors; 0 warnings** |
| Workspace POT parse | **6,726 messages parsed successfully** |
| Dependency audit CLI JSON parse | **valid single JSON document; blockers detected as expected** |
| Focused dependency-audit tests | **2 passed** |

The two full-discovery errors are `tests/test_hod_date_override.py` (missing
`frappe`) and `tests/test_hourly_equipment_downtime.py` (missing
`frappe.model.document.Document`). They are environment/dependency errors, not
claims of a passing full suite. Earlier diesel-receipt and daily-sheet discovery
results remain **43 run / 23 passed / 20 skipped** and **32 run / 18 passed /
14 skipped**, respectively; optional imaging dependencies are unavailable.

There is no `bench`, installed Frappe package, site, MariaDB, or Redis service
in this sandbox. The project declares Python `>=3.14`, while the sandbox has
Python 3.11.2. Clean installation, migration, upgrade, database preservation,
RTL browser rendering, PDF/PPTX generation, and real scheduled-job execution
have **not** been verified here.

### Outstanding critical work

1. **Remove the indirect ERPNext dependency through
   `Isambane-Mining/engineering`.** Engineering declares ERPNext and
   `buff0k/ir`; it remains in `required_apps` and is still imported for PBM
   loading, A&U models/reports, and dynamic daily dashboards.
2. Replace or migrate the engineering-backed PBM, A&U, Bell, HOD, and MPP 2
   relationships without deleting or renaming existing data. The new pure
   calculation modules do not replace those data models or report backends.
   For MPP 2 specifically, HP 2's `mining_areas` consumer is evidence of a
   relationship, but not enough evidence to infer date/site equivalence with
   Monthly Production Planning. The local reference and checked engineering
   branches contain no MPP 2 DocType schema. Obtain the site DocType export,
   representative parent/child records, and an explicit migration and rollback
   plan before changing any link. A speculative mapping draft was withdrawn;
   no MPP 2 records were changed. The user explicitly requires the actual
   parent/child schemas and representative records, and has not approved an
   automatic mapping to Monthly Production Planning before the schemas and
   business rules are compared. Missing or ambiguous mappings must be reported,
   never guessed or silently discarded.
3. Complete the application-owned A&U database/report backend; the new module
   covers only pure summary/rounding operations.
4. Review the uploaded machine-assisted Arabic draft entry by entry, replace
   source fallbacks and unsuitable model wording, and complete professional
   Arabic translation and RTL review. No final `locale/ar.po`,
   `translations/ar.csv`, MO, or validated RTL artifact has been produced.
5. Review the repeated `execute` definitions in `productivity.py` behaviorally;
   do not delete them merely to make the file shorter.
6. Add architectural CI checks for direct and transitive dependencies and
   DocType ownership, then run the full suite on a real Frappe **v16.68.0**
   bench with a clean site and no ERPNext/engineering/WhatsApp app.

### Localization status

- English remains the source language. The uploaded Arabic file is a complete
  machine-assisted **review draft**, not a completed or approved translation.
  Every entry remains fuzzy; source fallbacks and unchanged model output are
  listed in its review CSV and audit summary.
- Preserve `{0}`, other placeholders, `%s`, HTML, acronyms, dates, units, and
  technical identifiers during translation. Reused translation-memory entries
  and all model output remain fuzzy until reviewed in their actual app context.
- The source extractor retains numeric, version, and time-only options as well
  as alphabetic messages; do not reintroduce an alphabetic-only filter.

### Next implementation priority

Continue the dependency register item by item: implement and test an owned
replacement for each actively used database model/report backend, add a
non-destructive migration, rewire consumers, and only then remove the external
requirement. Do not describe or deploy this branch as a completed standalone
application.
