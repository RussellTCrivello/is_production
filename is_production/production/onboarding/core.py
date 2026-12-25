"""Pure rules shared by the onboarding API and its tests.

This module deliberately has no Frappe import.  Content is plain text, routes
are internal Desk routes, and progress is derived on the server from valid step
keys belonging to the requested lesson.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable, Mapping
from urllib.parse import unquote


CONTENT_TYPES = ("Lesson", "Guide", "FAQ", "Troubleshooting")
PROGRESS_ACTIONS = {"start", "complete", "skip", "reset"}
PROGRESS_STATUSES = {"Not started", "In progress", "Completed", "Skipped"}
_MAX_ROUTE_LENGTH = 500
_MAX_SELECTOR_LENGTH = 200
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def normalize_language(value: str | None) -> str:
    """Return the catalog language supported by the onboarding content."""
    value = (value or "en").replace("_", "-").strip().lower()
    return "ar" if value == "ar" or value.startswith("ar-") else "en"


def localized_text(
    record: Mapping[str, Any], field_prefix: str, language: str | None
) -> str:
    """Read a bilingual field with an explicit English fallback.

    A missing translation must not result in an empty instructional screen.
    Administrators are still required to supply both languages when saving a
    new lesson through the DocType validation.
    """
    language = normalize_language(language)
    value = record.get(f"{field_prefix}_{language}") or record.get(f"{field_prefix}_en") or ""
    return str(value)


def normalize_internal_route(value: str | None) -> str:
    """Validate and canonicalize a route accepted by Frappe's Desk router.

    External URLs, protocol-relative URLs, path traversal, and control
    characters are rejected.  Query strings are retained because Frappe uses
    them for record filters, but they cannot change the destination origin.
    """
    route = str(value or "").strip()
    if not route:
        return ""
    if len(route) > _MAX_ROUTE_LENGTH or _CONTROL_CHARACTERS.search(route):
        raise ValueError("Invalid onboarding route")
    if "\\" in route or route.startswith("//"):
        raise ValueError("Onboarding routes must be internal Desk routes")
    # urlsplit is intentionally not used here: a malformed scheme such as
    # javascript: must not be interpreted differently by a browser/router.
    scheme_separator = route.find(":")
    path_end = len(route)
    for delimiter in ("?", "#"):
        position = route.find(delimiter)
        if position >= 0:
            path_end = min(path_end, position)
    if scheme_separator >= 0 and scheme_separator < path_end:
        raise ValueError("Onboarding routes cannot contain a URL scheme")
    path = route.split("?", 1)[0].split("#", 1)[0]
    try:
        decoded_path = unquote(path, errors="strict")
    except (UnicodeDecodeError, ValueError) as error:
        raise ValueError("Invalid encoded onboarding route") from error
    # Validate the form a router may actually consume, not just the raw string.
    # Encoded delimiters are rejected rather than allowed to change the route's
    # meaning after validation.
    if (
        _CONTROL_CHARACTERS.search(decoded_path)
        or "\\" in decoded_path
        or any(marker in decoded_path for marker in (":", "?", "#"))
    ):
        raise ValueError("Onboarding routes cannot contain encoded delimiters")
    normalized = decoded_path.lstrip("/")
    if not normalized.startswith(("desk/", "app/")):
        raise ValueError("Onboarding routes must start with /desk/ or /app/")
    segments = normalized.split("/")
    if any(segment in {"", ".", ".."} for segment in segments):
        raise ValueError("Onboarding route contains an invalid path segment")
    return "/" + normalized + route[path_end:]


def validate_target_selector(value: str | None) -> str:
    """Validate a CSS selector used only for highlighting an existing element.

    Selectors are never inserted as HTML.  The browser catches invalid CSS;
    the server rejects markup and control characters before content is saved.
    """
    selector = str(value or "").strip()
    if not selector:
        return ""
    if (
        len(selector) > _MAX_SELECTOR_LENGTH
        or _CONTROL_CHARACTERS.search(selector)
        or "<" in selector
        or ">" in selector
    ):
        raise ValueError("Invalid onboarding target selector")
    return selector


def role_matches(user_roles: Iterable[str], lesson_roles: Iterable[str]) -> bool:
    """Return whether a lesson is visible to a user's assigned roles.

    An empty role list means a general lesson.  ``All`` is Frappe's explicit
    all-users role.  Administrator receives every role from Frappe, so the same
    rule also handles administrator-only content without a special bypass.
    """
    user_roles = {str(role) for role in user_roles if role}
    lesson_roles = {str(role) for role in lesson_roles if role}
    if not lesson_roles or "All" in lesson_roles:
        return True
    return bool(user_roles & lesson_roles)


def parse_step_keys(value: Any) -> list[str]:
    """Parse the JSON array stored in a progress document defensively."""
    if not value:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return []
    if not isinstance(value, list):
        return []
    # Preserve order while removing duplicates and non-string values.
    result = []
    seen = set()
    for item in value:
        if isinstance(item, str) and item and item not in seen:
            result.append(item)
            seen.add(item)
    return result


def progress_summary(
    steps: Iterable[Mapping[str, Any]],
    completed_steps: Any = None,
    skipped_steps: Any = None,
    status: str = "Not started",
) -> dict[str, Any]:
    """Calculate progress using only step keys that still belong to a lesson."""
    steps = list(steps)
    valid_keys = {str(step.get("name") or step.get("key")) for step in steps}
    valid_keys.discard("None")
    completed = [key for key in parse_step_keys(completed_steps) if key in valid_keys]
    skipped = [key for key in parse_step_keys(skipped_steps) if key in valid_keys]
    completed_set = set(completed)
    skipped_set = set(skipped) - completed_set
    total = len(valid_keys)
    completed_count = len(completed_set)
    skipped_count = len(skipped_set)
    outstanding = max(total - completed_count - skipped_count, 0)
    percentage = round((completed_count / total) * 100) if total else 100
    if status not in PROGRESS_STATUSES:
        status = "Not started"
    resolved_count = completed_count + skipped_count
    if total and completed_count == total and status != "Skipped":
        status = "Completed"
    elif total and resolved_count == total and completed_count and status != "Skipped":
        # A walkthrough is finished when every step was either completed or
        # deliberately skipped.  Skipped steps remain visible and do not count
        # as completed steps in the percentage.
        status = "Completed"
    elif total and skipped_count == total and not completed_count:
        status = "Skipped"
    elif status == "Completed" and completed_count != total:
        status = "In progress" if completed_count or skipped_count else "Not started"
    elif status == "Not started" and (completed_count or skipped_count):
        status = "In progress"
    return {
        "status": status,
        "total_steps": total,
        "completed_steps": completed_count,
        "skipped_steps": skipped_count,
        "outstanding_steps": outstanding,
        "percentage": percentage,
        "completed_keys": completed,
        "skipped_keys": sorted(skipped_set),
    }


def validate_content_type(value: str) -> str:
    if value not in CONTENT_TYPES:
        raise ValueError("Unsupported onboarding content type")
    return value


def validate_progress_action(value: str) -> str:
    if value not in PROGRESS_ACTIONS:
        raise ValueError("Unsupported onboarding progress action")
    return value
