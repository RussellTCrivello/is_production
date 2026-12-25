# ERPNext dependency-removal register

- Last verified: 2026-12-25 UTC
- Branch: `arena/0c16b09c-is-production`
- Repository: https://github.com/RussellTCrivello/is_production

## Continuation safety audit — uploaded guarded replacement draft

The replacement work is committed as `f0612a7` and pushed to PR #2, with
documentation follow-up `9270974`. The owned-replacement files and the removal
of `Isambane-Mining/engineering` from
`required_apps` remain a guarded draft, not a completed standalone application
or an approved migration.

- The draft contains **49 DocTypes whose names are also owned by Engineering**.
  Their JSON matches the reference schemas apart from module/timestamp metadata,
  but that does not authorize replacing an existing site's models.
- `before_install` and `before_migrate` now call
  `is_production.production.controllers.ownership_guard.guard_doctype_ownership`.
  The guard compares every shipped DocType's declared module with existing site
  metadata and stops before schema synchronization on a mismatch. It covers
  Production, master-data, GIS and CAD DocTypes, including possible ERPNext
  collisions such as `Asset Movement`; it does not migrate or delete records.
- A local schema scan found **283 shipped DocTypes**, all with module metadata,
  and **one unresolved Link/Table target** after accounting for local and
  Frappe-core models: `HP 2.mpp2_link -> MPP 2`.
- `Geo Mining Block`, `Geo Mining Block Layout`, `Raven Channel`, and `MPP 2`
  still lack authoritative schemas in the available sources. The newly added
  minimal `Supplier` model and the native `Asset Movement`/`Asset Movement Item`
  drafts also require explicit schema/ownership review; they are not validated
  replacements.
- The strengthened dependency audit reports zero direct and zero dynamic
  external Python/JavaScript references in the current draft. This is a static
  inventory only, not proof of transitive independence, installation, runtime
  behavior, or data preservation.

## Status summary

| Area | Current evidence | Disposition |
|---|---|---|
| Direct `erpnext` Python/JS imports | No executable direct import was found in the repository scan. Remaining matches are comments/documentation. | Keep the automated scan in CI. |
| Direct `required_apps` entry for ERPNext | Removed by earlier decoupling work. | Complete for the direct entry. |
| `shridarpatil/frappe_whatsapp` | Removed from this working branch's `required_apps`; no executable WhatsApp integration reference was found. | Removed; verify on the next migrate. |
| `Isambane-Mining/engineering` | Commit `f0612a7` removes it and adds owned replacements. Engineering's own `required_apps` still declares ERPNext and `buff0k/ir`. The new ownership guard blocks unreviewed cross-app DocType collisions. | **BLOCKER — draft only; migration and runtime validation remain.** |
| `buff0k/ir` | Indirect dependency of engineering. | **BLOCKER — included in the engineering migration.** |
| Non-local DocType relationships | `MPP 2` is still a Link target in `HP 2`; engineering child DocTypes are used by production/HOD schedules. No local `MPP 2` DocType or engineering source schema was found in the checked repository branches. Geo/Raven names and the new Supplier/Asset Movement drafts also need schema review. | **BLOCKER — a site DocType export and explicit record mapping are required before migration.** |
| Application-owned master data | `master_data/` contains Company, Location, Asset, Asset Category, Employee, Item, Branch, Customer, and Project DocTypes. | Retained; validate links during clean migration. |

A repository-wide search for `erpnext` alone is not sufficient: an indirect
 dependency can be declared by another required app. The engineering declaration
was inspected directly at
https://github.com/Isambane-Mining/engineering/blob/main/engineering/hooks.py.

## Dependency and replacement register

### 1. Engineering Python modules

The current AST scan finds six static engineering import statements in four
production files, plus dynamic report/page loading:

