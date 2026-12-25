"""Frappe persistence and whitelisted API for guided onboarding.

All state-changing methods are POST-only in ``api.py``.  This module keeps the
permission boundary explicit: lesson reads are filtered by active/role/admin
rules, and progress/preferences always use ``frappe.session.user``.
"""

from __future__ import annotations

import json
from typing import Any, Iterable

import frappe
from frappe import _
from frappe.utils import now

from .core import (
    normalize_internal_route,
    normalize_language,
    parse_step_keys,
    progress_summary,
    role_matches,
    validate_content_type,
    validate_progress_action,
    validate_target_selector,
)
from .default_content import DEFAULT_LESSONS


LESSON = "Onboarding Lesson"
LESSON_ROLE = "Onboarding Lesson Role"
LESSON_STEP = "Onboarding Lesson Step"
PROGRESS = "Onboarding Progress"
PREFERENCE = "Onboarding User Preference"
SETTINGS = "Onboarding Settings"
NATIVE_ONBOARDING = "Production Onboarding"
NATIVE_DOCTYPES = ("Module Onboarding", "Onboarding Permission")

DEFAULT_SETTINGS = {
    "enabled": 1,
    "first_time_enabled": 1,
    "contextual_help_enabled": 1,
    "defaults_initialized": 0,
}
DEFAULT_PREFERENCES = {
    "guidance_enabled": 1,
    "first_time_dismissed": 0,
    "contextual_help_enabled": 1,
}


def _require_user() -> str:
    user = getattr(frappe.session, "user", "Guest")
    if not user or user == "Guest":
        frappe.throw(_("You must be logged in to use onboarding."), frappe.PermissionError)
    return user


def _roles(user: str | None = None) -> list[str]:
    return list(frappe.get_roles(user or _require_user()))


def _native_onboarding_pending(user: str) -> bool:
    """Return whether the native Production onboarding can show this user a pending panel.

    Native Module Onboarding progress is site-wide.  The custom dashboard keeps its own
    per-user lesson progress, so the browser must not display both first-time introductions
    while the native panel is pending.  Missing native doctypes are normal on older sites;
    in that case the existing custom introduction remains available.
    """
    try:
        if not all(frappe.db.exists("DocType", doctype) for doctype in NATIVE_DOCTYPES):
            return False
        enabled = frappe.get_system_settings("enable_onboarding")
        if not enabled or str(enabled) == "0":
            return False
        if not frappe.db.exists("Module Onboarding", NATIVE_ONBOARDING):
            return False
        allowed_roles = set(frappe.get_all(
            "Onboarding Permission",
            filters={"parent": NATIVE_ONBOARDING, "parenttype": "Module Onboarding"},
            pluck="role",
        ))
        # Frappe adds System Manager implicitly to every Module Onboarding role list.
        allowed_roles.add("System Manager")
        if not allowed_roles.intersection(_roles(user)):
            return False
        onboarding = frappe.get_doc("Module Onboarding", NATIVE_ONBOARDING)
        # Mirror Desktop.get_onboarding_doc without persisting completion or enqueueing
        # its background task from this read-only custom dashboard endpoint.
        return not bool(onboarding.get("is_complete")) and not onboarding.required_steps_done()
    except (AttributeError, frappe.DoesNotExistError):
        # Optional native integration must never disable the existing custom dashboard.
        return False


def _is_manager(user: str | None = None) -> bool:
    user = user or _require_user()
    return user == "Administrator" or "System Manager" in _roles(user)


def _language(language: str | None = None) -> str:
    if language:
        return normalize_language(language)
    lang = getattr(frappe.local, "lang", None) or "en"
    return normalize_language(lang)


def _settings_doc(create: bool = False):
    if not frappe.db.exists("DocType", SETTINGS):
        return None
    try:
        return frappe.get_single(SETTINGS)
    except frappe.DoesNotExistError:
        if not create:
            return None
    doc = frappe.get_doc({"doctype": SETTINGS})
    doc.insert(ignore_permissions=True)
    return doc


def _settings() -> dict[str, Any]:
    doc = _settings_doc()
    result = dict(DEFAULT_SETTINGS)
    if doc:
        for key in result:
            result[key] = doc.get(key, result[key])
    return result


def _preference_doc(user: str, create: bool = False):
    if not frappe.db.exists("DocType", PREFERENCE):
        return None
    # get_all deliberately bypasses DocPerm; the user filter is the security
    # boundary and is always the current session user, never a request value.
    names = frappe.get_all(PREFERENCE, filters={"user": user}, pluck="name", limit_page_length=1)
    if names:
        return frappe.get_doc(PREFERENCE, names[0])
    if not create:
        return None
    doc = frappe.get_doc({"doctype": PREFERENCE, "user": user})
    doc.insert(ignore_permissions=True)
    return doc


