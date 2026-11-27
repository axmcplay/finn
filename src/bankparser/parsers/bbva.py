"""Parser for BBVA Mexico (Bancomer) TDC (credit card) statements.

BBVA TDC PDF statements have:
- Header with account info, period, balances
- "CARGOS,COMPRAS Y ABONOS REGULARES(NO A MESES)" section with transactions
- Each transaction: two dates (operation + charge), description, +/- sign, $ amount
- Optional foreign-currency continuation line with original amount and exchange rate

NOTE: BBVA statement formats vary between credit cards, debit accounts,
and different statement periods. If the parser doesn't work perfectly
with your statement, share a redacted sample to improve it.
"""

from __future__ import annotations

import contextlib
import re
from datetime import date
from pathlib import Path

from bankparser.models import ParseResult, StatementInfo, Transaction, TransactionType
from bankparser.parsers.base import BaseParser

# BBVA uses abbreviated months in some formats
MONTHS_ABBREV = {
    "ene": 1,
    "feb": 2,
    "mar": 3,
    "abr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dic": 12,
}


class BBVAParser(BaseParser):
    """Parses BBVA Mexico (Bancomer) PDF statements."""

    bank_name = "bbva"

    # ── Detection ─────────────────────────────────────────────────────────────

    def can_parse(self, pdf_path: Path) -> bool:
        text = self.extract_first_page_text(pdf_path).lower()
        return (
            "bbva" in text or "bancomer" in text or "bbva méxico" in text or "bbva mexico" in text
        )

    # ── Regexes ───────────────────────────────────────────────────────────────

    # Transaction line: two dates, description, +/- sign, $ amount
    # e.g. "11-ene-2026 12-ene-2026 OXXO TONALA + $48.50"
    TX_RE = re.compile(
        r"^(\d{1,2}-[a-z]{3}-\d{4})\s+(\d{1,2}-[a-z]{3}-\d{4})\s+(.+?)\s+([+-])\s+\$([\d,]+\.\d{2})\s*$"
    )

    # Foreign currency continuation line
    # e.g. "USD $100.45 TIPO DE CAMBIO $17.99"
    FOREIGN_RE = re.compile(r"^\s*([A-Z]{3})\s+\$([\d,]+\.\d{2})\s+TIPO DE CAMBIO\s+\$([\d,.]+)")

    # Installment prefix in description: "03 DE 03 TIENDA GRANDE"
    INSTALLMENT_RE = re.compile(r"^(\d{2}\s+DE\s+\d{2,3})\s+(.+)")
    # Installment suffix used by deferred fees: "ADM.TAR.TIT. 1 DE 03"
    INSTALLMENT_SUFFIX_RE = re.compile(r"\s(\d{1,2}\s+DE\s+\d{2,3})$")

    # MSI sin intereses row: date, desc, original amount, pending, required, installment, rate
    MSI_SIN_RE = re.compile(
        r"^(\d{1,2}-[a-z]{3}-\d{4})\s+(.+?)\s+\$([\d,]+\.\d{2})\s+\$([\d,]+\.\d{2})"
        r"\s+\$([\d,]+\.\d{2})\s+(\d+\s+de\s+\d+)\s+([\d.]+%)"
    )

    # MSI con intereses: date, desc, original, pending, interest, iva, required, installment, rate
    MSI_CON_RE = re.compile(
        r"^(\d{1,2}-[a-z]{3}-\d{4})\s+(.+?)\s+\$([\d,]+\.\d{2})\s+\$([\d,]+\.\d{2})"
        r"\s+\$([\d,]+\.\d{2})\s+\$([\d,]+\.\d{2})\s+\$([\d,]+\.\d{2})"
        r"\s+(\d+\s+de\s+\d+)\s+([\d.]+%)"
    )

    # Lines to skip (non-transaction content)
    SKIP_PATTERNS = [
        re.compile(r"^CARGOS,COMPRAS Y ABONOS"),
        re.compile(r"^Fecha"),
        re.compile(r"^de la\s+Descripción"),
        re.compile(r"^de cargo"),
        re.compile(r"^operación"),
        re.compile(r"^TOTAL\s+(CARGOS|ABONOS)"),
        re.compile(r"^IVA\s*:\$"),
        re.compile(r"^Capital de promoción"),
    ]

    # ── Main parse ────────────────────────────────────────────────────────────

    def parse(self, pdf_path: Path) -> ParseResult:
        pages_text = self.extract_text_from_pdf(pdf_path)
        warnings: list[str] = []

        full_text = "\n".join(pages_text)
        info = self._extract_info(full_text)

        # Collect all lines from all pages
        all_lines: list[str] = []
        for text in pages_text:
            all_lines.extend(text.split("\n"))

        transactions = self._parse_regular_section(all_lines)
        # The MSI tables list every active plan with its ORIGINAL amount on every
        # statement. They are a snapshot of outstanding debt, not new spending,
        # so they are returned separately to avoid double counting.
        plans = self._parse_msi_section(all_lines)
        self._mark_deferred_purchases(transactions, plans, info)
        transactions.extend(self._summary_only_charges(info, transactions))
        warnings.extend(self._validate(info, transactions))

        # Propagate cardholder from statement info to all transactions
        if info.cardholder:
            for tx in transactions + plans:
                tx.cardholder = info.cardholder

        return ParseResult(
            info=info, transactions=transactions, warnings=warnings, installment_plans=plans
        )

    # ── Deferred purchases & validation ───────────────────────────────────────

    DEFERRED_RE = re.compile(r"\bA \d{1,3} (MESES [SC]/I|MSI)\b")

    def _mark_deferred_purchases(
        self, transactions: list[Transaction], plans: list[Transaction], info: StatementInfo
    ) -> None:
        """Mark regular-section rows that are the full amount of a purchase moved
        to installments ("... A 20 MESES S/I", "compre ahora y pague después").

        BBVA lists them among the regular movements but excludes them from
        "Cargos regulares": they are paid through the monthly installments.
        """
        # A plan whose first installment is in this statement was created in
        # this period: its full-amount row may appear without the "A N MESES"
        # suffix (e.g. "compre ahora y pague después", deferred annual fee).
        def in_period(d: date) -> bool:
            return bool(info.period_start and info.period_end) and (
                info.period_start <= d <= info.period_end  # type: ignore[operator]
            )

        new_plans = [
            round(p.amount, 2)
            for p in plans
            if p.installment.startswith("1 de ") and in_period(p.date)
        ]
        for tx in transactions:
            if tx.tx_type not in (TransactionType.CHARGE, TransactionType.FEE) or tx.installment:
                continue
            if self.DEFERRED_RE.search(tx.description.upper()):
                tx.tx_type = TransactionType.MSI_PURCHASE
            elif round(tx.amount, 2) in new_plans:
                new_plans.remove(round(tx.amount, 2))
                tx.tx_type = TransactionType.MSI_PURCHASE

    def _summary_only_charges(
        self, info: StatementInfo, transactions: list[Transaction]
    ) -> list[Transaction]:
        """Interest and its IVA are sometimes reported only in the summary, not as
        movement rows. Add them as synthetic rows so cost-of-credit is never lost."""
        extra: list[Transaction] = []
        when = info.cut_date or info.period_end
        if when is None:
            return extra
        T = TransactionType
        for amount, tx_type, label in (
            (info.interest_total, T.INTEREST, "INTERESES DEL PERIODO (RESUMEN)"),
            (info.iva_total, T.TAX, "IVA DE INTERESES Y COMISIONES (RESUMEN)"),
        ):
            listed = sum(t.amount for t in transactions if t.tx_type == tx_type)
            if amount and abs(listed) < 0.01:
                extra.append(
                    Transaction(
                        date=when, description=label, amount=amount, currency="MXN",
                        bank=self.bank_name, tx_type=tx_type, tags=["from_summary"],
                    )
                )
        return extra

    @staticmethod
    def _validate(info: StatementInfo, transactions: list[Transaction]) -> list[str]:
        """Compare parsed movements against the statement's official summary.

        Identities checked (BBVA "RESUMEN DE CARGOS Y ABONOS DEL PERIODO"):
        - Cargos regulares  == charges + balance moved into installment promos
                               ("TRASPASO A PROMOCION" credits)
        - Cargos a meses    == installment charges of deferred purchases
        - Comisiones        == fee rows
        - Pagos y abonos    == payments + refunds
        """
        T = TransactionType

        def total(*types: TransactionType, positive: bool | None = None) -> float:
            return round(
                sum(
                    t.amount
                    for t in transactions
                    if t.tx_type in types
                    and (positive is None or (t.amount > 0) == positive)
                ),
                2,
            )

        adj = [t for t in transactions if t.tx_type == T.MSI_ADJUSTMENT]
        # "ABONO FINANC. COMPRAS" credits count as abonos; promo transfers reduce charges
        promo_transfer = round(sum(t.amount for t in adj if "TRASP" in t.description.upper()), 2)
        financed_credit = round(
            sum(t.amount for t in adj if t.amount < 0 and "TRASP" not in t.description.upper()), 2
        )
        checks = [
            (
                "Cargos regulares",
                info.regular_charges_total,
                round(total(T.CHARGE) + promo_transfer, 2),
            ),
            ("Cargos a meses", info.installment_charges_total, total(T.MSI, positive=True)),
            ("Comisiones", info.fees_total, total(T.FEE)),
            ("Intereses", info.interest_total, total(T.INTEREST)),
            (
                "Pagos y abonos",
                info.payments_total if info.payments_total else None,
                -round(total(T.PAYMENT, T.CREDIT, T.MSI, positive=False) + financed_credit, 2),
            ),
        ]
        return [
            f"{name}: parseado ${parsed:,.2f} vs estado de cuenta ${expected:,.2f}"
            for name, expected, parsed in checks
            if expected is not None and abs(parsed - expected) > 0.02
        ]

    # ── Info extraction ───────────────────────────────────────────────────────

    @staticmethod
    def _parse_bbva_date(date_str: str) -> date:
        """Parse a BBVA date in 'DD-mmm-YYYY' format (e.g. '08-ene-2026')."""
        day_s, month_s, year_s = date_str.split("-")
        month = MONTHS_ABBREV[month_s.lower()]
        return date(int(year_s), month, int(day_s))

    def _extract_info(self, text: str) -> StatementInfo:
        info = StatementInfo(bank=self.bank_name)

        # Account number: "Numero de tarjeta: 4152XXXXXXXXXXXX"
        acct_match = re.search(r"Número de tarjeta:\s*(\d+)", text)
        if acct_match:
            info.account_number = acct_match.group(1)

        # Period: "Periodo: 08-ene-2026 al 07-feb-2026"
        period_match = re.search(
            r"Periodo:\s+(\d{1,2}-[a-z]{3}-\d{4})\s+al\s+(\d{1,2}-[a-z]{3}-\d{4})",
            text,
        )
        if period_match:
            try:
                info.period_start = self._parse_bbva_date(period_match.group(1))
                info.period_end = self._parse_bbva_date(period_match.group(2))
            except (ValueError, KeyError):
                pass

        # Cardholder: line immediately after "TU PAGO REQUERIDO ESTE PERIODO"
        name_match = re.search(r"TU PAGO REQUERIDO ESTE PERIODO\n([A-ZÁÉÍÓÚÑ ]+)\n", text)
        if name_match:
            info.cardholder = name_match.group(1).strip()

        # Cut date: "Fecha de corte: 07-feb-2026"
        cut_match = re.search(r"Fecha de corte:\s+(\d{1,2}-[a-z]{3}-\d{4})", text)
        if cut_match:
            with contextlib.suppress(ValueError, KeyError):
                info.cut_date = self._parse_bbva_date(cut_match.group(1))

        # Due date: "Fecha límite de pago:1 martes, 10-nov-2026" (the 1 is a footnote mark)
        due_match = re.search(
            r"Fecha l[ií]mite de pago:\s*\d?\s*(?:[a-záéíóú]+,\s*)?(\d{1,2}-[a-z]{3}-\d{4})", text
        )
        if due_match:
            with contextlib.suppress(ValueError, KeyError):
                info.due_date = self._parse_bbva_date(due_match.group(1))

        # Previous balance: "Adeudo del periodo anterior $19,810.48"
        balance_match = re.search(r"Adeudo del periodo anterior\s+\$([\d,]+\.\d{2})", text)
        if balance_match:
            info.previous_balance = self.parse_mx_amount(balance_match.group(1))

        # Official summary of the period (used for validation and insights)
        money = r"\$([\d,]+\.\d{2})"
        summary_fields = {
            "regular_charges_total": r"Cargos regulares \(no a meses\)\s*\+\s*" + money,
            "installment_charges_total": r"Cargos compras a meses \(capital\)\d*\s*\+\s*" + money,
            "interest_total": r"Monto de intereses\d*\s*\+\s*" + money,
            "fees_total": r"Monto de comisiones\s*\+\s*" + money,
            "iva_total": r"IVA de intereses y comisiones\s*\+\s*" + money,
            "payments_total": r"Pagos y abonos\s*-\s*" + money,
            "no_interest_payment": r"Pago para no generar intereses:?\d*\s*" + money,
            "minimum_payment": r"Pago mínimo:\d*\s*" + money,
            "installment_balance": r"Saldo cargo a meses:\s*" + money,
            "current_balance": r"Saldo deudor total:\d*\s*" + money,
            "credit_limit": r"Límite de crédito:\s*" + money,
            "section_charges_total": r"TOTAL CARGOS\s*" + money,
            "interest_paid_12m": r"Monto de intereses pagados en los últimos 12\s*" + money,
            "fees_paid_12m": r"Monto de comisiones totales pagadas en los\s*" + money,
        }
        for attr, pattern in summary_fields.items():
            m = re.search(pattern, text)
            if m:
                setattr(info, attr, self.parse_mx_amount(m.group(1)))
        credits_match = re.search(r"TOTAL ABONOS\s*-\$([\d,]+\.\d{2})", text)
        if credits_match:
            info.section_credits_total = -self.parse_mx_amount(credits_match.group(1))
        rate_match = re.search(r"Sin IVA\s+([\d.]+)%", text)
        if rate_match:
            info.annual_rate = float(rate_match.group(1))

        return info

    # ── Transaction parsing ───────────────────────────────────────────────────

    def _parse_regular_section(self, lines: list[str]) -> list[Transaction]:
        """Parse the CARGOS,COMPRAS Y ABONOS REGULARES section.

        Iterates through lines, matching transaction patterns and looking
        ahead for foreign-currency continuation lines.
        """
        transactions: list[Transaction] = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # Skip empty lines
            if not line.strip():
                i += 1
                continue

            # Skip non-transaction lines
            if self._should_skip(line.strip()):
                i += 1
                continue

            # Try to match a transaction line
            tx_match = self.TX_RE.match(line.strip())
            if not tx_match:
                i += 1
                continue

            # Extract fields from the match
            op_date_str = tx_match.group(1)
            _charge_date_str = tx_match.group(2)  # noqa: F841
            description = tx_match.group(3).strip()
            sign = tx_match.group(4)
            amount_str = tx_match.group(5)

            # Parse dates
            tx_date = self._parse_bbva_date(op_date_str)
            amount = self.parse_mx_amount(amount_str)

            # Look ahead for foreign currency continuation
            original_amount = None
            original_currency = None
            exchange_rate = None
            j = i + 1

            if j < len(lines):
                foreign_match = self.FOREIGN_RE.match(lines[j])
                if foreign_match:
                    original_currency = foreign_match.group(1)
                    original_amount = self.parse_mx_amount(foreign_match.group(2))
                    exchange_rate = float(foreign_match.group(3).replace(",", ""))
                    j += 1

            # Determine sign: - means payment/credit, + means charge
            is_minus = sign == "-"
            if is_minus:
                amount = -amount

            # Check for installment prefix in description
            installment = ""
            inst_match = self.INSTALLMENT_RE.match(description) or (
                self.INSTALLMENT_SUFFIX_RE.search(description)
            )
            if inst_match:
                installment = inst_match.group(1)

            # Classify transaction
            tx_type = self._classify(description, is_minus, installment)

            tx = Transaction(
                date=tx_date,
                description=description,
                amount=amount,
                currency="MXN",
                bank=self.bank_name,
                tx_type=tx_type,
                installment=installment,
                original_amount=original_amount,
                original_currency=original_currency,
                exchange_rate=exchange_rate,
            )
            transactions.append(tx)
            i = j
            continue

        return transactions

    def _parse_msi_section(self, lines: list[str]) -> list[Transaction]:
        """Parse the MSI (Meses sin intereses) sections.

        Finds both 'MESES SIN INTERESES' and 'MESES CON INTERESES' section
        headers and parses the transaction rows within each section.
        Skips table header lines and continuation lines (e.g. '36 M.').
        """
        transactions: list[Transaction] = []

        # Track which section we are currently in: None, "sin", or "con"
        current_section: str | None = None

        for line in lines:
            stripped = line.strip()

            # Detect section headers
            if "COMPRAS Y CARGOS DIFERIDOS A MESES SIN INTERESES" in stripped:
                current_section = "sin"
                continue
            if "COMPRAS Y CARGOS DIFERIDOS A MESES CON INTERESES" in stripped:
                current_section = "con"
                continue

            # If not in an MSI section, skip
            if current_section is None:
                continue

            # Skip empty lines
            if not stripped:
                continue

            # Try to match a row depending on the current section
            if current_section == "con":
                match = self.MSI_CON_RE.match(stripped)
                if match:
                    tx = Transaction(
                        date=self._parse_bbva_date(match.group(1)),
                        description=match.group(2).strip(),
                        amount=self.parse_mx_amount(match.group(3)),
                        currency="MXN",
                        bank=self.bank_name,
                        tx_type=TransactionType.MSI,
                        installment=match.group(8),
                        pending_balance=self.parse_mx_amount(match.group(4)),
                        required_payment=self.parse_mx_amount(match.group(7)),
                    )
                    transactions.append(tx)
                # Non-matching lines (table headers, continuation lines like "36 M.")
                # are simply skipped
                continue

            if current_section == "sin":
                match = self.MSI_SIN_RE.match(stripped)
                if match:
                    tx = Transaction(
                        date=self._parse_bbva_date(match.group(1)),
                        description=match.group(2).strip(),
                        amount=self.parse_mx_amount(match.group(3)),
                        currency="MXN",
                        bank=self.bank_name,
                        tx_type=TransactionType.MSI,
                        installment=match.group(6),
                        pending_balance=self.parse_mx_amount(match.group(4)),
                        required_payment=self.parse_mx_amount(match.group(5)),
                    )
                    transactions.append(tx)
                continue

        return transactions

    def _classify(self, description: str, is_minus: bool, installment: str = "") -> TransactionType:
        """Classify a transaction based on its description and sign.

        Rules (checked in order, more specific patterns first):
        - "BMOVIL.PAGO TDC" or minus-sign + "PAGO" -> PAYMENT
        - "CONTRATACION BENEFICIOS" -> FEE
        - "ABONO FINANC. COMPRAS" or "ALTA PARA MESES S/INTERESES" -> MSI_ADJUSTMENT
        - "INTERES" in description -> INTEREST
        - "XX DE YY EFECTIVO INMEDIATO" or installment prefix -> MSI
        - Minus sign (not already classified) -> PAYMENT
        - Plus sign -> CHARGE
        """
        desc = description.upper()

        # Payment: BMOVIL.PAGO TDC or any minus-sign with PAGO
        if "BMOVIL.PAGO TDC" in desc:
            return TransactionType.PAYMENT
        # Whole word only: "MERPAGO*STORE -$X" is a refund, not a card payment
        if is_minus and re.search(r"\bPAGO\b", desc):
            return TransactionType.PAYMENT

        # Fee: CONTRATACION BENEFICIOS (before INTEREST, since some fees
        # may contain "intereses" in a different context), annual/admin fees,
        # late-payment penalties
        if any(
            k in desc
            for k in ("CONTRATACION BENEFICIOS", "PENALIZACION", "ADMINISTRACION TARJ",
                      "ADM.TAR", "COMISION")
        ) and not is_minus:
            return TransactionType.FEE

        # MSI Adjustment: ABONO FINANC. COMPRAS, ALTA PARA MESES S/INTERESES
        # Must be checked before INTEREST because "S/INTERESES" contains "INTERES"
        if "ABONO FINANC" in desc:
            return TransactionType.MSI_ADJUSTMENT
        if "ALTA PARA MESES S/INTERESES" in desc:
            return TransactionType.MSI_ADJUSTMENT
        if is_minus and ("TRASPASO A PROMOCION" in desc or "TRASP. A PROMOC" in desc):
            return TransactionType.MSI_ADJUSTMENT

        # Tax: IVA on fees/interest (before INTEREST, since "IVA DE INTERESES"
        # contains "INTERES" but should be classified as TAX)
        if desc.startswith("IVA"):
            return TransactionType.TAX

        # Interest: * INTERESES EFI * or anything with INTERES
        if "INTERES" in desc:
            return TransactionType.INTEREST

        # MSI: installment pattern (XX DE YY) in description
        if installment:
            return TransactionType.MSI
        if re.search(r"\d{2}\s+DE\s+\d{2,3}\s+EFECTIVO INMEDIATO", desc):
            return TransactionType.MSI

        # Remaining minus-sign transactions are refunds/bonuses, not payments
        if is_minus:
            return TransactionType.CREDIT

        return TransactionType.CHARGE

    def _should_skip(self, line: str) -> bool:
        """Check if a line should be skipped (headers, totals, breakdowns)."""
        return any(pattern.match(line) for pattern in self.SKIP_PATTERNS)
