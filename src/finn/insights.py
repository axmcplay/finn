"""Monthly insight engine.

Reads the local database and produces a `MonthReport`: how the month compares
with your recent average, what is recurring, where the small purchases go,
how much future income is already committed to installments, and a ranked list
of concrete cuts with estimated savings.

Everything here is deterministic and runs locally - no data leaves the machine.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import median

from finn.rules import DISCRETIONARY
from finn.services import OVERLAP_FAMILIES, service_of

BASELINE_MONTHS = 6
SMALL_PURCHASE = 300.0  # "gasto hormiga" threshold, MXN
BANK_COST_CATEGORIES = ("Intereses", "Comisiones del banco", "IVA de intereses y comisiones")
EATING_OUT = ("Restaurantes y bares", "Delivery")
MONTHS_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]  # fmt: skip


def month_label(month: str, short: bool = False) -> str:
    y, m = month.split("-")
    name = MONTHS_ES[int(m) - 1]
    return f"{name[:3]} {y[2:]}" if short else f"{name} {y}"


def add_months(month: str, n: int) -> str:
    y, m = map(int, month.split("-"))
    idx = y * 12 + (m - 1) + n
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def money(v: float) -> str:
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.0f}"


# ── Result types ──────────────────────────────────────────────────────────────


@dataclass
class Insight:
    tone: str  # "alerta" | "ojo" | "bien"
    title: str
    detail: str


@dataclass
class Cut:
    title: str
    detail: str
    monthly_saving: float
    effort: str  # "Fácil" | "Media" | "Difícil"
    # Machine-checkable target, so next month can tell whether it was met:
    # {"kind": "drop", "services": [...]}            no charge from these services
    # {"kind": "service_max", "service": s, "max": x} service charged at most x
    # {"kind": "category_max", "category": c, "max": x}
    # {"kind": "small_max", "max": x}                 small purchases total at most x
    goal: dict = field(default_factory=dict)


@dataclass
class CategoryLine:
    category: str
    this_month: float
    average: float

    @property
    def diff(self) -> float:
        return self.this_month - self.average


@dataclass
class Recurring:
    service: str
    family: str
    monthly: float
    months_active: int  # of the last BASELINE_MONTHS
    previous_typical: float | None  # median of earlier months, to spot price jumps
    active_now: bool


@dataclass
class Plan:
    card: str
    merchant: str
    original: float
    paid_n: int
    total_n: int
    monthly: float
    pending: float
    ends: str  # YYYY-MM of the last installment

    @property
    def months_left(self) -> int:
        return max(self.total_n - self.paid_n, 0)


@dataclass
class MonthReport:
    month: str
    total: float
    baseline_avg: float
    baseline_months: list[str]
    history: list[tuple[str, float]]
    categories: list[CategoryLine]
    recurring: list[Recurring]
    small_count: int
    small_total: float
    small_avg_count: float
    small_avg_total: float
    small_top: list[tuple[str, int, float]]
    eating_out_count: int
    eating_out_total: float
    eating_out_avg_total: float
    plans: list[Plan]
    deferred_lump: list[Plan]  # "compre ahora y pague después": one payment, still owed
    bank_cost_month: float
    fees_12m: float
    interest_12m: float
    balance: float
    credit_limit: float
    pay_no_interest: float
    big_purchases: list[tuple[str, str, float, str]]  # date, merchant, amount, type
    uncategorized: list[tuple[str, str, float]]
    new_services: list[tuple[str, float]] = field(default_factory=list)
    insights: list[Insight] = field(default_factory=list)
    cuts: list[Cut] = field(default_factory=list)

    @property
    def delta_pct(self) -> float:
        return (self.total / self.baseline_avg - 1) if self.baseline_avg else 0.0

    @property
    def committed_monthly(self) -> float:
        return sum(p.monthly for p in self.plans if p.months_left > 0)

    @property
    def recurring_monthly(self) -> float:
        return sum(r.monthly for r in self.recurring if r.active_now)

    @property
    def total_saving(self) -> float:
        return sum(c.monthly_saving for c in self.cuts)


# ── Data access ───────────────────────────────────────────────────────────────


def complete_months(conn: sqlite3.Connection) -> list[str]:
    """Calendar months fully covered by at least one card's statements."""
    covered: set[date] = set()
    for row in conn.execute("SELECT period_start, period_end FROM statements"):
        if not row[0] or not row[1] or row[0] == "unknown":
            continue
        d0, d1 = date.fromisoformat(row[0]), date.fromisoformat(row[1])
        cur = d0
        while cur <= d1:
            covered.add(cur)
            cur = date.fromordinal(cur.toordinal() + 1)
    if not covered:
        return []
    months: list[str] = []
    m = min(covered).strftime("%Y-%m")
    last = max(covered).strftime("%Y-%m")
    while m <= last:
        y, mo = map(int, m.split("-"))
        nxt = date(y + (mo == 12), mo % 12 + 1, 1)
        days = (nxt - date(y, mo, 1)).days
        if all(date(y, mo, d) in covered for d in range(1, days + 1)):
            months.append(m)
        m = add_months(m, 1)
    return months


