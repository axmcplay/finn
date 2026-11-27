"""Tests for Finn's cleaning/categorization layer and the BBVA parser fixes."""

from datetime import date

import pytest

from bankparser.models import StatementInfo, Transaction, TransactionType
from bankparser.parsers.bbva import BBVAParser
from finn.categorize import categorize
from finn.clean import clean_description, merchant_name

T = TransactionType


def tx(desc: str, amount: float, tx_type: T = T.CHARGE, installment: str = "") -> Transaction:
    return Transaction(
        date=date(2026, 8, 7),
        description=desc,
        amount=amount,
        tx_type=tx_type,
        installment=installment,
    )


# ── Cleaning ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "raw, clean",
    [
        ("NETFLIX ; Tarjeta Digital ***2601", "NETFLIX"),
        ("16 DE 18 WALMART CASHI VENTA E ; Tarjeta Digital ***260", "WALMART CASHI VENTA E"),
        ("02 DE 03 02 DE 03 MERPAGO*OLIE", "MERPAGO*OLIE"),
        ("MACSTORE CIB II A 20 MESES S/I ; Tarjeta Digital ***2601", "MACSTORE CIB II"),
        ("CCP PASEO ACOXPA A 03 MSI", "CCP PASEO ACOXPA"),
        ("ADM.TAR.TIT. 1 DE 03", "ADM.TAR.TIT."),
        ("WALMART CASHI VENTA EN LI ; Ta", "WALMART CASHI VENTA EN LI"),
    ],
)
def test_clean_description(raw: str, clean: str) -> None:
    assert clean_description(raw) == clean


def test_merchant_name_strips_processor_and_store_number() -> None:
    assert merchant_name("DLO*UBER EATS ; Tarjeta Digital ***2601") == "Uber Eats"
    assert merchant_name("GASOL E 09533") == "Gasol E"


# ── Categorization & what counts as spending ──────────────────────────────────


@pytest.mark.parametrize(
    "desc, category",
    [
        ("DLO*UBER EATS ; Tarjeta Digital ***2601", "Delivery"),
        ("DLO*UBER RIDES ; Tarjeta Digital ***2601", "Transporte"),
        ("ANTHROPIC* CLAUDE SUB ; Tarjeta Digital ***2601", "Software e IA"),
        ("OXXOHERNAN CORTES", "Tiendas de conveniencia"),
        ("REST FOND ARGENTINA TE", "Restaurantes y bares"),
        ("MERPAGO*KEVINYAIRMART", "Pagos a personas"),
        ("SOMETHING UNKNOWN", "Sin categoría"),
    ],
)
def test_categories(desc: str, category: str) -> None:
    assert categorize(tx(desc, 100)).category == category


def test_installment_counts_but_full_msi_purchase_does_not() -> None:
    purchase = categorize(tx("MACSTORE CIB II A 20 MESES S/I", 36000, T.MSI_PURCHASE))
    monthly = categorize(tx("05 DE 20 MACSTORE CIB II", 1800, T.MSI, "05 DE 20"))
    assert not purchase.is_spend
    assert monthly.is_spend and monthly.is_installment
    assert monthly.category == purchase.category == "Compras"


def test_restructured_balance_installments_not_double_counted() -> None:
    inst = categorize(tx("03 DE 06 ABONO POR TRASP.", 1500, T.MSI, "03 DE 06"))
    offset = categorize(tx("ABONO POR TRASPASO A PROMOCION", -88, T.MSI_ADJUSTMENT))
    assert not inst.is_spend
    assert offset.is_spend  # undoes the original charge


def test_payments_are_not_spend() -> None:
    assert not categorize(tx("BMOVIL.PAGO TDC", -5000, T.PAYMENT)).is_spend


# ── BBVA parser fixes ─────────────────────────────────────────────────────────


@pytest.fixture
def parser() -> BBVAParser:
    return BBVAParser()


@pytest.mark.parametrize(
    "desc, is_minus, installment, expected",
    [
        ("MERPAGO*MACSTOREONLINE", True, "", T.CREDIT),  # refund, not a payment
        ("BMOVIL.PAGO TDC", True, "", T.PAYMENT),
        ("PENALIZACION POR PAGO TARDIO", False, "", T.FEE),
        ("ADMINISTRACION TARJ. TITULAR", False, "", T.FEE),
        ("ADM.TAR.TIT. 1 DE 03", False, "1 DE 03", T.FEE),
        ("ABONO POR TRASPASO A PROMOCION", True, "", T.MSI_ADJUSTMENT),
        ("03 DE 06 ABONO POR TRASP.", False, "03 DE 06", T.MSI),
    ],
)
def test_classify(parser, desc, is_minus, installment, expected) -> None:  # type: ignore[no-untyped-def]
    assert parser._classify(desc, is_minus, installment) == expected


def test_summary_extraction(parser: BBVAParser) -> None:
    text = (
        "Periodo: 22-jul-2026 al 21-ago-2026\n"
        "Cargos regulares (no a meses) + $36,383.29\n"
        "Cargos compras a meses (capital)7 + $5,952.00\n"
        "Monto de intereses8 + $0.00\n"
        "Pagos y abonos - $50,967.53\n"
        "Saldo cargo a meses: $67,893.09\n"
    )
    info = parser._extract_info(text)
    assert info.regular_charges_total == 36383.29
    assert info.installment_charges_total == 5952.00
    assert info.interest_total == 0.0
    assert info.payments_total == 50967.53
    assert info.installment_balance == 67893.09


def test_deferred_purchase_marked_by_new_plan_in_period(parser: BBVAParser) -> None:
    info = StatementInfo(period_start=date(2026, 3, 22), period_end=date(2026, 4, 21))
    regular = [tx("MACSTORE CIB II", 9999, T.CHARGE), tx("OXXO", 88, T.CHARGE)]
    plans = [
        Transaction(
            date=date(2026, 4, 2),
            description="MACSTORE CIB II",
            amount=9999,
            tx_type=T.MSI,
            installment="1 de 1",
        ),
        # stale plan from an earlier period must not capture a same-amount charge
        Transaction(
            date=date(2025, 8, 31),
            description="UBER",
            amount=88,
            tx_type=T.MSI,
            installment="1 de 1",
        ),
    ]
    parser._mark_deferred_purchases(regular, plans, info)
    assert regular[0].tx_type == T.MSI_PURCHASE
    assert regular[1].tx_type == T.CHARGE


def test_validation_flags_mismatch(parser: BBVAParser) -> None:
    info = StatementInfo(regular_charges_total=100.0)
    assert parser._validate(info, [tx("A", 100)]) == []
    assert parser._validate(info, [tx("A", 90)])
