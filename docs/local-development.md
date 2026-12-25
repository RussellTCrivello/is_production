# Local development and verification

## Update the checked-out branch

Run these commands from the bench root (`~/frappe-bench` in the examples), the
directory containing `apps/` and `sites/`. Stay on the branch already checked
out in `apps/is_production`; do not create or switch branches as part of this
update.

```bash
cd ~/frappe-bench/apps/is_production
git remote -v
git status --short
git pull --ff-only
```

The remote name is deliberately not hardcoded: a bench may call it `origin`,
`upstream`, or something else. `git pull --ff-only` uses the configured remote
and upstream for the current branch. Review local changes before pulling and
do not run a hard reset or discard them.

Use the Python interpreter from the bench environment for direct Python
scripts. The system/plain `python` on the bench is not a substitute: it may
lack Babel even when the bench environment has it.

```bash
cd ~/frappe-bench
BENCH_PYTHON="$PWD/env/bin/python"
test -x "$BENCH_PYTHON"
"$BENCH_PYTHON" -c 'import babel; print("bench Python and Babel are available")'
```

If `bench` uses a differently named virtual environment, set `BENCH_PYTHON` to
the interpreter used by that bench. The `bench` commands themselves continue
to use the bench's configured environment.

## Regenerate and install the Desk navigation

The app-owned navigation is authored as Frappe 16.68.0 `Workspace`, `Sidebar`,
and app-level `Dock` fixtures. The generator reads the shipped DocType, Page,
and Report names; it does not create business records or portal routes.

From the app repository root, regenerate the checked-in fixtures:

```bash
cd ~/frappe-bench/apps/is_production
"$BENCH_PYTHON" tools/build_desk_navigation.py
```

The generator advances a fixture's `modified` timestamp only when its content
changes. Regenerating unchanged files is byte-for-byte idempotent; commit the
resulting JSON so Frappe's normal migration timestamp check imports the edit.
Do not hand-edit a fixture without regenerating or deliberately advancing its
timestamp.

The Dock is `is_production/dock/is_production/is_production.json`. Module
Sidebars live under each module's `sidebar/` directory. The three module
Workspaces are Geo Planning, CAD Engineering, and Master Data; the existing
Production, Mining Planning, and Survey Data Workspaces remain in place.
`/portal_cad`, `/portal_gis`, and `/portal_mining_simulation` remain URL
destinations, and `public/js/gis_workstation/Dock.vue` is a separate Vue
workstation component, not Frappe Desk navigation.

`Manage {module} Sidebar` edits the module's Sidebar. `Manage {app} Dock` edits
the app's Dock. Frappe's own **Build** module has its own native Sidebar and
Dock entries; this app does not overwrite Frappe-owned Build navigation. The
legacy Desktop Icon grid is deprecated in Frappe 16.68.0, while the existing
`app_home`/`add_to_apps_screen` route `/desk/production` remains the Apps
screen integration.

For a new local site only, install the app before migrating it:

```bash
cd ~/frappe-bench
bench --site site1.local install-app is_production
```

Skip `install-app` when the app is already installed on an existing site. Take
an approved backup before a real migration, then import the fixtures and
restart:

```bash
cd ~/frappe-bench
bench --site site1.local migrate
bench restart
```

The migration must be run with Frappe 16.68.0. Standard Workspace/Sidebar/Dock
changes belong in the app fixtures or developer mode; site-specific arrangement
belongs in the native customization layers, not by editing another app's
standard records.

## Build and run the complete project

A configured Frappe bench, its Python environment, MariaDB, Redis, and the
locked JavaScript dependencies are prerequisites. QGIS/PyQGIS is additionally
required only for the GIS workstation features; see `README.md` for that
host-specific setup.

Build this app and its production assets first:

```bash
cd ~/frappe-bench
bench build --app is_production --force --production
```

Then build the entire bench, including Frappe and every other installed app:

```bash
bench build --force --production
```

Restart after changing fixtures or assets:

```bash
bench restart
```

