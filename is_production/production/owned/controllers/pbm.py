import frappe

# Keep the application-owned pure calculator canonical; this module owns only
# the permission-checked database adapter and re-exports that calculator.
from is_production.production.controllers.pbm import get_adt_availability_segments


PBM_REQUIRED_FIELDS = (
    "location",
    "asset_name",
    "downtime_type",
    "breakdown_start_datetime",
    "resolved_datetime",
    "open_closed",
    "exclude_from_au",
    "breakdown_reason",
    "resolution_summary",
    "docstatus",
)


def permitted_rows(doctype, filters, *, order_by="name asc", **kwargs):
    """Read rows through Frappe's permission-aware get_list."""
    result = []

    for offset in range(0, 100000, 500):
        rows = frappe.get_list(
            doctype,
            filters=filters,
            fields=["name"],
            limit_start=offset,
            limit_page_length=500,
            order_by=order_by,
            **kwargs,
        )
        result.extend(rows)

        if len(rows) < 500:
            return result

    raise ValueError("Too many PBM records for one reporting period")


def read_pbm_document(name):
    """Read PBM fields only after document and field-level permission checks."""
    doc = frappe.get_doc("Plant Breakdown or Maintenance", name)
    doc.check_permission("read")

    before = doc.as_dict()
    doc.apply_fieldlevel_read_permissions()
    result = doc.as_dict()

    if any(
        before.get(field) != result.get(field)
        for field in PBM_REQUIRED_FIELDS
    ):
        raise frappe.PermissionError(
            "Read access to PBM calculation fields is required"
        )

    return result


def get_pbm_records(
    site,
    start,
    end,
    assets=None,
    *,
    include_excluded=False,
    include_all_types=False,
    include_all_docstatuses=False,
):
    """Shared permission-checked PBM collection for Engineering and A&U."""
    frappe.has_permission(
        "Plant Breakdown or Maintenance", "read", throw=True
    )

    filters = {
        "breakdown_start_datetime": ["<", end],
    }

    if site:
        filters["location"] = site

    if assets is not None:
        aliases = sorted({
            value
            for asset in assets
            for value in (asset.get("name"), asset.get("asset_name"))
            if value
        })

        if not aliases:
            return []

        filters["asset_name"] = ["in", aliases]

    if not include_all_types:
        filters["downtime_type"] = [
            "in", ["Breakdown", "Planned Maintenance"]
        ]

    if not include_all_docstatuses:
        filters["docstatus"] = ["<", 2]

    if not include_excluded:
        filters["exclude_from_au"] = 0

    rows = permitted_rows(
        "Plant Breakdown or Maintenance",
        filters,
        order_by="breakdown_start_datetime asc",
        or_filters=[
            ["resolved_datetime", ">", start],
            ["open_closed", "=", "Open"],
            ["resolved_datetime", "is", "not set"],
        ],
    )

    return [read_pbm_document(row.name) for row in rows]
