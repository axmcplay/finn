"""Everything the web UI needs, as one JSON document.

The analysis lives in Python (insights.py); the UI only renders. A snapshot holds
the report for every complete month, a follow-up of last month's suggested cuts,
and the transactions behind them.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from finn.insights import MonthReport, add_months, build_report, complete_months
from finn.services import service_of
from finn.story import build_stories, load_plan

SCHEMA_VERSION = 3


@dataclass
class GoalCheck:
    title: str  # the cut suggested last month
    target: str  # what "done" means, in words
    target_value: float | None
    actual: float
    met: bool


def _service_spend(conn: sqlite3.Connection, month: str) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for r in conn.execute(
        "SELECT description, amount FROM transactions"
        " WHERE month = ? AND is_spend AND NOT is_installment",
        (month,),
    ):
        hit = service_of(r["description"])
        if hit:
            out[hit[0]] += r["amount"]
    return out


def check_goals(
    conn: sqlite3.Connection, previous: MonthReport, current: MonthReport
) -> list[GoalCheck]:
    """Did `current` meet the cuts suggested in `previous`?"""
    svc = _service_spend(conn, current.month)
    cat = {c.category: c.this_month for c in current.categories}
    out: list[GoalCheck] = []
    for cut in previous.cuts:
        g = cut.goal
        kind = g.get("kind")
        if kind == "drop":
            actual = sum(svc.get(s, 0) for s in g["services"])
            names = ", ".join(g["services"])
            out.append(GoalCheck(cut.title, f"Sin cargos de {names}", 0, actual, actual <= 0))
        elif kind == "service_max":
            actual = svc.get(g["service"], 0)
            out.append(
                GoalCheck(cut.title, f"{g['service']} en su plan anterior", g["max"], actual,
                          actual <= g["max"])
            )  # fmt: skip
        elif kind == "category_max":
            actual = cat.get(g["category"], 0)
            out.append(
                GoalCheck(cut.title, f"{g['category']} bajo el tope", g["max"], actual,
                          actual <= g["max"])
            )  # fmt: skip
        elif kind == "small_max":
            out.append(
                GoalCheck(cut.title, "Compras chicas a la mitad", g["max"], current.small_total,
                          current.small_total <= g["max"])
            )  # fmt: skip
    return out


def _transactions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT t.statement_id, t.date, t.month, s.product AS card, t.merchant, t.description,"
        " t.amount, t.category, t.type, t.installment, t.is_spend, t.original_amount,"
        " t.original_currency FROM transactions t JOIN statements s ON s.id = t.statement_id"
        " ORDER BY t.date DESC, t.id DESC"
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["is_spend"] = bool(d["is_spend"])
        hit = service_of(d["description"] or "")
        d["service"] = hit[0] if hit else None
        out.append(d)
    return out


_CYCLE_FIELDS = (
    "previous_balance", "payments_total", "regular_charges_total", "installment_charges_total",
    "interest_total", "fees_total", "iva_total", "no_interest_payment", "installment_balance",
    "current_balance", "minimum_payment", "credit_limit",
)  # fmt: skip


def _cycles(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """One entry per statement: the billing cycle as the bank closed it, newest first.

    `paid_previous` compares what was paid during the cycle with the previous cycle's
    "pago para no generar intereses" of the same card.
    """
    rows = conn.execute(
        "SELECT id, product, card, period_start, period_end, cut_date, due_date, summary_json"
        " FROM statements ORDER BY card, period_start"
    ).fetchall()
    out: list[dict[str, Any]] = []
    prev: dict[str, dict[str, Any]] = {}
    for r in rows:
        summary = json.loads(r["summary_json"] or "{}")
        cycle: dict[str, Any] = {
            "id": r["id"],
            "card": r["product"] or f"Tarjeta {r['card']}",
            "last4": r["card"],
            "period_start": r["period_start"],
            "period_end": r["period_end"],
            "cut_date": r["cut_date"] or r["period_end"],
            "due_date": r["due_date"],
            **{k: summary.get(k) or 0.0 for k in _CYCLE_FIELDS},
        }
        before = prev.get(r["card"])
        cycle["previous_due"] = before["no_interest_payment"] if before else None
        prev[r["card"]] = cycle
        out.append(cycle)
    out.sort(key=lambda c: (c["cut_date"], c["card"]), reverse=True)
    return out


def build_snapshot(conn: sqlite3.Connection, plan_path: Path | None = None) -> dict[str, Any]:
    months = complete_months(conn)
    if not months:
        span = conn.execute(
            "SELECT MIN(period_start), MAX(period_end) FROM statements WHERE period_end IS NOT NULL"
        ).fetchone()
        if not span or not span[0]:
            raise ValueError("No hay estados de cuenta. Corre primero: finn ingest")
        raise ValueError(
            f"Tus estados de cuenta cubren del {span[0]} al {span[1]} y todavía no completan un mes"
            " calendario. Agrega el estado de cuenta anterior (con 3 meses Finn ya compara)."
        )
    reports = {m: build_report(conn, m) for m in months}
    plan = load_plan(plan_path or Path())
    payload: dict[str, dict[str, Any]] = {}
    for m, r in reports.items():
        prev = reports.get(add_months(m, -1))
        goals = check_goals(conn, prev, r) if prev else []
        payload[m] = {
            **asdict(r),
            "delta_pct": r.delta_pct,
            "committed_monthly": r.committed_monthly,
            "recurring_monthly": r.recurring_monthly,
            "total_saving": r.total_saving,
            "goals": [asdict(g) for g in goals],
        }
    products = sorted({row[0] for row in conn.execute("SELECT product FROM statements") if row[0]})
    return {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "cards": products,
        "months": months,
        "reports": payload,
        "cycles": _cycles(conn),
        "plan": {"income": plan.get("ingreso", {})},
        "stories": build_stories(conn, plan),
        "transactions": _transactions(conn),
    }
