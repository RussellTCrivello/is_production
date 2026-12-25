"""HTTP API for the onboarding Desk page.

Read methods are login-protected by the service.  Every mutation is POST-only
and derives identity from the Frappe session.
"""

import frappe

from . import service


@frappe.whitelist()
def dashboard(language=None):
    return service.get_dashboard(language)


@frappe.whitelist()
def lesson(name, language=None):
    return service.get_lesson(name, language)


@frappe.whitelist()
def search(query, language=None, content_type=None):
    return service.search_content(query, language, content_type)


@frappe.whitelist()
def context_help(doctype=None, route=None, language=None):
    return service.get_context_help(doctype, route, language)


@frappe.whitelist(methods=["POST"])
def record_progress(lesson, step_key, action):
    return service.record_progress(lesson, step_key, action)


@frappe.whitelist(methods=["POST"])
def skip_lesson(lesson):
    return service.skip_lesson(lesson)


@frappe.whitelist(methods=["POST"])
def reset_progress(lesson=None):
    return service.reset_progress(lesson)


@frappe.whitelist(methods=["POST"])
def update_preferences(guidance_enabled=None, first_time_dismissed=None, contextual_help_enabled=None):
    return service.update_preferences(guidance_enabled, first_time_dismissed, contextual_help_enabled)


@frappe.whitelist(methods=["POST"])
def dismiss_first_time():
    return service.dismiss_first_time()
