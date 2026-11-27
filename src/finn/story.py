"""The month told as a story: how small purchases add up, when they happen, and what to do next.

A "month" here is a billing cycle of the primary card (`[tarjetas] principal` in the plan, by
product name or last 4 digits; otherwise the one with most statements): from the
day after one cut to the next cut, with every card's movements dated inside that window. That is
the month the bank charges you for, and the one you review when the statement arrives.

The plan (budget caps, upcoming events, notes written each month) lives in data/plan.toml.
"""

from __future__ import annotations

import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from finn.insights import add_months

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

SMALL_LIMIT = 1000  # "gastos chicos": each purchase under this amount

# Default budget buckets: key -> (label, categories). Installments are their own bucket whatever
# the category; "viajes" is funded from the events in the plan. A plan can rename or add buckets
# under [rubros] (see buckets()).
BUCKETS: dict[str, tuple[str, tuple[str, ...]]] = {
    "bolsa": (
        "Bolsa libre",
        ("Restaurantes y bares", "Café y antojos", "Delivery", "Transporte",
         "Tiendas de conveniencia", "Entretenimiento y eventos", "Compras",
         "Mercado Pago (sin detalle)", "Pagos a personas", "Sin categoría"),
    ),
    "mensualidades": ("Mensualidades a meses", ()),
    "trabajo": ("Software y trabajo", ("Software e IA", "Publicidad")),
    "auto": ("Gasolina, auto y casetas", ("Gasolina y auto", "Casetas y estacionamiento")),
    "super": ("Súper", ("Súper y despensa",)),
    "salud": ("Salud", ("Salud y bienestar",)),
    "telefonia": ("Teléfono y streaming", ("Telefonía e internet", "Streaming y apps")),
    "mascotas": ("Mascotas", ("Mascotas",)),
    "gobierno": ("Gobierno e impuestos", ("Gobierno e impuestos",)),
    "viajes": ("Viajes", ("Viajes",)),
    "banco": ("Intereses y comisiones",
              ("Intereses", "Comisiones del banco", "IVA de intereses y comisiones")),
}  # fmt: skip
SMALL_CATEGORIES = set(BUCKETS["bolsa"][1])
OUTING_CATEGORIES = {"Restaurantes y bares", "Café y antojos", "Entretenimiento y eventos"}
TICKET_RANGES = ((0, 100, "Menos de $100"), (100, 300, "$100 a $299"),
                 (300, 600, "$300 a $599"), (600, SMALL_LIMIT, "$600 a $999"))  # fmt: skip
OUTINGS_TARGET = 4  # one outing per weekend, unless the plan says otherwise ([metas])


def load_plan(path: Path) -> dict[str, Any]:
    plan: dict[str, Any] = {}
    if path.is_file():
        with path.open("rb") as f:
            plan = tomllib.load(f)
    plan.setdefault("ingreso", {})
    plan.setdefault("topes", {})
    plan.setdefault("eventos", [])
    plan.setdefault("notas", {})
    plan.setdefault("rubros", {})
    plan.setdefault("metas", {})
    plan.setdefault("tarjetas", {})
    return plan


def buckets(plan: dict[str, Any]) -> dict[str, tuple[str, tuple[str, ...]]]:
    """Default buckets merged with the plan's own [rubros].

    A rubro with a default key renames or regroups it. A category claimed by a plan rubro leaves
    its default bucket; a default left empty is replaced in place by the rubro that took its
    categories. Other new rubros go before "viajes".

        [rubros.negocio]
        nombre = "Mi negocio"
        categorias = ["Software e IA", "Publicidad"]
    """
    custom = {
        k: (v.get("nombre", k), tuple(v.get("categorias", ()))) for k, v in plan["rubros"].items()
    }
    claimed = {c for _, cats in custom.values() for c in cats}
    new = {k: v for k, v in custom.items() if k not in BUCKETS}
    out: dict[str, tuple[str, tuple[str, ...]]] = {}
    for k, (label, cats) in BUCKETS.items():
        if k == "viajes":
            out.update(new)
            new = {}
        if k in custom:
            out[k] = custom[k]
            continue
        rest = tuple(c for c in cats if c not in claimed)
        if rest or k == "mensualidades":
            out[k] = (label, rest)
        else:  # emptied: the rubro that took its categories takes its place
            took = [ck for ck, (_, ccats) in new.items() if set(ccats) & set(cats)]
            out.update({ck: new.pop(ck) for ck in took})
    out.update(new)
    return out


# ---------------------------------------------------------------- cycles


