"""Regression tests for the app-owned Frappe 16.68 Desk navigation fixtures."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.build_desk_navigation import write


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "is_production"
MODULES = {
    "Production": "production",
    "Geo Planning": "geo_planning",
    "CAD Engineering": "cad_engineering",
    "Master Data": "master_data",
}
PORTAL_URLS = {"/portal_cad", "/portal_gis", "/portal_mining_simulation"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def shipped(module, kind):
    folder = MODULES[module]
    directory = APP / folder / ("doctype" if kind == "DocType" else kind.lower())
    expected_doctype = kind
    result = {}
    for path in directory.glob("*/*.json"):
        doc = load(path)
        if doc.get("doctype") != expected_doctype:
            continue
        if kind == "DocType" and doc.get("istable"):
            continue
        if doc.get("name"):
            result[doc["name"]] = doc
    return result


def workspace_paths():
    return sorted(APP.glob("*/workspace/*/*.json"))


def workspaces():
    return {load(path)["name"]: load(path) for path in workspace_paths()}


def sidebars():
    return {
        load(path)["name"]: load(path)
        for path in APP.glob("*/sidebar/*/*.json")
    }


class TestDeskNavigation(unittest.TestCase):
    def test_modules_and_app_dock(self):
        self.assertEqual(
            (APP / "modules.txt").read_text(encoding="utf-8").splitlines(),
            list(MODULES),
        )
        dock = load(APP / "dock" / "is_production" / "is_production.json")
        self.assertEqual(dock["doctype"], "Dock")
        self.assertEqual(dock["app"], "is_production")
        self.assertEqual(dock["name"], "is_production")
        self.assertEqual(dock["standard"], 1)
        self.assertEqual(dock["user"], "")
        self.assertEqual(
            [(row["link_type"], row["link_to"]) for row in dock["items"]],
            [
                ("Sidebar", "Production"),
                ("Sidebar", "Geo Planning"),
                ("Sidebar", "CAD Engineering"),
                ("Sidebar", "Master Data"),
                ("Workspace", "Mining Planning"),
                ("Workspace", "Survey Data"),
            ],
        )
        # A standard app Dock is the base layer; Frappe's shipped Dock fixture
        # uses added=0 for these full base rows as well.
        self.assertTrue(all(row["added"] == 0 for row in dock["items"]))
        self.assertTrue(all(row["icon"] and row["title"] for row in dock["items"]))
        self.assertTrue({row["link_type"] for row in dock["items"]} <= {"Sidebar", "Workspace", "URL"})

    def test_module_sidebars_use_current_item_type_columns(self):
        available = {
            kind: {
                module: shipped(module, kind)
                for module in MODULES
            }
            for kind in ("DocType", "Page", "Report")
        }
        available["Workspace"] = workspaces()
        for module, sidebar in sidebars().items():
            if module not in MODULES:
                continue
            self.assertEqual(sidebar["module"], module)
            self.assertEqual(sidebar["title"], module)
            self.assertEqual(sidebar["standard"], 1)
            for row in sidebar["items"]:
                with self.subTest(sidebar=module, item=row.get("label")):
                    self.assertTrue(row.get("item_type"), row)
                    if row["item_type"] == "Section":
                        self.assertEqual(row["type"], "Section Break")
                        self.assertIsNone(row.get("link_type"))
                        self.assertNotIn("link_to", row)
                        self.assertNotIn("link_doctype", row)
                        continue
                    self.assertEqual(row["type"], "Link")
                    self.assertEqual(row["link_type"], row["item_type"])
                    if row["item_type"] == "URL":
                        self.assertTrue(row.get("url"))
                        self.assertNotIn("link_to", row)
                        self.assertNotIn("link_doctype", row)
                        continue
                    self.assertEqual(row.get("link_doctype"), row["item_type"])
                    self.assertIn(row["item_type"], available)
                    if row["item_type"] == "Workspace":
                        targets = set(available["Workspace"])
                    else:
                        targets = set().union(*(set(available[row["item_type"]][m]) for m in MODULES))
                    # The legacy Production sidebar also names the separate
                    # Engineering app's ADT Page; that external route is preserved.
                    if module == "Production" and row["item_type"] == "Page":
                        targets |= {"adt-hourly-productivity"}
                    self.assertIn(row["link_to"], targets)

    def test_new_module_sidebars_cover_every_shipped_desk_entity_once(self):
        for module in ("Geo Planning", "CAD Engineering", "Master Data"):
            sidebar = sidebars()[module]
            for kind in ("DocType", "Page", "Report"):
                expected = set(shipped(module, kind))
                actual = [row["link_to"] for row in sidebar["items"] if row.get("item_type") == kind]
                with self.subTest(module=module, kind=kind):
                    self.assertEqual(len(actual), len(set(actual)))
                    self.assertEqual(set(actual), expected)

    def test_workspace_widgets_and_links_are_consistent(self):
        for name, workspace in workspaces().items():
            with self.subTest(workspace=name):
                blocks = json.loads(workspace["content"])
                self.assertIsInstance(blocks, list)
                self.assertEqual(len({block["id"] for block in blocks}), len(blocks))
                shortcut_labels = {row["label"] for row in workspace["shortcuts"]}
                card_labels = {row["label"] for row in workspace["links"] if row["type"] == "Card Break"}
                self.assertEqual(
                    {block["data"]["shortcut_name"] for block in blocks if block["type"] == "shortcut"},
                    shortcut_labels,
                )
                self.assertEqual(
                    {block["data"]["card_name"] for block in blocks if block["type"] == "card"},
                    card_labels,
                )
                current_card = None
                card_counts = {}
                for row in workspace["links"]:
                    if row["type"] == "Card Break":
                        current_card = row["label"]
                        card_counts[current_card] = 0
                    else:
                        self.assertIsNotNone(current_card)
                        card_counts[current_card] += 1
                        self.assertIn(row["link_type"], {"DocType", "Page", "Report"})
                        self.assertTrue(row.get("link_to"))
                for row in workspace["links"]:
                    if row["type"] == "Card Break":
                        self.assertEqual(row["link_count"], card_counts[row["label"]])
                for row in workspace["shortcuts"]:
                    if row["type"] == "URL":
                        self.assertTrue(row.get("url"))
                        self.assertNotIn("link_to", row)
                    else:
                        self.assertIn(row["type"], {"DocType", "Page", "Report"})
                        self.assertTrue(row.get("link_to"))

    def test_existing_portal_routes_are_url_destinations_not_invented_pages(self):
        found = set()
        for workspace in workspaces().values():
            for row in workspace["shortcuts"]:
                if row["type"] == "URL":
                    found.add(row["url"])
        self.assertTrue(PORTAL_URLS <= found)
        for sidebar in sidebars().values():
            for row in sidebar["items"]:
                if (row.get("url") or "").startswith("/portal_"):
                    self.assertEqual(row["item_type"], "URL")
                    self.assertNotIn("link_to", row)

    def test_production_onboarding_and_roles_are_preserved(self):
        production = workspaces()["Production"]
        self.assertEqual(production["module_onboarding"], "Production Onboarding")
        self.assertEqual(
            {row["role"] for row in production["roles"]},
            {"System Manager", "Production User", "Production Manager", "Control Clerk"},
        )
        self.assertTrue(any(row.get("link_to") == "onboarding" and row.get("link_type") == "Page" for row in production["links"]))
        self.assertTrue(any(row.get("link_to") == "onboarding" and row.get("type") == "Page" for row in production["shortcuts"]))
        blocks = json.loads(production["content"])
        self.assertTrue(any(
            block["type"] == "onboarding"
            and block["data"].get("onboarding_name") == "Production Onboarding"
            for block in blocks
        ))

    def test_machine_review_catalog_is_not_a_direct_locale_po(self):
        self.assertFalse((APP / "locale" / "ar-machine-draft.po").exists())
        self.assertTrue((APP / "locale" / "review" / "ar-machine-draft.po").exists())
        self.assertTrue((APP / "locale" / "main.pot").exists())


class TestFixtureTimestamp(unittest.TestCase):
    def test_write_advances_for_content_changes_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dock.json"
            original = {
                "doctype": "Dock",
                "name": "example",
                "modified": "2020-01-01 00:00:00.000000",
                "items": [],
            }
            write(path, original)
            first = load(path)
            write(path, original)
            self.assertEqual(load(path), first)

            changed = dict(original, items=[{"added": 0}])
            write(path, changed)
            second = load(path)
            self.assertGreater(second["modified"], first["modified"])
            write(path, changed)
            self.assertEqual(load(path), second)


if __name__ == "__main__":
    unittest.main()