| Current reference | Used for | Replacement/status |
|---|---|---|
| `engineering.controllers.pbm` in `hourly_productivity_analysis.py` and `hourly_productivity_summary.py` | Database-backed PBM record loading | **Partial:** pure time-weighted segments are owned in `production/controllers/pbm.py`; `get_pbm_records` and its model remain unresolved. |
| `engineering.engineering.doctype.availability_and_utilisation` in `hod_presentation.py` | A&U document calculations | **Pending:** owned DocType/model and migration. |
| `engineering.engineering.report.availability_and_utilisation_month_end_report` in `hod_presentation.py` and `avail_and_util_report.py` | Month-end A&U calculations/details | **Pending:** port required calculations and replace report adapters; do not copy ERPNext-dependent subsystems wholesale. |
| Dynamic `daily_availability_and_utilization_dashboard` loading in HOD reports | HOD engineering dashboard composition | **Pending:** explicit application-owned backend. |
| Dynamic `availability_and_utilisation_engine_(24)` loading in HOD reports | Industry Formula A&U snapshot | **Pending:** owned Industry Formula backend. |

Completed pure-function replacements:

- `production/controllers/adt_hourly_productivity.py`: ADT hourly buckets,
  unavailable-time overlap, excavator events, and target factors. Existing
  consumers now use this module; database/report rendering remains separate.
- `production/controllers/pbm.py`: deterministic PBM availability segments.
  This does not own PBM records or replace `get_pbm_records`.
- `production/controllers/fuel.py`: strict finite, nonnegative litre conversion.
  The Bell health report no longer imports engineering for this operation.
- `production/controllers/availability.py`: pure A&U summary aggregation,
  percentage-basis application, and rounding. `build_grid_data` uses these
  functions; the full engineering engine is still required elsewhere.

Each port has unit tests and differential checks against the downloaded
engineering reference. These checks establish calculation parity only, not a
clean installation or migration.

### 2. Engineering DocTypes and records

The audit found references to, among others:

- `Availability and Utilisation`, `Availability Child`, `Availability Day Entry 1`
- `Utilisation Child`, `Utilisation Day Entry`
- `Availability and Utilisation Efficiency Comments`, `Availability and Utilisation Efficiency Improvements`
- `Sample Efficiency Child`, `WearCheck Results`, `WearCheck Users`
- `Breakdown History`, `Plant Breakdown or Maintenance`
- `API Bell Settings`, `Bell Results`, `Bell Operating Hours Reading`, `Bell Equipment Fuel Consumption`
- `Plant Technical Specification`, `Support Equipment`, `Support Equipment Assets`
- `Mechanical Downtime sign-off`, `Mechanical Service Report`
- `Startup and Fatigue spesification`
- `MPP 2` (still referenced by `HP 2`, but not owned by the current
  `is_production` DocType set and not defined in the checked engineering
  source branches)

MPP 2 is a site-data blocker, not a reason to invent a schema. The HP 2 form
shows that it consumes a `mining_areas` table, but that alone does not prove
that its dates, site, or other fields are equivalent to Monthly Production
Planning. A safe migration needs the actual DocType JSON, representative
records (including child rows), and an explicit mapping/rollback plan. No
MPP 2 record update or destructive migration has been applied.

The required input is the MPP 2 parent DocType JSON, all child-table DocType
JSON files, at least three representative parent records and their child rows,
plus relevant custom fields, property setters, and workflows. Automatic mapping
to Monthly Production Planning is **not approved** until the schemas and business
rules have been compared. Missing or ambiguous mappings must be reported for
review, never silently discarded or guessed; original record names,
relationships, values, and audit history must be preserved wherever possible.

Each referenced model must be classified as (a) already owned locally, (b)
replaceable with a Frappe-native model, or (c) requiring an owned replacement
plus a data migration. No records should be deleted or renamed as part of the
dependency removal. A same-named replacement must not be introduced while the
engineering DocType still owns the global Frappe DocType name; use an explicit
migration/ownership plan.

### 3. Installation and runtime verification still required

- Install on a clean Frappe **v16.68.0** site with no ERPNext, engineering,
  `buff0k/ir`, or WhatsApp app.
