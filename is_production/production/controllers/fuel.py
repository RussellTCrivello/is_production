"""Fuel-unit validation shared by application-owned reporting code."""

from decimal import Decimal, InvalidOperation


LITRE_UNITS = frozenset({"l", "litre", "litres", "liter", "liters"})


def litres(value, units):
    """Return a finite, non-negative litre quantity as a float.

    Gallons and other units are rejected here. Callers that support gallons
    must handle that conversion explicitly instead of treating them as litres.
    """
    if isinstance(value, bool) or str(units or "").strip().lower() not in LITRE_UNITS:
        raise ValueError("Fuel requires finite nonnegative litres and recognised litre units.")
    try:
        result = Decimal(str(value))
        if result.is_finite() and result >= 0:
            return float(result)
    except (InvalidOperation, ValueError, TypeError):
        pass
    raise ValueError("Fuel litres must be finite and nonnegative.")
