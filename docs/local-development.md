# Local development and verification

## Update the uploaded branch

Run these commands from the bench root (`~/frappe-bench` in the examples), the
directory containing `apps/` and `sites/`. The branch below is the branch used
for PR #2; replace only the site name if your local site has a different name.

```bash
cd ~/frappe-bench

git -C apps/is_production fetch origin
git -C apps/is_production checkout arena/0c16b09c-is-production
git -C apps/is_production pull --ff-only origin arena/0c16b09c-is-production
```

If this is a fresh clone and the local branch does not exist yet, create it from
the fetched remote branch instead of the `checkout` command above:

```bash
git -C apps/is_production checkout -b arena/0c16b09c-is-production \
  --track origin/arena/0c16b09c-is-production
```

Do not run a hard reset or discard local changes before reviewing them.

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
bench build
```

For a new local site only, install the app before migrating it:

```bash
bench --site site1.local install-app is_production
```

Skip `install-app` when the app is already installed on an existing site. Take
an approved backup before a real migration, then run:

```bash
bench --site site1.local migrate
bench restart
```

The app-only production build was verified in the disposable validation
runtime. The full-bench command requires the complete configured bench and its
dependencies; it was not run against `site1.local` in this workspace. A successful
local build is not production or dependency-approval evidence.

## Focused tests

From the app repository root:

```bash
python3 -m unittest discover -s tests -p 'test_translation*.py' -v
python3 -m unittest tests.test_arabic_machine_draft -v
node tests/test_floating_onboarding_ui.cjs
```

The translation tests check structure and fail-closed release behavior, not
translation quality. The floating-onboarding test covers the panel lifecycle;
it does not replace an authenticated browser test on the target workstation.

## Arabic machine-assisted draft

The uploaded files `is_production/locale/ar-machine-draft.po`,
`ar-machine-draft.csv`, and `ar-machine-review.csv` are a complete **review
draft**, not an approved Arabic release. Every PO entry is fuzzy. The CSV is a
headerless `msgid,msgstr,msgctxt` review export; the review CSV additionally
contains provenance, issues, comments, and source locations.

To regenerate the source inventory against a local Frappe checkout and audit the
PO without compiling it:

```bash
cd ~/frappe-bench/apps/is_production
FRAPPE_SOURCE="$PWD/../frappe" TR_OUT=/tmp/tr-current \
  python3 tools/extract_translations.py
python3 tools/validate_translation_catalog.py \
  is_production/locale/ar-machine-draft.po \
  --inventory /tmp/tr-current/msgids.json \
  --report /tmp/ar-machine-audit.json
```

The audit is expected to exit nonzero while fuzzy entries remain. That is
intentional. Do **not** copy the machine draft into `translations/ar.csv`, do
not clear its fuzzy flags automatically, and do not compile it as a release.

After a human translator has reviewed every entry and corrected any source
fallbacks or unchanged technical values, create a separate reviewed
`is_production/locale/ar.po`, clear fuzzy flags only for reviewed entries, and
run the release gate:

```bash
python3 tools/validate_translation_catalog.py is_production/locale/ar.po \
  --inventory /tmp/tr-current/msgids.json \
  --compile /tmp/is_production-ar-review.mo
```

Only a passing gate may be followed by Frappe's normal compilation and restart:

```bash
cd ~/frappe-bench
bench compile-po-to-mo --app is_production --locale ar
bench build --app is_production --force --production
bench --site site1.local migrate
bench restart
```

Release approval also requires Arabic/RTL checks on the actual authenticated
application workstations. The machine-generated draft and disposable core-page
RTL checks do not establish that approval.
