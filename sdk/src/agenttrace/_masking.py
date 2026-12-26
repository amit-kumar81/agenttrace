"""Turns any Python value into plain JSON data, hiding private fields."""

import dataclasses
import math
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

HIDDEN = "[hidden]"


def clean(value, hidden_fields=frozenset()):
    """Return a JSON-safe copy of value.

    It must be a copy: if the app changes its data later, the recording should
    still show what the data was at that moment.
    """
    if isinstance(value, dict):
        return {
            str(key): HIDDEN if str(key).lower() in hidden_fields else clean(item, hidden_fields)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [clean(item, hidden_fields) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {f.name: getattr(value, f.name) for f in dataclasses.fields(value)}
        return clean(fields, hidden_fields)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)  # JSON has no way to write "infinity" or "not a number"
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (datetime, date, time, Decimal, UUID)):
        return str(value)
    # For any other object, record only its type. Its text form could contain
    # private fields that we have no safe way to find and hide.
    return f"<{type(value).__name__}>"
