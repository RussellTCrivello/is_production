"""Build the app-owned Frappe 16.68 Desk navigation fixtures.

The source of truth for record names is the shipped JSON in this repository.  This
script deliberately does not create DocTypes, Pages, Reports, roles, or workstation
routes.  It only writes Workspace, Sidebar, and Dock documents in Frappe's current
module/app layout.

Run from the repository root with Python (no Frappe site is needed):

    python3 tools/build_desk_navigation.py

The generated files are checked in so a normal ``bench migrate`` can import them.
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "is_production"
APP_NAME = "is_production"
MODIFIED = "2026-12-25 19:30:00.000000"
CREATED = "2026-12-25 19:30:00.000000"

MODULE_INFO = {
    "Production": {
        "folder": "production",
        "icon": "arrow-up-right",
        "sequence": 42,
    },
    "Geo Planning": {
        "folder": "geo_planning",
        "icon": "geo-globe-duotone",
        "sequence": 60,
    },
    "CAD Engineering": {
        "folder": "cad_engineering",
        "icon": "component",
        "sequence": 61,
    },
    "Master Data": {
        "folder": "master_data",
        "icon": "database",
        "sequence": 62,
    },
}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _without_modified(value: dict) -> dict:
    """Return fixture content without the import timestamp."""
    return {key: item for key, item in value.items() if key != "modified"}


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _next_modified(previous: str | None = None) -> str:
    """Return a timestamp that Frappe will consider newer than ``previous``.

    Frappe 16.68 skips an existing non-DocType fixture when its JSON
    ``modified`` value is not newer than the database value.  A fixed timestamp
    therefore makes later fixture edits silently disappear on ``bench migrate``.
    Use the current UTC time for a real content change, while ensuring it is
    strictly later than the old value even if the clock has not advanced.
    """
    current = datetime.now(timezone.utc).replace(tzinfo=None)
    if previous:
        old = _parse_timestamp(previous)
        if current <= old:
            current = old + timedelta(microseconds=1)
    return current.strftime("%Y-%m-%d %H:%M:%S.%f")


def write(path: Path, value) -> None:
    """Write a fixture without rewriting its timestamp when content is unchanged.

    Frappe's fixture importer uses ``modified`` as its change signal.  Advance
    that value only when the actual document content changes, and preserve it
    on an unchanged regeneration so the checked-in files are idempotent.
    """
    value = dict(value)
    if path.exists():
        previous = read(path)
        if _without_modified(previous) == _without_modified(value):
            value["modified"] = previous.get("modified", MODIFIED)
        else:
            value["modified"] = _next_modified(previous.get("modified"))
    else:
        # A newly authored fixture must also be importable over an existing
        # database record with the same name.
        value["modified"] = _next_modified()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def entry(kind: str, target: str, label: str | None = None):
    """Return (kind, target, label), reading labels from shipped records when omitted."""
    if label is not None:
        return kind, target, label
    if kind == "DocType" or kind == "Report":
        return kind, target, target
    if kind == "Page":
        path = APP / "production" / "page"
        # The caller supplies the module-specific page lookup through page_label.
        return kind, target, page_label(target)
    raise ValueError(f"A label is required for {kind} {target}")


def page_label(name: str) -> str:
    for module in MODULE_INFO.values():
        path = APP / module["folder"] / "page"
        for candidate in path.glob("*/*.json"):
            doc = read(candidate)
            if doc.get("doctype") == "Page" and doc.get("name") == name:
                return (doc.get("title") or name).strip()
    raise ValueError(f"Unknown shipped Page: {name}")


def dt(name: str):
    return entry("DocType", name)


def pg(name: str, label: str | None = None):
    return entry("Page", name, label)


def rp(name: str):
    return entry("Report", name)


def url(label: str, target: str):
    return entry("URL", target, label)


# Every shipped, non-child DocType, Page, and Report in the three modules without
# existing Workspaces is assigned exactly once.  The assertions in build_module
# make an omitted or accidentally duplicated record a build error.
GEO_SECTIONS = [
    {
        "title": "GIS & Projects",
        "description": "Projects, datasets, features, and the GIS workstation.",
        "entries": [
            dt("Geo Project"), dt("GIS Project"), dt("GIS Dataset"), dt("GIS Feature"),
            dt("Geo Feature"), dt("Geo Drillhole"), dt("Mining Work Area"),
            dt("Mining Work Area Cut Fill Run"), dt("Mining Workspace Polygon"), dt("Pit Outline Points"),
            pg("geo-planning-viewer"), pg("geology-viewer"), url("GIS Workstation", "/portal_gis"),
        ],
    },
    {
        "title": "Models & Layouts",
        "description": "Geological models, pit layouts, blocks, and material calculations.",
        "entries": [
            dt("Geo Calculated Points"), dt("Geo Calculation Batch"), dt("Geo Model Output"),
            dt("Geo Model Output Type"), dt("Geo Model Point"), dt("Geo Model Points"),
            dt("Geo Pit Layout"), dt("Geo Pit Layout Block"), dt("Geo Pit Layout Geology Result"),
            dt("Geo Pit Layout Geology Run"), dt("Geo Pit Layout Material Stack"), dt("Mining Block"),
            dt("Mining Block Generation Batch"), dt("Mining Block Material Calculation Batch"),
            dt("Mining Block Material Summary"), dt("Mining Block Material Value"),
            pg("geo-batch-contour-vi"), pg("geo-seam-3d-viewer"),
        ],
    },
    {
        "title": "Scheduling & Simulation",
        "description": "Mine schedules, scenarios, block selection, and simulation.",
        "entries": [
            dt("Mine Schedule Block"), dt("Mine Schedule Period"), dt("Mine Schedule Scenario"),
            dt("Mining Schedule Allocation"), dt("Mining Schedule Calendar Day"),
            dt("Mining Schedule Engine Run"), dt("Mining Schedule Fleet Resource"),
            dt("Mining Schedule Rule Set"), dt("Mining Schedule Scenario"),
            dt("Mining Schedule Selection"), dt("Mining Schedule Task"), dt("Mining Simulation Project"),
            pg("mine-schedule-worksp"), pg("mining-schedule-view"), pg("mining-schedule-gant"),
            pg("mining-schedule-simu"), pg("mining-block-selecto"),
            url("Mining Simulation", "/portal_mining_simulation"),
        ],
    },
    {
        "title": "Reports & Analysis",
        "description": "Geo model, material, schedule, and equipment reports.",
        "entries": [
            rp("Geo Model Points Viewer"), rp("Mining Block Material Report"),
            rp("Mining Schedule Scenario Comparison"), rp("Mining Simulation Equipment Plan"),
        ],
    },
    {
        "title": "Import & Processing",
        "description": "Batch imports, layout assignments, and GIS processing jobs.",
        "entries": [
            dt("Geo Import Batch"), dt("GIS Import Export Job"), dt("GIS Processing Job"),
            dt("Geo Layout Generation Batch"), dt("Geo Layout Geology Assignment Batch"),
        ],
    },
    {
        "title": "Setup & Reference",
        "description": "Lookup lists, GIS services, quality domains, and source settings.",
        "entries": [
            dt("Define Geo Feature Type"), dt("Drillhole Type"), dt("File Format"),
            dt("Geo Lithology Interval"), dt("Hole Satus"), dt("Interval Type"), dt("Material Type"),
            dt("GIS Map Service"), dt("GIS Plugin"), dt("GIS Plugin Settings"), dt("GIS Settings"),
            dt("Project Status Setup"), dt("Quality Domain"), dt("Quality Variable Code"),
            dt("Quality Variable Name"), dt("Quality Variable Unit"), dt("Source System Setup"),
            dt("Source Type Setup"),
        ],
    },
]

CAD_SECTIONS = [
    {
        "title": "Design & Models",
        "description": "CAD models, geometry, design standards, and publications.",
        "entries": [
            dt("CAD Model"), dt("CAD Layer"), dt("CAD Entity"), dt("CAD Block"), dt("CAD Surface"),
            dt("CAD Design Standard"), dt("CAD Design Revision"), dt("CAD Design Validation"),
            dt("CAD Design Publication"), dt("CAD Geology Model"), url("CAD Workstation", "/portal_cad"),
        ],
    },
    {
        "title": "Processing & Reconciliation",
        "description": "Imports, processing jobs, volumes, optimisation, and reconciliation.",
        "entries": [
            dt("CAD Import Export"), dt("CAD Processing Job"), dt("CAD Volume Calculation"),
            dt("CAD Pit Optimisation"), dt("CAD Survey Reconciliation"),
        ],
    },
    {
        "title": "Settings",
        "description": "CAD workstation and processing settings.",
        "entries": [dt("CAD Settings")],
    },
]

MASTER_SECTIONS = [
    {
        "title": "Organization",
        "description": "Companies, branches, employees, and customers.",
        "entries": [dt("Company"), dt("Branch"), dt("Employee"), dt("Customer")],
    },
    {
        "title": "Assets & Items",
        "description": "Assets, asset categories, and items.",
        "entries": [dt("Asset"), dt("Asset Category"), dt("Item")],
    },
    {
        "title": "Projects & Locations",
        "description": "Projects and their locations.",
        "entries": [dt("Project"), dt("Location")],
    },
]

MODULE_SECTIONS = {
    "Geo Planning": GEO_SECTIONS,
    "CAD Engineering": CAD_SECTIONS,
    "Master Data": MASTER_SECTIONS,
}


def shipped(module: str, kind: str) -> dict[str, dict]:
    folder = MODULE_INFO[module]["folder"]
    expected = {"DocType": "DocType", "Page": "Page", "Report": "Report"}[kind]
    result = {}
    for path in sorted((APP / folder / kind.lower() if kind != "DocType" else APP / folder / "doctype").glob("*/*.json")):
        doc = read(path)
        if doc.get("doctype") != expected:
            continue
        if kind == "DocType" and doc.get("istable"):
            continue
        name = doc.get("name")
        if name:
            result[name] = doc
    return result


def report_is_query(doc: dict) -> int:
    return int(doc.get("report_type") == "Query Report")


def workspace_link(item, records: dict[str, dict]) -> dict:
    kind, target, label = item
    row = {
        "hidden": 0,
        "is_query_report": report_is_query(records[kind].get(target, {})) if kind == "Report" else 0,
        "label": label,
        "link_count": 0,
        "link_type": kind,
        "link_to": target,
        "onboard": 0,
        "type": "Link",
    }
    return row


def workspace_shortcut(item, records: dict[str, dict]) -> dict:
    kind, target, label = item
    if kind == "URL":
        return {"color": "Blue", "doc_view": "", "label": label, "type": "URL", "url": target}
    return {
        "color": "Grey",
        "doc_view": "",
        "label": label,
        "link_to": target,
        "type": kind,
    }


def sidebar_item(item, records: dict[str, dict], *, child: bool = True, home_icon: str | None = None) -> dict:
    kind, target, label = item
    if kind == "URL":
        row = {
            "added": 0,
            "child": int(child),
            "collapsible": 0,
            "hidden": 0,
            "icon": "external-link",
            "indent": 0,
            "is_default_module": 0,
            "item_type": "URL",
            "keep_closed": 0,
            "label": label,
            "link_type": "URL",
            "open_in_new_tab": 1,
            "show_arrow": 0,
            "type": "Link",
            "url": target,
        }
        return row
    row = {
        "added": 0,
        "child": int(child),
        "collapsible": 0,
        "hidden": 0,
        "icon": home_icon or {"DocType": "file-text", "Page": "panel-top", "Report": "table", "Workspace": "wallpaper"}[kind],
        "indent": 0,
        "is_default_module": 0,
        "item_type": kind,
        "keep_closed": 0,
        "label": label,
        "link_doctype": kind,
        "link_to": target,
        "link_type": kind,
        "open_in_new_tab": 0,
        "show_arrow": 0,
        "type": "Link",
    }
    return row


def section_item(title: str) -> dict:
    return {
        "added": 0,
        "child": 0,
        "collapsible": 1,
        "hidden": 0,
        "indent": 1,
        "is_default_module": 0,
        "item_type": "Section",
        "keep_closed": 0,
        "label": title,
        "open_in_new_tab": 0,
        "show_arrow": 0,
        "type": "Section Break",
    }


def make_sidebar(module: str, sections: list[dict], records: dict[str, dict]) -> dict:
    info = MODULE_INFO[module]
    items = [sidebar_item(("Workspace", module, "Home"), records, child=False, home_icon=info["icon"])]
    for section in sections:
        items.append(section_item(section["title"]))
        items.extend(sidebar_item(item, records) for item in section["entries"])
    return {
        "app": APP_NAME,
        "creation": CREATED,
        "docstatus": 0,
        "doctype": "Sidebar",
        "header_icon": info["icon"],
        "idx": 0,
        "items": items,
        "modified": MODIFIED,
        "modified_by": "Administrator",
        "module": module,
        "name": module,
        "owner": "Administrator",
        "standard": 1,
        "title": module,
    }


def make_workspace(module: str, sections: list[dict], records: dict[str, dict]) -> dict:
    info = MODULE_INFO[module]
    prefix = info["folder"][:3]
    blocks = []
    shortcuts = []
    links = []
    counter = 0

    def add_block(kind: str, data: dict) -> None:
        nonlocal counter
        counter += 1
        blocks.append({"id": f"{prefix}{counter:03d}", "type": kind, "data": data})

    for section in sections:
        add_block("header", {"text": f'<span class="h2"><b>{html.escape(section["title"])}</b></span>', "col": 12})
        add_block("paragraph", {"text": f'<span class="text-muted">{html.escape(section["description"])}</span>', "col": 12})
        section_shortcuts = [item for item in section["entries"] if item[0] in {"Page", "URL"}]
        section_cards = [item for item in section["entries"] if item[0] in {"DocType", "Report"}]
        widgets = []
        for item in section_shortcuts:
            shortcut = workspace_shortcut(item, records)
            shortcuts.append(shortcut)
            widgets.append(("shortcut", {"shortcut_name": item[2], "col": 4}))
        chunks = [section_cards[i : i + 6] for i in range(0, len(section_cards), 6)]
        for index, chunk in enumerate(chunks, start=1):
            card_name = section["title"] if len(chunks) == 1 else f'{section["title"]} {index}'
            links.append({
                "hidden": 0,
                "is_query_report": 0,
                "label": card_name,
                "link_count": len(chunk),
                "link_type": chunk[0][0],
                "onboard": 0,
                "type": "Card Break",
            })
            links.extend(workspace_link(item, records) for item in chunk)
            widgets.append(("card", {"card_name": card_name, "col": 4}))
        for index, (kind, data) in enumerate(widgets):
            add_block(kind, data)
            if (index + 1) % 3 == 0 and index + 1 < len(widgets):
                add_block("spacer", {"col": 12})

    return {
        "charts": [],
        "content": json.dumps(blocks, ensure_ascii=False),
        "creation": CREATED,
        "custom_blocks": [],
        "docstatus": 0,
        "doctype": "Workspace",
        "for_user": "",
        "hide_custom": 1,
        "icon": info["icon"],
        "idx": 0,
        "indicator_color": "green",
        "is_hidden": 0,
        "label": module,
        "links": links,
        "modified": MODIFIED,
        "modified_by": "Administrator",
        "module": module,
        "name": module,
        "number_cards": [],
        "owner": "Administrator",
        "parent_page": "",
        "public": 1,
        "quick_lists": [],
        "roles": [],
        "sequence_id": info["sequence"],
        "shortcuts": shortcuts,
        "standard": 1,
        "title": module,
        "type": "Workspace",
    }


def convert_production_sidebar() -> None:
    path = APP / "production" / "sidebar" / "production" / "production.json"
    doc = read(path)
    converted = []
    for old in doc["items"]:
        row = dict(old)
        if old.get("type") == "Section Break":
            row["item_type"] = "Section"
            row["type"] = "Section Break"
            for field in ("link_doctype", "link_type", "link_to", "url"):
                row.pop(field, None)
        else:
            kind = old.get("link_type") or ("URL" if old.get("url") else "DocType")
            row["item_type"] = kind
            row["type"] = "Link"
            row["link_type"] = kind
            if kind == "URL":
                row.pop("link_doctype", None)
                row.pop("link_to", None)
            else:
                row["link_doctype"] = kind
                row.pop("url", None)
        converted.append(row)
    doc["items"] = converted
    write(path, doc)


def repair_production_workspace() -> None:
    path = APP / "production" / "workspace" / "production" / "production.json"
    doc = read(path)
    blocks = json.loads(doc["content"])
    # Keep the native onboarding block, page card, and page shortcut.  Move the
    # shortcut out of Diesel and put it beside its card in Settings & Retired.
    blocks = [block for block in blocks if block.get("id") != "sc47"]
    blocks = [block for block in blocks if block.get("id") != "sp48"]
    card_index = next(i for i, block in enumerate(blocks) if block.get("id") == "cd47")
    onboarding_block = next(block for block in json.loads(read(path)["content"]) if block.get("id") == "sc47")
    blocks[card_index:card_index] = [
        {"id": "sp48", "type": "spacer", "data": {"col": 12}},
        onboarding_block,
    ]
    doc["content"] = json.dumps(blocks, ensure_ascii=False)
    write(path, doc)


def build_module(module: str) -> None:
    folder = MODULE_INFO[module]["folder"]
    sections = MODULE_SECTIONS[module]
    records = {kind: shipped(module, kind) for kind in ("DocType", "Page", "Report")}
    expected = {
        kind: set(records[kind])
        for kind in records
    }
    assigned = {kind: set() for kind in records}
    for section in sections:
        for kind, target, _label in section["entries"]:
            if kind in assigned:
                if target in assigned[kind]:
                    raise ValueError(f"Duplicate {kind} entry in {module}: {target}")
                assigned[kind].add(target)
    for kind in records:
        if assigned[kind] != expected[kind]:
            raise ValueError(
                f"{module} {kind} inventory mismatch; missing={sorted(expected[kind] - assigned[kind])}, "
                f"extra={sorted(assigned[kind] - expected[kind])}"
            )
    workspace = make_workspace(module, sections, records)
    sidebar = make_sidebar(module, sections, records)
    write(APP / folder / "workspace" / folder / f"{folder}.json", workspace)
    write(APP / folder / "sidebar" / folder / f"{folder}.json", sidebar)
    (APP / folder / "workspace" / "__init__.py").touch()
    (APP / folder / "sidebar" / "__init__.py").touch()


def normalize_legacy_icons() -> None:
    """Replace icon IDs that are absent from Frappe 16.68's Lucide sprites."""
    renames = {"home": "house", "table_2": "table-2"}
    paths = list(APP.glob("*/sidebar/*/*.json")) + list(APP.glob("*/workspace/*/*.json"))
    for path in paths:
        doc = read(path)
        changed = False
        if doc.get("icon") in renames:
            doc["icon"] = renames[doc["icon"]]
            changed = True
        if doc.get("header_icon") in renames:
            doc["header_icon"] = renames[doc["header_icon"]]
            changed = True
        for row in doc.get("items", []):
            if row.get("icon") in renames:
                row["icon"] = renames[row["icon"]]
                changed = True
        if changed:
            write(path, doc)


