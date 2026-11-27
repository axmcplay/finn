---
name: finn-corte
description: Revisión mensual de Finn cuando llegan estados de cuenta nuevos. Lee y cuadra los PDFs, categoriza lo nuevo, pregunta qué viene, actualiza plan y perfil, escribe las notas del corte y recorre la Historia contra el corte anterior. Úsalo cuando la persona dice que ya llegaron sus estados de cuenta, "revisemos el mes", "nuevo corte" o "/finn-corte".
---

# /finn-corte

La revisión de cada mes. Antes de empezar, lee `data/perfil.md` y las `[notas]` del corte anterior
en `data/plan.toml`: vas a revisar si se cumplieron esos acuerdos.

## 1. Leer y cuadrar

1. Confirma que los PDFs nuevos ya están en `Estados de cuenta/<tarjeta>/`.
2. `.venv/bin/finn ingest "Estados de cuenta"`. Volver a leer los PDFs viejos es seguro: se
   reemplazan, no se duplican.
3. Reporta cuántos cuadran. Un estado con ⚠ se explica en palabras y no se oculta.

## 2. Comercios nuevos

1. `.venv/bin/finn pending --json --month AAAA-MM` con los meses del corte nuevo.
2. Propón categorías en una tabla, la persona corrige, aplica con `finn label` o
   `data/reglas.toml` + `finn recategorize` (ver `CLAUDE.md`).

## 3. Lo que viene

Pregunta, una cosa a la vez:

1. ¿Cambió algo de tu ingreso o tu situación?
2. ¿Viene algún viaje, evento o gasto extraordinario? (si sí, usa el flujo de `/finn-evento`)
3. ¿Algo de este corte que deba saber? (un gasto que no se repite, algo compartido)

Actualiza `data/perfil.md` y `data/plan.toml` con lo que cambie.

## 4. Notas del corte

El corte se nombra por el mes en que cierra la tarjeta principal (corte del 21 de noviembre →
`"2026-11"`). Escribe en `data/plan.toml`:

```toml
[notas."AAAA-MM"]
contexto = "Qué pasó en este corte, en una o dos frases."
consejos = [
  "Un acuerdo concreto y medible para el mes que viene.",
]
```

Los consejos son acuerdos con la persona, no frases genéricas: con monto, periodo y cómo saber si
se cumplió. Antes de escribirlos, léeselos y ajústalos con ella.

## 5. Historia

1. `.venv/bin/finn snapshot`.
2. Lee la historia del corte desde `web/data/finn.json` (`stories["AAAA-MM"]`) y cuéntala:
   - gasto del corte contra el anterior, por rubro contra su tope;
   - qué acuerdos del corte anterior se cumplieron y cuáles no;
   - los consejos de Finn y los que acordaron.
3. Ofrece abrir la vista con `.venv/bin/finn web` (en segundo plano).

## 6. Cierre

Agrega una línea en "Historial de sesiones" de `data/perfil.md`: fecha, corte revisado y lo
decidido.
