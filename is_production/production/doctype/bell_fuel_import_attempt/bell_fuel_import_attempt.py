from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.doctype.bell_fuel_import_attempt.bell_fuel_import_attempt")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
