"""Finn CLI: ingest bank statements and summarize spending.

finn init                           # create data/ with plan, rules and profile templates
finn doctor                         # check install, privacy and profile
finn ingest "Estados de cuenta"     # parse + validate + store every PDF
finn months                         # spending per month
finn categories [--month 2026-10]   # spending per category
finn pending [--month 2026-10]      # merchants still without a category
finn label "Kioskos Mix" "Tiendas de conveniencia"   # teach Finn a merchant
finn recategorize                   # re-apply rules and labels after editing reglas.toml
finn sugerir-topes                  # what each budget bucket really costs per cycle
finn snapshot                       # JSON for the web UI
finn web                            # snapshot + open the local web UI
finn export finanzas.csv            # all transactions as CSV

months, categories, pending, recategorize, sugerir-topes and doctor take --json, so Claude reads
data instead of formatted text.
"""

from __future__ import annotations

import contextlib
import csv
import json
from pathlib import Path
from typing import Any

import click

from bankparser.parsers import create_default_registry
from finn.store import connect

DEFAULT_DB = Path("data/finn.db")
DEFAULT_PLAN = Path("data/plan.toml")
STATEMENTS = Path("Estados de cuenta")
NO_DB = {"init", "doctor"}  # commands that must work before data/ exists


def _money(v: float) -> str:
    return f"${v:,.2f}"


def _json(data: Any) -> None:
    click.echo(json.dumps(data, ensure_ascii=False, indent=2))


json_option = click.option("--json", "as_json", is_flag=True, help="Salida en JSON.")


@click.group()
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB, show_default=True)
@click.pass_context
def main(ctx: click.Context, db: Path) -> None:
    """Finn: tus estados de cuenta convertidos en datos y decisiones."""
    from finn.rules import load_user_rules

    ctx.meta["db"] = db
    if ctx.invoked_subcommand in NO_DB:
        return
    try:
        load_user_rules(db.parent / "reglas.toml")
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    ctx.obj = connect(db)


@main.command()
@click.argument(
    "folder", type=click.Path(exists=True, path_type=Path), default=STATEMENTS, required=False
)
@click.pass_obj
def ingest(conn, folder: Path) -> None:  # type: ignore[no-untyped-def]
    """Parse, validate and store every PDF under FOLDER (default: "Estados de cuenta").

    Each subfolder is a card, named as you call it ("Tarjeta Oro").
    """
    pdfs = sorted(folder.rglob("*.pdf"))
    if not pdfs:
        raise click.ClickException(f"No hay PDFs en {folder}")
    from finn.store import save_statement

    registry = create_default_registry()
    ok = 0
    for pdf in pdfs:
        try:
            result = registry.parse(pdf)
        except ValueError as e:
            click.secho(f"✗ {pdf}: {e}", fg="red")
            continue
        product = pdf.parent.name if pdf.parent != folder else ""
        sid = save_statement(conn, pdf, result, product)
        period = f"{result.info.period_start} → {result.info.period_end}"
        if result.warnings:
            click.secho(f"⚠ {sid} {period} ({len(result.transactions)} mov.)", fg="yellow")
            for w in result.warnings:
                click.echo(f"    {w}")
        else:
            ok += 1
            click.secho(f"✓ {sid} {period} ({len(result.transactions)} mov.) cuadra", fg="green")
    click.echo(f"\n{ok}/{len(pdfs)} estados cuadran con los totales del banco.")