Both the app-only production build and the full-bench production build exited
`0` in the disposable Frappe 16.68.0 validation runtime with the navigation
fixtures. The full build also completed Frappe's Studio and Flow frontend
phases. In that restricted sandbox, `YARN_REGISTRY=https://registry.npmjs.org/`
was needed because Yarn's default registry was unavailable; use the configured
registry on a normal bench. Neither build was run against the user's
`site1.local`. A successful local build is not production or dependency-approval
evidence.

## Focused tests

From the app repository root, using the verified bench Python:

```bash
cd ~/frappe-bench/apps/is_production
"$BENCH_PYTHON" -m unittest tests.test_desk_navigation -v
"$BENCH_PYTHON" -m unittest tests.test_workspace_links tests.test_onboarding_schema -v
"$BENCH_PYTHON" -m unittest discover -s tests -p 'test_translation*.py' -v
"$BENCH_PYTHON" -m unittest tests.test_arabic_machine_draft -v
"$BENCH_PYTHON" -m unittest discover -s tests -p 'test_*.py'
node --test tests/test_floating_onboarding_ui.cjs tests/test_hod_date_override.cjs \
  tests/test_hourly_equipment_downtime.cjs tests/test_onboarding_ui.cjs \
  tests/test_weather_planning_ui.cjs
```

In the disposable validation runtime, the complete Python discovery run passed
**210 tests**, and the five standalone JavaScript files above passed **27
tests**. The focused navigation/onboarding run passed **59 Python tests**, and
the translation and Arabic-draft suites passed **11 and 4 tests**, respectively.

The navigation tests cover Dock destinations, current Sidebar item types,
shipped-entity coverage, Workspace widgets and links, preserved portal URLs,
and the review-locale boundary. The translation tests check structure and
fail-closed release behavior, not translation quality. The floating-onboarding
test covers the panel lifecycle; it does not replace an authenticated browser
test on the target workstation.

## Arabic interface activation

The historical files under `is_production/locale/review/`, including
`ar-machine-draft.po`, `ar-machine-draft.csv`, and `ar-machine-review.csv`, are
still an untouched **fuzzy review draft** for the older 7,888-entry inventory.
They are not the activation catalog and must not be compiled as a release.
Frappe 16.68.0 discovers direct `locale/*.po` files, so the draft remains in
`locale/review/`; the separate activation PO is `locale/ar.po`.

The current activation contains the refreshed 7,937-entry inventory and
explicit Arabic values for all 303 audited Workspace/Sidebar/Dock labels. Its
source fallbacks and unchanged technical values are intentional structural
fallbacks, not professional linguistic approval. Rebuild it with:

```bash
cd ~/frappe-bench/apps/is_production
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  "$BENCH_PYTHON" tools/extract_translations.py
"$BENCH_PYTHON" tools/build_arabic_interface.py \
  --inventory /tmp/tr-current/msgids.json \
  --review-csv is_production/locale/review/ar-machine-review.csv \
  --overrides is_production/locale/review/ar-interface-overrides.json \
  --output-dir is_production/locale \
  --csv-output is_production/translations/ar.csv \
  --mo-output /tmp/tr-current/is_production.mo
"$BENCH_PYTHON" tools/validate_translation_catalog.py \
  is_production/locale/ar.po \
  --inventory /tmp/tr-current/msgids.json \
  --compile /tmp/tr-current/validated-is_production.mo
```

After deploying the files to the configured bench, compile and restart using
Frappe's normal workflow:

```bash
cd ~/frappe-bench
bench compile-po-to-mo --app is_production --locale ar
bench build --app is_production --force --production
bench restart
```

These bench commands were not run against `site1.local` in this workspace; the
user separately performed that site's migration. Do not repeat the migration
just to validate translations. Frappe caches merged translations; if old values
remain after restart, an optional cache clear (not a migration) is
`bench --site site1.local clear-cache`, followed by `bench restart`. Arabic/RTL
checks on the actual authenticated application workstations and linguistic
review are still required before claiming professional approval. Structural
validation is not linguistic or RTL approval.
