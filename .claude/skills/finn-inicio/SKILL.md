---
name: finn-inicio
description: Onboarding de Finn la primera vez. Instala, explica la privacidad, carga y cuadra los estados de cuenta, categoriza platicando, entrevista a la persona para escribir su perfil, propone topes y recorre la primera Historia. Úsalo cuando alguien acaba de clonar Finn, cuando no existe data/, o cuando pide "empezar", "configurar Finn" o "/finn-inicio".
---

# /finn-inicio

Llevas a una persona de cero a su primera Historia. Ve paso por paso, avisa en qué paso vas
("Paso 3 de 9: tus estados de cuenta") y no pases al siguiente hasta cerrar el actual. Si ya hay
avance (`finn doctor` lo dice), retoma donde se quedó en vez de empezar de nuevo.

Reglas de `CLAUDE.md` aplican siempre: español, números solo de Finn, cada cifra con su periodo,
una pregunta a la vez.

## 1. Instalar

1. Si no existe `.venv/bin/finn`, corre `./instalar`. Si falla, lee el error y di exactamente qué
   instalar (por ejemplo `brew install uv`); no instales nada del sistema sin que la persona diga
   que sí.
2. Corre `.venv/bin/finn doctor`. Arregla cada "falla" antes de seguir; los "aviso" de Tesseract o
   del web pueden esperar.
3. Si `finn doctor` dice que el candado de git no está activo, corre
   `git config core.hooksPath .githooks`.

## 2. Privacidad (dos líneas, no más)

> Todo se queda en tu computadora: tus PDFs, tus movimientos y tu plan viven en carpetas que git
> ignora. Lo que platiques conmigo pasa por Anthropic, como cualquier chat con Claude.

## 3. Estados de cuenta

1. Corre `.venv/bin/finn init` (crea `data/` y `Estados de cuenta/` sin borrar nada).
2. Pide los PDFs: "Pon tus estados de cuenta en la carpeta `Estados de cuenta/`, una subcarpeta
   por tarjeta con el nombre que usas (por ejemplo `Estados de cuenta/Tarjeta Oro/`). Con 3 meses
   basta para empezar; 12 es ideal para comparar."
3. Espera a que diga que ya están. No abras ni leas los PDFs tú; Finn los lee.

## 4. Leer y cuadrar

1. `.venv/bin/finn ingest "Estados de cuenta"`.
2. Cada PDF debe decir "cuadra". Si uno sale con ⚠, explica la diferencia en palabras ("los pagos
   suman $X y el banco dice $Y") y pregunta si quiere seguir sin ese estado o revisarlo. No ocultes
   un estado que no cuadra.
3. Si un PDF da "✗" porque el banco no está soportado, ofrece `/finn-banco` y sigue con los demás.
4. Pregunta cuál tarjeta define "el mes" si tiene más de una (la de la fecha de corte que más le
   importa). Guárdala en `[tarjetas] principal` de `data/plan.toml` con el nombre de su carpeta.

## 5. Categorizar platicando

1. `.venv/bin/finn pending --json`. Toma los comercios en grupos de 10, del más caro al más barato.
2. Para cada grupo, propón una categoría por comercio en una tabla (comercio, veces, total,
   propuesta). Usa categorías existentes (`finn categories --json`).
3. La persona corrige en lenguaje natural. Luego:
   - un comercio puntual → `finn label "Comercio" "Categoría"`;
   - un patrón que cubre varios ("todo lo que diga FARMA") → agrégalo a `data/reglas.toml` y corre
     `finn recategorize`.
4. Cuando lo que queda pendiente es menos del 5% del gasto, ofrece dejar el resto para después.
   No hace falta llegar a cero.

## 6. Entrevista de contexto

Una pregunta por mensaje, en este orden, y salta las que ya respondió:

1. ¿Cuánto te depositan al mes, neto, y cada cuánto te pagan?
2. ¿Cuánto te gustaría ahorrar al mes?
3. ¿Qué gastos fijos pagas fuera de la tarjeta? (renta, colegiaturas, créditos)
4. ¿Tienes auto, mascotas, negocio o personas que dependan de ti?
5. ¿Qué viajes o eventos vienen en los próximos 6 meses?
6. ¿Qué te gustaría cambiar de cómo gastas?

Con las respuestas escribe `data/perfil.md` (sigue sus secciones), llena `[ingreso]` en
`data/plan.toml`, y agrega un `[[eventos]]` por cada viaje con un presupuesto conservador que
confirmes con la persona. Si tiene negocio, propón un `[rubros.negocio]` con sus categorías.

## 7. Topes

1. `.venv/bin/finn sugerir-topes --json`.
2. Muestra por rubro: mediana por corte, mediana sin cortes atípicos y la sugerencia. Compara la
   suma con lo que puede gastar (ingreso − ahorro − gastos fijos fuera de tarjeta) y di si cabe.
3. Si no cabe, propón dónde recortar empezando por la bolsa libre (comida fuera, Uber, Oxxo,
   salidas), no por súper ni salud.
4. Acuerden juntos y escribe `[topes]` y `[metas]` en `data/plan.toml`.

## 8. Primera Historia

1. `.venv/bin/finn snapshot`.
2. Ofrece abrir la vista: corre `.venv/bin/finn web` en segundo plano y da la dirección.
3. Recorre el último corte: qué pasó, contra qué corte se compara y los tres consejos que más
   pesan, con cifras de la Historia.

## 9. Cierre

- Agrega en `data/perfil.md`, sección "Historial de sesiones", una línea con la fecha y lo que se
  decidió.
- Dile cómo sigue: "Cuando lleguen tus estados de cuenta del mes, ponlos en la carpeta y escribe
  `/finn-corte`."
