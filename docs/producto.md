# Finn como producto

Un repo que cualquiera clona, abre en Claude Code y le pasa sus estados de cuenta. A partir de ahí,
Claude hace el onboarding, la categorización y el ajuste del plan platicando. El producto sigue
siendo el mismo: leer los estados de cuenta, cuadrarlos con el banco y contar cada corte contra el
anterior, con consejos para el siguiente mes.

## Principios

- **Todo local.** Los PDFs, la base y el plan viven en la computadora de cada quien, fuera de git.
  No hay servidor ni cuentas.
- **Los números salen del código, no de Claude.** El motor en Python calcula, cuadra y genera la
  Historia. Claude pregunta, configura, explica y escribe notas, pero nunca inventa una cifra.
  Así el análisis es igual de confiable para todos.
- **Claude es la interfaz de configuración.** Nadie edita TOML a mano: lo dicen en el chat ("tengo
  un perro", "en marzo me voy a Oaxaca", "Avante Milenio es llantas") y Claude escribe el archivo.
- **Lo personal es de la persona.** El contexto vive en `data/` (no en la memoria de Claude de una
  máquina), así que se respalda, se mueve de computadora y se borra junto con sus datos.

## Tres capas

| Capa | Qué es | Dónde vive |
|---|---|---|
| Motor | Parsers por banco, ingesta, cuadre con el banco, cortes, Historia, consejos, web local | `src/`, `web/` (en git, igual para todos) |
| Perfil | Datos y acuerdos de cada persona | `data/` y `Estados de cuenta/` (fuera de git) |
| Claude | Comandos que guían el onboarding y la revisión mensual | `CLAUDE.md`, `.claude/skills/` (en git) |

### El perfil (`data/`)

| Archivo | Contenido | Quién lo escribe |
|---|---|---|
| `perfil.md` | Contexto en prosa: situación, ingreso, auto, negocio, metas, acuerdos. Claude lo lee al empezar cada sesión | Claude, en el chat |
| `plan.toml` | Ingreso, ahorro, topes por rubro, `[rubros]` propios, `[metas]`, eventos y notas de cada corte | Claude, en el chat |
| `reglas.toml` | Patrones de comercios propios (la taquería de tu calle) | Claude, al categorizar |
| `finn.db` | Movimientos, cortes y etiquetas manuales por comercio | `finn ingest`, `finn label` |

`finn init` crea los tres archivos de texto con plantillas comentadas; `finn doctor` revisa que se
lean bien.

## Onboarding: `/finn-inicio`

El amigo clona el repo, abre la carpeta en Claude Code (app de escritorio o terminal) y escribe
`/finn-inicio`. Claude:

1. **Instala.** Corre `./instalar` (Python con `uv`, dependencias del web con `pnpm`) y `finn doctor`
   para confirmar que todo funciona. Si falta algo del sistema, dice exactamente qué instalar.
2. **Explica la privacidad** en dos líneas: todo se queda en tu computadora; lo que platiques
   conmigo pasa por Anthropic, como cualquier chat con Claude.
3. **Pide los estados de cuenta.** "Pon tus PDFs en `Estados de cuenta/`, una carpeta por tarjeta.
   Mientras más meses, mejor la comparación; con 3 basta para empezar, 12 es ideal."
4. **Ingiere y cuadra.** `finn ingest`. Cada estado debe cuadrar con los totales del banco; si uno
   no cuadra, Claude lo dice y no sigue con ese PDF hasta entender por qué.
5. **Banco no soportado.** Si el banco no tiene parser, Claude ofrece escribirlo con `/finn-banco`
   (ver abajo).
6. **Categoriza platicando.** `finn pending --json` da los comercios sin categoría, ordenados por
   monto. Claude los presenta en grupos de 10 con su mejor propuesta; la persona corrige en lenguaje
   natural. Un comercio puntual va a `finn label`; un patrón (todas las sucursales) va a
   `reglas.toml`, seguido de `finn recategorize`.
7. **Entrevista de contexto.** Pocas preguntas, una por mensaje: ingreso y cada cuánto pagan,
   cuánto quiere ahorrar, gastos fijos fuera de tarjeta (renta, colegiaturas), si tiene auto,
   mascotas o negocio, y qué viajes o eventos vienen. Con eso escribe `perfil.md`.
8. **Propone topes.** `finn sugerir-topes` calcula la mediana de 12 meses por rubro. Claude la
   contrasta con el ingreso y el ahorro, propone topes y los ajustan juntos en `plan.toml`.
9. **Primera Historia.** `finn snapshot`, abre el web local y recorre el último corte: qué pasó,
   contra qué corte se compara y los tres consejos que más pesan.

## Cada mes: `/finn-corte`

Cuando llegan los estados de cuenta:

1. `finn ingest` con los PDFs nuevos y revisión del cuadre.
2. Etiquetar los comercios nuevos (normalmente pocos).
3. Preguntar qué viene: eventos, cambios de ingreso, gastos extraordinarios. Actualizar `plan.toml`
   y `perfil.md`.
4. Escribir `[notas."AAAA-MM"]`: contexto del corte y los acuerdos que no salen de los datos.
5. `finn snapshot` y recorrido por la Historia: este corte contra el anterior y qué hacer el mes
   que viene. Toda cifra dice su periodo ("al mes", "en este corte", "al año").

Comandos chicos para el resto del mes: `/finn-evento` (agregar o ajustar un viaje) y
`/finn-pregunta` ("¿cuánto llevo en Uber este corte?"), que responde con una consulta, no de memoria.

## Bancos

| Banco | Estado |
|---|---|
| BBVA crédito | Probado con 15 meses reales; cortes, cuadre y fecha límite |
| Amex, HSBC | Parsers heredados de bankparser; falta probarlos con Finn (cortes y cuadre) |
| Nu, Santander, Banorte, Banamex, débito | No hay parser |

`/finn-banco` es la respuesta a la cola larga de bancos. Claude extrae el texto del PDF, escribe el
parser con su generador de PDF falso y sus tests (nunca con el PDF real en el repo), y el parser
solo se acepta si los movimientos cuadran con los totales del propio estado de cuenta. Si el amigo
quiere, abre un PR al repo para que el banco quede para todos.

## Motor

Comandos que existen para el onboarding y la revisión mensual:

- `finn init`: crea `data/` con plantillas comentadas de `plan.toml`, `reglas.toml` y `perfil.md`.
- `finn doctor`: revisa Python, dependencias, privacidad (`.gitignore` y candado de git), perfil,
  base, cuadre, comercios pendientes, Tesseract (solo para HSBC) y el web. Solo lee.
- `finn recategorize`: vuelve a aplicar reglas y etiquetas a lo ya guardado (`--dry-run` para ver).
- `finn sugerir-topes`: mediana por rubro de los últimos 12 cortes, con y sin cortes atípicos.
- Salida `--json` en `pending`, `months`, `categories`, `recategorize`, `sugerir-topes` y `doctor`.
- `[tarjetas] principal` en `plan.toml` (nombre de carpeta o últimos 4 dígitos).
- `finn web`: actualiza el snapshot y levanta la vista local.
- `finn ingest` usa `Estados de cuenta/` por defecto.

Pendiente: más reglas genéricas conforme lleguen datos de otras personas.

## Distribución

- **Repo nuevo y propio**, publicado como template en GitHub. El parser viene de bankparser (MIT,
  Pedro Perafan): se conserva la licencia y el crédito. Este repo no se sube.
- `CLAUDE.md` es para quien usa Finn (comandos, privacidad, español, dónde va cada cosa); lo de
  desarrollo está en `docs/desarrollo.md`. El README de bankparser está en `docs/bankparser.md`.
- `.githooks/pre-commit` impide subir `data/`, `Estados de cuenta/`, `web/data/`, PDFs, CSV, bases
  SQLite y líneas que parecen un número de tarjeta, aunque alguien quite el `.gitignore`.
  `./instalar` lo activa.
- `./instalar` usa `uv` si está, o cualquier Python 3.10+; instala el web si hay `pnpm`.
- Requisito: Claude Code. Con la app de escritorio no hace falta tocar la terminal.

## Fases

1. **Separar lo personal.** Hecho (26 nov 2026): reglas propias en `data/reglas.toml`, rubros y
   metas en `plan.toml`, tests sin datos reales.
2. **Motor genérico.** Hecho (27 nov 2026): `init`, `doctor`, `recategorize`, `sugerir-topes`,
   salidas JSON, tarjeta principal configurable, `finn web` y más cadenas nacionales.
3. **Capa Claude.** Hecho (27 nov 2026): `CLAUDE.md` de usuario y skills `/finn-inicio`,
   `/finn-corte`, `/finn-evento`, `/finn-pregunta` y `/finn-banco`; el contexto del primer usuario
   pasó de la memoria de Claude a su `data/perfil.md`.
4. **Bancos.** Pospuesta: probar Amex y HSBC de punta a punta y validar `/finn-banco` con un banco
   nuevo.
5. **Beta con un amigo.** Listo en local: instalador, candado de git y README de Finn. Falta crear
   el repo nuevo, pasárselo a un amigo y observar dónde se atora el onboarding.

## Preguntas abiertas

- ¿Tus amigos tienen otros bancos? Eso decide qué parser se escribe primero.
- ¿Tarjetas de débito y cuentas de nómina entran? Cambian el modelo: hay ingresos, no solo gastos.
- ¿Un perfil por persona o parejas que comparten gastos?
- ¿El web se queda en Next.js (requiere Node) o se simplifica a HTML estático generado por Python,
  que instala más fácil?