def build_dock() -> None:
    items = []
    for module in MODULE_INFO:
        items.append({
            "added": 0,
            "hidden": 0,
            "icon": MODULE_INFO[module]["icon"],
            "link_to": module,
            "link_type": "Sidebar",
            "title": module,
        })
    for workspace, icon in (("Mining Planning", "pickaxe"), ("Survey Data", "scale-3d")):
        items.append({
            "added": 0,
            "hidden": 0,
            "icon": icon,
            "link_to": workspace,
            "link_type": "Workspace",
            "title": workspace,
        })
    doc = {
        "app": APP_NAME,
        "creation": CREATED,
        "docstatus": 0,
        "doctype": "Dock",
        "idx": 0,
        "items": items,
        "modified": MODIFIED,
        "modified_by": "Administrator",
        "name": APP_NAME,
        "owner": "Administrator",
        "standard": 1,
        "user": "",
    }
    write(APP / "dock" / APP_NAME / f"{APP_NAME}.json", doc)


def main() -> None:
    convert_production_sidebar()
    repair_production_workspace()
    for module in MODULE_SECTIONS:
        build_module(module)
    build_dock()
    normalize_legacy_icons()
    print("Built Frappe 16.68 Workspace, Sidebar, and Dock fixtures for", ", ".join(MODULE_INFO))


if __name__ == "__main__":
    main()
