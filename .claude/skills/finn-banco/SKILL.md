---
name: finn-banco
description: Escribir el lector (parser) de un banco o tipo de estado de cuenta que Finn todavía no soporta, validado contra los totales del propio estado de cuenta. Úsalo cuando `finn ingest` dice que no reconoce un PDF, o la persona pide agregar un banco o escribe "/finn-banco".
---

# /finn-banco

Un parser nuevo solo se acepta si los movimientos que lee cuadran con los totales que imprime el
propio estado de cuenta. Sin cuadre, no hay parser.

Antes de empezar, lee `docs/desarrollo.md` y `docs/adding-a-parser.md`, y estudia
`src/bankparser/parsers/bbva.py` (el parser probado con Finn): cómo detecta el banco, cómo lee
el periodo, la fecha de corte y la fecha límite, y cómo llena los totales de `StatementInfo`
que `_validate` compara con los movimientos y convierte en advertencias (`result.warnings`).

## Privacidad

- El PDF real nunca entra al repo, ni completo ni en pedazos. Trabaja con su texto en una carpeta
  temporal fuera del repo.
- Los tests usan texto inventado con la misma forma: cambia nombres, montos, números de tarjeta,
  RFC y direcciones. Revisa el diff antes de terminar: ningún dato real.

## Pasos

1. Extrae el texto de la primera página y de una página de movimientos con pdfplumber, a una
   carpeta temporal. Identifica: marca del banco en la primera página, formato de fechas, formato
   de montos, dónde están los totales (pagos, cargos, intereses, comisiones, saldo).
2. Crea `src/bankparser/parsers/<banco>.py` extendiendo `BaseParser`: `can_parse()` con algo
   único de la primera página, y `parse()` que llene `StatementInfo` (incluidos los totales) y las
   transacciones con su `TransactionType`.
3. Regístralo en `src/bankparser/parsers/__init__.py`.
4. Escribe `tests/test_parsers/test_<banco>.py` con texto inventado (mock de
   `extract_text_from_pdf`), incluyendo el caso de cuadre.
5. Corre `.venv/bin/pytest` y `.venv/bin/ruff check src tests`.
6. Prueba con el PDF real: `.venv/bin/finn ingest "Estados de cuenta"`. Debe decir "cuadra". Si no
   cuadra, encuentra el movimiento que falta o sobra; no relajes la validación.
7. Pregunta si quiere compartir el parser con quien le pasó Finn (un PR al repo original), y
   recuérdale que solo va código y tests inventados.
