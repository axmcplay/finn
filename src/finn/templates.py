"""Starting files for a new profile (`finn init`). Claude fills them in during onboarding."""

from __future__ import annotations

PLAN = """\
# Tu plan con Finn. Lo lee `finn snapshot` y lo ajustas con Claude cada mes.
# Vive en data/ (fuera de git): son tus números personales.

[ingreso]
# mensual = 30000        # lo que te depositan al mes, neto
# ahorro = 4500          # lo que apartas el día de pago, antes de gastar
# tope_tarjeta = 20000   # todo lo que pasa por tus tarjetas en un corte
# situacion = "Una línea con tu contexto: trabajo, cambios que vienen."

# La tarjeta cuyos cortes definen "el mes". Nombre de la carpeta o últimos 4 dígitos.
# Si no la pones, es la que tiene más estados de cuenta.
[tarjetas]
# principal = "Tarjeta Oro"

# Tope por rubro, por corte. Corre `finn sugerir-topes` para ver lo que gastas de verdad.
# Rubros: bolsa, mensualidades, trabajo, auto, super, salud, telefonia, mascotas, gobierno, banco.
# `viajes` no va aquí: sale de lo que hay que apartar para los eventos de abajo.
[topes]
# bolsa = 6000           # comida fuera, café, Uber, Oxxo, salidas, compras chicas
# banco = 0              # intereses y comisiones: cero si pagas el total

# Rubros propios: renombran o agregan rubros (un negocio, hijos, una casa).
# [rubros.negocio]
# nombre = "Mi negocio"
# categorias = ["Software e IA", "Publicidad"]

# Metas de hábitos que la Historia usa para darte consejos.
[metas]
# salidas_por_corte = 4  # una por fin de semana
# tope_por_salida = 800  # todo incluido

# Eventos que vienen. `desde` es el primer mes en que empiezas a apartar; el monto se reparte
# parejo hasta `mes`.
# [[eventos]]
# nombre = "Boda de mi prima"
# mes = "2027-03"
# cuando = "mediados de marzo"
# desde = "2026-12"
# presupuesto = 8000
# partidas = [["Transporte", 3000], ["Hospedaje", 3000], ["Regalo", 2000]]
# consejos = ["Compra el transporte con dos meses de anticipación."]

# Notas de cada corte: contexto y acuerdos que no salen solos de los datos.
# [notas."2026-11"]
# contexto = "Qué pasó este corte."
# consejos = ["Un acuerdo concreto para el mes que viene."]
"""

REGLAS = """\
# Tus reglas de comercios. Se revisan después de las genéricas de src/finn/rules.py, así que
# sirven para lo local: la taquería de tu calle, tu gimnasio, la gasolinera de siempre.
# `patron` es una expresión regular sobre la descripción limpia (sin distinguir mayúsculas).
# Para forzar un comercio aunque una regla genérica lo atrape: finn label "Comercio" "Categoría".
# Después de editar este archivo corre: finn recategorize

# [[reglas]]
# categoria = "Restaurantes y bares"
# patron = "TAQUERIA EL PASTORCITO"
"""

PERFIL = """\
# Perfil

Contexto en prosa que Claude lee al empezar cada sesión de Finn. Lo escribe Claude contigo en la
entrevista de `/finn-inicio` y lo actualiza en cada `/finn-corte`. Vive en data/ (fuera de git).

## Situación

- Ingreso: (cuánto, neto o bruto, cada cuánto te pagan)
- Tarjetas: (cuáles y para qué usas cada una)
- Gastos fijos fuera de tarjeta: (renta, colegiaturas, créditos)

## Contexto

- Auto, mascotas, negocio, dependientes:

## Metas

- Ahorro:
- Lo que quieres cambiar:

## Acuerdos

- (reglas que acordaste, por ejemplo: "la bolsa libre se paga con débito")

## Historial de sesiones

- (fecha: qué se revisó y qué se decidió)
"""

FILES = {"plan.toml": PLAN, "reglas.toml": REGLAS, "perfil.md": PERFIL}