def _spend_rows(conn: sqlite3.Connection, months: list[str]) -> list[sqlite3.Row]:
    marks = ",".join("?" * len(months))
    return conn.execute(
        f"SELECT * FROM transactions WHERE is_spend AND month IN ({marks})", months
    ).fetchall()


def _parse_installment(text: str) -> tuple[int, int] | None:
    m = re.match(r"\s*(\d+)\s+de\s+(\d+)", text or "", re.IGNORECASE)
    return (int(m.group(1)), int(m.group(2))) if m else None


# ── Build ─────────────────────────────────────────────────────────────────────


def build_report(conn: sqlite3.Connection, month: str | None = None) -> MonthReport:
    months = complete_months(conn)
    if not months:
        raise ValueError("No hay meses completos en la base. Corre `finn ingest` primero.")
    month = month or months[-1]
    baseline = [m for m in months if m < month][-BASELINE_MONTHS:]
    window = baseline + [month]
    rows = _spend_rows(conn, window)
    this = [r for r in rows if r["month"] == month]
    nb = max(len(baseline), 1)

    def total_of(rs: list[sqlite3.Row]) -> float:
        return round(sum(r["amount"] for r in rs), 2)

    total = total_of(this)
    by_month: dict[str, float] = defaultdict(float)
    for r in _spend_rows(conn, months + ([month] if month not in months else [])):
        by_month[r["month"]] += r["amount"]
    history = [(m, round(by_month[m], 2)) for m in months if m <= month][-12:]
    baseline_avg = round(sum(by_month[m] for m in baseline) / nb, 2) if baseline else 0.0

    # Categories: this month vs average of the baseline (months without spend count as 0)
    cat_this: dict[str, float] = defaultdict(float)
    cat_base: dict[str, float] = defaultdict(float)
    for r in rows:
        (cat_this if r["month"] == month else cat_base)[r["category"]] += r["amount"]
    categories = sorted(
        (
            CategoryLine(c, round(cat_this.get(c, 0.0), 2), round(cat_base.get(c, 0.0) / nb, 2))
            for c in set(cat_this) | set(cat_base)
            if c != "Reestructura a meses"
        ),
        key=lambda c: -max(c.this_month, c.average),
    )

    # Recurring services over the window
    svc_month: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        if r["is_installment"]:
            continue
        hit = service_of(r["description"])
        if hit:
            svc_month[hit][r["month"]] += r["amount"]
    recurring: list[Recurring] = []
    new_services: list[tuple[str, float]] = []
    prev = baseline[-1] if baseline else None
    for (svc, fam), per_month in svc_month.items():
        present = [m for m in window if per_month.get(m, 0) > 0]
        active_now = month in present or (prev in present and len(present) >= 2)
        if len(present) < 2:
            # Seen once: a one-off charge or a brand-new subscription, not (yet) recurring
            if present == [month]:
                new_services.append((svc, round(per_month[month], 2)))
            continue
        current = per_month.get(month) or per_month[present[-1]]
        earlier = [per_month[m] for m in present if m != month]
        recurring.append(
            Recurring(
                svc, fam, round(current, 2), len(present),
                round(median(earlier), 2) if earlier else None, active_now,
            )
        )  # fmt: skip
    recurring.sort(key=lambda r: (-r.active_now, -r.monthly))

    # Small purchases ("gasto hormiga")
    def small(rs: list[sqlite3.Row]) -> list[sqlite3.Row]:
        return [
            r for r in rs
            if r["type"] == "charge" and 0 < r["amount"] < SMALL_PURCHASE
            and r["category"] in DISCRETIONARY | {"Transporte", "Casetas y estacionamiento"}
            and service_of(r["description"]) is None  # subscriptions have their own cut
        ]  # fmt: skip

    small_this = small(this)
    small_base = small([r for r in rows if r["month"] != month])
    top: dict[str, list[float]] = defaultdict(list)
    for r in small_this:
        top[r["merchant"]].append(r["amount"])
    small_top = sorted(
        ((m, len(v), round(sum(v), 2)) for m, v in top.items()), key=lambda x: (-x[1], -x[2])
    )[:6]

    eat_this = [r for r in this if r["category"] in EATING_OUT and r["amount"] > 0]
    eat_base = [r for r in rows if r["month"] != month and r["category"] in EATING_OUT]

    # Card status and installment plans from the latest statement of each card
    plans: list[Plan] = []
    lump: list[Plan] = []
    balance = limit = pay_no_int = fees_12m = int_12m = 0.0
    latest = conn.execute(
        "SELECT s.* FROM statements s JOIN (SELECT card, MAX(period_start) p FROM statements"
        " GROUP BY card) l ON s.card = l.card AND s.period_start = l.p"
    ).fetchall()
    for st in latest:
        summary = json.loads(st["summary_json"] or "{}")
        balance += summary.get("current_balance") or 0
        limit += summary.get("credit_limit") or 0
        pay_no_int += summary.get("no_interest_payment") or 0
        fees_12m += summary.get("fees_paid_12m") or 0
        int_12m += summary.get("interest_paid_12m") or 0
        cut_month = (st["cut_date"] or st["period_end"])[:7]
        for p in conn.execute(
            "SELECT * FROM installment_plans WHERE statement_id = ?", (st["id"],)
        ):
            k_n = _parse_installment(p["installment"])
            if not k_n:
                continue
            k, n = k_n
            plan = Plan(
                card=st["product"] or st["card"], merchant=p["merchant"],
                original=p["original_amount"], paid_n=k, total_n=n,
                monthly=p["required_payment"] or round(p["original_amount"] / n, 2),
                pending=p["pending_balance"] or 0.0, ends=add_months(cut_month, n - k),
            )  # fmt: skip
            if n == 1 and (p["required_payment"] or 0) == 0 and plan.pending > 0:
                lump.append(plan)
            elif plan.months_left > 0:
                plans.append(plan)
    plans.sort(key=lambda p: -p.pending)

    bank_cost_month = total_of([r for r in this if r["category"] in BANK_COST_CATEGORIES])
    big = sorted(
        (
            (r["date"], r["merchant"], r["amount"], r["type"])
            for r in conn.execute(
                "SELECT * FROM transactions WHERE month = ? AND amount >= 3000"
                " AND type IN ('charge','msi_purchase')",
                (month,),
            )
        ),
        key=lambda x: -x[2],
    )[:5]
    uncategorized = [
        (r["date"], r["description"], r["amount"]) for r in this if r["category"] == "Sin categoría"
    ]

    report = MonthReport(
        month=month, total=total, baseline_avg=baseline_avg, baseline_months=baseline,
        history=history, categories=categories, recurring=recurring,
        small_count=len(small_this), small_total=total_of(small_this),
        small_avg_count=round(len(small_base) / nb, 1), small_avg_total=total_of(small_base) / nb,
        small_top=small_top, eating_out_count=len(eat_this), eating_out_total=total_of(eat_this),
        eating_out_avg_total=total_of(eat_base) / nb, plans=plans, deferred_lump=lump,
        bank_cost_month=bank_cost_month, fees_12m=fees_12m, interest_12m=int_12m,
        balance=balance, credit_limit=limit, pay_no_interest=pay_no_int, big_purchases=big,
        uncategorized=uncategorized, new_services=new_services,
    )  # fmt: skip
    report.insights = _insights(report)
    report.cuts = _cuts(report)
    return report


