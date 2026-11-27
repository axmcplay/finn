"""Engine commands for onboarding: init, doctor, recategorize, sugerir-topes, JSON outputs."""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner

from bankparser.models import ParseResult, StatementInfo, Transaction, TransactionType
from finn.caps import _typical, suggest_caps
from finn.cli import main
from finn.doctor import FAIL, OK, run_checks
from finn.rules import load_user_rules
from finn.store import connect, recategorize, save_statement
from finn.story import cycles, load_plan, primary_card


@pytest.fixture(autouse=True)
def _no_user_rules():  # type: ignore[no-untyped-def]
    load_user_rules(Path("/nonexistent"))
    yield
    load_user_rules(Path("/nonexistent"))


def _result(start: date, card: str = "1234") -> ParseResult:
    info = StatementInfo(bank="BBVA", account_number=card, period_start=start,
                         period_end=date(start.year, start.month, 28))  # fmt: skip
    day = date(start.year, start.month, 3)
    txs = [
        Transaction(date=day, description="LA ESQUINITA DE JUAN", amount=250.0,
                    tx_type=TransactionType.CHARGE),
        Transaction(date=day, description="OXXO CENTRO", amount=80.0,
                    tx_type=TransactionType.CHARGE),
        Transaction(date=day, description="BMOVIL.PAGO TDC", amount=-5000.0,
                    tx_type=TransactionType.PAYMENT),
    ]  # fmt: skip
    return ParseResult(info=info, transactions=txs)


def _db(tmp_path: Path) -> sqlite3.Connection:
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(b"x")
    conn = connect(tmp_path / "data" / "finn.db")
    for m in (9, 10, 11):
        save_statement(conn, pdf, _result(date(2026, m, 1)), "Tarjeta Oro")
    save_statement(conn, pdf, _result(date(2026, 11, 1), card="9999"), "Tarjeta Azul")
    return conn


def _cat(conn: sqlite3.Connection, merchant: str) -> set[str]:
    rows = conn.execute("SELECT category FROM transactions WHERE merchant = ?", (merchant,))
    return {r[0] for r in rows}


# ---------------------------------------------------------------- recategorize


def test_recategorize_applies_new_user_rules(tmp_path: Path) -> None:
    conn = _db(tmp_path)
    assert _cat(conn, "La Esquinita De Juan") == {"Sin categoría"}
    rules = tmp_path / "reglas.toml"
    rules.write_text('[[reglas]]\ncategoria = "Restaurantes y bares"\npatron = "ESQUINITA"\n')
    load_user_rules(rules)

    preview = recategorize(conn, apply=False)
    assert preview == [{"merchant": "La Esquinita De Juan", "old": "Sin categoría",
                        "new": "Restaurantes y bares", "count": 4}]  # fmt: skip
    assert _cat(conn, "La Esquinita De Juan") == {"Sin categoría"}  # dry run wrote nothing

    recategorize(conn)
    assert _cat(conn, "La Esquinita De Juan") == {"Restaurantes y bares"}
    assert recategorize(conn) == []  # idempotent


def test_recategorize_keeps_labels_and_forced_types(tmp_path: Path) -> None:
    conn = _db(tmp_path)
    runner = CliRunner()
    db = str(tmp_path / "data" / "finn.db")
    runner.invoke(main, ["--db", db, "label", "Oxxo Centro", "Café y antojos"])
    assert recategorize(conn) == []
    assert _cat(conn, "Oxxo Centro") == {"Café y antojos"}
    paid = conn.execute("SELECT category, is_spend FROM transactions WHERE type = 'payment'")
    assert {tuple(r) for r in paid} == {("Pago de tarjeta", 0)}


# ---------------------------------------------------------------- primary card


def test_primary_card_from_plan_by_name_or_digits(tmp_path: Path) -> None:
    conn = _db(tmp_path)
    assert primary_card(conn) == "1234"  # most statements
    assert primary_card(conn, "Tarjeta Azul") == "9999"
    assert primary_card(conn, "tarjeta azul") == "9999"
    assert primary_card(conn, "9999") == "9999"
    assert primary_card(conn, "No existe") == "1234"
    assert [k for k, _, _ in cycles(conn, "9999")] == ["2026-11"]