def primary_card(conn: sqlite3.Connection, wanted: str | None = None) -> str | None:
    """Last 4 digits of the card whose cuts define the month.

    `wanted` (from `[tarjetas] principal`) matches a product name or the last 4 digits; without
    it, or if nothing matches, it is the card with most statements.
    """
    if wanted:
        hit = conn.execute(
            "SELECT card FROM statements WHERE card = ? OR product = ? COLLATE NOCASE LIMIT 1",
            (str(wanted), str(wanted)),
        ).fetchone()
        if hit:
            return str(hit[0])
    row = conn.execute(
        "SELECT card FROM statements GROUP BY card ORDER BY COUNT(*) DESC, card LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def cycles(conn: sqlite3.Connection, primary: str | None = None) -> list[tuple[str, str, str]]:
    """(key, start, end) for each billing cycle of the primary card, oldest first.

    key is the cut month ("2026-11" for the cycle that closes on 21-nov-2026).
    """
    card = primary_card(conn, primary)
    if not card:
        return []
    rows = conn.execute(
        "SELECT period_start, period_end FROM statements WHERE card = ? AND period_end IS NOT NULL"
        " ORDER BY period_start",
        (card,),
    ).fetchall()
    return [(end[:7], start, end) for start, end in rows]


def _rows(conn: sqlite3.Connection, start: str, end: str) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT date, merchant, amount, category, is_installment FROM transactions"
            " WHERE is_spend AND date BETWEEN ? AND ? ORDER BY date",
            (start, end),
        )
    ]


# ---------------------------------------------------------------- metrics


def _days(start: str, end: str) -> list[date]:
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    return [a + timedelta(n) for n in range((b - a).days + 1)]


def metrics(rows: list[dict[str, Any]], start: str, end: str) -> dict[str, Any]:
    """Small-purchase behavior inside [start, end]."""
    small = [
        r
        for r in rows
        if not r["is_installment"] and 0 < r["amount"] < SMALL_LIMIT
        and r["category"] in SMALL_CATEGORIES
    ]  # fmt: skip
    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in small:
        by_day[r["date"]].append(r)
    days = _days(start, end)
    total = sum(r["amount"] for r in small)

    dow = [0.0] * 7
    for r in small:
        dow[date.fromisoformat(r["date"]).weekday()] += r["amount"]
    weekend = dow[4] + dow[5] + dow[6]

    sundays = [d for d in days if d.weekday() == 6]
    tickets = []
    for lo, hi, label in TICKET_RANGES:
        hit = [r["amount"] for r in small if lo <= r["amount"] < hi]
        tickets.append({"label": label, "total": round(sum(hit), 2), "count": len(hit)})

    chains = {d: rs for d, rs in by_day.items() if len(rs) >= 3}
    worst = max(by_day.items(), key=lambda kv: sum(r["amount"] for r in kv[1]), default=None)
    outings = [d for d, rs in by_day.items() if any(r["category"] in OUTING_CATEGORIES for r in rs)]
    outing_total = sum(sum(r["amount"] for r in by_day[d]) for d in outings)

    def uber(eats: bool) -> dict[str, float]:
        hit = [
            r["amount"]
            for r in rows
            if r["merchant"].lower().startswith(("uber", "serv uber", "trans uber"))
            and ("eats" in r["merchant"].lower()) == eats
        ]
        return {"count": len(hit), "total": round(sum(hit), 2)}

    first = [r["amount"] for r in small if int(r["date"][8:]) <= 7]
    first_days = sum(1 for d in days if d.day <= 7) or 1
    rest_days = (len(days) - first_days) or 1

    merchants: dict[str, list[float]] = defaultdict(list)
    for r in small:
        merchants[r["merchant"]].append(r["amount"])

    return {
        "start": start,
        "end": end,
        "days": len(days),
        "total": round(total, 2),
        "count": len(small),
        "spend_days": len(by_day),
        "dow": [round(v, 2) for v in dow],
        "weekend_share": round(weekend / total, 3) if total else 0,
        "sundays": len(sundays),
        "sundays_with_spend": sum(1 for d in sundays if d.isoformat() in by_day),
        "tickets": tickets,
        "chain_days": len(chains),
        "chain_total": round(sum(sum(r["amount"] for r in rs) for rs in chains.values()), 2),
        "worst_day": {
            "date": worst[0],
            "total": round(sum(r["amount"] for r in worst[1]), 2),
            "items": [[r["merchant"], r["amount"]] for r in worst[1]],
        }
        if worst
        else None,
        "outings": len(outings),
        "outing_avg": round(outing_total / len(outings), 2) if outings else 0,
        "uber_eats": uber(True),
        "uber_rides": uber(False),
        "first_week_per_day": round(sum(first) / first_days, 2),
        "rest_per_day": round((total - sum(first)) / rest_days, 2),
        "top_merchants": sorted(
            ([m, len(v), round(sum(v), 2)] for m, v in merchants.items()),
            key=lambda x: -x[2],
        )[:5],
    }


