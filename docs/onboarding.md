# Production onboarding configuration

## Status and scope

This change adds Frappe's native Desk onboarding records for the **Production**
module. It does not replace the existing bilingual Onboarding & Knowledge Center
or its per-user lesson progress. The records use the app's real Production
objects; the TulipWorks/Stock screenshots were references only and no Stock,
Item, Warehouse, or TulipWorks records were created.

The standard records are:

- `is_production/production/module_onboarding/production_onboarding/`
- `is_production/production/onboarding_step/`
- `is_production/production/form_tour/hourly_production_form_tour/`
- `is_production/production/workspace/production/production.json`

Frappe v16's module synchronizer imports these directories during migration;
they are standard JSON records, not fixtures or a new custom wizard. The existing
`after_install` and `after_migrate` calls to `ensure_default_content` are unchanged.

## Native workflow

The Production workspace contains both the native `module_onboarding` link and an
`onboarding` content block naming **Production Onboarding**. The block is titled
**Set up Production** and contains these steps:

| Step | Native action | Completion behavior |
|---|---|---|
| Configure Hourly Site Control | Create Entry | Native record detection; an existing Hourly Site Control record can satisfy the site-wide step. |
| Enter Hourly Production | Create Entry + Form Tour | The full form opens with field guidance. Saving the production record completes the step; the tour does not auto-save a draft. |
| Review Daily Reporting | View Report | Opening the report is the native report-step action. The report references the existing Hourly Production source. |
| Configure Hourly Productivity Settings | Update Settings | Optional. It opens the existing single settings record. Only System Manager can edit thresholds; Production Manager/User retain read-only access and may skip. |
| Open Hourly Dashboard | Go to Page | Optional. It opens the existing `/desk/hourly-dashboard` page. |
| Open Onboarding & Knowledge Center | Go to Page | Optional. It opens `/desk/onboarding` and never blocks required-step completion. |

The Form Tour covers Site, Production Shift Start Date, Shift, Hour Slot, Trucks
Loads, and Dozer Production. Its field names, labels, and field types are checked
against the existing Hourly Production DocType. `save_on_complete` is disabled so
the tour cannot save an incomplete production record.

The native onboarding's explicit roles are **Production Manager** and
**Production User**. Frappe implicitly adds **System Manager**, matching native
Module Onboarding behavior. These roles have the required create/write access to
Hourly Site Control and Hourly Production and the Daily Reporting report role.
Hourly Productivity Settings intentionally remains read-only for Production
Manager/User; its optional settings step does not grant write access. Control
Clerk, Production Supervisor, Production Foreman, and Engineering roles are not
silently granted this workflow; their existing custom Knowledge Center access is
unchanged.

## Floating checklist and guided tour

`public/js/floating_onboarding.js` and `public/css/floating_onboarding.css` add a
reusable bottom-right presentation for a Frappe native onboarding widget. The
component attaches to the existing native widget factory and hides its workspace
source outside customize mode; it does not create another progress store or a
second completion workflow. Start Step, Skip, Skip all, route hooks, validation,
and Form Tour startup still call the native widget methods and native APIs.

The view accepts `headerTitle`, `title`, `introduction`, `labels`, `hideSource`,
and `skipOptional` options. Task names, descriptions, optional labels, completion
rules, and tour steps remain configurable in the existing Module Onboarding,
Onboarding Step, and Form Tour records. By default Skip all skips every pending
step, including optional steps; set `skipOptional: false` to preserve optional
steps. Collapse only changes the panel layout. Close hides it for the browser
session and offers a reopen control. Hide for a day uses Frappe's existing
`dismissed-onboarding` 24-hour preference.

The native Form Tour remains Driver.js-based. The enhancement adds scoped dimming
and field highlighting, progress dots, Back/Next labels, and a close control that
returns to the checklist. It preserves native field selectors, table-row handling,
route hooks, and `save_on_complete` behavior. Starting the existing custom lesson
walkthrough closes an active native tour, and starting a native tour closes the
custom walkthrough, avoiding two overlays at once.

## Progress and first-time behavior

The two progress stores are intentionally different:

- **Native Module Onboarding** uses Frappe's site-wide `Onboarding Step` and
  `Module Onboarding` completion flags. Required steps must be done or skipped;
  the optional settings, dashboard, and Knowledge Center steps do not hold
  completion open.
- **The existing custom tracker** continues to store bilingual lesson progress
  and preferences for `frappe.session.user` in Onboarding Progress and Onboarding
  User Preference. It is not migrated into native site-wide flags.
- This change configures a **Form Tour**, not an automatic UI Tour. It does not
  claim to replace the custom per-user lesson-progress store.

When native onboarding is installed, System Settings has `enable_onboarding`
enabled, the user has an allowed role, and the native onboarding is not complete,
the dashboard reports `native_onboarding_pending`. The client then suppresses only
the custom first-time modal, preventing two competing introductions. If native
onboarding is disabled, complete, unavailable, or not allowed for the user, the
existing custom introduction behavior remains available. Lesson progress and
preferences are not changed by this guard.