@main.command()
@json_option
@click.pass_obj
def months(conn, as_json: bool) -> None:  # type: ignore[no-untyped-def]
    """Monthly spending: regular, installments, bank costs."""
    rows = conn.execute(
        """
        SELECT month,
               SUM(CASE WHEN is_spend THEN amount ELSE 0 END)                       AS total,
               SUM(CASE WHEN is_spend AND is_installment THEN amount ELSE 0 END)    AS meses,
               SUM(CASE WHEN is_spend AND category IN ('Intereses','Comisiones del banco',
                   'IVA de intereses y comisiones') THEN amount ELSE 0 END)         AS banco,
               SUM(CASE WHEN type = 'msi_purchase' THEN amount ELSE 0 END)          AS nuevas_msi,
               COUNT(CASE WHEN is_spend AND amount > 0 THEN 1 END)                  AS n
        FROM transactions GROUP BY month ORDER BY month
        """
    ).fetchall()
    if as_json:
        _json([dict(r) for r in rows])
        return
    click.echo(
        f"{'Mes':8} {'Gasto':>12} {'Mensualid.':>11} {'Banco':>9} {'Nuevo a MSI':>12} {'#':>4}"
    )
    for r in rows:
        click.echo(
            f"{r['month']:8} {_money(r['total']):>12} {_money(r['meses']):>11} "
            f"{_money(r['banco']):>9} {_money(r['nuevas_msi']):>12} {r['n']:>4}"
        )


@main.command()
@click.option("--month", help="YYYY-MM (por defecto: todo el historial)")
@json_option
@click.pass_obj
def categories(conn, month: str | None, as_json: bool) -> None:  # type: ignore[no-untyped-def]
    """Spending per category."""
    where, args = ("AND month = ?", [month]) if month else ("", [])
    rows = conn.execute(
        f"SELECT category, SUM(amount) AS total, COUNT(*) AS n FROM transactions"
        f" WHERE is_spend {where} GROUP BY category ORDER BY total DESC",
        args,
    ).fetchall()
    if as_json:
        _json([dict(r) for r in rows])
        return
    grand = sum(r["total"] for r in rows) or 1
    for r in rows:
        click.echo(
            f"{r['category']:32} {_money(r['total']):>13} {r['total'] / grand:6.1%} {r['n']:>5}"
        )
    click.echo(f"{'TOTAL':32} {_money(grand):>13}")


@main.command()
@click.option("--month", help="YYYY-MM (por defecto: el último mes completo)")
@click.option(
    "--out",
    "out_dir",
    type=click.Path(path_type=Path),
    default=Path("data/reportes"),
    show_default=True,
)
@click.option("--open/--no-open", "open_it", default=False, help="Abrir en el navegador")
@click.pass_obj
def report(conn, month: str | None, out_dir: Path, open_it: bool) -> None:  # type: ignore[no-untyped-def]
    """Monthly report with insights and suggested cuts (HTML)."""
    import webbrowser

    from finn.insights import build_report
    from finn.insights import money as fmt
    from finn.report import render

    try:
        r = build_report(conn, month)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    products = sorted({row[0] for row in conn.execute("SELECT product FROM statements") if row[0]})
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{r.month}.html"
    path.write_text(render(r, cards=" y ".join(products)), encoding="utf-8")
    click.echo(f"Gasto {r.month}: {fmt(r.total)} ({r.delta_pct:+.0%} vs promedio)")
    click.echo(f"Ahorro posible: {fmt(r.total_saving)}/mes en {len(r.cuts)} recortes")
    click.echo(f"Reporte → {path}")
    if open_it:
        webbrowser.open(path.resolve().as_uri())


@main.command()
@click.option("--month", help="YYYY-MM (por defecto: todo el historial)")
@json_option
@click.pass_obj
def pending(conn, month: str | None, as_json: bool) -> None:  # type: ignore[no-untyped-def]
    """Merchants without a category, biggest first."""
    where, args = ("AND month = ?", [month]) if month else ("", [])
    rows = conn.execute(
        "SELECT merchant, COUNT(*) AS n, ROUND(SUM(amount), 2) AS total,"
        " MIN(raw_description) AS raw, MIN(date) AS first, MAX(date) AS last"
        f" FROM transactions WHERE category = 'Sin categoría' AND is_spend {where}"
        " GROUP BY merchant COLLATE NOCASE ORDER BY total DESC",
        args,
    ).fetchall()
    if as_json:
        _json([dict(r) for r in rows])
        return
    if not rows:
        click.secho("Todo está categorizado.", fg="green")
        return
    for r in rows:
        click.echo(f"{r['merchant']:28} {_money(r['total']):>12} {r['n']:>3}x  {r['raw']}")
    click.echo(f'\n{len(rows)} comercios. Etiqueta con: finn label "<comercio>" "<categoría>"')


