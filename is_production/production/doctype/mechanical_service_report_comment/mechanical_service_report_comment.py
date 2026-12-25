from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.doctype.mechanical_service_report_comment.mechanical_service_report_comment")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