def _preferences(user: str | None = None) -> dict[str, Any]:
    user = user or _require_user()
    result = dict(DEFAULT_PREFERENCES)
    doc = _preference_doc(user)
    if doc:
        for key in result:
            result[key] = doc.get(key, result[key])
    return result


def _lesson_doc(name: str):
    if not name or len(str(name)) > 255:
        frappe.throw(_("Invalid onboarding lesson."), frappe.DoesNotExistError)
    try:
        return frappe.get_doc(LESSON, name)
    except frappe.DoesNotExistError:
        frappe.throw(_("Onboarding lesson not found."), frappe.DoesNotExistError)


def _lesson_roles(doc) -> list[str]:
    return [row.role for row in doc.get("roles", []) if row.get("role")]


def _can_read_lesson(doc, user_roles: Iterable[str] | None = None) -> bool:
    if not doc.get("active"):
        return False
    if doc.get("admin_only") and not _is_manager():
        return False
    return role_matches(user_roles if user_roles is not None else _roles(), _lesson_roles(doc))


def _visible_lesson(name: str):
    doc = _lesson_doc(name)
    if not _can_read_lesson(doc):
        frappe.throw(_("You do not have access to this lesson."), frappe.PermissionError)
    return doc


def _step_data(row, language: str) -> dict[str, Any]:
    def text(prefix: str) -> str:
        return str(row.get(f"{prefix}_{language}") or row.get(f"{prefix}_en") or "")

    return {
        "key": row.name,
        "sequence": row.get("sequence") or 0,
        "title": text("title"),
        "body": text("body"),
        "target_selector": row.get("target_selector") or "",
        "action_label": text("action_label"),
        "action_route": row.get("action_route") or "",
        "example": text("example"),
    }


def _serialize_lesson(doc, language: str, include_steps: bool = True) -> dict[str, Any]:
    def text(prefix: str) -> str:
        return str(doc.get(f"{prefix}_{language}") or doc.get(f"{prefix}_en") or "")

    steps = sorted(doc.get("steps", []), key=lambda row: (row.get("sequence") or 0, row.name))
    result = {
        "name": doc.name,
        "title": text("title"),
        "content_type": doc.get("content_type") or "Lesson",
        "route": doc.get("route") or "",
        "context_doctype": doc.get("context_doctype") or "",
        "sequence": doc.get("sequence") or 0,
        "first_time": bool(doc.get("first_time")),
        "admin_only": bool(doc.get("admin_only")),
        "keywords": doc.get("keywords") or "",
        "roles": _lesson_roles(doc),
        "steps": [_step_data(row, language) for row in steps] if include_steps else [],
        "step_count": len(steps),
    }
    return result


def _all_lesson_names() -> list[str]:
    if not frappe.db.exists("DocType", LESSON):
        return []
    # get_all is used only to obtain names; every returned document then goes
    # through _can_read_lesson before any content is serialized.
    return list(frappe.get_all(LESSON, filters={"active": 1}, pluck="name", order_by="sequence asc, creation asc"))


def _visible_lessons(user_roles: Iterable[str] | None = None) -> list[Any]:
    user_roles = list(user_roles if user_roles is not None else _roles())
    result = []
    for name in _all_lesson_names():
        doc = _lesson_doc(name)
        if _can_read_lesson(doc, user_roles):
            result.append(doc)
    return result


def _progress_rows(user: str) -> list[Any]:
    if not frappe.db.exists("DocType", PROGRESS):
        return []
    return list(
        frappe.get_all(
            PROGRESS,
            filters={"user": user},
            fields=["name", "lesson", "status", "current_step", "completed_steps", "skipped_steps", "last_seen_at", "completed_at"],
            order_by="modified desc",
        )
    )


def _progress_for_lessons(user: str, lessons: list[Any]) -> dict[str, dict[str, Any]]:
    by_name = {doc.name: doc for doc in lessons}
    result = {}
    for row in _progress_rows(user):
        doc = by_name.get(row.lesson)
        if not doc:
            continue
        steps = sorted(doc.get("steps", []), key=lambda item: (item.get("sequence") or 0, item.name))
        summary = progress_summary(
            [{"name": step.name} for step in steps],
            row.get("completed_steps"),
            row.get("skipped_steps"),
            row.get("status") or "Not started",
        )
        summary.update(
            {
                "lesson": row.lesson,
                "current_step": row.get("current_step") or "",
                "last_seen_at": row.get("last_seen_at"),
                "completed_at": row.get("completed_at"),
            }
        )
        result[row.lesson] = summary
    return result


