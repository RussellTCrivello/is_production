import frappe
from frappe import _
from frappe.model.document import Document

from is_production.production.onboarding.core import (
    CONTENT_TYPES,
    normalize_internal_route,
    validate_target_selector,
)


class OnboardingLesson(Document):
    def validate(self):
        if not self._can_manage_content() and not self.flags.ignore_permissions:
            frappe.throw(_("Only System Managers can maintain onboarding content."), frappe.PermissionError)
        for field in ("title_en", "title_ar"):
            if not str(self.get(field) or "").strip():
                frappe.throw(_("{0} is required.").format(_(field)), frappe.ValidationError)
        if not str(self.route or "").strip():
            frappe.throw(_("An internal Desk route is required."), frappe.ValidationError)
        if self.content_type not in CONTENT_TYPES:
            frappe.throw(_("Unsupported onboarding content type."), frappe.ValidationError)
        try:
            self.route = normalize_internal_route(self.route)
        except ValueError as error:
            frappe.throw(str(error), frappe.ValidationError)
        if self.context_doctype:
            if not frappe.db.exists("DocType", self.context_doctype):
                frappe.throw(_("Select an installed parent DocType."), frappe.ValidationError)
            if frappe.db.get_value("DocType", self.context_doctype, "istable"):
                frappe.throw(_("Context DocType must be a parent DocType."), frappe.ValidationError)
        if not self.steps:
            frappe.throw(_("Add at least one instructional step."), frappe.ValidationError)
        sequences = set()
        for row in self.steps:
            self._validate_step(row, sequences)

    def _can_manage_content(self):
        return self.user_is_manager(frappe.session.user)

    @staticmethod
    def user_is_manager(user):
        return user == "Administrator" or "System Manager" in frappe.get_roles(user)

    def _validate_step(self, row, sequences):
        for field in ("title_en", "title_ar", "body_en", "body_ar"):
            if not str(row.get(field) or "").strip():
                frappe.throw(_("Both languages are required for every step."), frappe.ValidationError)
        try:
            sequence = int(row.sequence or 0)
        except (TypeError, ValueError):
            sequence = 0
        if sequence <= 0 or sequence in sequences:
            frappe.throw(_("Step sequences must be positive and unique."), frappe.ValidationError)
        sequences.add(sequence)
        row.sequence = sequence
        try:
            row.target_selector = validate_target_selector(row.get("target_selector"))
            row.action_route = normalize_internal_route(row.get("action_route"))
        except ValueError as error:
            frappe.throw(str(error), frappe.ValidationError)
        self._validate_language_pair(row, "action_label")
        self._validate_language_pair(row, "example")
        if row.action_route and not (row.action_label_en and row.action_label_ar):
            frappe.throw(_("An action route needs labels in both languages."), frappe.ValidationError)

    @staticmethod
    def _validate_language_pair(row, prefix):
        english = str(row.get(f"{prefix}_en") or "").strip()
        arabic = str(row.get(f"{prefix}_ar") or "").strip()
        if bool(english) != bool(arabic):
            frappe.throw(_("Provide both languages or leave both fields blank."), frappe.ValidationError)