- Run install, migrate, patches, scheduled jobs, and restart checks.
- Verify all Link/Table targets resolve to an installed DocType.
- Verify existing records and relationships survive the engineering migration.
- Run architectural tests that inspect both direct and transitive
  `required_apps` declarations.
- Run Arabic/RTL browser checks with English retained as an additional language.

Until those checks pass, the application must be described as **partially
decoupled**, not fully standalone.

## Localization artifacts and verification

- `is_production/locale/main.pot` is generated from the current application
  source and contains **7,888 unique msgids**; ignored `dist`, `node_modules`,
  and `build` directories are excluded from extraction.
- `tools/extract_translations.py` uses the pinned Frappe v16.68.0 extractors;
  it retains numeric/time options and reports extraction errors separately.
- `tools/build_translation_catalog.py` creates a POT and an explicitly fuzzy
  memory-only Arabic review draft. It rejects translation-memory matches whose
  checked placeholders, percent signs, HTML, comments, or entities differ. Its
  CSV export uses `msgid,msgstr,msgctxt`; review status is separate in
  `ar-review.csv` (the Frappe row export is headerless), and neither draft CSV
  is import-ready.
- `tools/build_arabic_machine_draft.py` creates the uploaded
  `is_production/locale/review/ar-machine-draft.po`, headerless
  `ar-machine-draft.csv`, and provenance-rich `ar-machine-review.csv` in the
  same review directory. It uses exact/normalized translation memory and an
  offline Argos model, preserves formatting through validation, and marks every
  entry fuzzy. It never writes an MO. The model's attribution and reuse review
  remain separate from structural validation.
- `tools/validate_translation_catalog.py` is a fail-closed release gate. It
  rejects fuzzy, empty, formatting-damaged, or source-incomplete catalogs and
  verifies MO completeness before writing an optional MO. Babel otherwise
  omits fuzzy entries, so the fuzzy draft must not be compiled as a release.
- The uploaded machine draft covers all 7,888 source identities with populated
  review values and zero checked formatting mismatches. It is **not a release
  catalog**: Arabic coverage, unchanged-source warnings, and source fallbacks
  are recorded in `is_production/locale/review/ar-machine-audit-summary.json` and the
  review CSV. Final `locale/ar.po`, `translations/ar.csv`, and MO remain
  outstanding. A disposable core-page browser RTL check passed, but it does not
  validate the app's release catalog or authenticated workstation layouts. See
  [`localization.md`](localization.md) for the review workflow and audit.

## Verification commands

```bash
cd ~/frappe-bench
BENCH_PYTHON="$PWD/env/bin/python"
cd apps/is_production

# Inventory direct imports/required apps; --strict is the eventual CI gate
"$BENCH_PYTHON" tools/audit_dependencies.py
"$BENCH_PYTHON" tools/audit_dependencies.py --strict

# Direct source scan (review every match; comments are not executable dependencies)
grep -RIn --binary-files=without-match --exclude-dir=.git --exclude-dir=node_modules \
  --exclude-dir=__pycache__ -i erpnext .

# Python syntax check
"$BENCH_PYTHON" - <<'PY'
import pathlib, py_compile
for root in ('is_production', 'tests', 'tools'):
    for path in pathlib.Path(root).rglob('*.py'):
        py_compile.compile(str(path), doraise=True)
print('all Python files compiled')
PY

# Source-only extraction (requires the pinned Frappe source and Babel)
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  "$BENCH_PYTHON" tools/extract_translations.py
"$BENCH_PYTHON" tools/build_translation_catalog.py /tmp/tr-current/msgids.json /tmp/tr-current/catalog \
  --frappe-tm /tmp/tr/frappe_ar.json --erpnext-tm /tmp/tr/erpnext_ar.json
"$BENCH_PYTHON" tools/validate_translation_catalog.py /tmp/tr-current/catalog/ar-draft.po \
  --inventory /tmp/tr-current/msgids.json
```

The register will be updated with the replacement commit, migration patch, and
test evidence as each item is completed.

## Final integration review — 2026-12-25