def _progress_payload(row, doc) -> dict[str, Any]:
    steps = sorted(doc.get("steps", []), key=lambda item: (item.get("sequence") or 0, item.name))
    summary = progress_summary(
        [{"name": step.name} for step in steps],
        row.get("completed_steps"),
        row.get("skipped_steps"),
        row.get("status") or "Not started",
    )
    summary.update({"lesson": doc.name, "current_step": row.get("current_step") or ""})
    return summary


def get_dashboard(language: str | None = None) -> dict[str, Any]:
    """Return role-visible learning paths and the current user's progress."""
    user = _require_user()
    language = _language(language)
    roles = _roles(user)
    lessons = _visible_lessons(roles)
    serialized = [_serialize_lesson(doc, language) for doc in lessons]
    progress = _progress_for_lessons(user, lessons)
    preferences = _preferences(user)
    settings = _settings()
    native_onboarding_pending = _native_onboarding_pending(user)
    for item in serialized:
        item["progress"] = progress.get(item["name"], progress_summary(item["steps"]))
    first_time = bool(
        settings.get("enabled")
        and settings.get("first_time_enabled")
        and preferences.get("guidance_enabled")
        and not preferences.get("first_time_dismissed")
        and any(
            item["first_time"]
            and item["name"] not in progress
            for item in serialized
        )
    )
    return {
        "user": {"name": user, "roles": roles, "language": language, "direction": "rtl" if language == "ar" else "ltr"},
        "settings": settings,
        "preferences": preferences,
        "can_manage": _is_manager(user),
        "lessons": serialized,
        "progress": progress,
        "first_time": first_time,
        "native_onboarding_pending": native_onboarding_pending,
    }


def get_lesson(name: str, language: str | None = None) -> dict[str, Any]:
    user = _require_user()
    language = _language(language)
    doc = _visible_lesson(name)
    result = _serialize_lesson(doc, language)
    rows = [row for row in _progress_rows(user) if row.lesson == doc.name]
    result["progress"] = _progress_payload(rows[0], doc) if rows else progress_summary(result["steps"])
    return result


def _search_text(doc) -> str:
    values = [doc.get("title_en"), doc.get("title_ar"), doc.get("keywords")]
    for row in doc.get("steps", []):
        for key in ("title_en", "title_ar", "body_en", "body_ar", "example_en", "example_ar"):
            values.append(row.get(key))
    return " ".join(str(value or "") for value in values).casefold()


def search_content(
    query: str, language: str | None = None, content_type: str | None = None
) -> list[dict[str, Any]]:
    """Search both languages without interpolating the query into SQL."""
    _require_user()
    query = str(query or "").strip()
    if not query or len(query) > 100:
        return []
    if content_type:
        try:
            validate_content_type(content_type)
        except ValueError as error:
            frappe.throw(str(error), frappe.ValidationError)
    language = _language(language)
    needle = query.casefold()
    result = []
    for doc in _visible_lessons():
        if content_type and doc.get("content_type") != content_type:
            continue
        if needle in _search_text(doc):
            result.append(_serialize_lesson(doc, language))
        if len(result) >= 50:
            break
    return result


def _context_route(route: str | None) -> str:
    if not route:
        return ""
    route = str(route).strip()
    try:
        if route.startswith(("desk/", "app/", "/desk/", "/app/")):
            return normalize_internal_route(route)
        # The JS client normally supplies a /desk/ route.  Accept a bare Frappe
        # route as a convenience for integrations, while retaining the same checks.
        return normalize_internal_route("/desk/" + route.lstrip("/"))
    except ValueError as error:
        frappe.throw(str(error), frappe.ValidationError)


def get_context_help(
    doctype: str | None = None, route: str | None = None, language: str | None = None
) -> list[dict[str, Any]]:
    """Return relevant, role-visible help for the current form or page."""
    user = _require_user()
    settings = _settings()
    preferences = _preferences(user)
    if not settings.get("enabled") or not preferences.get("contextual_help_enabled"):
        return []
    language = _language(language)
    doctype = str(doctype or "").strip()
    route = _context_route(route)
    matches = []
    for doc in _visible_lessons():
        lesson_route = normalize_internal_route(doc.get("route")) if doc.get("route") else ""
        route_match = bool(route and lesson_route and (route == lesson_route or route.startswith(lesson_route + "/")))
        doctype_match = bool(doctype and doc.get("context_doctype") == doctype)
        if route_match or doctype_match:
            item = _serialize_lesson(doc, language)
            item["match"] = "doctype" if doctype_match else "route"
            matches.append(item)
        if len(matches) >= 5:
            break
    if not matches and not doctype and not route:
        matches = [_serialize_lesson(doc, language) for doc in _visible_lessons()[:3]]
    return matches


