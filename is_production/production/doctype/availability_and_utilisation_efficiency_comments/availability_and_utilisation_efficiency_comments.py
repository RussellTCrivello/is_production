from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.doctype.availability_and_utilisation_efficiency_comments.availability_and_utilisation_efficiency_comments")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
