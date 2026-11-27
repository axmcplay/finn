"""Recurring services: map noisy merchant strings to one service and a family.

Bank descriptions for the same subscription vary month to month
("NETFLIX" / "NETFLIX COM 1", "TELCEL MEXICO CR" / "TELCEL CR9", "Audible*7J1BA3I73").
Grouping them is what makes recurring-charge and duplicate detection work.

Families listed in OVERLAP_FAMILIES are ones where having two active services
usually means paying twice for the same need.
"""

from __future__ import annotations

import re

# (service, family, regex) - first match wins
SERVICES: list[tuple[str, str, str]] = [
    ("Claude", "Asistente de IA", r"ANTHROPIC|CLAUDE"),
    ("ChatGPT", "Asistente de IA", r"OPENAI|CHATGPT"),
    ("Perplexity", "Asistente de IA", r"PERPLEXITY"),
    ("Gemini", "Asistente de IA", r"GEMINI"),
    ("Midjourney", "IA creativa", r"MIDJOURNEY"),
    ("Flim", "IA creativa", r"FLIM"),
    ("Suno", "IA creativa", r"SUNO"),
    ("Higgsfield", "IA creativa", r"HIGGSFIELD"),
    ("Supabase", "Infraestructura", r"SUPABASE"),
    ("Vercel", "Infraestructura", r"VERCEL"),
    ("Resend", "Infraestructura", r"RESEND"),
    ("Upstash", "Infraestructura", r"UPSTASH"),
    ("Google Cloud", "Infraestructura", r"GOOGLE CLOUD"),
    ("Miro", "Productividad", r"MIRO"),
    ("Adobe", "Productividad", r"ADOBE"),
    ("Microsoft", "Productividad", r"MICROSOFT"),
    ("Netflix", "Streaming", r"NETFLIX"),
    ("Vix", "Streaming", r"\bVIX"),
    ("Paramount+", "Streaming", r"PARAMOUNT"),
    ("HBO Max", "Streaming", r"HBO"),
    ("Disney+", "Streaming", r"DISNEY"),
    ("Spotify", "Música y audio", r"SPOTIFY"),
    ("Audible", "Música y audio", r"AUDIBLE"),
    ("Apple (App Store / iCloud)", "Apps", r"ITUNES|APPLE\.COM"),
    ("Telcel", "Celular", r"TELCEL"),
    ("Bait", "Celular", r"\bBAIT\b"),
    ("Virgin Mobile", "Celular", r"VIRGIN"),
    ("Whoop", "Bienestar", r"WHOOP"),
]

# Families where two active services at once are worth questioning
OVERLAP_FAMILIES = {"Asistente de IA", "Celular", "Streaming"}

_COMPILED = [(svc, fam, re.compile(pat, re.IGNORECASE)) for svc, fam, pat in SERVICES]


def service_of(description: str) -> tuple[str, str] | None:
    """Return (service, family) for a cleaned description, or None."""
    for service, family, regex in _COMPILED:
        if regex.search(description):
            return service, family
    return None