def _get_progress_doc(user: str, lesson: str, for_update: bool = False):
    if not frappe.db.exists("DocType", PROGRESS):
        return None
    names = frappe.get_all(PROGRESS, filters={"user": user, "lesson": lesson}, pluck="name", limit_page_length=1)
    if not names:
        return None
    return frappe.get_doc(PROGRESS, names[0], for_update=for_update)


def _next_step(steps: list[Any], current_key: str, completed: set[str], skipped: set[str]) -> str:
    def is_outstanding(step):
        return step.name not in completed and step.name not in skipped

    for index, step in enumerate(steps):
        if step.name == current_key:
            # Continue in reading order, then wrap to an earlier unresolved
            # step. Otherwise completing the last step out of order can close
            # the walkthrough while an earlier step is still outstanding.
            for candidate in steps[index + 1 :] + steps[:index]:
                if is_outstanding(candidate):
                    return candidate.name
            return ""
    for step in steps:
        if is_outstanding(step):
            return step.name
    return ""


def record_progress(lesson: str, step_key: str, action: str) -> dict[str, Any]:
    """Apply one server-validated progress event for the current user."""
    user = _require_user()
    try:
        action = validate_progress_action(str(action or ""))
    except ValueError as error:
        frappe.throw(str(error), frappe.ValidationError)
    doc = _visible_lesson(lesson)
    steps = sorted(doc.get("steps", []), key=lambda row: (row.get("sequence") or 0, row.name))
    valid_keys = {row.name for row in steps}
    if action != "reset" and step_key not in valid_keys:
        frappe.throw(_("The selected step does not belong to this lesson."), frappe.ValidationError)
    row = _get_progress_doc(user, doc.name, for_update=True)
    if row is None:
        row = frappe.get_doc(
            {
                "doctype": PROGRESS,
                "user": user,
                "lesson": doc.name,
                "status": "Not started",
                "current_step": steps[0].name if steps else "",
                "completed_steps": "[]",
                "skipped_steps": "[]",
            }
        )
        row.insert(ignore_permissions=True)
    completed = set(parse_step_keys(row.get("completed_steps"))) & valid_keys
    skipped = set(parse_step_keys(row.get("skipped_steps"))) & valid_keys
    if action == "reset":
        completed.clear()
        skipped.clear()
        row.status = "Not started"
        row.current_step = steps[0].name if steps else ""
        row.completed_at = None
    else:
        if action == "complete":
            completed.add(step_key)
            skipped.discard(step_key)
        elif action == "skip":
            skipped.add(step_key)
            completed.discard(step_key)
        row.current_step = _next_step(steps, step_key, completed, skipped)
        if steps and completed == valid_keys:
            row.status = "Completed"
            row.completed_at = now()
        elif steps and skipped == valid_keys:
            row.status = "Skipped"
            row.completed_at = None
        elif steps and (completed | skipped) == valid_keys and completed:
            # Every step has been resolved, but some were deliberately skipped.
            # Do not leave the user stuck in an unfinishable In progress state.
            row.status = "Completed"
            row.completed_at = now()
        else:
            row.status = "In progress"
            row.completed_at = None
    row.completed_steps = json.dumps(sorted(completed), ensure_ascii=False)
    row.skipped_steps = json.dumps(sorted(skipped), ensure_ascii=False)
    row.last_seen_at = now()
    row.save(ignore_permissions=True)
    return _progress_payload(row, doc)


