from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.page.daily_availability_and_utilization_dashboard.daily_availability_and_utilization_dashboard")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
