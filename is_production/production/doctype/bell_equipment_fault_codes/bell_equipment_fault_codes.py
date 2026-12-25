from importlib import import_module as _owned_import_module

_owned = _owned_import_module("is_production.production.owned.engineering.doctype.bell_equipment_fault_codes.bell_equipment_fault_codes")
globals().update({name: value for name, value in vars(_owned).items() if not name.startswith("__")})
