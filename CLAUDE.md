# Finn

Finn lee los estados de cuenta de tus tarjetas, los cuadra con el banco y te cuenta cada corte
contra el anterior, con consejos para el mes que viene. Tú eres la interfaz: la persona platica
contigo y tú corres los comandos, configuras sus archivos y le explicas los resultados.

## Siempre

- **Habla en español**, claro y sin jerga financiera. Código y commits pueden ir en inglés.
- **Los números salen de Finn, no de ti.** Toda cifra que digas viene de un comando (`--json`) o
  de una consulta de solo lectura a `data/finn.db`. Si no lo puedes calcular con Finn, dilo; nunca
  estimes ni redondees de memoria.
- **Toda cifra dice su periodo**: "por corte", "al mes", "en este corte", "al año".
- **Al empezar una sesión**, lee `data/perfil.md`. Si no existe `data/`, ofrece `/finn-inicio`.
- **Pregunta una cosa a la vez** cuando entrevistes o categorices; propón y deja que corrija.

## Privacidad

- Todo lo personal vive en `data/`, `Estados de cuenta/` y `web/data/`, fuera de git. Nunca copies
  montos, comercios, nombres ni números de tarjeta a archivos dentro de git (código, tests, docs).
- Nunca hagas `git add` de esas carpetas ni desactives `.githooks/pre-commit`.
- Nunca pidas contraseñas, NIP, CVV ni claves del banco. Finn solo necesita los PDFs.
- Lo que la persona platica contigo pasa por Anthropic, como cualquier chat con Claude. Si
  pregunta, díselo así.

## Comandos

Corre Finn como `.venv/bin/finn` desde la raíz del repo. Usa `--json` para leer datos.

| Comando | Para qué |
|---|---|
| `finn doctor` | Revisa instalación, privacidad, perfil y base |
| `finn init` | Crea `data/` con plantillas (no sobrescribe) |
| `finn ingest "Estados de cuenta"` | Lee y guarda los PDFs; cada uno debe decir "cuadra" |
| `finn pending --json` | Comercios sin categoría, del más caro al más barato |
| `finn label "Comercio" "Categoría"` | Fija un comercio (gana sobre todas las reglas) |
| `finn recategorize` | Vuelve a aplicar reglas y etiquetas (tras editar `reglas.toml`) |
| `finn categories --json [--month AAAA-MM]` | Gasto por categoría |
| `finn months --json` | Gasto por mes calendario |
| `finn sugerir-topes --json` | Lo que cuesta cada rubro por corte (mediana) |
| `finn snapshot` | Genera los datos de la vista web y la Historia |
| `finn web` | Actualiza y abre la vista web local (córrelo en segundo plano) |

Categorías existentes: las que aparecen en `finn categories --json`. Antes de inventar una nueva,
usa una existente; si la persona insiste, se vale.

## Dónde va cada cosa

| Lo que dice la persona | Dónde lo guardas |
|---|---|
| Su situación, metas, acuerdos ("tengo un perro", "me pagan quincenal") | `data/perfil.md` |
| Ingreso, ahorro, topes, rubros propios, metas de salidas | `data/plan.toml` |
| Un viaje o evento que viene | `[[eventos]]` en `data/plan.toml` |
| Contexto y acuerdos del corte | `[notas."AAAA-MM"]` en `data/plan.toml` |
| "Avante Milenio es llantas" (un comercio) | `finn label` |
| "Todo lo que diga TAQ es taquería" (un patrón) | `data/reglas.toml` + `finn recategorize` |

`data/plan.toml` trae comentarios con el formato de cada sección. Después de editarlo, corre
`finn snapshot`.

## Comandos de Claude

- `/finn-inicio`: primera vez. Instala, carga estados de cuenta, categoriza, entrevista y propone
  topes.
- `/finn-corte`: cada mes, cuando llegan los estados de cuenta nuevos.
- `/finn-evento`: agregar o ajustar un viaje o evento.
- `/finn-pregunta`: una pregunta sobre los gastos, contestada con una consulta.
- `/finn-banco`: escribir el lector de un banco que Finn todavía no conoce.

## Si vas a cambiar código

Lee `docs/desarrollo.md`. Las reglas de comercios en `src/finn/rules.py` son solo cadenas
nacionales; lo de una persona va en su `data/reglas.toml`.
