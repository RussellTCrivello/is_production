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

Run the focused checks from the repository root:

```bash
python3 -m unittest tests.test_onboarding_core tests.test_onboarding_schema tests.test_onboarding_service -v
node --test tests/test_onboarding_ui.cjs
```

The schema checks cover record references, workspace integration, Form Tour field
metadata, optional-step behavior, and role permissions. The service/client checks
cover native pending, disabled, completed, and role-filtered states.

The following disposable validation was also performed in this workspace; it did
not touch `site1.local` or a production database:

- 32 onboarding Python tests, 5 onboarding Node tests, and 11 translation tests
  passed; Python compilation and `git diff --check` passed.
- A clean SQLite clone imported one Module Onboarding, six Onboarding Steps, one
  Form Tour with six steps, and the 49-block Production Workspace. A repeat
  migration exited 0, confirming idempotent record import. The existing 9 custom
  lessons and 23 custom lesson steps remained present.
- Frappe's real `Workspace.get_onboardings()` rendered all six steps. With
  onboarding enabled in the process, the custom pending guard was true; after
  marking only required steps complete in a rolled-back transaction, it became
  false even while the summary flag remained 0. The transaction was rolled back.
- The Production app asset build passed with Node 24 and Frappe (`DONE`, exit
  0). A full all-app build also completed the Production bundle, but its later
  Studio phase failed because the disposable `common_site_config.json` lacks the
  unrelated `socketio_port` setting.
- Frappe printed its non-fatal flow-server setup warning after migration. This
  SQLite run does not certify MariaDB, authenticated browser behavior, or
  production rollback.

The source POT is refreshed from the tracked application tree. A temporary Arabic
review draft remains incomplete and unapproved; no `ar.po`, release `ar.mo`, or
release Arabic CSV is produced by this onboarding change.

## Complete local update, build, migration, and restart commands

Run these commands **from the bench root**, the directory containing `apps/` and
`sites/`. They are instructions for the configured local workstation; they were
not executed against `site1.local` in this workspace:

```bash
git -C apps/is_production pull
bench build --app is_production
bench --site site1.local migrate
bench restart
```

Before running the migration on a real site, take the site's approved backup and
complete the outstanding Engineering/ERPNext ownership, MPP 2 mapping, migration,
Arabic-release, and RTL workstation reviews. Do not treat this command sequence or
a disposable validation transcript as production approval.

Rollback is a reviewed revert of the app change followed by the same backup,
migration, and restart procedure on the target site. Do not delete source records
or native progress as a rollback shortcut. No production migration or rollback
has been performed for this change.