@main.command()
@click.argument("merchant")
@click.argument("category")
@click.pass_obj
def label(conn, merchant: str, category: str) -> None:  # type: ignore[no-untyped-def]
    """Assign CATEGORY to every transaction from MERCHANT (now and on future imports)."""
    from finn.store import set_label

    known = {r[0] for r in conn.execute("SELECT DISTINCT category FROM transactions")}
    if category not in known:
        click.secho(f"Nota: '{category}' es una categoría nueva.", fg="yellow")
    changed = set_label(conn, merchant, category)
    if changed == 0:
        click.secho(f"No hay movimientos de '{merchant}' todavía; se aplicará al importar.",
                    fg="yellow")  # fmt: skip
    else:
        click.secho(f"✓ {merchant} → {category} ({changed} movimientos)", fg="green")


@main.command()
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("web/data/finn.json"),
    show_default=True,
)
@click.option(
    "--plan",
    "plan_path",
    type=click.Path(path_type=Path),
    default=DEFAULT_PLAN,
    show_default=True,
    help="Topes, eventos y notas del mes.",
)
@click.pass_obj
def snapshot(conn, out: Path, plan_path: Path) -> None:  # type: ignore[no-untyped-def]
    """Export every month, goal follow-up and transaction as JSON for the web UI."""
    _write_snapshot(conn, out, plan_path)


def _write_snapshot(conn: Any, out: Path, plan_path: Path) -> None:
    from finn.snapshot import build_snapshot

    try:
        data = build_snapshot(conn, plan_path)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    click.echo(
        f"{len(data['months'])} meses, {len(data['stories'])} historias,"
        f" {len(data['transactions'])} movimientos → {out}"
    )


@main.command()
@click.option("--force", is_flag=True, help="Reemplazar archivos que ya existen.")
@click.pass_context
def init(ctx: click.Context, force: bool) -> None:
    """Create data/ with commented templates: plan.toml, reglas.toml, perfil.md."""
    from finn.templates import FILES

    data = ctx.meta["db"].parent
    data.mkdir(parents=True, exist_ok=True)
    STATEMENTS.mkdir(exist_ok=True)
    for name, body in FILES.items():
        path = data / name
        if path.exists() and not force:
            click.echo(f"· {path} ya existe, no lo toco")
            continue
        path.write_text(body, encoding="utf-8")
        click.secho(f"✓ {path}", fg="green")
    click.echo(f"\nPon tus PDFs en '{STATEMENTS}/', una carpeta por tarjeta (ej. 'Tarjeta Oro').")


@main.command()
@json_option
@click.pass_context
def doctor(ctx: click.Context, as_json: bool) -> None:
    """Check Python, dependencies, privacy, profile files, database and web."""
    from finn.doctor import FAIL, OK, as_dicts, run_checks

    checks = run_checks(Path.cwd(), ctx.meta["db"], STATEMENTS)
    if as_json:
        _json(as_dicts(checks))
    else:
        marks = {OK: ("✓", "green"), FAIL: ("✗", "red")}
        for c in checks:
            mark, color = marks.get(c.status, ("⚠", "yellow"))
            click.secho(f"{mark} {c.name}: {c.detail}", fg=color)
            if c.fix and c.status != OK:
                click.echo(f"    → {c.fix}")
    if any(c.status == FAIL for c in checks):
        ctx.exit(1)


@main.command()
@click.option("--dry-run", is_flag=True, help="Solo mostrar qué cambiaría.")
@json_option
@click.pass_obj
def recategorize(conn, dry_run: bool, as_json: bool) -> None:  # type: ignore[no-untyped-def]
    """Re-apply rules (generic + data/reglas.toml) and labels to stored transactions."""
    from finn.store import recategorize as run

    changes = run(conn, apply=not dry_run)
    if as_json:
        _json(changes)
        return
    for c in changes:
        click.echo(f"{c['merchant']:28} {c['old']} → {c['new']} ({c['count']}x)")
    n = sum(c["count"] for c in changes)
    verb = "cambiarían" if dry_run else "cambiaron"
    click.secho(f"{n} movimientos {verb} de categoría.", fg="green" if n else None)


