"""Suggested budget caps: what each bucket really costs per billing cycle.

The suggestion is the median of the last cycles, with and without atypical cycles (a trip, a
one-off purchase). Claude compares it with income and savings and agrees the caps with the person;
this module only computes.
"""

from __future__ import annotations

import sqlite3
import statistics
from typing import Any

from finn.story import _rows, buckets, budget, cycles

NOTES = {
    "viajes": "Se financia con los eventos del plan; no lleva tope fijo.",
    "mensualidades": "Ya está comprometido: baja solo cuando terminan los planes a meses.",
    "banco": "La meta es $0: pagar el total antes de la fecha límite.",
}


def _round(v: float) -> float:
    return float(round(v / 100) * 100)


def _typical(values: list[float]) -> list[float]:
    """Drop high outliers (above Q3 + 1.5×IQR); low months are kept, they are not a risk."""
    if len(values) < 4:
        return values
    q1, _, q3 = statistics.quantiles(values, n=4)
    limit = q3 + 1.5 * (q3 - q1)
    return [v for v in values if v <= limit]


def suggest_caps(conn: sqlite3.Connection, plan: dict[str, Any], n: int = 12) -> dict[str, Any]:
    """Per bucket: median of the last `n` cycles, median without outliers, last cycle, cap today."""
    cyc = cycles(conn, plan["tarjetas"].get("principal"))[-n:]
    if not cyc:
        raise ValueError("No hay cortes. Corre primero: finn ingest <carpeta>")
    groups = buckets(plan)
    per_cycle = [
        {b["key"]: b["actual"] for b in budget(_rows(conn, start, end), {}, groups)}
        for _, start, end in cyc
    ]
    caps = plan["topes"]
    out = []
    for key, (label, _) in groups.items():
        values = [c.get(key, 0.0) for c in per_cycle]
        typical = _typical(values)
        out.append(
            {
                "key": key,
                "label": label,
                "median": round(statistics.median(values), 2),
                "typical_median": round(statistics.median(typical), 2),
                "atypical_cycles": [cyc[i][0] for i, v in enumerate(values) if v not in typical],
                "last": round(values[-1], 2),
                "suggested": _round(statistics.median(typical)),
                "current_cap": caps.get(key),
                "note": NOTES.get(key, ""),
            }
        )
    return {
        "cycles": [k for k, _, _ in cyc],
        "income": plan["ingreso"].get("mensual"),
        "savings": plan["ingreso"].get("ahorro"),
        "buckets": out,
        "total_suggested": sum(b["suggested"] for b in out if b["key"] != "viajes"),
    }
