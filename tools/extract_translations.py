from __future__ import annotations

import csv
import importlib
import json
import os
import runpy
import sys
import types
from collections import Counter
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.extract import DEFAULT_KEYWORDS, extract_from_dir, pathmatch

try:  # Support direct script execution as well as package imports.
    from .source_paths import directory_filter as source_directory_filter
except ImportError:  # pragma: no cover - exercised by the command-line workflow
    from source_paths import directory_filter as source_directory_filter

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'is_production'
FRAPPE = Path(os.environ.get('FRAPPE_SOURCE', '/tmp/frappe_ref'))
OUT = Path(os.environ.get('TR_OUT', str(ROOT / '.translation-work')))

# Generated bundles and installed dependencies are not application source.
# Frappe's own extractor honors ignored paths; this source-only counterpart
# must do the same so a local bench build cannot change the POT inventory.
def directory_filter(dirpath):
    return source_directory_filter(dirpath, APP)


# Load Frappe's source extractors without importing the Frappe application or
# requiring a site/database. Only the small utilities used by the extractors
# are stubbed; extraction itself is the v16.68.0 implementation.
frappe = types.ModuleType('frappe')
frappe.__path__ = [str(FRAPPE / 'frappe')]
frappe.as_unicode = lambda value: value
frappe.local = types.SimpleNamespace()
sys.modules['frappe'] = frappe
model = types.ModuleType('frappe.model')
model.__path__ = []
sys.modules['frappe.model'] = model
model_utils = types.ModuleType('frappe.model.utils')
model_utils.InvalidIncludePath = type('InvalidIncludePath', (Exception,), {})
model_utils.render_include = lambda value: value
sys.modules['frappe.model.utils'] = model_utils


def extractor(name):
    return importlib.import_module(f'frappe.gettext.extractors.{name}').extract


# Frappe's method map, with callables loaded from the pinned source tree.
method_map = []
with (FRAPPE / 'babel_extractors.csv').open() as stream:
    for pattern, method in csv.reader(stream):
        method_name = method.split('extractors.', 1)[1].rsplit('.', 1)[0]
        # hooks.py is handled by the Python extractor plus the safe hook
        # supplement below; importing Frappe's navbar extractor would require
        # a bench/site and is unnecessary for source-only extraction.
        if method_name == 'navbar':
            continue
        method_map.append((pattern, extractor(method_name)))
    method_map.insert(0, ('**/hooks.py', extractor('python')))


def line_number(text, key, value):
    index = text.find(f'{json.dumps(key)}: {json.dumps(value)}')
    return text.count('\n', 0, index) + 1 if index >= 0 else None


def json_messages(path):
    """Extract user-facing fields not covered by Frappe's default map."""
    text = path.read_text(encoding='utf-8')
    try:
        data = json.loads(text)
    except Exception:
        return
    if not isinstance(data, dict):
        return
    kind = data.get('doctype')
    # These are the app-specific records for which Frappe's CSV map has no
    # extractor. Keep this list explicit so arbitrary JSON is not translated.
    if kind == 'Page':
        fields = [('title', 'Name of a Page'), ('description', 'Description of a Page')]
        for key, comment in fields:
            if data.get(key):
                yield line_number(text, key, data[key]), '_', data[key], [comment]
        for section in ('sections', 'cards'):
            for item in data.get(section) or []:
                if isinstance(item, dict):
                    for key in ('label', 'title', 'description'):
                        if item.get(key):
                            yield line_number(text, key, item[key]), '_', item[key], [f'{key} in Page {data.get("name")}']
    elif kind == 'Number Card':
        for key in ('name', 'label', 'description', 'function', 'format'):
            if data.get(key) and key != 'function':
                yield line_number(text, key, data[key]), '_', data[key], [f'{key} of Number Card']
    elif kind == 'Print Format':
        for key in ('name', 'title', 'description'):
            if data.get(key):
                yield line_number(text, key, data[key]), '_', data[key], [f'{key} of Print Format']
        # HTML is already extracted by the HTML extractor when wrapped; raw
        # print-format HTML needs the same code-message scan as other templates.
        if data.get('html'):
            from frappe.gettext.extractors.utils import extract_messages_from_code
            for lineno, message, context in extract_messages_from_code(str(data['html'])):
                yield lineno, '_', message, [f'HTML of Print Format {data.get("name")}']
    elif kind in ('Dashboard', 'Dashboard Chart Source'):
        for key in ('name', 'label', 'title', 'description', 'empty_state_message'):
            if data.get(key):
                yield line_number(text, key, data[key]), '_', data[key], [f'{key} of {kind}']
    elif kind == 'Form Tour':
        # Frappe's pinned JSON map does not include Form Tour. Extract only
        # visible copy; selectors, routes, fieldnames, and conditions are code.
        if data.get('title'):
            yield line_number(text, 'title', data['title']), '_', data['title'], [
                f'Title of Form Tour {data.get("name")}'
            ]
        for index, step in enumerate(data.get('steps') or [], 1):
            if not isinstance(step, dict):
                continue
            for key in ('title', 'description', 'ondemand_description'):
                if step.get(key):
                    yield line_number(text, key, step[key]), '_', step[key], [
                        f'{key} in Form Tour step {index} of {data.get("name")}'
                    ]
    elif kind == 'DocType':
        # Default extractor handles these; no supplement needed.
        return


