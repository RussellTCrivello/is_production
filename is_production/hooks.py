app_name = "is_production"
app_title = "Production"
app_publisher = "Isambane Mining (Pty) Ltd"
app_description = "Isambane Mining Frappe App for Production Records"
app_email = "eben@isambane.co.za"
app_license = "gpl-3.0"
# Draft only: local Python/browser replacements do not prove standalone
# operation. External DocType ownership and migration remain review blockers;
# see docs/erpnext-dependency-register.md before installing or migrating.
required_apps = []

# The owned DocTypes are a replacement draft.  Do not let Frappe synchronize
# them over an existing schema owned by another module before a plan is approved.
before_install = [
    "is_production.production.controllers.ownership_guard.guard_doctype_ownership",
]
before_migrate = [
    "is_production.production.controllers.ownership_guard.guard_doctype_ownership",
]

source_link = "http://github.com/buff0k/is_production"
app_logo_url = "/assets/is_production/images/is-logo.png"
app_home = "/desk/production"
add_to_apps_screen = [
    {
        "name": app_name,
        "logo": "/assets/is_production/images/is-logo.png",
        "title": app_title,
        "route": app_home,
        "has_permission": "is_production.production.utils.check_app_permission",
    }
]
fixtures = [
    {"dt": "Role", "filters": [["name", "in", ["Production Manager", "Production User", "Production Supervisor", "Production Foreman", "Engineering Supervisor", "Control Clerk", "External Surveryor", "Drill Supervisor"]]]},
    {"dt": "Custom DocPerm", "filters": [["role", "in", ["Production Manager", "Production User", "Production Supervisor", "Production Foreman", "Engineering Supervisor", "Control Clerk", "External Surveryor", "Drill Supervisor"]]]},
]

# Asset Categories (Dozer, ADT, Excavator) are not a fixture: they are plain
# master records created by is_production.setup.asset_categories.
after_install = [
    "is_production.production.doctype.mining_prospect_scoring_settings.mining_prospect_scoring_settings.ensure_scoring_defaults",
    "is_production.setup.asset_categories.ensure_asset_categories",
    "is_production.geo_planning.services.gis_map_service.initialize_map_services",
    "is_production.geo_planning.services.gis_storage_service.ensure_geometry_schema",
    "is_production.production.onboarding.service.ensure_default_content",
]
after_migrate = [
    "is_production.production.controllers.weather_scheduler.register_lab_jobs",
    "is_production.production.controllers.excavator_mail.sync_schedule",
    "is_production.production.doctype.mining_prospect_scoring_settings.mining_prospect_scoring_settings.ensure_scoring_defaults",
    "is_production.setup.asset_categories.ensure_asset_categories",
    # GIS Feature's native GEOMETRY column + SPATIAL index are not Frappe fields.
    "is_production.geo_planning.services.gis_storage_service.ensure_geometry_schema",
    "is_production.geo_planning.services.gis_map_service.ensure_default_map_services",
    "is_production.geo_planning.services.gis_plugin_service.ensure_single_defaults",
    "is_production.cad_engineering.services.cad_health_service.ensure_settings_defaults",
    # Initialize bilingual learning content once; the settings flag prevents
    # migrations from overwriting administrator edits or recreating deletions.
    "is_production.production.onboarding.service.ensure_default_content",
]

# CAD records follow their CAD Model's record permissions (Company / Branch / Location restrictions).
has_permission = {
    "Mining Prospect Checklist": "is_production.production.controllers.mining_prospect_permissions.has_checklist_permission",
    "CAD Entity": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Layer": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Design Revision": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Processing Job": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Block": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Import Export": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Surface": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Volume Calculation": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Design Validation": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Design Publication": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Survey Reconciliation": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Geology Model": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
    "CAD Pit Optimisation": "is_production.cad_engineering.services.cad_permissions.has_model_permission",
}

permission_query_conditions = {
    "Mining Prospect Checklist": "is_production.production.controllers.mining_prospect_permissions.checklist_query_condition",
    "CAD Entity": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Layer": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Design Revision": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Processing Job": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Block": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Import Export": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Surface": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Volume Calculation": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Design Validation": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Design Publication": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Survey Reconciliation": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Geology Model": "is_production.cad_engineering.services.cad_permissions.model_condition",
    "CAD Pit Optimisation": "is_production.cad_engineering.services.cad_permissions.model_condition",
}

override_whitelisted_methods = {
    # Override the PDF‐body renderer
    "frappe.utils.pdf.pdf_body_html": "is_production.utils.pdf.pdf_body_html"
}

# ------------------------------------------------------------------------
# Include external JS/CSS in Desk <head>
# ------------------------------------------------------------------------

