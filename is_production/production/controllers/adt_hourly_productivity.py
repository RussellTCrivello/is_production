"""Application-owned hourly ADT availability and production calculations.

The original engineering app supplied these pure functions. They are kept here
so production reports do not need that app merely to perform time arithmetic.
Database access and report rendering remain in their respective applications.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from math import isfinite


HOUR_SLOT = re.compile(r"^\s*(\d{1,2}):00\s*[-–]\s*(\d{1,2}):00\s*$")


def _now():
    try:
        from frappe.utils import now_datetime
    except ImportError:
        return datetime.now()
    return now_datetime()


def _getdate(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value)[:10]).date()


def _get_datetime(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time())
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def current_shift(now=None):
    now = now or _now()
    shift_date = now.date()
    if now.time() < time(6):
        shift_date -= timedelta(days=1)
        shift = "Night"
    elif now.time() < time(18):
        shift = "Day"
    else:
        shift = "Night"
    return {"date": shift_date.isoformat(), "shift": shift}


def _value(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _bucket_start(shift_date, shift):
    return datetime.combine(shift_date, time(6 if shift == "Day" else 18))


def _production_hour(slot, shift):
    match = HOUR_SLOT.match(str(slot or ""))
    if not match:
        return None
    start_hour, end_hour = map(int, match.groups())
    if start_hour > 23 or end_hour != (start_hour + 1) % 24:
        return None
    order = (start_hour - (6 if shift == "Day" else 18)) % 24
    return order if order < 12 else None


def _clock_time(value):
    """Read Frappe Time values, including MariaDB TIME timedeltas."""
    if isinstance(value, datetime):
        return value.time()
    if isinstance(value, time):
        return value
    if isinstance(value, timedelta):
        seconds = value.total_seconds()
        if not 0 <= seconds < 86400:
            return None
        return (datetime.min + value).time()
    if not value:
        return None
    try:
        return time.fromisoformat(str(value).strip())
    except ValueError:
        return None


def _event_hour(value, shift):
    clock = _clock_time(value)
    if clock is None:
        return None, None
    index = (clock.hour - (6 if shift == "Day" else 18)) % 24
    return (clock, index) if index < 12 else (None, None)


def _excavator_events(production, shift, hours):
    grouped = {}
    for row in production:
        asset = str(_value(row, "asset_name_shoval") or "").strip()
        if not asset:
            continue
        item = grouped.setdefault(asset, {"label": asset, "first": None, "last": None})
        label = _value(row, "excavator_label") or _value(row, "excavator_plant_no")
        if label:
            item["label"] = str(label).strip()
        if _production_hour(_value(row, "hour_slot"), shift) is None:
            continue
        for field, event_name in (("exc_start_load_time", "first"), ("exc_end_load_time", "last")):
            clock, event_hour = _event_hour(_value(row, field), shift)
            if clock is None:
                continue
            event_key = (event_hour, clock.minute, clock.second, clock.microsecond)
            current = item[event_name]
            if (current is None
                    or (event_name == "first" and event_key < current[0])
                    or (event_name == "last" and event_key > current[0])):
                item[event_name] = (event_key, clock, event_hour)

    excavators = []
    for item in sorted(grouped.values(), key=lambda row: row["label"]):
        result = {"excavator": item["label"]}
        for event_name in ("first", "last"):
            event = item[event_name]
            result[f"{event_name}_load_time"] = event[1].strftime("%H:%M") if event else None
            result[f"{event_name}_load_hour"] = hours[event[2]]["label"] if event else None
            if event:
                hours[event[2]][f"{event_name}_load_events"].append({
                    "excavator": item["label"], "time": result[f"{event_name}_load_time"]
                })
        excavators.append(result)
    return excavators


def _unavailable_seconds(intervals, start, end):
    """Return merged downtime overlap, capped at one hour per asset/hour."""
    clipped = sorted(
        (max(start, left), min(end, right))
        for left, right in intervals
        if left < end and right > start
    )
    total = 0.0
    merged_end = start
    for left, right in clipped:
        if right > merged_end:
            total += (right - max(left, merged_end)).total_seconds()
            merged_end = right
    return min(total, 3600.0)


def _target_factors(planned_adts, tub_factors):
    """Average valid factors per material, rejecting conflicting model values."""
    by_model = defaultdict(dict)
    ambiguous = set()
    for row in tub_factors:
        model = str(_value(row, "item_name") or "").strip()
        material = str(_value(row, "mat_type") or "").strip()
        try:
            factor = float(_value(row, "tub_factor"))
        except (TypeError, ValueError):
            continue
        if not model or not material or not isfinite(factor) or factor <= 0:
            continue
        existing = by_model[model].get(material)
        if existing is not None and existing != factor:
            ambiguous.add(model)
        by_model[model][material] = factor

    factors = []
    missing = []
    seen_assets = set()
    for row in planned_adts:
        asset = _value(row, "name")
        if not asset or asset in seen_assets:
            continue
        seen_assets.add(asset)
        model = str(_value(row, "item_name") or "").strip()
        values = by_model[model].values()
        if model in ambiguous or not values:
            missing.append(str(_value(row, "asset_name") or asset))
            continue
        factors.append(sum(values) / len(values))
    return factors, sorted(missing)


def build_report(shift_date, shift, site, assets, breakdowns, production,
                 excavator_assets=(), planned_adts=(), tub_factors=()):
    """Calculate twelve bounded hourly buckets from already-fetched rows."""
    if shift not in ("Day", "Night"):
        raise ValueError("Shift must be Day or Night")
    shift_date = _getdate(shift_date)
    start = _bucket_start(shift_date, shift)
    asset_rows = sorted(
        (row for row in assets if not _value(row, "location") or _value(row, "location") == site),
        key=lambda row: (_value(row, "asset_name") or _value(row, "name") or ""),
    )
    asset_names = {_value(row, "name") for row in asset_rows}
    aliases = {
        alias: _value(row, "name")
        for row in asset_rows
        for alias in (_value(row, "name"), _value(row, "asset_name"))
        if alias
    }
    excavator_rows = sorted(
        (row for row in excavator_assets if not _value(row, "location") or _value(row, "location") == site),
        key=lambda row: (_value(row, "asset_name") or _value(row, "name") or ""),
    )
    excavator_names = {_value(row, "name") for row in excavator_rows}
    excavator_aliases = {
        alias: _value(row, "name")
        for row in excavator_rows
        for alias in (_value(row, "name"), _value(row, "asset_name"))
        if alias
    }
    intervals = defaultdict(list)
    excavator_intervals = defaultdict(list)
    for row in breakdowns:
        asset_key = str(_value(row, "asset_name") or "").strip()
        asset = aliases.get(asset_key)
        excavator = excavator_aliases.get(asset_key)
        started = _value(row, "breakdown_start_datetime")
        if not (asset or excavator) or not started:
            continue
        left = _get_datetime(started)
        right_value = _value(row, "resolved_datetime")
        right = _get_datetime(right_value) if right_value else start + timedelta(hours=12)
        if right > left:
            if asset:
                intervals[asset].append((left, right))
            if excavator:
                excavator_intervals[excavator].append((left, right))

    loads_by_hour = defaultdict(int)
    excavators_used_by_hour = defaultdict(set)
    for row in production:
        asset = aliases.get(str(_value(row, "asset_name_truck") or "").strip())
        index = _production_hour(_value(row, "hour_slot"), shift)
        if asset in asset_names and index is not None:
            loads_by_hour[(index, asset)] += max(int(_value(row, "loads") or 0), 0)
        excavator = excavator_aliases.get(str(_value(row, "asset_name_shoval") or "").strip())
        if excavator in excavator_names and index is not None and int(_value(row, "loads") or 0) > 0:
            excavators_used_by_hour[index].add(excavator)

    factors, missing_tub_factors = _target_factors(planned_adts, tub_factors)
    hours = []
    details = []
    used_assets = set()
    for index in range(12):
        left = start + timedelta(hours=index)
        right = left + timedelta(hours=1)
        label = f"{left:%H:%M}–{right:%H:%M}"
        available = 0.0
        utilised = 0
        total_loads = 0
        for row in asset_rows:
            asset = _value(row, "name")
            name = _value(row, "asset_name") or asset
            minutes = (3600 - _unavailable_seconds(intervals[asset], left, right)) / 60
            loads = loads_by_hour[(index, asset)]
            status = "full" if minutes >= 60 else "partial" if minutes > 0 else "unavailable"
            available += minutes / 60
            utilised += int(loads > 0)
            total_loads += loads
            if loads:
                used_assets.add(asset)
            details.append({
                "adt": name,
                "hour": label,
                "available": minutes > 0,
                "available_minutes": minutes,
                "availability_contribution": minutes / 60,
                "availability_status": status,
                "utilised": loads > 0,
                "loads": loads,
            })
        excavator_available = sum(
            (3600 - _unavailable_seconds(excavator_intervals[_value(row, "name")], left, right)) / 3600
            for row in excavator_rows
        )
        target_bcm = 55 if index == 0 else 165 if index == 11 else 220
        hours.append({
            "label": label,
            "start": left.strftime("%Y-%m-%d %H:%M:%S"),
            "end": right.strftime("%Y-%m-%d %H:%M:%S"),
            "available": available,
            "utilised": utilised,
            "loads": total_loads,
            "target_bcm": target_bcm,
            "target_loads": (round(sum(target_bcm / factor for factor in factors), 1)
                             if factors or not missing_tub_factors else None),
            "excavator_available": excavator_available,
            "excavator_utilised": len(excavators_used_by_hour[index]),
            "first_load_events": [],
            "last_load_events": [],
        })
    excavators = _excavator_events(production, shift, hours)
    return {
        "date": shift_date.isoformat(),
        "shift": shift,
        "site": site,
        "hours": hours,
        "excavators": excavators,
        "missing_tub_factors": missing_tub_factors,
        "details": details,
        "summary": {
            "adts_at_site": len(asset_rows),
            "average_available": sum(row["available"] for row in hours) / 12,
            "adts_utilised": len(used_assets),
            "total_loads": sum(row["loads"] for row in hours),
        },
    }
