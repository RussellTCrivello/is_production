import frappe
from frappe import _
from frappe.model.document import Document


class OnboardingUserPreference(Document):
    def validate(self):
        user = frappe.session.user
        if self.user != user and user != "Administrator" and "System Manager" not in frappe.get_roles(user):
            frappe.throw(_("You can only change your own onboarding preferences."), frappe.PermissionError)
        if self.user:
            duplicate = frappe.db.exists("Onboarding User Preference", {"user": self.user})
            if duplicate and duplicate != self.name:
                frappe.throw(_("Preferences already exist for this user."), frappe.ValidationError)
