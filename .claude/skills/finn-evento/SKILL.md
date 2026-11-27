---
name: finn-evento
description: Agregar, ajustar o quitar un viaje o evento del plan de Finn, con un presupuesto conservador repartido en apartados mensuales. Úsalo cuando la persona menciona un viaje, boda, festival, cumpleaños u otro gasto futuro, o escribe "/finn-evento".
---

# /finn-evento

Un evento es un gasto futuro que se aparta poco a poco. Finn reparte `presupuesto` parejo desde el
mes `desde` hasta el mes `mes`, y la Historia lo muestra en el rubro de viajes.

## Preguntas (una a la vez, salta lo que ya dijo)

1. ¿Qué es y cuándo? (mes y, si sabe, la fecha)
2. ¿Desde dónde y cómo vas a llegar?
3. ¿Dónde te vas a quedar y con quién compartes gastos?
4. ¿Hay algo que ya pagaste?

## Presupuesto

- Si ya hizo un viaje parecido, búscalo en sus movimientos (`finn categories --json --month`,
  o una consulta de solo lectura a `data/finn.db` en la categoría Viajes) y úsalo de referencia.
  Di la cifra con su periodo.
- Propón un presupuesto conservador por partidas: transporte, hospedaje, comida, entradas,
  traslados. "Conservador" es lo mínimo para ir y disfrutarlo, no el máximo.
- Calcula cuánto hay que apartar al mes: presupuesto ÷ meses de `desde` a `mes` (inclusive).
  Di si cabe en lo que le queda después de sus topes; si no, propón recortar el evento, no el
  siguiente corte.

## Escribir el evento

Agrega o actualiza en `data/plan.toml`:

```toml
[[eventos]]
nombre = "Boda de mi prima"
mes = "2027-03"
cuando = "mediados de marzo"
desde = "2026-12"
presupuesto = 8000
referencia = "De dónde salen los montos."
partidas = [["Transporte", 3000], ["Hospedaje", 3000], ["Regalo", 2000]]
consejos = ["Compra el transporte con dos meses de anticipación."]
```

Las partidas deben sumar `presupuesto`. Después corre `.venv/bin/finn snapshot` y confirma el
apartado mensual que muestra la Historia.

Si el evento ya pasó o se cancela, pregunta antes de quitarlo y anota en `data/perfil.md` cuánto
costó de verdad.
