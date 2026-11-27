---
name: finn-pregunta
description: Contestar una pregunta sobre los gastos de la persona con una consulta a Finn, nunca de memoria. Úsalo para preguntas como "¿cuánto llevo en Uber este corte?", "¿cuánto gasté en restaurantes en octubre?", "¿cuándo termina la Mac?" o "/finn-pregunta".
---

# /finn-pregunta

Toda respuesta sale de una consulta. Si no se puede contestar con los datos, dilo.

## Cómo contestar

1. Decide el periodo. "Este corte" es el ciclo de la tarjeta principal que sigue abierto o el
   último cerrado; búscalo en `web/data/finn.json` (`cycles`) o en la tabla `statements`. "Este
   mes" sin más contexto es el corte, no el mes calendario; si la diferencia importa, pregunta.
2. Usa el comando que ya responde, si existe:
   - por categoría: `.venv/bin/finn categories --json --month AAAA-MM`;
   - por mes: `.venv/bin/finn months --json`;
   - por rubro y su tope: la historia del corte en `web/data/finn.json`.
3. Si no, consulta `data/finn.db` en modo solo lectura:

   ```bash
   sqlite3 -readonly data/finn.db "SELECT ROUND(SUM(amount), 2), COUNT(*) FROM transactions
     WHERE is_spend AND merchant LIKE '%Uber%' AND date BETWEEN '2026-10-22' AND '2026-11-21'"
   ```

   Tablas: `transactions` (date, month, merchant, description, amount, category, type,
   installment, is_spend, is_installment), `statements` (product, card, period_start,
   period_end, cut_date, due_date, summary_json), `installment_plans` (planes a meses:
   merchant, installment "5 de 20", pending_balance, required_payment).
   Suma siempre con `is_spend = 1`: los pagos a la tarjeta y el total de una compra a meses no
   son gasto.
4. Contesta en una o dos frases con la cifra, su periodo y cuántos movimientos son. Ofrece el
   detalle si son pocos.

Nunca escribas en `data/finn.db` desde aquí.
