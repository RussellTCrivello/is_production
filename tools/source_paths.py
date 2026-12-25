"""Source-path filtering shared by the translation extractor and its tests."""

from __future__ import annotations

from pathlib import Path


IGNORED_DIRECTORY_NAMES = frozenset({"dist", "node_modules", "build"})


def directory_filter(dirpath, app_root):
    """Return whether *dirpath* is inside the extractable application tree.

    Hidden and underscore-prefixed directories follow Frappe's source-only
    extraction convention. Generated bundles and installed dependencies are
    excluded even when they exist only as ignored local build artifacts.
    """

    path = Path(dirpath)
    root = Path(app_root)
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = path
    return not any(
        part in IGNORED_DIRECTORY_NAMES or part.startswith((".", "_"))
        for part in relative.parts
    )