@main.command("sugerir-topes")
@click.option("--cortes", default=12, show_default=True, help="Cuántos cortes mirar.")
@click.option("--plan", "plan_path", type=click.Path(path_type=Path), default=DEFAULT_PLAN)
@json_option
@click.pass_obj
def suggest_caps(conn, cortes: int, plan_path: Path, as_json: bool) -> None:  # type: ignore[no-untyped-def]
    """Median spend per budget bucket per cycle, with and without atypical cycles."""
    from finn.caps import suggest_caps as run
    from finn.story import load_plan

    try:
        data = run(conn, load_plan(plan_path), cortes)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    if as_json:
        _json(data)
        return
    c = data["cycles"]
    span = f"el corte {c[0]}" if len(c) == 1 else f"{len(c)} cortes, de {c[0]} a {c[-1]}"
    click.echo(f"Por corte, mirando {span}:\n")
    if len(c) < 3:
        click.secho("Con menos de 3 cortes la mediana todavía no es confiable.\n", fg="yellow")
    click.echo(f"{'Rubro':28} {'Mediana':>10} {'Sin atípicos':>13} {'Último':>10} {'Tope hoy':>10}")
    for b in data["buckets"]:
        cap = _money(b["current_cap"]) if b["current_cap"] is not None else "—"
        click.echo(
            f"{b['label']:28} {_money(b['median']):>10} {_money(b['typical_median']):>13}"
            f" {_money(b['last']):>10} {cap:>10}"
        )
    click.echo(f"\nSuma sugerida (sin viajes): {_money(data['total_suggested'])} por corte")


@main.command()
@click.option("--port", default=3000, show_default=True)
@click.option("--snapshot/--no-snapshot", "refresh", default=True, help="Actualizar datos antes.")
@click.option("--open/--no-open", "open_it", default=True, help="Abrir en el navegador.")
@click.pass_obj
def web(conn, port: int, refresh: bool, open_it: bool) -> None:  # type: ignore[no-untyped-def]
    """Update the snapshot and serve the web UI locally (Ctrl+C to stop)."""
    import shutil
    import subprocess
    import threading
    import webbrowser

    web_dir = Path("web")
    if not web_dir.is_dir():
        raise click.ClickException("No encuentro web/. Corre finn desde la raíz del repo.")
    if not shutil.which("pnpm"):
        raise click.ClickException("Falta pnpm. Instálalo con: brew install pnpm")
    if refresh:
        _write_snapshot(conn, web_dir / "data" / "finn.json", DEFAULT_PLAN)
    if not (web_dir / "node_modules").is_dir():
        subprocess.run(["pnpm", "--dir", str(web_dir), "install"], check=True)
    url = f"http://localhost:{port}"
    click.secho(f"Finn en {url} (Ctrl+C para cerrar)", fg="green")
    if open_it:
        threading.Timer(4, webbrowser.open, (url,)).start()
    with contextlib.suppress(KeyboardInterrupt):
        subprocess.run(["pnpm", "--dir", str(web_dir), "dev", "--port", str(port)], check=False)


@main.command()
@click.argument("output", type=click.Path(path_type=Path))
@click.pass_obj
def export(conn, output: Path) -> None:  # type: ignore[no-untyped-def]
    """Export all transactions to CSV."""
    rows = conn.execute(
        "SELECT t.date, t.month, s.product AS tarjeta, t.merchant, t.description, t.amount,"
        " t.category, t.type, t.installment, t.is_spend, t.original_amount,"
        " t.original_currency, t.raw_description FROM transactions t"
        " JOIN statements s ON s.id = t.statement_id ORDER BY t.date"
    ).fetchall()
    with output.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(rows[0].keys())
        w.writerows(tuple(r) for r in rows)
    click.echo(f"{len(rows)} movimientos → {output}")


if __name__ == "__main__":
    main()