The 6,726-message counts in this review section are a historical snapshot from
before the current-source POT regeneration described above.

### Differential and static review

- A deterministic differential harness loaded the local ports and the read-only
  engineering reference with lightweight Frappe date/number stubs. **150 ADT
  hourly scenarios, 150 PBM segment scenarios, and 150 A&U scenarios across
  `build_summary_row`, `apply_au_percentage_basis`, and `round_engine_row`**
  matched. These checks cover pure calculations only; they do not validate
  database loading, permissions, rendering, migrations, or real-Frappe behavior.
- The expanded AST/JSON scan found **6 static engineering imports**, **1 dynamic
  `importlib` expression**, **9 external Link/Table targets**, **8 external
  workspace/sidebar/report references**, and **5 Custom DocPerm fixture
  references**. Frappe core targets such as User, File, and Currency were not
  incorrectly classified as engineering dependencies.
- The dynamic expression is
  `importlib.import_module(f"engineering.engineering.report.{name}.{name}")` at
  `production/report/hod_presentation/hod_presentation.py:1393`.
- Engineering's checked `engineering/hooks.py` still declares
  `required_apps = ["frappe/erpnext", "buff0k/ir"]`; therefore removing ERPNext
  directly from this app does not establish transitive independence.
- No external-model data migration was performed. No MPP 2 schema, representative
  records, or automatic Monthly Production Planning mapping was inferred.

The detailed machine-readable surface inventory from this review is retained at
`/tmp/integration-dependency-surface.json`; the differential harness is retained
at `/tmp/differential_review.py`.

### Translation and browser validation

- A second independent extraction against the pinned Frappe source produced
  **6,726 unique msgids and 0 errors**. Its msgids exactly match the committed
  POT: **0 missing and 0 extra**.
- Rebuilding `/tmp/tr-integration/catalog/ar-draft.po` reproduced **449 fuzzy
  matches, 6,277 untranslated entries, and 0 rejected matches**. A separate CSV
  and PO check found **0 placeholder/HTML mismatches** among translated rows.
- No `ar.po`, `ar.mo`, or RTL release artifact exists in the app tree. The fuzzy
  draft is not suitable for release. A later Chromium check of the disposable
  Frappe login page passed for Arabic RTL and English LTR; it is recorded in
  the clean-site update below and does not validate the app release catalog or
  authenticated workstation layouts.

### Test results after replacing stale HOD client assertions

The obsolete HOD tests called `sites_add`, `run_as`, and an undefined `__`; these
handlers are not in the current client. They were replaced with tests of the
actual recipient-grid refresh, Daily HOD read-only behavior, explicit-site
preview, and parent scoping. Two tests of recipient-location derivation were
also added. **Production HOD source was not changed.**

| Check | Result |
|---|---|
| Non-browser JavaScript test files, including the weather saved-render stub | **134 passed, 0 failed** |
| `python3 -m unittest discover -s tests/hod_scheduler` | **41 passed** |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | **132 run, 2 import errors** (missing `frappe`) |
| `python3 -m unittest discover -s is_production -p 'test_*.py'` | **167 run, 147 import errors** (missing `frappe`, `numpy`, `pptx`, and `openpyxl`) |
| Python syntax compilation across `is_production`, `tests`, and `tools` | **937 files, 0 errors** |

These are earlier environment-limited results. The seven browser JavaScript
files could not start at that point because `playwright-core` was not installed.
The weather saved-render test passed when rerun with a `[]` input instead of the
prior interactive/timeout invocation. Later temporary Chromium validation is
recorded below; neither set of results is a full-suite or production-readiness
pass.

### Merge disposition

**PR #2 remains OPEN and unmerged.** Standalone completion is blocked by the
required engineering app and its ERPNext/`buff0k/ir` dependencies, unresolved
external DocType/report/fixture relationships, absent data migrations, missing
release Arabic catalog validation, and unavailable native MariaDB/QGIS and
Engineering/ERPNext integration testing. This review does not approve merging,
deleting records, renaming models, or retargeting MPP 2 links.

