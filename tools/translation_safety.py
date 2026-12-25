"""Conservative formatting checks for gettext translations.

The checks in this module are deliberately structural, not a claim that a
translation is linguistically correct.  A translator may reorder ordinary
words, but formatting tokens, HTML, and entities must survive unchanged.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List


# Order matters: a JavaScript placeholder starts with '$' and contains a
# brace placeholder; consuming the complete token first prevents the inner
# brace from being checked twice.  The printf expression intentionally does
# not consume a percent sign followed by a space, since UI strings commonly
# contain literal values such as "% Hours".
_TOKEN_RE = re.compile(
    r"(?P<html_comment><!--[\s\S]*?-->)"
    r"|(?P<html_tag></?[A-Za-z][^>]*>)"
    r"|(?P<html_entity>&(?:[A-Za-z][A-Za-z0-9]+|#[0-9]+|#[xX][0-9A-Fa-f]+);)"
    r"|(?P<js_placeholder>\$\{[^{}]*\})"
    r"|(?P<brace_placeholder>\{[^{}]*\})"
    r"|(?P<mapping_printf>%\([^)]*\)[a-zA-Z])"
    r"|(?P<printf>%(?:\d+\$)?[-+0]?\d*(?:\.\d+)?[a-zA-Z])"
    r"|(?P<percent>%%|%)"
)

_TOKEN_GROUPS = {
    "js_placeholder": "placeholders",
    "brace_placeholder": "placeholders",
    "mapping_printf": "printf",
    "printf": "printf",
    "percent": "percent",
    "html_tag": "html_tags",
    "html_comment": "html_comments",
    "html_entity": "entities",
}


def formatting_tokens(value: str) -> Dict[str, List[str]]:
    """Return formatting tokens in their original order.

    The returned groups are ``placeholders``, ``printf``, ``percent``,
    ``html_tags``, ``html_comments``, and ``entities``.  Keeping HTML tags in
    order lets the validator reject accidentally reopened or crossed tags as
    well as missing tags.  Other token groups are compared as multisets so
    grammatical reordering of placeholders remains possible.
    """

    result: Dict[str, List[str]] = {
        "placeholders": [],
        "printf": [],
        "percent": [],
        "html_tags": [],
        "html_comments": [],
        "entities": [],
    }
    if not isinstance(value, str):
        return result
    for match in _TOKEN_RE.finditer(value):
        group = _TOKEN_GROUPS[match.lastgroup]  # type: ignore[index]
        result[group].append(match.group(0))
    return result


def protected_tokens(value: str):
    """Return the legacy ``(placeholders, html_tags)`` view.

    This small compatibility helper is kept for callers of the original draft
    builder.  New code should use :func:`translation_issues`, which also checks
    entities, JavaScript placeholders, printf tokens, and literal percent signs.
    """

    tokens = formatting_tokens(value)
    # The original helper treated %% as a placeholder but did not treat a
    # literal single percent sign as one. Retain that behavior for callers;
    # translation_issues below performs the stricter percent-sign comparison.
    placeholders = tokens["placeholders"] + tokens["printf"] + [
        token for token in tokens["percent"] if token == "%%"
    ]
    tags = tokens["html_tags"]
    return sorted(placeholders), sorted(tags)


def _counter_description(values) -> str:
    return ", ".join(f"{token}×{count}" for token, count in sorted(Counter(values).items())) or "none"


def translation_issues(source: str, target: str) -> List[str]:
    """Describe formatting damage in *target*, without judging its language.

    Empty translations are handled by the catalog auditor, which can report
    them separately from a formatting mismatch.  This function returns an
    empty list for an identical, fully protected source and target.
    """

    if not isinstance(source, str) or not isinstance(target, str):
        return ["source and translation must be strings"]
    source_tokens = formatting_tokens(source)
    target_tokens = formatting_tokens(target)
    issues: List[str] = []
    for group in ("placeholders", "printf", "percent", "entities"):
        expected = Counter(source_tokens[group])
        actual = Counter(target_tokens[group])
        if expected != actual:
            issues.append(
                f"{group} mismatch (source: {_counter_description(source_tokens[group])}; "
                f"translation: {_counter_description(target_tokens[group])})"
            )
    for group in ("html_tags", "html_comments"):
        if source_tokens[group] != target_tokens[group]:
            issues.append(
                f"{group} mismatch (source: {source_tokens[group]!r}; "
                f"translation: {target_tokens[group]!r})"
            )
    return issues