# ── Insights ──────────────────────────────────────────────────────────────────


def _insights(r: MonthReport) -> list[Insight]:
    out: list[Insight] = []
    label = month_label(r.month)
    if r.baseline_avg:
        pct = r.delta_pct
        tone = "alerta" if pct > 0.15 else "bien" if pct < -0.1 else "ojo"
        word = "más" if pct >= 0 else "menos"
        out.append(Insight(
            tone,
            f"Gastaste {money(r.total)} en {label}: {abs(pct):.0%} {word} que tu promedio",
            f"Tu promedio de los últimos {len(r.baseline_months)} meses es "
            f"{money(r.baseline_avg)}. Al año, ese promedio equivale a "
            f"{money(r.baseline_avg * 12)}.",
        ))  # fmt: skip

    spikes = [
        c for c in r.categories
        if c.diff > 1000 and c.diff > 0.25 * max(c.average, 1) and c.category != "Sin categoría"
    ]  # fmt: skip
    for c in sorted(spikes, key=lambda c: -c.diff)[:3]:
        out.append(Insight(
            "ojo",
            f"{c.category}: {money(c.this_month)} ({money(c.diff)} arriba de lo normal)",
            f"Normalmente gastas {money(c.average)} al mes en esta categoría.",
        ))  # fmt: skip

    if r.eating_out_count:
        days = 30 / r.eating_out_count
        out.append(Insight(
            "ojo" if r.eating_out_total > r.eating_out_avg_total else "bien",
            f"Comiste fuera o pediste comida {r.eating_out_count} veces "
            f"({money(r.eating_out_total)})",
            f"Es una vez cada {days:.1f} días, con un ticket promedio de "
            f"{money(r.eating_out_total / r.eating_out_count)}. Tu promedio mensual en "
            f"restaurantes y delivery es {money(r.eating_out_avg_total)}.",
        ))  # fmt: skip

    if r.small_count:
        out.append(Insight(
            "ojo",
            f"{r.small_count} compras chicas (menos de {money(SMALL_PURCHASE)}) "
            f"sumaron {money(r.small_total)}",
            "Ninguna duele sola, pero juntas son "
            f"{money(r.small_avg_total * 12)} al año a tu ritmo promedio. Las más repetidas: "
            + ", ".join(f"{m} ({n}×)" for m, n, _ in r.small_top[:3]) + ".",
        ))  # fmt: skip

    active = [s for s in r.recurring if s.active_now]
    if active:
        out.append(Insight(
            "ojo",
            f"Pagas {len(active)} servicios recurrentes: {money(r.recurring_monthly)} al mes",
            f"Son {money(r.recurring_monthly * 12)} al año, aunque no hagas nada.",
        ))  # fmt: skip
    for s in active:
        if _price_jump(s):
            usage = s.family == "Infraestructura"
            out.append(Insight(
                "ojo" if usage else "alerta",
                f"{s.service} subió a {money(s.monthly)} al mes",
                f"Antes pagabas alrededor de {money(s.previous_typical or 0)}. "
                + ("Cobra por uso: revisa qué proyecto lo está haciendo crecer."
                   if usage else "Revisa si cambiaste de plan o si te están cobrando dos veces."),
            ))  # fmt: skip

    if r.new_services:
        out.append(Insight(
            "ojo",
            "Cargos nuevos este mes: "
            + ", ".join(f"{s} {money(a)}" for s, a in sorted(r.new_services, key=lambda x: -x[1])),
            "No aparecían en los meses anteriores. Si es una suscripción, confirma que la "
            "quieres antes de que se vuelva un cargo fijo; si fue un pago único, ignóralo.",
        ))  # fmt: skip

    work = sum(c.average for c in r.categories if c.category in ("Software e IA", "Publicidad"))
    if work > 3000:
        out.append(Insight(
            "ojo",
            f"Software, IA y publicidad: {money(work)} al mes en promedio",
            "Si son herramientas de tu negocio, llévalas en una tarjeta aparte y pide factura: "
            "así no se mezclan con tu gasto personal y pueden ser deducibles.",
        ))  # fmt: skip

    if r.plans:
        last = max(r.plans, key=lambda p: p.ends)
        out.append(Insight(
            "alerta" if r.committed_monthly > 0.15 * max(r.baseline_avg, 1) else "ojo",
            f"Ya debes {money(sum(p.pending for p in r.plans))} a meses: "
            f"{money(r.committed_monthly)} al mes comprometidos",
            f"Son {len(r.plans)} compras diferidas; la última termina en "
            f"{month_label(last.ends)} ({last.merchant}). Cada nueva compra a meses se suma "
            "a este cargo fijo.",
        ))  # fmt: skip
    for p in r.deferred_lump:
        out.append(Insight(
            "alerta",
            f"Tienes {money(p.pending)} de \"compre ahora, pague después\" pendiente",
            f"Es la compra de {p.merchant}. Se cobra de un solo golpe: confirma en la app de "
            "BBVA la fecha para que no te tome por sorpresa.",
        ))  # fmt: skip

    if r.interest_12m < 1000 and r.bank_cost_month == 0:
        out.append(Insight(
            "bien",
            "No pagaste intereses este mes",
            f"En los últimos 12 meses pagaste {money(r.interest_12m)} de intereses y "
            f"{money(r.fees_12m)} de comisiones. Sigue cubriendo el \"pago para no generar "
            "intereses\": la tasa de tu tarjeta ronda 47% anual.",
        ))  # fmt: skip
    elif r.bank_cost_month:
        out.append(Insight(
            "alerta",
            f"Le pagaste {money(r.bank_cost_month)} al banco en intereses y comisiones",
            "Es dinero que no compra nada. Paga siempre el \"pago para no generar intereses\" "
            "antes de la fecha límite.",
        ))  # fmt: skip

    if r.credit_limit:
        use = r.balance / r.credit_limit
        out.append(Insight(
            "alerta" if use > 0.5 else "ojo" if use > 0.3 else "bien",
            f"Usas {use:.0%} de tu línea de crédito ({money(r.balance)} de "
            f"{money(r.credit_limit)})",
            "Arriba de 30% empieza a pesar en tu historial crediticio.",
        ))  # fmt: skip
    return out