# Load Sortable.js from CDN across all Desk pages
# production_dependencies.bundle.js (three.js, SortableJS) is loaded with frappe.require by the
# pages and forms that use it, not on every desk page
app_include_js = [
    "/assets/is_production/js/hourly_production_ui.js",
    "/assets/is_production/js/onboarding.js",
    "/assets/is_production/js/floating_onboarding.js",
]

# ------------------------------------------------------------------------
# Include doctype-specific JS
# ------------------------------------------------------------------------

doctype_js = {
    "Monthly Production Planning": "production/doctype/monthly_production_planning/monthly_production_planning.js"
}

app_include_css = [
    "/assets/is_production/css/dashboards.css",
    "/assets/is_production/css/onboarding.css",
    "/assets/is_production/css/floating_onboarding.css",
    "/assets/is_production/css/engineering.css",
]

page_js = {
    "production-dashboard": "public/js/production_dashboard.js",
}

scheduler_events = {
    "daily": [
        # GIS dependency health (QGIS Server, PyQGIS, database account), shown on GIS Settings.
        "is_production.geo_planning.services.gis_health_service.scheduled_health_check",
        # CAD worker (Open CASCADE) and model storage, shown on CAD Settings.
        "is_production.cad_engineering.services.cad_health_service.scheduled_health_check",
    ],
    "hourly": [
        "is_production.production.doctype.monthly_production_planning.monthly_production_planning.update_all_active_mpp_mtd",
    ],

    "cron": {
        # Only the configured LIVE site checks for Monday 06:00 SAST delivery.
        "* * * * *": [
            "is_production.production.controllers.hod_presentation_scheduler.dispatch_weekly_hod",
        ],
        "20 6 * * *": [
            "is_production.production.controllers.excavator_mail.dispatch",
        ],
        # Current-period summaries: stagger after backups and existing reports.
        "22 * * * *": [
            "is_production.production.controllers.production_summary_scheduler.create_hourly_summaries",
        ],
        "37 6 * * *": [
            "is_production.production.controllers.production_summary_scheduler.create_daily_summaries",
        ],
        # Historical recovery: one bounded batch per type, no auto-continuations.
        "37 2 * * *": [
            "is_production.production.controllers.production_summary_scheduler.recover_hourly_summaries",
        ],
        "43 2 * * *": [
            "is_production.production.controllers.production_summary_scheduler.recover_shift_summaries",
        ],
        "49 2 * * *": [
            "is_production.production.controllers.production_summary_scheduler.recover_daily_summaries",
        ],
        "27 6,18 * * *": [
            "is_production.production.controllers.production_summary_scheduler.create_shift_summaries",
        ],
        # Diesel L/BCM Tracker: entries from the Daily Diesel Sheets and Hourly Production
        # (the last week every hour; the last three months every night).
        "14 * * * *": [
            "is_production.production.controllers.diesel_tracker.scheduled_sync",
        ],
        "56 2 * * *": [
            "is_production.production.controllers.diesel_tracker.scheduled_resync",
        ],
        # DAILY 05:55 - CEO Dashboard 1 PDF snapshot email
        "55 5 * * *": [
            "is_production.production.controllers.notifications.send_ceo_dashboard_daily_emails",
        ],

        # Monday 04:00 - create new week
        "0 4 * * MON": [
            "is_production.production.doctype.production_efficiency.production_efficiency.create_weekly_records"
        ],

        # Daily 06:00 - update current week
        "0 6 * * *": [
            "is_production.production.doctype.production_efficiency.production_efficiency.update_weekly_records"
        ],

        # SUNDAY 14:30 - extra update to bring in production (requested)
        "30 14 * * SUN": [
            "is_production.production.doctype.production_efficiency.production_efficiency.update_weekly_records"
        ],

        # SUNDAY 15:00 - close previous week (requested)
        "0 15 * * SUN": [
            "is_production.production.doctype.production_efficiency.production_efficiency.close_off_weekly_records"
        ],

        # SUNDAY 15:05 - send weekly Production Efficiency LINK emails (requested)
        "5 15 * * SUN": [
            "is_production.production.controllers.notifications.send_production_efficiency_weekly_emails",
        ],
    }
}

# Draft local replacements for Engineering workflows. Keep the existing
# production jobs above and add only targets that have a local backend.
scheduler_events["hourly"].extend([
    "is_production.production.owned.controllers.notifications.send_open_breakdowns_digest_hourly_gate",
    "is_production.production.owned.engineering.doctype.availability_and_utilisation.availability_and_utilisation.run_hourly_gate",
    "is_production.production.owned.controllers.importer.run_scheduled_wearcheck_sync",
])