def supplement_json():
    for path in sorted(APP.rglob('*.json')):
        if not directory_filter(path.parent):
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            continue
        if isinstance(data, dict) and data.get('doctype') in {
            'Page', 'Number Card', 'Print Format', 'Dashboard', 'Dashboard Chart Source', 'Form Tour'
        }:
            with path.open('rb') as stream:
                # Reuse the file object API expected by Babel.
                text = stream.read().decode('utf-8')
            for lineno, funcname, message, comments in json_messages(path):
                yield str(path.relative_to(APP)), lineno, message, comments, None


def hooks_supplement():
    path = APP / 'hooks.py'
    try:
        hooks = runpy.run_path(str(path))
    except Exception:
        return
    for hook, key, comment in (
        ('standard_portal_menu_items', 'title', 'Label of a standard portal menu item'),
        ('standard_navbar_items', 'item_label', 'Label of a standard navbar item'),
        ('standard_help_items', 'item_label', 'Label of a standard help item'),
    ):
        for item in hooks.get(hook) or []:
            if isinstance(item, dict) and item.get(key):
                yield str(path.relative_to(APP)), None, item[key], [comment], None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    keywords = dict(DEFAULT_KEYWORDS)
    keywords.update({'__': None, '_': None, 'N_': None, '_lt': None})
    records = []
    errors = []
    try:
        for filename, lineno, message, comments, context in extract_from_dir(
            str(APP), method_map, keywords=keywords, directory_filter=directory_filter
        ):
            if not message:
                continue
            records.append((filename, lineno, message, comments or [], context))
    except Exception as exc:
        errors.append(f'extract_from_dir: {type(exc).__name__}: {exc}')
    for filename, lineno, message, comments, context in supplement_json():
        records.append((filename, lineno, message, comments, context))
    for filename, lineno, message, comments, context in hooks_supplement():
        records.append((filename, lineno, message, comments, context))

    # Deduplicate by source/context while retaining all locations/comments.
    merged = {}
    for filename, lineno, message, comments, context in records:
        if isinstance(message, (tuple, list)):
            if len(message) == 2:
                context, message = message
            elif len(message) == 1:
                message = message[0]
            else:
                continue
        # Keep numeric, version, and time-only select options as well as
        # alphabetic messages. They are user-facing values and must not be
        # silently omitted from the translation catalog.
        if not isinstance(message, str) or not message.strip():
            continue
        key = (message, context)
        item = merged.setdefault(key, {'msgid': message, 'context': context, 'locations': [], 'comments': []})
        loc = f'{filename}:{lineno}' if lineno is not None else filename
        if loc not in item['locations']:
            item['locations'].append(loc)
        for comment in comments or []:
            if comment and comment not in item['comments']:
                item['comments'].append(comment)
    values = sorted(merged.values(), key=lambda x: (x['msgid'], x['context'] or ''))
    (OUT / 'msgids.json').write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'extract-errors.json').write_text(json.dumps(errors, indent=2), encoding='utf-8')
    print('records', len(records), 'unique', len(values), 'errors', len(errors))
    print('contexts', sum(bool(x['context']) for x in values))
    print('locations', sum(len(x['locations']) for x in values))
    for error in errors:
        print(error)
    counts = Counter(x['locations'][0].split('/')[0] if '/' in x['locations'][0] else x['locations'][0] for x in values)
    print('top_groups', counts.most_common(15))


if __name__ == '__main__':
    main()