# ── Cuts ──────────────────────────────────────────────────────────────────────


def _price_jump(s: Recurring) -> bool:
    return (
        bool(s.previous_typical)
        and s.monthly > 1.4 * (s.previous_typical or 0)
        and (s.monthly - (s.previous_typical or 0) > 200)
    )


def _cuts(r: MonthReport) -> list[Cut]:
    cuts: list[Cut] = []
    active = [s for s in r.recurring if s.active_now]
    dropped: set[str] = set()

    by_family: dict[str, list[Recurring]] = defaultdict(list)
    for s in active:
        by_family[s.family].append(s)
    for fam, svcs in by_family.items():
        if fam not in OVERLAP_FAMILIES or len(svcs) < 2:
            continue
        svcs = sorted(svcs, key=lambda s: -s.monthly)
        drop = svcs[1:]
        dropped.update(s.service for s in drop)
        names = " y ".join(s.service for s in drop)
        cuts.append(Cut(
            f"{fam}: quédate con uno ({svcs[0].service}) y cancela {names}",
            "Pagas " + ", ".join(f"{s.service} {money(s.monthly)}" for s in svcs)
            + ". Si de verdad usas ambos, al menos rota: uno al mes.",
            round(sum(s.monthly for s in drop), 2),
            "Fácil",
            {"kind": "drop", "services": [s.service for s in drop]},
        ))  # fmt: skip

    for s in active:
        if _price_jump(s) and s.service not in dropped and s.family != "Infraestructura":
            cuts.append(Cut(
                f"Regresa {s.service} a su plan anterior",
                f"Pasó de {money(s.previous_typical or 0)} a {money(s.monthly)} al mes.",
                round(s.monthly - (s.previous_typical or 0), 2),
                "Fácil",
                {"kind": "service_max", "service": s.service,
                 "max": round((s.previous_typical or 0) * 1.1, 2)},
            ))  # fmt: skip

    cat = {c.category: c for c in r.categories}
    rest = cat.get("Restaurantes y bares")
    if rest and rest.average > 2000:
        cap = round(rest.average * 0.7, -2)
        cuts.append(Cut(
            f"Tope de {money(cap)} al mes para restaurantes y bares",
            f"Hoy promedias {money(rest.average)}. Bajar 30% es más o menos una salida "
            "menos por semana.",
            round(rest.average - cap, 2),
            "Media",
            {"kind": "category_max", "category": "Restaurantes y bares", "max": cap},
        ))  # fmt: skip
    deli = cat.get("Delivery")
    if deli and deli.average > 500:
        cuts.append(Cut(
            "Delivery solo una vez por semana",
            f"Promedias {money(deli.average)} al mes en apps de comida; además de la comida "
            "pagas envío, servicio y propina.",
            round(deli.average * 0.5, 2),
            "Media",
            {"kind": "category_max", "category": "Delivery", "max": round(deli.average * 0.5, 2)},
        ))  # fmt: skip
    if r.small_avg_total > 1000:
        cuts.append(Cut(
            "Reduce a la mitad las compras chicas",
            f"Promedias {r.small_avg_count:.0f} compras de menos de {money(SMALL_PURCHASE)} al "
            f"mes ({money(r.small_avg_total)}). Antes de cada una, pregúntate si la "
            "planeabas.",
            round(r.small_avg_total * 0.5, 2),
            "Media",
            {"kind": "small_max", "max": round(r.small_avg_total * 0.5, 2)},
        ))  # fmt: skip
    ia = [s for s in active if s.family == "IA creativa"]
    if ia:
        cuts.append(Cut(
            "Pausa las herramientas de IA creativa que no usaste este mes",
            "Activas: " + ", ".join(f"{s.service} {money(s.monthly)}" for s in ia)
            + ". Se pueden reactivar el día que tengas un proyecto.",
            round(sum(s.monthly for s in ia), 2),
            "Fácil",
            {"kind": "drop", "services": [s.service for s in ia]},
        ))  # fmt: skip
    return sorted(cuts, key=lambda c: -c.monthly_saving)