# ---------------------------------------------------------------- caps


def test_typical_drops_only_high_outliers() -> None:
    assert _typical([100, 110, 90, 105, 95, 1000]) == [100, 110, 90, 105, 95]
    assert _typical([5, 5000]) == [5, 5000]  # too few cycles to judge


def test_suggest_caps_per_bucket(tmp_path: Path) -> None:
    conn = _db(tmp_path)
    plan = load_plan(tmp_path / "no-plan.toml")
    plan["topes"]["bolsa"] = 500
    out = suggest_caps(conn, plan)
    assert out["cycles"] == ["2026-09", "2026-10", "2026-11"]
    bolsa = next(b for b in out["buckets"] if b["key"] == "bolsa")
    # Oro cycles: 330 each (taquería + Oxxo); the Azul statement adds 330 inside November
    assert bolsa["median"] == 330.0
    assert bolsa["last"] == 660.0
    assert bolsa["suggested"] == 300.0
    assert bolsa["current_cap"] == 500


# ---------------------------------------------------------------- CLI


def test_init_creates_templates_without_overwriting(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    res = runner.invoke(main, ["init"])
    assert res.exit_code == 0, res.output
    for name in ("plan.toml", "reglas.toml", "perfil.md"):
        assert (tmp_path / "data" / name).is_file()
    assert (tmp_path / "Estados de cuenta").is_dir()
    assert not (tmp_path / "data" / "finn.db").exists()  # init does not create the database
    load_plan(tmp_path / "data" / "plan.toml")  # template is valid TOML
    assert load_user_rules(tmp_path / "data" / "reglas.toml") == 0

    (tmp_path / "data" / "plan.toml").write_text("[ingreso]\nmensual = 1\n")
    runner.invoke(main, ["init"])
    assert "mensual = 1" in (tmp_path / "data" / "plan.toml").read_text()


def test_doctor_reports_without_writing(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".gitignore").write_text("data/\nEstados de cuenta/\n*.pdf\n")
    checks = run_checks(tmp_path, tmp_path / "data" / "finn.db", tmp_path / "Estados de cuenta")
    by_name = {c.name: c for c in checks}
    assert by_name["Privacidad"].status == OK
    assert by_name["Perfil"].status == FAIL
    assert not (tmp_path / "data").exists()

    res = CliRunner().invoke(main, ["doctor", "--json"])
    assert res.exit_code == 1
    assert any(c["name"] == "Perfil" for c in json.loads(res.output))


def test_doctor_flags_broken_plan_and_open_gitignore(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "plan.toml").write_text("[topes\n")
    checks = {c.name: c for c in run_checks(tmp_path, data / "finn.db", tmp_path / "x")}
    assert checks["plan.toml"].status == FAIL
    assert checks["Privacidad"].status == FAIL


def test_json_outputs(tmp_path: Path) -> None:
    _db(tmp_path)
    db = str(tmp_path / "data" / "finn.db")
    runner = CliRunner()
    pending = json.loads(runner.invoke(main, ["--db", db, "pending", "--json"]).output)
    assert pending[0]["merchant"] == "La Esquinita De Juan"
    assert pending[0]["total"] == 1000.0
    assert {"n", "raw", "first", "last"} <= set(pending[0])
    months = json.loads(runner.invoke(main, ["--db", db, "months", "--json"]).output)
    assert [m["month"] for m in months] == ["2026-09", "2026-10", "2026-11"]
    cats = json.loads(runner.invoke(main, ["--db", db, "categories", "--json"]).output)
    assert {c["category"] for c in cats} == {"Sin categoría", "Tiendas de conveniencia"}
    caps = json.loads(
        runner.invoke(main, ["--db", db, "sugerir-topes", "--plan", "x.toml", "--json"]).output
    )
    assert caps["cycles"] == ["2026-09", "2026-10", "2026-11"]
