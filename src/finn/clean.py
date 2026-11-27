"""Normalize raw bank descriptions into readable merchant names."""

from __future__ import annotations

import re

# "; Tarjeta Digital ***2601" and truncated variants ("; Tarjeta Digital *", "; Ta")
_CARD_SUFFIX = re.compile(r"\s*;\s*T(a(r(j(e(t(a)?)?)?)?)?)?\b.*$", re.IGNORECASE)
_INSTALLMENT_PREFIX = re.compile(r"^(\d{2}\s+DE\s+\d{2,3}\s+)+", re.IGNORECASE)
_INSTALLMENT_SUFFIX = re.compile(r"\s+\d{1,2}\s+DE\s+\d{2,3}$", re.IGNORECASE)
_DEFERRED_SUFFIX = re.compile(r"\s+A\s+\d{1,3}\s+(MESES\s+[SC]/I|MSI)\b.*$", re.IGNORECASE)
# Payment processors / aggregators that prefix the real merchant
_PROCESSOR = re.compile(
    r"^(MERPAGO|MERCADOPAGO|MEXPAGO|PAYPAL|PAY PAL|PAYCLIP|CLIP|CONEKTA|STRIPE|DLO|SR|SQ|"
    r"OPENPAY|PMX|NAYAXX1|STR|GOOGLE|APPLE|BBVA OPENPAY)\s*\*\s*",
    re.IGNORECASE,
)
_SPACES = re.compile(r"\s+")


def clean_description(raw: str) -> str:
    """Return the description without card suffixes or installment markers."""
    s = _CARD_SUFFIX.sub("", raw)
    s = _INSTALLMENT_PREFIX.sub("", s)
    s = _INSTALLMENT_SUFFIX.sub("", s)
    s = _DEFERRED_SUFFIX.sub("", s)
    return _SPACES.sub(" ", s).strip()


def merchant_name(raw: str) -> str:
    """Best-effort merchant name: drop processor prefixes and store numbers."""
    s = clean_description(raw)
    s = _PROCESSOR.sub("", s)
    s = re.sub(r"\s+\d{3,}\b.*$", "", s)  # store numbers: "GASOL E 09533", "7 ELEVEN 2179"
    s = s.strip(" *.-")
    return s.title() if s else clean_description(raw).title()