_owned_cron_handlers = {
    "45 * * * *": [
        "is_production.production.owned.controllers.bell_additional.run_scheduled_fault_codes",
    ],
    "15 * * * *": [
        "is_production.production.owned.engineering.doctype.hourly_downtime_summary.hourly_downtime_summary.create_all_hourly_downtime_summaries",
    ],
    "0 6 * * *": [
        "is_production.production.owned.api.deviation_email.send_open_deviation_emails",
        "is_production.production.owned.engineering.report.down_time.down_time.send_daily_downtime_night_shift",
        "is_production.production.owned.engineering.report.down_time.down_time.send_full_daily_downtime_summary",
    ],
    "0 18 * * *": [
        "is_production.production.owned.engineering.report.down_time.down_time.send_daily_downtime_day_shift",
    ],
    "0 6,18 * * 1-5": [
        "is_production.production.owned.controllers.notifications.send_open_breakdowns_digest",
    ],
    "0 6,15 * * 0,6": [
        "is_production.production.owned.controllers.notifications.send_open_breakdowns_digest",
    ],
    "5 0 * * *": [
        "is_production.production.owned.engineering.doctype.availability_and_utilisation.availability_and_utilisation.run_daily",
        "is_production.production.doctype.monthly_production_planning.monthly_production_planning.queue_daily_mpp_machine_refresh",
    ],
    "0 2 * * *": [
        "is_production.production.owned.controllers.engine_24_nightly.prepare_engine_24_reports",
    ],
    "5 * * * *": [
        "is_production.production.owned.controllers.fault_tickets.send_shift_fault_lists",
    ],
}
for _cron, _handlers in _owned_cron_handlers.items():
    scheduler_events["cron"].setdefault(_cron, []).extend(_handlers)

# The Bell shift jobs were previously registered by Engineering after migrate.
after_migrate.append(
    "is_production.production.owned.controllers.bell_shift_schedule.sync_shift_jobs"
)

# Breakdown History's list view is also application-owned now.
doctype_list_js = {
    "Breakdown History": "public/js/breakdown_history_list.js",
}

standard_portal_menu_items = [
	{
		"title": "Capture Survey",
		"route": "/survey_portal",
		"reference_doctype": "Survey",
		"role": "External Surveyor",
	},
	{
		"title": "My Surveys",
		"route": "/survey_portal_list",
		"reference_doctype": "Survey",
		"role": "External Surveyor",
	}
]

# BEGIN DEFINE MONTHLY PRODUCTION AUTO SYNC

_define_monthly_sync_handler = (
    "is_production.production.doctype."
    "define_monthly_production.auto_sync."
    "sync_monthly_production_plan"
)

_define_monthly_remove_handler = (
    "is_production.production.doctype."
    "define_monthly_production.auto_sync."
    "remove_monthly_production_plan"
)

if "doc_events" not in globals():
    doc_events = {}

_mpp_doc_events = doc_events.setdefault(
    "Monthly Production Planning",
    {},
)


def _add_mpp_doc_event(event, handler):
    existing = _mpp_doc_events.get(event)

    if not existing:
        _mpp_doc_events[event] = handler
        return

    if isinstance(existing, (list, tuple)):
        values = list(existing)

        if handler not in values:
            values.append(handler)

        _mpp_doc_events[event] = values
        return

    if existing != handler:
        _mpp_doc_events[event] = [
            existing,
            handler,
        ]


_add_mpp_doc_event(
    "after_insert",
    _define_monthly_sync_handler,
)

_add_mpp_doc_event(
    "on_update",
    _define_monthly_sync_handler,
)

_add_mpp_doc_event(
    "on_cancel",
    _define_monthly_remove_handler,
)

_add_mpp_doc_event(
    "on_trash",
    _define_monthly_remove_handler,
)

# END DEFINE MONTHLY PRODUCTION AUTO SYNC

# Mining Prospect access is permission-controlled; explicit sharing is blocked.
for _prospect_doctype in (
    "Mining Prospect",
    "Mining Prospect Checklist",
    "Mining Prospect Scoring Settings",
):
    doc_events.setdefault(_prospect_doctype, {})[
        "validate_share"
    ] = "is_production.production.controllers.mining_prospect_permissions.validate_prospect_share"

# Fault-ticket workflow events previously supplied by Engineering. The native
# Asset Movement controller owns its own submit/cancel location updates; no
# Vehicle Licence or Kobelco hook is registered without an owned implementation.
doc_events.setdefault("Mechanical Service Report", {})["on_update"] = (
    "is_production.production.owned.controllers.fault_tickets.record_ticket_closer"
)
doc_events.setdefault("Bell Equipment Fault Codes", {})["after_insert"] = (
    "is_production.production.owned.controllers.fault_tickets.queue_critical_alert"
)
