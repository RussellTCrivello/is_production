"""Application-owned, permission-independent PBM time calculations.

Database access is deliberately separate: callers must supply rows they are
already allowed to read. This module contains only deterministic interval
 arithmetic, so it can be tested without a Frappe site.
"""

from __future__ import annotations

from datetime import timedelta

from .adt_hourly_productivity import _get_datetime


def _unknown_segment(left=0, right=60):
    return [{
        "start_minute": left,
        "end_minute": right,
        "category": "unknown",
        "available": None,
        "unavailable": None,
        "unknown": True,
    }]


def get_adt_availability_segments(
    production_adts, assets, breakdowns, start, end, now, *,
    all_adts=None, include_excluded=False,
):
    """Calculate two exact, time-weighted 30-minute ADT availability blocks.

    Open and unresolved records are unknown rather than silently available.
    Overlapping records are unioned so an asset is never double-counted.
    """
    start = _get_datetime(start)
    end = _get_datetime(end)
    now = _get_datetime(now)

    production_adts = set(production_adts or ())
    all_adts = set(all_adts) if all_adts is not None else set(production_adts)
    if not production_adts or not production_adts.issubset(all_adts) or end <= start:
        return _unknown_segment()

    assets_by_name = {row["name"]: row for row in assets}
    aliases = {
        alias: row["name"]
        for row in assets
        for alias in (row.get("name"), row.get("asset_name"))
        if alias
    }
    if any(
        asset not in assets_by_name
        or assets_by_name[asset].get("asset_category") != "ADT"
        for asset in all_adts
    ):
        return _unknown_segment()

    events = {asset: [] for asset in all_adts}
    for row in breakdowns:
        if not include_excluded and row.get("exclude_from_au"):
            continue
        if int(row.get("docstatus") or 0) >= 2:
            continue
        if row.get("downtime_type") not in ("Breakdown", "Planned Maintenance"):
            continue
        asset = aliases.get(row.get("asset_name"))
        if asset not in all_adts or not row.get("breakdown_start_datetime"):
            continue
        try:
            event_start = _get_datetime(row["breakdown_start_datetime"])
            status = str(row.get("open_closed") or "").strip().lower()
            resolved = row.get("resolved_datetime")
            if status == "open":
                event_end = now
                uncertain = False
            elif status == "closed" and resolved:
                event_end = _get_datetime(resolved)
                uncertain = False
            elif resolved:
                event_end = _get_datetime(resolved)
                uncertain = True
            else:
                event_end = now
                uncertain = True
            event_end = min(event_end, now)
        except (TypeError, ValueError):
            continue
        if event_end <= event_start:
            continue
        events[asset].append({"start": event_start, "end": event_end, "uncertain": uncertain})

    segments = []
    fleet_total = len(all_adts)
    for half in range(2):
        block_start = start + timedelta(minutes=half * 30)
        block_end = min(block_start + timedelta(minutes=30), end)
        known_end = min(block_end, now)
        offset = half * 30
        block_offset_end = (block_end - start).total_seconds() / 60
        if block_start >= now or known_end <= block_start:
            segments.extend(_unknown_segment(offset, block_offset_end))
            continue

        boundaries = {block_start, known_end}
        for asset in all_adts:
            for event in events[asset]:
                if event["start"] < known_end and event["end"] > block_start:
                    boundaries.add(max(block_start, event["start"]))
                    boundaries.add(min(known_end, event["end"]))
        ordered = sorted(boundaries)
        for left, right in zip(ordered, ordered[1:]):
            if right <= left:
                continue
            unavailable_ids = set()
            unknown_ids = set()
            for asset in all_adts:
                active = [event for event in events[asset] if event["start"] <= left < event["end"]]
                if any(not event["uncertain"] for event in active):
                    unavailable_ids.add(asset)
                elif active:
                    unknown_ids.add(asset)
            available_count = fleet_total - len(unavailable_ids)
            if unknown_ids:
                category = "unknown"
                available_value = None
            else:
                shortfall = len(production_adts) - available_count
                category = "red" if shortfall >= 2 else "orange" if shortfall == 1 else "green"
                available_value = available_count
            segments.append({
                "start_minute": (left - start).total_seconds() / 60,
                "end_minute": (right - start).total_seconds() / 60,
                "category": category,
                "available": available_value,
                "unavailable": len(unavailable_ids),
                "unknown": bool(unknown_ids),
            })
        if known_end < block_end:
            segments.extend(_unknown_segment(
                (known_end - start).total_seconds() / 60,
                block_offset_end,
            ))
    return segments or _unknown_segment()
