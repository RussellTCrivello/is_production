import frappe
from frappe import _
from frappe.model.document import Document


class AssetMovement(Document):
    """Native asset location/custodian movement used by site-history reports."""

    def validate(self):
        seen = set()
        for row in self.assets or []:
            if not row.asset:
                frappe.throw(_("Select an Asset for every movement row."))
            if row.asset in seen:
                frappe.throw(_("Asset {0} is already added in another row.").format(row.asset))
            seen.add(row.asset)

            if self.purpose in ("Receipt", "Transfer", "Transfer and Issue") and not row.target_location:
                frappe.throw(_("Target Location is required for Asset {0}.").format(row.asset))
            if self.purpose in ("Transfer", "Transfer and Issue"):
                if not row.source_location:
                    row.source_location = frappe.db.get_value("Asset", row.asset, "location")
                if row.source_location == row.target_location:
                    frappe.throw(_("Source and Target Location cannot be the same."))

    def on_submit(self):
        for row in self.assets or []:
            values = {}
            if row.target_location:
                values["location"] = row.target_location
            if row.to_employee:
                values["custodian"] = row.to_employee
            if values:
                frappe.db.set_value("Asset", row.asset, values)

    def on_cancel(self):
        # Restore the latest remaining submitted movement, if one exists.
        for row in self.assets or []:
            latest = frappe.db.sql(
                """
                SELECT item.source_location, item.target_location, item.to_employee
                FROM `tabAsset Movement Item` item
                INNER JOIN `tabAsset Movement` movement ON movement.name = item.parent
                WHERE item.asset = %(asset)s
                  AND movement.docstatus = 1
                  AND movement.name != %(current)s
                ORDER BY movement.transaction_date DESC, movement.name DESC
                LIMIT 1
                """,
                {"asset": row.asset, "current": self.name},
                as_dict=True,
            )
            if latest:
                values = {
                    "location": latest[0].target_location or latest[0].source_location,
                    "custodian": latest[0].to_employee or "",
                }
            else:
                values = {"location": row.source_location or "", "custodian": ""}
            frappe.db.set_value("Asset", row.asset, values)
