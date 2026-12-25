"""Application-owned, pure Availability & Utilisation calculations.

These functions operate on already-fetched rows. They deliberately do not import
Frappe or an engineering report at module import time; database access belongs
to the report/controller layer.
"""

from __future__ import annotations


def _flt(value):
    """Match Frappe's forgiving numeric conversion without requiring a site."""
    try:
        from frappe.utils import flt
        return flt(value)
    except ImportError:
        if value is None:
            return 0.0
        if isinstance(value, str):
            value = value.replace(",", "")
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0


def apply_au_percentage_basis(rows, percentage_basis):
    """Apply the selected A&U target basis to two percentage fields in place."""
    multiplier = 1.0 if percentage_basis == "100% A & U" else 0.85
    for row in rows:
        for fieldname in ("availability_percentage", "utilisation_percentage"):
            value = row.get(fieldname)
            if value is None:
                continue
            row[fieldname] = round(_flt(value) * multiplier, 3)
    return rows


def round_engine_row(row):
    """Round the stored hour and percentage fields to three decimals."""
    percentage_fields = {"availability_percentage", "utilisation_percentage"}
    for fieldname in (
        "planned_downtime", "required_hours", "work_hours", "pbm_elapsed_time",
        "pbm_startup_fatigue_time", "pbm_sunday_time", "planned_maintenance_hours",
        "breakdown_hours", "pbm_total_downtime", "utilisation_available_hours",
        "availability_available_hours", "availability_percentage", "utilisation_percentage",
    ):
        if fieldname in percentage_fields and row.get(fieldname) is None:
            continue
        row[fieldname] = round(_flt(row.get(fieldname)), 3)


def get_valid_rows(rows):
    """Include physically valid rows even when their A&U reconciliation is invalid."""
    return [row for row in rows if not row.get("invalid_pre_use")]


def build_summary_row(rows, indent, **identity_fields):
    """Aggregate hour-weighted A&U metrics over the same valid source rows."""
    valid_rows = get_valid_rows(rows)
    problem_dates = {
        str(row.get("shift_date"))
        for row in rows
        if row.get("shift_date")
        and row.get("au_validation_level") in ("warning", "invalid")
        and not row.get("invalid_au_excluded")
    }
    invalid_au_rows = [
        row for row in rows
        if row.get("au_validation_level") == "invalid" and not row.get("invalid_au_excluded")
    ]
    warning_au_rows = [
        row for row in rows if row.get("au_validation_level") == "warning"
    ]
    if invalid_au_rows:
        au_validation_level = "invalid"
        au_validation_status = f"{len(invalid_au_rows)} invalid A&U shift(s)"
    elif warning_au_rows:
        au_validation_level = "warning"
        au_validation_status = f"{len(warning_au_rows)} A&U warning shift(s)"
    else:
        au_validation_level = "valid"
        au_validation_status = "Valid"

    summary = {
        **identity_fields,
        "indent": indent,
        "au_problem_day_count": len(problem_dates),
        "au_validation_level": au_validation_level,
        "au_validation_status": au_validation_status,
        "invalid_pre_use_status": "" if valid_rows else "No valid Pre-Use",
    }
    summary["actual_hours"] = sum(_flt(row.get("actual_hours")) for row in rows)
    for fieldname in (
        "planned_downtime", "required_hours", "work_hours", "utilisation_available_hours",
        "availability_available_hours",
    ):
        summary[fieldname] = sum(_flt(row.get(fieldname)) for row in valid_rows)

    # PBM values are stored as hours but are aggregated in whole minutes to
    # avoid accumulating display-rounding errors over a reporting period.
    for fieldname in (
        "pbm_elapsed_time", "pbm_startup_fatigue_time", "pbm_sunday_time",
        "planned_maintenance_hours", "breakdown_hours", "pbm_total_downtime",
    ):
        summary[fieldname] = sum(
            int(round(_flt(row.get(fieldname)) * 60)) for row in valid_rows
        ) / 60

    summary["availability_percentage"] = (
        summary["availability_available_hours"] / summary["required_hours"] * 100
        if summary["required_hours"] > 0 else None
    )
    summary["utilisation_percentage"] = (
        summary["work_hours"] / summary["utilisation_available_hours"] * 100
        if summary["utilisation_available_hours"] > 0 else None
    )
    round_engine_row(summary)
    return summary
