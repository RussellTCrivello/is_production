from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.report.availability_and_utilisation_engine_(24).availability_and_utilisation_engine_(24)")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
