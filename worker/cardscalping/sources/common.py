"""Petits utilitaires partagés par les sources."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_PRICE = re.compile(r"(\d+(?:[   ]\d{3})*(?:[.,]\d{1,2})?)")


def price_to_cents(value: str | float | int | None) -> int | None:
    """« 21,99 € », « 1 299,00 € », 19.99, "19.9" → centimes ; None si illisible."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        text = repr(float(value))
    else:
        match = _PRICE.search(value)
        if not match:
            return None
        text = re.sub(r"[   ]", "", match.group(1)).replace(",", ".")
    try:
        cents = (Decimal(text) * 100).quantize(Decimal(1))
    except InvalidOperation:
        return None
    return int(cents) if cents > 0 else None