def skip_lesson(lesson: str) -> dict[str, Any]:
    """Mark a whole lesson skipped without marking its steps completed."""
    user = _require_user()
    doc = _visible_lesson(lesson)
    row = _get_progress_doc(user, doc.name, for_update=True)
    if row is None:
        row = frappe.get_doc(
            {
                "doctype": PROGRESS,
                "user": user,
                "lesson": doc.name,
                "status": "Not started",
                "current_step": "",
                "completed_steps": "[]",
                "skipped_steps": "[]",
            }
        )
        row.insert(ignore_permissions=True)
    steps = sorted(doc.get("steps", []), key=lambda row: (row.get("sequence") or 0, row.name))
    valid_keys = {row.name for row in steps}
    completed = set(parse_step_keys(row.get("completed_steps"))) & valid_keys
    # Preserve genuinely completed steps, but make the remaining steps explicitly
    # skipped so the progress indicator has no phantom outstanding work.
    row.completed_steps = json.dumps(sorted(completed), ensure_ascii=False)
    row.skipped_steps = json.dumps(sorted(valid_keys - completed), ensure_ascii=False)
    if valid_keys and completed == valid_keys:
        # Skipping an already-finished lesson must not downgrade it to Skipped.
        row.status = "Completed"
        row.completed_at = now()
    else:
        row.status = "Skipped"
        row.completed_at = None
    row.current_step = ""
    row.last_seen_at = now()
    row.save(ignore_permissions=True)
    return _progress_payload(row, doc)


def reset_progress(lesson: str | None = None) -> dict[str, Any]:
    """Reset own progress in place; no records are deleted."""
    user = _require_user()
    if lesson:
        doc = _visible_lesson(lesson)
        rows = [row for row in _progress_rows(user) if row.lesson == doc.name]
        lessons = [doc]
    else:
        rows = _progress_rows(user)
        lessons = _visible_lessons()
    reset_count = 0
    for row in rows:
        doc = next((item for item in lessons if item.name == row.lesson), None)
        if not doc:
            continue
        steps = sorted(doc.get("steps", []), key=lambda item: (item.get("sequence") or 0, item.name))
        full = frappe.get_doc(PROGRESS, row.name, for_update=True)
        full.status = "Not started"
        full.current_step = steps[0].name if steps else ""
        full.completed_steps = "[]"
        full.skipped_steps = "[]"
        full.completed_at = None
        full.last_seen_at = now()
        full.save(ignore_permissions=True)
        reset_count += 1
    return {"reset": reset_count, "progress": _progress_for_lessons(user, lessons)}


def _boolean(value: Any, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if value in (0, 1, "0", "1"):
        return int(value)
    frappe.throw(_("{0} must be true or false.").format(_(field)), frappe.ValidationError)


def update_preferences(
    guidance_enabled: Any = None,
    first_time_dismissed: Any = None,
    contextual_help_enabled: Any = None,
) -> dict[str, Any]:
    """Update only the current user's onboarding preferences."""
    user = _require_user()
    values = {
        "guidance_enabled": guidance_enabled,
        "first_time_dismissed": first_time_dismissed,
        "contextual_help_enabled": contextual_help_enabled,
    }
    doc = _preference_doc(user, create=True)
    for field, value in values.items():
        if value is not None:
            doc.set(field, _boolean(value, field))
    doc.save(ignore_permissions=True)
    return {key: doc.get(key, DEFAULT_PREFERENCES[key]) for key in DEFAULT_PREFERENCES}


def dismiss_first_time() -> dict[str, Any]:
    return update_preferences(first_time_dismissed=1)


def _ensure_role(role: str) -> None:
    """Ensure a role needed by starter content exists without replacing it."""
    if role == "All" or frappe.db.exists("Role", role):
        return
    # Production roles are also declared in hooks.fixtures.  Creating a missing
    # role here makes a clean install deterministic; existing roles are untouched.
    frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def ensure_default_content() -> dict[str, int]:
    """Initialize starter content once, preserving all later admin edits.

    The settings flag is the guard against recreating deliberately deleted
    lessons on every migrate.  Existing lesson names are never updated.
    """
    if not frappe.db.exists("DocType", SETTINGS) or not frappe.db.exists("DocType", LESSON):
        return {"created": 0, "skipped": 0}
    settings = _settings_doc(create=True)
    if settings.get("defaults_initialized"):
        return {"created": 0, "skipped": 0}
    created = 0
    skipped = 0
    for data in DEFAULT_LESSONS:
        name = data["name"]
        if frappe.db.exists(LESSON, name):
            skipped += 1
            continue
        values = {key: value for key, value in data.items() if key != "name"}
        # ``All`` makes a lesson general even when it is listed alongside
        # other roles.  Preserve that meaning instead of accidentally narrowing
        # the audience; an empty role table is the general-lesson representation.
        if any(row.get("role") == "All" for row in values.get("roles", [])):
            values["roles"] = []
        for role_row in values["roles"]:
            _ensure_role(role_row["role"])
        doc = frappe.get_doc({"doctype": LESSON, **values})
        doc.insert(ignore_permissions=True, set_name=name)
        created += 1
    settings.defaults_initialized = 1
    settings.save(ignore_permissions=True)
    return {"created": created, "skipped": skipped}