## Clean-site validation update — 2026-12-25

This update supersedes the earlier statement that real-Frappe installation and
migration were unavailable. The validation used the disposable SQLite site
`clean-validation-4.local`; it did not use or modify `onboarding-test.local`, and
no backup or destructive migration was performed.

### Completed checks

- The final `install-app is_production` completed with exit code 0 on a site with
  only `frappe` and `is_production` installed. Two subsequent `migrate` commands
  also completed with exit code 0. The fixes were to initialize the GIS basemap
  after Frappe's `init_singles()` and to distinguish Frappe's automatically
  populated scoring Single defaults from an administrator's existing configuration.
- The installed metadata contains 283 app DocTypes and 617 DocTypes in total.
  An audit of 591 app Link/Table fields found one unresolved target:
  `HP 2.mpp2_link -> MPP 2`. A separate read-only check loaded and validated
  links for 88 existing app records with zero link or load errors.
- A real GIS document write stored a 21-byte WKB BLOB with the expected bbox;
  bounding-box hit and miss queries returned the expected results. The transaction
  was rolled back after the check. SQLite does not provide the native MariaDB
  spatial index, and the GIS health check reports that limitation rather than
  claiming native spatial validation.
- All 32 unique app scheduler handler imports succeeded. Frappe's
  `trigger-scheduler-event` executed the GIS scheduled health handler with exit
  code 0. Its resulting health status is `Error` because QGIS Server, PyQGIS,
  and native MariaDB spatial indexing are unavailable; this is not a passing
  QGIS or full scheduled-job validation.
- Across the second migration, the complete rows in six sampled tables were
  unchanged: 9 scoring criteria, 5 fatal-flaw rows, 3 asset categories,
  6 GIS map services, 9 onboarding lessons, and 23 onboarding steps. This is
  clean-site migration preservation evidence only, not evidence for an
  Engineering/ERPNext record migration.
- Onboarding direction tests passed: 30 Python tests and 4 JavaScript tests,
  including Arabic/RTL direction handling.
- The complete bench build finished with exit code 0 using Node 24.24.0, the
  exact locked JavaScript dependencies in a temporary bench copy, and a bounded
  Node heap. It generated Frappe core and app JavaScript, LTR/RTL CSS, framework
  and page islands, translations, and Studio assets. Generated `dist/` files
  remain ignored build artifacts, not committed source changes.
- Real Chromium browser checks passed on the built login page. With
  `Accept-Language: ar`, the document and body computed to `rtl`, Arabic labels
  were rendered, and both RTL stylesheets loaded with HTTP 200. With English,
  the document and body computed to `ltr` and both LTR stylesheets loaded with
  HTTP 200. Both runs had no page errors, failed local requests, or failed local
  asset responses. These checks cover Frappe's core login page, not the app's
  release translation catalog or authenticated GIS/CAD workstation layouts.

### Remaining blockers

- `MPP 2` still requires its authoritative parent/child schemas, representative
  records, custom metadata, and an approved ownership/mapping/rollback plan.
  No mapping, deletion, rename, or same-named replacement was introduced.
- The successful build required temporary Node 24, exact locked JavaScript
  dependencies, registry/path configuration, and a bounded heap in the disposable
  bench. A reproducible production toolchain and sufficient build memory remain
  to be configured; the successful disposable build is not deployment readiness.
- Native GIS/QGIS validation requires MariaDB and the QGIS/PyQGIS toolchain.
  SQLite's BLOB/bbox fallback is not a claim of native spatial or QGIS support.
- Arabic release artifacts (`ar.po`/`ar.mo`), professional review of the
  uploaded machine-assisted draft (including its source fallbacks and unchanged
  model output), license/attribution review, and authenticated app workstation/
  release-catalog RTL validation remain outstanding. The fuzzy review draft is
  not a release catalog.
- Engineering ownership, external record migration, transitive dependency
  review, and normal-operation testing remain open. The application is still
  partially decoupled, and PR #2 is not approved for merge or deployment.