def budget(
    rows: list[dict[str, Any]], caps: dict[str, float],
    groups: dict[str, tuple[str, tuple[str, ...]]] = BUCKETS,
) -> list[dict[str, Any]]:  # fmt: skip
    """Actual spend per bucket against the plan's caps."""
    cat_bucket = {c: k for k, (_, cats) in groups.items() for c in cats}
    actual: dict[str, float] = defaultdict(float)
    for r in rows:
        key = "mensualidades" if r["is_installment"] else cat_bucket.get(r["category"])
        if key:
            actual[key] += r["amount"]
    return [
        {
            "key": k,
            "label": label,
            "cap": caps.get(k),
            "actual": round(actual.get(k, 0.0), 2),
        }
        for k, (label, _) in groups.items()
    ]


# ---------------------------------------------------------------- events


def _month_span(a: str, b: str) -> int:
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7]) + 1


def event_plan(plan: dict[str, Any], month: str) -> list[dict[str, Any]]:
    """Each event with what to set aside in `month` (spread evenly from `desde` to the event)."""
    out = []
    for e in plan["eventos"]:
        start = e.get("desde", month)
        span = max(_month_span(start, e["mes"]), 1)
        active = start <= month <= e["mes"]
        out.append(
            {
                "name": e["nombre"],
                "month": e["mes"],
                "when": e.get("cuando", ""),
                "budget": e["presupuesto"],
                "monthly": round(e["presupuesto"] / span, 2) if active else 0,
                "months_left": _month_span(month, e["mes"]) if month <= e["mes"] else 0,
                "reference": e.get("referencia", ""),
                "items": [{"concept": c, "amount": a} for c, a in e.get("partidas", [])],
                "tips": e.get("consejos", []),
            }
        )
    return sorted(out, key=lambda e: e["month"])


# ---------------------------------------------------------------- advice


def _money(v: float) -> str:
    return f"${v:,.0f}"


