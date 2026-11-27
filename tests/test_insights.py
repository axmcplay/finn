"""Tests for the monthly insight engine and HTML report, on a synthetic database."""

import json
import sqlite3
from pathlib import Path

import pytest

from finn.insights import add_months, build_report, complete_months
from finn.report import render
from finn.store import connect

MONTHS = ["2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]


def _tx(conn, month, desc, amount, category, *, type_="charge", spend=True, inst=False):
    conn.execute(
        "INSERT INTO transactions (statement_id, date, month, description, merchant, amount,"
        " type, category, installment, is_spend, is_installment) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("1234:x", f"{month}-10", month, desc, desc.title(), amount, type_, category,
         "", int(spend), int(inst)),
    )  # fmt: skip


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    c = connect(tmp_path / "finn.db")
    summary = {"current_balance": 50000, "credit_limit": 100000, "no_interest_payment": 30000,
               "fees_paid_12m": 0, "interest_paid_12m": 0}  # fmt: skip
    c.execute(
        "INSERT INTO statements (id, file, file_sha256, card, product, period_start, period_end,"
        " cut_date, summary_json) VALUES (?,?,?,?,?,?,?,?,?)",
        ("1234:x", "f.pdf", "sha", "1234", "Tarjeta Oro", "2026-03-22", "2026-11-21",
         "2026-11-21", json.dumps(summary)),
    )  # fmt: skip
    for m in MONTHS:
        _tx(c, m, "REST LA FONDA", 5000, "Restaurantes y bares")
        _tx(c, m, "NETFLIX", 269, "Streaming y apps")
        _tx(c, m, "OXXO CENTRO", 80, "Tiendas de conveniencia")
        _tx(c, m, "OXXO CENTRO", 90, "Tiendas de conveniencia")
        _tx(c, m, "TELCEL MEXICO CR", 498, "Telefonía e internet")
        _tx(c, m, "BAIT", 230, "Telefonía e internet")
        _tx(c, m, "ANTHROPIC* CLAUDE SUB", 3700 if m == "2026-10" else 1730, "Software e IA")
        _tx(c, m, "BMOVIL.PAGO TDC", -9000, "Pago de tarjeta", type_="payment", spend=False)
    _tx(c, "2026-10", "TRIP.COM", 9000, "Viajes")
    c.execute(
        "INSERT INTO installment_plans (statement_id, purchase_date, merchant, original_amount,"
        " installment, pending_balance, required_payment) VALUES"
        " ('1234:x','2026-04-01','Macstore',36000,'8 de 20',21600,1800),"
        " ('1234:x','2026-04-02','Macstore',9999,'1 de 1',9999,0)"
    )
    c.commit()
    return c


def test_add_months() -> None:
    assert add_months("2026-11", 3) == "2027-02"
    assert add_months("2026-01", -1) == "2025-12"


def test_complete_months_excludes_partial_edges(conn: sqlite3.Connection) -> None:
    months = complete_months(conn)
    assert months[0] == "2026-04" and months[-1] == "2026-10"


def test_totals_and_baseline(conn: sqlite3.Connection) -> None:
    r = build_report(conn, "2026-10")
    base = 5000 + 269 + 80 + 90 + 498 + 230 + 1730
    assert r.baseline_avg == pytest.approx(base)
    assert r.total == pytest.approx(base - 1730 + 3700 + 9000)
    assert r.baseline_months == MONTHS[:-1]
    assert r.delta_pct > 0.15


def test_payments_never_count_as_spending(conn: sqlite3.Connection) -> None:
    r = build_report(conn, "2026-10")
    assert all(c.category != "Pago de tarjeta" for c in r.categories)


def test_detects_spike_price_jump_and_duplicates(conn: sqlite3.Connection) -> None:
    r = build_report(conn, "2026-10")
    titles = " ".join(i.title for i in r.insights)
    assert "Viajes" in titles
    assert "Claude subió" in titles
    cut_titles = [c.title for c in r.cuts]
    assert any("Celular" in t and "Bait" in t for t in cut_titles)
    assert any("Regresa Claude" in t for t in cut_titles)
    # Bait is dropped by the duplicate cut, so it can't also be counted as a price cut
    assert sum("Bait" in t for t in cut_titles) == 1


def test_installments_and_buy_now_pay_later(conn: sqlite3.Connection) -> None:
    r = build_report(conn, "2026-10")
    assert r.committed_monthly == 1800
    assert r.plans[0].months_left == 12 and r.plans[0].ends == "2027-11"
    assert r.deferred_lump[0].pending == 9999


def test_small_purchases(conn: sqlite3.Connection) -> None:
    r = build_report(conn, "2026-10")
    assert r.small_count == 2 and r.small_total == 170


def test_render_is_self_contained_html(conn: sqlite3.Connection) -> None:
    html = render(build_report(conn, "2026-10"), cards="Tarjeta Oro")
    assert html.startswith("<!doctype html>")
    assert "Octubre 2026" in html and "Qué recortar" in html
    assert "http://" not in html and "https://" not in html  # no external assets


def test_empty_database_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_report(connect(tmp_path / "empty.db"))


def test_one_off_charge_is_new_not_recurring(conn: sqlite3.Connection) -> None:
    _tx(conn, "2026-10", "MIDJOURNEY INC.", 1500, "Software e IA")
    conn.commit()
    r = build_report(conn, "2026-10")
    assert ("Midjourney", 1500) in r.new_services
    assert all(s.service != "Midjourney" for s in r.recurring)
    assert all("Midjourney" not in c.title + c.detail for c in r.cuts)


def test_snapshot_checks_last_months_goals(conn: sqlite3.Connection) -> None:
    from finn.snapshot import build_snapshot

    s = build_snapshot(conn)
    assert s["months"][-1] == "2026-10"
    goals = {g["title"]: g for g in s["reports"]["2026-10"]["goals"]}
    # September suggested dropping Bait (duplicate phone line); October still paid it
    bait = next(g for t, g in goals.items() if "Bait" in t)
    assert bait["met"] is False and bait["actual"] == 230
    assert all(t["is_spend"] in (True, False) for t in s["transactions"])
    cycle = s["cycles"][0]
    assert cycle["id"] == "1234:x" and cycle["cut_date"] == "2026-11-21"
    assert cycle["no_interest_payment"] == 30000 and cycle["previous_due"] is None
    assert all("statement_id" in t for t in s["transactions"])
    json.dumps(s)  # serializable
