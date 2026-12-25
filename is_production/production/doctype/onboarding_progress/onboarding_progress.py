import json

import frappe
from frappe import _
from frappe.model.document import Document

from is_production.production.onboarding.core import PROGRESS_STATUSES, parse_step_keys


class OnboardingProgress(Document):
    def validate(self):
        if not self._is_owner_or_manager():
            frappe.throw(_("You can only change your own onboarding progress."), frappe.PermissionError)
        if self.status not in PROGRESS_STATUSES:
            frappe.throw(_("Unsupported onboarding progress status."), frappe.ValidationError)
        for field in ("completed_steps", "skipped_steps"):
            value = self.get(field)
            if value:
                try:
                    parsed = json.loads(value) if isinstance(value, str) else value
                except (TypeError, ValueError):
                    frappe.throw(_("Progress step keys must be a JSON array."), frappe.ValidationError)
                if not isinstance(parsed, list) or any(not isinstance(item, str) for item in parsed):
                    frappe.throw(_("Progress step keys must be a JSON array of strings."), frappe.ValidationError)
            else:
                self.set(field, "[]")
        if self.lesson:
            duplicate = frappe.db.exists("Onboarding Progress", {"user": self.user, "lesson": self.lesson})
            if duplicate and duplicate != self.name:
                frappe.throw(_("Progress already exists for this user and lesson."), frappe.ValidationError)

    def _is_owner_or_manager(self):
        user = frappe.session.user
        return self.user == user or user == "Administrator" or "System Manager" in frappe.get_roles(user)
