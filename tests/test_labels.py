"""Manual merchant labels: applied to stored rows and to future imports."""

from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner

from bankparser.models import ParseResult, StatementInfo, Transaction, TransactionType
from finn.cli import main
from finn.rules import load_user_rules, match_category
from finn.store import connect, labels, save_statement, set_label


def _result() -> ParseResult:
    info = StatementInfo(bank="BBVA", account_number="1234", period_start=date(2026, 10, 1))
    txs = [
        Transaction(date=date(2026, 10, 3), description="KIOSKOS MIX", amount=300.0,
                    tx_type=TransactionType.CHARGE),
        Transaction(date=date(2026, 10, 4), description="UN REGALO DE DIOS", amount=1230.0,
                    tx_type=TransactionType.CHARGE),
        Transaction(date=date(2026, 10, 5), description="BMOVIL.PAGO TDC", amount=-5000.0,
                    tx_type=TransactionType.PAYMENT),
    ]  # fmt: skip
    return ParseResult(info=info, transactions=txs)


def _cats(conn) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return {r["merchant"]: r["category"] for r in conn.execute("SELECT * FROM transactions")}


def test_label_updates_stored_rows_and_future_imports(tmp_path: Path) -> None:
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(b"x")
    conn = connect(tmp_path / "finn.db")
    save_statement(conn, pdf, _result(), "Oro")
    assert _cats(conn)["Un Regalo De Dios"] == "Sin categoría"

    assert set_label(conn, "un regalo de dios", "Regalos") == 1  # case-insensitive
    assert _cats(conn)["Un Regalo De Dios"] == "Regalos"

    save_statement(conn, pdf, _result(), "Oro")  # re-import keeps the label
    assert _cats(conn)["Un Regalo De Dios"] == "Regalos"
    assert labels(conn) == {"un regalo de dios": "Regalos"}


def test_label_never_overrides_payments(tmp_path: Path) -> None:
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(b"x")
    conn = connect(tmp_path / "finn.db")
    save_statement(conn, pdf, _result(), "Oro")
    merchant = next(m for m, c in _cats(conn).items() if c == "Pago de tarjeta")
    assert set_label(conn, merchant, "Compras") == 0
    assert _cats(conn)[merchant] == "Pago de tarjeta"


def test_new_rules() -> None:
    assert match_category("KIOSKOS MIX") == "Tiendas de conveniencia"
    assert match_category("FIX FERR CENTRO") == "Compras"
    assert match_category("PEMEX ESTACION 1234") == "Gasolina y auto"


def test_user_rules_extend_generic_ones(tmp_path: Path) -> None:
    rules = tmp_path / "reglas.toml"
    rules.write_text(
        '[[reglas]]\ncategoria = "Restaurantes y bares"\npatron = "LA ESQUINITA|DON PEPE"\n'
        '[[reglas]]\ncategoria = "Compras"\npatron = "OXXO"\n',
        encoding="utf-8",
    )
    try:
        assert load_user_rules(rules) == 2
        assert match_category("LA ESQUINITA CDMX") == "Restaurantes y bares"
        assert match_category("OXXO CENTRO") == "Tiendas de conveniencia"  # generic wins
    finally:
        load_user_rules(tmp_path / "missing.toml")
    assert match_category("LA ESQUINITA CDMX") is None


def test_user_rules_reject_bad_patterns(tmp_path: Path) -> None:
    rules = tmp_path / "reglas.toml"
    rules.write_text('[[reglas]]\ncategoria = "X"\npatron = "("\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Regla inválida"):
        load_user_rules(rules)
    load_user_rules(tmp_path / "missing.toml")


def test_cli_pending_and_label(tmp_path: Path) -> None:
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(b"x")
    db = tmp_path / "finn.db"
    save_statement(connect(db), pdf, _result(), "Oro")
    runner = CliRunner()
    out = runner.invoke(main, ["--db", str(db), "pending"]).output
    assert "Un Regalo De Dios" in out
    out = runner.invoke(main, ["--db", str(db), "label", "Un Regalo De Dios", "Regalos"]).output
    assert "categoría nueva" in out and "1 movimientos" in out
    out = runner.invoke(main, ["--db", str(db), "pending"]).output
    assert "Todo está categorizado" in out
