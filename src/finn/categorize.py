"""Turn parsed transactions into categorized, analysis-ready rows."""

from __future__ import annotations

from dataclasses import dataclass

from bankparser.models import Transaction, TransactionType
from finn.clean import clean_description, merchant_name
from finn.rules import PERSON_RAIL, match_category

T = TransactionType

# Category forced by transaction type (checked before merchant rules)
TYPE_CATEGORY = {
    T.PAYMENT: "Pago de tarjeta",
    T.INTEREST: "Intereses",
    T.TAX: "IVA de intereses y comisiones",
    T.FEE: "Comisiones del banco",
}


@dataclass
class Row:
    date: str
    month: str
    description: str
    merchant: str
    amount: float
    type: str
    category: str
    installment: str
    is_spend: bool  # counts toward monthly spending
    is_installment: bool
    original_amount: float | None
    original_currency: str | None
    raw_description: str


def category_for(desc: str, tx_type: TransactionType) -> str:
    """Category from the transaction type, then merchant rules, then fallbacks."""
    category = TYPE_CATEGORY.get(tx_type) or match_category(desc) or "Sin categoría"
    if category == "Sin categoría" and PERSON_RAIL.match(desc):
        category = "Pagos a personas"
    if tx_type == T.CREDIT and category == "Sin categoría":
        category = "Devoluciones y bonificaciones"
    return category


def counts_as_spend(tx_type: TransactionType, category: str) -> bool:
    """What counts as money spent this month.

    Counted: regular charges, installment payments, fees, interest, IVA, minus refunds/bonuses
    and balance moved into installment promos. NOT counted: payments to the card, the full amount
    of an MSI purchase (it is counted through its monthly installments), and installments of a
    restructured balance (that money was already counted when first spent).
    """
    if tx_type in (T.PAYMENT, T.MSI_PURCHASE):
        return False
    if category == "Reestructura a meses":
        # "ABONO POR TRASPASO A PROMOCION" (-) undoes charges moved to a plan and
        # "CARGO POR TRASPASO" (+) charges them back: both count. The monthly
        # installments of a restructured balance do not.
        return tx_type != T.MSI
    return tx_type != T.MSI_ADJUSTMENT


def categorize(tx: Transaction) -> Row:
    desc = clean_description(tx.description)
    category = category_for(desc, tx.tx_type)
    is_spend = counts_as_spend(tx.tx_type, category)

    return Row(
        date=tx.date.isoformat(),
        month=tx.date.strftime("%Y-%m"),
        description=desc,
        merchant=merchant_name(tx.description),
        amount=round(tx.amount, 2),
        type=tx.tx_type.value,
        category=category,
        installment=tx.installment,
        is_spend=is_spend,
        is_installment=bool(tx.installment) and tx.tx_type == T.MSI,
        original_amount=tx.original_amount,
        original_currency=tx.original_currency,
        raw_description=tx.description,
    )
