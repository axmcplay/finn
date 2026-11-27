"""Story: small-purchase behavior per billing cycle, budget vs caps, plan events."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from finn.store import connect
from finn.story import advice, buckets, build_stories, event_plan, load_plan, metrics

PLAN = """
[ingreso]
tope_tarjeta = 30000

[topes]
bolsa = 1000
super = 3000

[[eventos]]
nombre = "Playa"
mes = "2026-12"
desde = "2026-11"
presupuesto = 6000
partidas = [["Vuelo", 6000]]

[notas."2026-11"]
contexto = "Corte de prueba"
consejos = ["Paga el total"]
"""


def _st(c: sqlite3.Connection, sid: str, start: str, end: str) -> None:
    c.execute(
        "INSERT INTO statements (id, file, file_sha256, card, product, period_start, period_end,"
        " cut_date, summary_json) VALUES (?,?,?,?,?,?,?,?,?)",
        (sid, "f.pdf", "sha", "1234", "Tarjeta Oro", start, end, end, "{}"),
    )


def _tx(c: sqlite3.Connection, sid: str, day: str, merchant: str, amount: float, cat: str,
        inst: int = 0) -> None:  # fmt: skip
    c.execute(
        "INSERT INTO transactions (statement_id, date, month, description, merchant, amount,"
        " type, category, installment, is_spend, is_installment) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (sid, day, day[:7], merchant, merchant, amount, "charge", cat, "", 1, inst),
    )


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    c = connect(tmp_path / "finn.db")
    _st(c, "a", "2026-09-22", "2026-10-21")
    _st(c, "b", "2026-10-22", "2026-11-21")
    _tx(c, "a", "2026-10-04", "Rest Uno", 400, "Restaurantes y bares")
    # Sunday 2026-11-08: a chain of three small purchases
    _tx(c, "b", "2026-11-08", "Rest Dos", 600, "Restaurantes y bares")
    _tx(c, "b", "2026-11-08", "Uber Eats", 300, "Delivery")
    _tx(c, "b", "2026-11-08", "Oxxo Centro", 90, "Tiendas de conveniencia")
    _tx(c, "b", "2026-11-10", "Liverpool", 2500, "Compras")  # big: bolsa, not small
    _tx(c, "b", "2026-11-11", "Superama", 500, "Súper y despensa")  # súper is not small spend
    _tx(c, "b", "2026-11-12", "Macstore", 1800, "Compras", inst=1)
    c.commit()
    return c


def test_metrics_counts_small_discretionary_only(conn: sqlite3.Connection) -> None:
    from finn.story import _rows

    m = metrics(_rows(conn, "2026-10-22", "2026-11-21"), "2026-10-22", "2026-11-21")
    assert m["total"] == 990 and m["count"] == 3
    assert m["chain_days"] == 1 and m["worst_day"]["date"] == "2026-11-08"
    assert m["dow"][6] == 990 and m["sundays_with_spend"] == 1
    assert m["uber_eats"] == {"count": 1, "total": 300}
    assert m["outings"] == 1


def test_stories_compare_cycles_and_budget(conn: sqlite3.Connection, tmp_path: Path) -> None:
    path = tmp_path / "plan.toml"
    path.write_text(PLAN, encoding="utf-8")
    stories = build_stories(conn, load_plan(path))
    assert list(stories) == ["2026-11"]  # the first cycle has nothing to compare against
    st = stories["2026-11"]
    assert st["previous"]["total"] == 400
    lines = {b["key"]: b for b in st["budget"]}
    assert lines["bolsa"]["actual"] == 3490 and lines["bolsa"]["cap"] == 1000
    assert lines["mensualidades"]["actual"] == 1800
    assert lines["viajes"]["cap"] == 3000  # half of the trip, set aside in november
    titles = [a["title"] for a in st["advice"]]
    assert any("bolsa libre" in t for t in titles)
    assert any("Uber Eats" in t for t in titles)
    assert st["notes"] == {"context": "Corte de prueba", "tips": ["Paga el total"]}
    json.dumps(stories)


def test_event_plan_spreads_budget_until_the_trip() -> None:
    plan = {"eventos": [{"nombre": "Playa", "mes": "2027-01", "desde": "2026-12",
                         "presupuesto": 9000}]}  # fmt: skip
    assert event_plan(plan, "2026-12")[0]["monthly"] == 4500
    assert event_plan(plan, "2027-02")[0]["monthly"] == 0


def test_missing_plan_is_empty(tmp_path: Path) -> None:
    assert load_plan(tmp_path / "nope.toml")["eventos"] == []


def test_plan_rubros_rename_and_take_over_default_buckets() -> None:
    plan = load_plan(Path("missing.toml"))
    default = buckets(plan)
    assert "trabajo" in default and "negocio" not in default

    plan["rubros"] = {
        "negocio": {"nombre": "Mi negocio", "categorias": ["Software e IA", "Publicidad"]},
        "super": {"nombre": "Comida en casa", "categorias": ["Súper y despensa"]},
        "hijos": {"nombre": "Hijos", "categorias": ["Escuela"]},
    }
    keys = list(buckets(plan))
    assert "trabajo" not in keys
    assert keys.index("negocio") == list(default).index("trabajo")  # takes its place
    assert buckets(plan)["super"][0] == "Comida en casa"
    assert keys.index("hijos") == keys.index("viajes") - 1


def test_outing_goal_comes_from_plan() -> None:
    cur = {"outings": 6, "outing_avg": 500.0, "chain_days": 0, "worst_day": None,
           "sundays_with_spend": 0, "sundays": 4, "dow": [0] * 7,
           "uber_eats": {"count": 0, "total": 0}, "total": 0}  # fmt: skip
    tips = advice(cur, None, [], [], "2026-12", {"salidas_por_corte": 2, "tope_por_salida": 600})
    assert tips[0]["title"] == "6 días de salida: bájalos a 2"
    assert "$600" in tips[0]["detail"] and "$2,000" in tips[0]["detail"]
