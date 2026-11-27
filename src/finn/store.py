"""Local SQLite store: statements, transactions and installment-plan snapshots.

Ingest is idempotent: re-importing a statement (same card + period) replaces it.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Any

from bankparser.models import ParseResult, TransactionType
from finn.categorize import TYPE_CATEGORY, Row, categorize, category_for, counts_as_spend
from finn.clean import merchant_name

SCHEMA = """
CREATE TABLE IF NOT EXISTS statements (
    id              TEXT PRIMARY KEY,         -- card last4 + period start
    file            TEXT NOT NULL,
    file_sha256     TEXT NOT NULL,
    bank            TEXT,
    card            TEXT,                      -- last 4 digits
    product         TEXT,                      -- e.g. "Tarjeta Oro"
    period_start    TEXT,
    period_end      TEXT,
    cut_date        TEXT,
    due_date        TEXT,                      -- fecha límite de pago
    summary_json    TEXT,                      -- official totals from the statement
    warnings_json   TEXT,
    imported_at     TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS transactions (
    id              INTEGER PRIMARY KEY,
    statement_id    TEXT NOT NULL REFERENCES statements(id) ON DELETE CASCADE,
    date            TEXT NOT NULL,
    month           TEXT NOT NULL,
    description     TEXT,
    merchant        TEXT,
    amount          REAL NOT NULL,
    type            TEXT,
    category        TEXT,
    installment     TEXT,
    is_spend        INTEGER,
    is_installment  INTEGER,
    original_amount REAL,
    original_currency TEXT,
    raw_description TEXT
);
CREATE TABLE IF NOT EXISTS installment_plans (
    id              INTEGER PRIMARY KEY,
    statement_id    TEXT NOT NULL REFERENCES statements(id) ON DELETE CASCADE,
    purchase_date   TEXT,
    merchant        TEXT,
    original_amount REAL,
    installment     TEXT,                      -- "5 de 20"
    pending_balance REAL,                      -- what is still owed after this statement
    required_payment REAL                      -- installment charged this statement
);
CREATE TABLE IF NOT EXISTS merchant_labels (
    merchant        TEXT PRIMARY KEY COLLATE NOCASE,  -- cleaned merchant name, e.g. "Kioskos Mix"
    category        TEXT NOT NULL,
    created_at      TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_tx_month ON transactions(month);
CREATE INDEX IF NOT EXISTS ix_tx_category ON transactions(category);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(statements)")}
    if "due_date" not in cols:  # databases created before due dates were parsed
        conn.execute("ALTER TABLE statements ADD COLUMN due_date TEXT")
    return conn


# Categories that come from the transaction type; a merchant label never overrides them
_FORCED = set(TYPE_CATEGORY.values()) | {"Reestructura a meses"}


def labels(conn: sqlite3.Connection) -> dict[str, str]:
    """Manual merchant -> category labels, keyed by lower-cased merchant name."""
    return {
        r["merchant"].lower(): r["category"]
        for r in conn.execute("SELECT merchant, category FROM merchant_labels")
    }


def set_label(conn: sqlite3.Connection, merchant: str, category: str) -> int:
    """Save a manual label and apply it to stored transactions. Returns rows changed."""
    placeholders = ",".join("?" * len(_FORCED))
    with conn:
        conn.execute(
            "INSERT INTO merchant_labels (merchant, category) VALUES (?, ?)"
            " ON CONFLICT(merchant) DO UPDATE SET category = excluded.category",
            (merchant, category),
        )
        cur = conn.execute(
            f"UPDATE transactions SET category = ? WHERE merchant = ? COLLATE NOCASE"
            f" AND category NOT IN ({placeholders})",
            (category, merchant, *_FORCED),
        )
    return cur.rowcount


def _apply_label(row: Row, manual: dict[str, str]) -> Row:
    label = manual.get(row.merchant.lower())
    if label and row.category not in _FORCED:
        row.category = label
    return row


def recategorize(conn: sqlite3.Connection, apply: bool = True) -> list[dict[str, Any]]:
    """Re-run rules and labels over stored transactions (e.g. after editing reglas.toml).

    Returns one entry per merchant whose category changes: merchant, old, new, count. With
    apply=False nothing is written.
    """
    manual = labels(conn)
    changes: dict[tuple[str, str, str], int] = {}
    updates: list[tuple[str, int, int]] = []
    for r in conn.execute("SELECT id, description, merchant, type, category FROM transactions"):
        tx_type = TransactionType(r["type"])
        category = category_for(r["description"] or "", tx_type)
        label = manual.get((r["merchant"] or "").lower())
        if label and category not in _FORCED:
            category = label
        if category != r["category"]:
            key = (r["merchant"] or "", r["category"], category)
            changes[key] = changes.get(key, 0) + 1
            updates.append((category, int(counts_as_spend(tx_type, category)), r["id"]))
    if apply and updates:
        with conn:
            conn.executemany(
                "UPDATE transactions SET category = ?, is_spend = ? WHERE id = ?", updates
            )
    return [
        {"merchant": m, "old": old, "new": new, "count": n}
        for (m, old, new), n in sorted(changes.items(), key=lambda kv: -kv[1])
    ]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_statement(conn: sqlite3.Connection, pdf: Path, result: ParseResult, product: str) -> str:
    info = result.info
    card = (info.account_number or "")[-4:] or "????"
    start = info.period_start.isoformat() if info.period_start else "unknown"
    statement_id = f"{card}:{start}"
    summary = {
        k: v
        for k, v in asdict(info).items()
        if k
        not in (
            "bank",
            "account_number",
            "cardholder",
            "period_start",
            "period_end",
            "cut_date",
            "due_date",
        )
    }
    manual = labels(conn)
    with conn:
        conn.execute("DELETE FROM statements WHERE id = ?", (statement_id,))
        conn.execute(
            "INSERT INTO statements (id, file, file_sha256, bank, card, product, period_start,"
            " period_end, cut_date, due_date, summary_json, warnings_json)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                statement_id,
                str(pdf),
                _sha256(pdf),
                info.bank,
                card,
                product,
                start,
                info.period_end.isoformat() if info.period_end else None,
                info.cut_date.isoformat() if info.cut_date else None,
                info.due_date.isoformat() if info.due_date else None,
                json.dumps(summary),
                json.dumps(result.warnings, ensure_ascii=False),
            ),
        )
        conn.executemany(
            "INSERT INTO transactions (statement_id, date, month, description, merchant, amount,"
            " type, category, installment, is_spend, is_installment, original_amount,"
            " original_currency, raw_description) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    statement_id,
                    r.date,
                    r.month,
                    r.description,
                    r.merchant,
                    r.amount,
                    r.type,
                    r.category,
                    r.installment,
                    int(r.is_spend),
                    int(r.is_installment),
                    r.original_amount,
                    r.original_currency,
                    r.raw_description,
                )
                for r in (_apply_label(categorize(t), manual) for t in result.transactions)
            ],
        )
        conn.executemany(
            "INSERT INTO installment_plans (statement_id, purchase_date, merchant,"
            " original_amount, installment, pending_balance, required_payment)"
            " VALUES (?,?,?,?,?,?,?)",
            [
                (
                    statement_id,
                    p.date.isoformat(),
                    merchant_name(p.description),
                    p.amount,
                    p.installment,
                    p.pending_balance,
                    p.required_payment,
                )
                for p in result.installment_plans
            ],
        )
    return statement_id