def advice(
    cur: dict[str, Any], prev: dict[str, Any] | None, lines: list[dict[str, Any]],
    events: list[dict[str, Any]], next_month: str, goals: dict[str, Any] | None = None,
) -> list[dict[str, str]]:  # fmt: skip
    """Concrete moves for the coming cycle, each backed by a number from this one."""
    out: list[dict[str, str]] = []
    goals = goals or {}
    target = int(goals.get("salidas_por_corte", OUTINGS_TARGET))
    outing_cap = goals.get("tope_por_salida")
    bolsa = next((b for b in lines if b["key"] == "bolsa"), None)
    if bolsa and bolsa["cap"]:
        gap = bolsa["actual"] - bolsa["cap"]
        weekly = bolsa["cap"] / 4
        if gap > 0:
            out.append({
                "tone": "alerta",
                "title": f"Te pasaste {_money(gap)} de la bolsa libre",
                "detail": f"Gastaste {_money(bolsa['actual'])} contra un tope de "
                f"{_money(bolsa['cap'])}. El próximo corte son {_money(weekly)} por semana, "
                "transferidos cada lunes a tu débito. Lo que sobre no se acumula: va al ahorro.",
            })  # fmt: skip
        else:
            out.append({
                "tone": "bien",
                "title": "La bolsa libre alcanzó",
                "detail": f"Gastaste {_money(bolsa['actual'])} de {_money(bolsa['cap'])}. "
                "Repite el método: débito, una salida por fin de semana.",
            })  # fmt: skip

    if cur["outings"] > target:
        saving = (cur["outings"] - target) * cur["outing_avg"]
        cap_text = f", con tope de {_money(outing_cap)} todo incluido" if outing_cap else ""
        out.append({
            "tone": "alerta",
            "title": f"{cur['outings']} días de salida: bájalos a {target}",
            "detail": f"Cada salida te costó {_money(cur['outing_avg'])} en promedio. Con "
            f"{target} salidas en el corte{cap_text}, te ahorras {_money(saving)}. "
            "Decide el viernes cuál es; lo que no se planeó no se hace.",
        })  # fmt: skip

    if cur["chain_days"]:
        w = cur["worst_day"]
        out.append({
            "tone": "ojo",
            "title": f"{cur['chain_days']} días en cadena sumaron {_money(cur['chain_total'])}",
            "detail": "Son días con 3 o más compras chicas seguidas. "
            + (f"El peor fue el {w['date'][8:]}/{w['date'][5:7]}: {_money(w['total'])} en "
               f"{len(w['items'])} compras. " if w else "")
            + "Regla: una compra por salida. Come antes del cine, nada de Oxxo de regreso.",
        })  # fmt: skip

    if cur["sundays_with_spend"] >= max(cur["sundays"] - 1, 2):
        sunday = cur["dow"][6]
        out.append({
            "tone": "ojo",
            "title": f"Gastaste {cur['sundays_with_spend']} de {cur['sundays']} domingos",
            "detail": f"Los domingos sumaron {_money(sunday)} en gastos chicos. Que el domingo "
            "sea sin gasto por default: cocina, algo gratis, o la salida del fin de semana si "
            "no la usaste el sábado.",
        })  # fmt: skip

    eats = cur["uber_eats"]
    if eats["count"]:
        out.append({
            "tone": "alerta",
            "title": f"{eats['count']} pedidos de Uber Eats ({_money(eats['total'])})",
            "detail": "Quita la tarjeta guardada de la app. Si estás en casa, cocinas: el súper "
            "tiene tope más alto justo para esto.",
        })  # fmt: skip

    over = sorted(
        (b for b in lines if b["cap"] and b["key"] not in ("bolsa", "viajes")
         and b["actual"] > b["cap"] * 1.1),
        key=lambda b: b["cap"] - b["actual"],
    )[:2]  # fmt: skip
    for b in over:
        out.append({
            "tone": "ojo",
            "title": f"{b['label']}: {_money(b['actual'])} contra {_money(b['cap'])}",
            "detail": "Revisa qué lo subió en Movimientos y si fue puntual o ya es costumbre.",
        })  # fmt: skip

    soon = [e for e in events if e["monthly"] and e["months_left"] <= 3]
    if soon:
        total = sum(e["monthly"] for e in events if e["month"] >= next_month and e["monthly"])
        names = ", ".join(e["name"].split(" · ")[0] for e in soon)
        out.append({
            "tone": "ojo",
            "title": f"Aparta {_money(total)} para viajes este corte",
            "detail": f"Se acercan: {names}. Aparta ese monto el día que te paguen, junto con el "
            "ahorro. El mes del viaje la bolsa libre baja a la mitad: la diversión de ese mes es "
            "el viaje.",
        })  # fmt: skip

    if prev and cur["total"] < prev["total"] * 0.9:
        out.append({
            "tone": "bien",
            "title": "Tus gastos chicos bajaron",
            "detail": f"De {_money(prev['total'])} a {_money(cur['total'])} contra el corte "
            "anterior. Lo que funcionó, repítelo.",
        })  # fmt: skip
    return out


# ---------------------------------------------------------------- story


def build_stories(conn: sqlite3.Connection, plan: dict[str, Any]) -> dict[str, Any]:
    cyc = cycles(conn, plan["tarjetas"].get("principal"))
    caps = {k: float(v) for k, v in plan["topes"].items()}
    groups = buckets(plan)
    stories: dict[str, Any] = {}
    for i, (key, start, end) in enumerate(cyc):
        if i == 0:
            continue  # needs a previous cycle to compare against
        pkey, pstart, pend = cyc[i - 1]
        rows, prows = _rows(conn, start, end), _rows(conn, pstart, pend)
        cur, prev = metrics(rows, start, end), metrics(prows, pstart, pend)
        ystart = (date.fromisoformat(end) - timedelta(364)).isoformat()
        year = metrics(_rows(conn, ystart, end), ystart, end)
        next_month = add_months(key, 1)
        events = event_plan(plan, next_month)
        month_caps = {**caps, "viajes": sum(e["monthly"] for e in event_plan(plan, key))}
        lines = budget(rows, month_caps, groups)
        prev_lines = {b["key"]: b["actual"] for b in budget(prows, month_caps, groups)}
        for b in lines:
            b["previous"] = prev_lines.get(b["key"], 0.0)
        note = plan["notas"].get(key, {})
        stories[key] = {
            "key": key,
            "previous_key": pkey,
            "next_month": next_month,
            "current": cur,
            "previous": prev,
            "year": year,
            "budget": lines,
            "events": events,
            "advice": advice(cur, prev, lines, events, next_month, plan["metas"]),
            "notes": {"context": note.get("contexto", ""), "tips": note.get("consejos", [])},
        }
    return stories
