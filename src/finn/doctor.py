"""`finn doctor`: is everything installed and is the profile in shape? Reads only, never writes."""

from __future__ import annotations

import importlib.util
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

OK, WARN, FAIL = "ok", "aviso", "falla"


@dataclass
class Check:
    status: str
    name: str
    detail: str
    fix: str = ""


def _toml_error(path: Path) -> str | None:
    if sys.version_info >= (3, 11):
        import tomllib
    else:  # pragma: no cover
        import tomli as tomllib
    try:
        with path.open("rb") as f:
            tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        return str(e)
    return None


def _system() -> list[Check]:
    out = []
    v = sys.version_info
    out.append(
        Check(OK, "Python", f"{v.major}.{v.minor}.{v.micro}")
        if v >= (3, 10)
        else Check(FAIL, "Python", f"{v.major}.{v.minor}: se necesita 3.10 o más", "./instalar")
    )
    missing = [m for m in ("pdfplumber", "click") if importlib.util.find_spec(m) is None]
    out.append(
        Check(FAIL, "Dependencias", "faltan " + ", ".join(missing), "./instalar")
        if missing
        else Check(OK, "Dependencias", "pdfplumber y click instalados")
    )
    out.append(
        Check(OK, "Tesseract", "instalado (OCR para HSBC)")
        if shutil.which("tesseract")
        else Check(WARN, "Tesseract", "no instalado; solo hace falta para HSBC",
                   "brew install tesseract tesseract-lang poppler")
    )  # fmt: skip
    return out


def _web(root: Path) -> list[Check]:
    if not (root / "web").is_dir():
        return []
    if not (shutil.which("node") and shutil.which("pnpm")):
        return [Check(WARN, "Web", "falta Node o pnpm; Finn funciona, pero sin la vista web",
                      "brew install node pnpm")]  # fmt: skip
    if not (root / "web" / "node_modules").is_dir():
        return [Check(WARN, "Web", "dependencias sin instalar", "pnpm --dir web install")]
    return [Check(OK, "Web", "lista: finn web")]


def _privacy(root: Path) -> list[Check]:
    out = []
    gitignore = root / ".gitignore"
    ignored = gitignore.read_text().splitlines() if gitignore.is_file() else []
    need = {"data/", "Estados de cuenta/", "*.pdf"}
    lacking = sorted(need - {line.strip() for line in ignored})
    out.append(
        Check(FAIL, "Privacidad", ".gitignore no excluye " + ", ".join(lacking),
              "Agrega esas líneas a .gitignore")
        if lacking
        else Check(OK, "Privacidad", "data/, PDFs y estados de cuenta fuera de git")
    )  # fmt: skip
    if (root / ".git").exists() and (root / ".githooks").is_dir():
        try:
            hooks = subprocess.run(
                ["git", "config", "core.hooksPath"], cwd=root, capture_output=True, text=True
            ).stdout.strip()
        except OSError:
            hooks = ""
        out.append(
            Check(OK, "Candado de git", "bloquea commits con datos personales")
            if hooks == ".githooks"
            else Check(WARN, "Candado de git", "no está activo",
                       "git config core.hooksPath .githooks")
        )  # fmt: skip
    return out


def _profile(data: Path, statements: Path) -> list[Check]:
    if not data.is_dir():
        return [Check(FAIL, "Perfil", f"no existe {data}/", "finn init")]
    out = []
    for name in ("plan.toml", "reglas.toml"):
        p = data / name
        if not p.is_file():
            out.append(Check(WARN, name, "no existe", "finn init"))
        elif err := _toml_error(p):
            out.append(Check(FAIL, name, f"no se puede leer: {err}", f"Corrige {p}"))
        else:
            out.append(Check(OK, name, "se lee bien"))
    out.append(
        Check(OK, "perfil.md", "existe")
        if (data / "perfil.md").is_file()
        else Check(WARN, "perfil.md", "no existe; Claude lo escribe en /finn-inicio", "finn init")
    )
    pdfs = sorted(statements.rglob("*.pdf")) if statements.is_dir() else []
    out.append(
        Check(OK, "Estados de cuenta", f"{len(pdfs)} PDFs en {statements}/")
        if pdfs
        else Check(WARN, "Estados de cuenta", f"no hay PDFs en {statements}/",
                   "Pon tus PDFs ahí, una carpeta por tarjeta")
    )  # fmt: skip
    return out


def _database(db: Path) -> list[Check]:
    if not db.is_file():
        return [Check(WARN, "Base", "sin movimientos todavía", 'finn ingest "Estados de cuenta"')]
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        n, cards, last = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT card), MAX(period_end) FROM statements"
        ).fetchone()
        tx = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        pending = conn.execute(
            "SELECT COUNT(DISTINCT merchant) FROM transactions"
            " WHERE category = 'Sin categoría' AND is_spend"
        ).fetchone()[0]
        bad = conn.execute(
            "SELECT COUNT(*) FROM statements WHERE warnings_json NOT IN ('[]', '')"
        ).fetchone()[0]
    except sqlite3.Error as e:
        return [Check(FAIL, "Base", f"no se puede leer: {e}")]
    finally:
        conn.close()
    detail = f"{n} estados de {cards} tarjetas, {tx} movimientos, último corte {last}"
    out = [Check(OK, "Base", detail)]
    if bad:
        out.append(Check(WARN, "Cuadre", f"{bad} estados no cuadran con el banco",
                         'finn ingest "Estados de cuenta" y revisa los ⚠'))  # fmt: skip
    if pending:
        out.append(Check(WARN, "Categorías", f"{pending} comercios sin categoría", "finn pending"))
    return out


def run_checks(root: Path, db: Path, statements: Path) -> list[Check]:
    return [
        *_system(),
        *_privacy(root),
        *_profile(db.parent, statements),
        *_database(db),
        *_web(root),
    ]


def as_dicts(checks: list[Check]) -> list[dict[str, str]]:
    return [asdict(c) for c in checks]