Setup Wizard remains a site-provisioning tool; it is not used as a replacement for
this module onboarding configuration.

## Local validation

Run the focused checks from the repository root with the bench environment's
Python (the plain bench `python` may not have all test dependencies):

```bash
cd ~/frappe-bench
BENCH_PYTHON="$PWD/env/bin/python"
cd apps/is_production
"$BENCH_PYTHON" -m unittest tests.test_onboarding_core tests.test_onboarding_schema tests.test_onboarding_service -v
node --test tests/test_onboarding_ui.cjs
```

The schema checks cover record references, workspace integration, Form Tour field
metadata, optional-step behavior, and role permissions. The service/client checks
cover native pending, disabled, completed, and role-filtered states.

The following disposable validation was also performed in this workspace; it did
not touch `site1.local` or a production database:

- 32 focused onboarding Python tests, 16 onboarding JavaScript tests (the original
  five plus eleven floating-component tests), and 15 translation tests (11 existing
  plus four machine-draft tests) passed; Python compilation, JavaScript syntax
  checks, and `git diff --check` passed.
- A clean SQLite clone imported one Module Onboarding, six Onboarding Steps, one
  Form Tour with six steps, and the 49-block Production Workspace. A repeat
  migration exited 0, confirming idempotent record import. The existing 9 custom
  lessons and 23 custom lesson steps remained present.
- Frappe's real `Workspace.get_onboardings()` rendered all six steps. With
  onboarding enabled in the process, the custom pending guard was true; after
  marking only required steps complete in a rolled-back transaction, it became
  false even while the summary flag remained 0. The transaction was rolled back.
- The Production app asset build passed again with Node 24 and Frappe (`DONE`,
  exit 0) after adding the floating assets. The full all-app production build
  also exited 0 after the disposable validation environment received its missing
  `socketio_port` setting and an npm-registry override; those were runtime-only
  fixes, not application changes.
- Synthetic Chromium checks passed for panel controls, Driver.js overlay/highlight,
  progress dots, Back/Next, close-to-checklist, rerender rebinding, source
  restoration, stale-response suppression, and route/reset ordering. An
  authenticated disposable browser check rendered all six native steps and opened
  the real Hourly Production Form Tour; closing it restored the checklist. The disposable site had
  `enable_onboarding = 0`, so that check attached the existing native widget
  directly rather than changing the site setting. No production or onboarding
  record was changed by the browser check.
- The source POT now contains 7,888 messages. The uploaded machine-assisted
  Arabic review draft has a populated review value for every entry, zero checked
  token mismatches, and `release_ready = false` because every entry remains
  fuzzy. It contains 6,247 Arabic-containing entries, 1,349 exact source-text
  rows, and 17 explicit source fallbacks; coverage and fallback counts are in
  `is_production/locale/review/ar-machine-audit-summary.json`, with row-level detail in
  `ar-machine-review.csv`. No release Arabic PO/MO/CSV was produced.
- Frappe printed its non-fatal flow-server setup warning after migration. Table-row
  tour steps, MariaDB, production migration/rollback, and authenticated Arabic/RTL
  workstation layouts remain unverified.

The source POT is refreshed from the tracked application tree. The uploaded
Arabic machine draft is for human review only; it is not an approved translation,
and no `ar.po`, release `ar.mo`, or release Arabic CSV is produced by this
onboarding change.

## Complete local update, build, migration, and restart commands

Run these commands **from the bench root**, the directory containing `apps/` and
`sites/`. They are instructions for the configured local workstation; they were
not executed against `site1.local` in this workspace:

```bash
cd ~/frappe-bench/apps/is_production
git remote -v
git pull --ff-only

cd ~/frappe-bench
# Build this app and its production assets.
bench build --app is_production --force --production

# Build the entire configured bench, including Frappe and all installed apps.
bench build --force --production

bench --site site1.local migrate
bench restart
```

Stay on the already checked-out branch and use the configured remote; do not
hardcode `origin`. See [`local-development.md`](local-development.md) for
prerequisites, the bench Python setup, new-site installation, focused tests,
and the Arabic review commands.

Both `bench build --app is_production --force --production` and the full-bench
`bench build --force --production` command exited `0` in the disposable Node
24/SQLite runtime. The full-bench build still requires all configured apps and
dependencies on a workstation. The update, site migration, and restart sequence
above was **not** executed against `site1.local` or a production site.

Before running the migration on a real site, take the site's approved backup and
complete the outstanding Engineering/ERPNext ownership, MPP 2 mapping, migration,
Arabic-release, and RTL workstation reviews. Do not treat this command sequence or
a disposable validation transcript as production approval.

Rollback is a reviewed revert of the app change followed by the same backup,
migration, and restart procedure on the target site. Do not delete source records
or native progress as a rollback shortcut. No production migration or rollback
has been performed for this change.
