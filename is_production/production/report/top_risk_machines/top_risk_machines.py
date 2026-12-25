from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.report.top_risk_machines.top_risk_machines")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
