# Finn

Tus estados de cuenta, contados como historia. Finn lee los PDFs de tus tarjetas, revisa que
cuadren con los totales del banco y te cuenta cada corte contra el anterior: en qué se fue el
dinero, qué hábitos se repiten y qué hacer el mes que viene.

No tiene pantallas de configuración: lo configuras platicando con Claude en Claude Code.

## Qué necesitas

- Una Mac (o Linux) con [Claude Code](https://claude.com/claude-code). La app de escritorio
  basta; no hace falta usar la terminal.
- Los estados de cuenta en PDF de tus tarjetas. Hoy Finn lee **BBVA crédito**; Amex y HSBC
  tienen lector pero todavía no están probados con Finn. Para otro banco, Claude puede escribir el
  lector contigo (`/finn-banco`).

## Empezar

1. Clona este repositorio y ábrelo en Claude Code.
2. Escribe `/finn-inicio`.

Claude instala lo necesario, te pide los PDFs, los lee y cuadra, categoriza tus gastos contigo,
te hace unas preguntas sobre tu situación y propone topes con lo que gastas de verdad. Al final
recorre contigo tu primera Historia.

Si prefieres la terminal: `./instalar` y luego `.venv/bin/finn --help`.

## Cada mes

Cuando lleguen tus estados de cuenta, ponlos en `Estados de cuenta/<tu tarjeta>/` y escribe
`/finn-corte`. Para el resto del mes:

- `/finn-evento`: un viaje o evento que viene, con lo que hay que apartar al mes.
- `/finn-pregunta`: "¿cuánto llevo en Uber este corte?", contestado con tus datos.

`.venv/bin/finn web` abre la vista web en tu computadora.

## Privacidad

- Todo se queda en tu computadora. Tus PDFs, movimientos, plan y perfil viven en
  `Estados de cuenta/`, `data/` y `web/data/`, que git ignora, y un candado de git (`.githooks/`)
  bloquea cualquier commit que los incluya.
- No hay servidor ni cuentas. Finn nunca pide contraseñas del banco.
- Lo que platicas con Claude pasa por Anthropic, como cualquier chat con Claude.

## Cómo está hecho

- **Motor** (`src/`): Python. Lee los PDFs, cuadra, categoriza y calcula. Los números salen de
  aquí, nunca de Claude.
- **Perfil** (`data/`, fuera de git): `perfil.md`, `plan.toml`, `reglas.toml` y la base `finn.db`.
- **Claude** (`CLAUDE.md`, `.claude/skills/`): los comandos `/finn-…` que guían cada sesión.
- **Web** (`web/`): Next.js local que muestra la Historia de cada corte.

Para cambiar el código, ver [docs/desarrollo.md](docs/desarrollo.md). El plan del producto está en
[docs/producto.md](docs/producto.md).

## Créditos

Los lectores de PDF vienen de [bank-statement-parser](https://github.com/Perafan18/bank-statement-parser)
de Pedro Perafan, bajo licencia MIT (ver [LICENSE](LICENSE) y
[docs/bankparser.md](docs/bankparser.md)).
