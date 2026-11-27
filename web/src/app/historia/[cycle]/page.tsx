import { notFound } from "next/navigation"

import {
  Advice,
  BudgetTable,
  Chapter,
  Delta,
  DowBars,
  Events,
  TicketBars,
  WorstDay,
  YearHabits,
} from "@/components/story"
import { getSnapshot } from "@/lib/data"
import { money, monthName, shortDate } from "@/lib/format"

const pct = (v: number) => `${Math.round(v * 100)}%`
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)

export default async function StoryPage({ params }: PageProps<"/historia/[cycle]">) {
  const { cycle } = await params
  const s = getSnapshot()
  const st = s?.stories?.[cycle]
  if (!s || !st) notFound()
  const { current: c, previous: p, year: y } = st
  const bolsa = st.budget.find((b) => b.key === "bolsa")
  const next = monthName(st.next_month)
  const weekendTotal = c.dow[4] + c.dow[5] + c.dow[6]
  const big = c.tickets.slice(2).reduce((acc, t) => acc + t.total, 0)
  const income = s.plan?.income ?? {}

  return (
    <article>
      <header className="max-w-3xl pb-10">
        <p className="text-sm text-muted-foreground">
          Corte del {shortDate(c.start)} al {shortDate(c.end)} · comparado con el corte que cerró en{" "}
          {monthName(st.previous_key)}
        </p>
        <h1 className="mt-2 font-heading text-[clamp(2.4rem,6vw,4.25rem)] leading-[1.02] font-semibold tracking-tight text-balance">
          {cap(monthName(cycle))}, contado.
        </h1>
        <p className="mt-5 text-lg leading-relaxed text-pretty">
          En gastos chicos (compras de menos de $1,000 en comida fuera, café, Uber, Oxxo, salidas y
          compras sueltas) se fueron <strong className="tabular font-semibold">{money(c.total)}</strong>{" "}
          en {c.count} compras, repartidas en {c.spend_days} de {c.days} días.
          {bolsa?.cap ? (
            <>
              {" "}
              Tu tope para la bolsa libre es de {money(bolsa.cap)} por corte.
            </>
          ) : null}
        </p>
        <p className="mt-2">
          <Delta now={c.total} before={p.total} />
        </p>
        {st.notes.context && (
          <p className="mt-5 border-l-2 border-primary pl-4 text-sm leading-relaxed text-muted-foreground">
            {st.notes.context}
          </p>
        )}
      </header>

      <Chapter
        eyebrow="Cuándo"
        figure={pct(c.weekend_share)}
        figureNote={`de tus gastos chicos fue de viernes a domingo (${money(weekendTotal)} en este corte)`}
        delta={<Delta now={weekendTotal} before={p.dow[4] + p.dow[5] + p.dow[6]} />}
        aside={<DowBars cur={c} prev={p} />}
      >
        <p>
          Gastaste algo en {c.sundays_with_spend} de los {c.sundays} domingos del corte; los domingos
          sumaron {money(c.dow[6])}. En el corte anterior fueron {money(p.dow[6])}.
        </p>
        <p className="text-muted-foreground">
          Del 1 al 7 de cada mes gastaste {money(c.first_week_per_day)} por día; el resto del corte,{" "}
          {money(c.rest_per_day)} por día.
        </p>
      </Chapter>

      <Chapter
        eyebrow="De qué tamaño"
        figure={money(big)}
        figureNote="en compras de $300 a $999 en este corte"
        delta={<Delta now={big} before={p.tickets.slice(2).reduce((a, t) => a + t.total, 0)} />}
        aside={<TicketBars m={c} />}
      >
        <p>
          Lo que pesa no son los cafés de $50: son comidas y salidas que se sienten «menos de mil».
          Cada una cuenta contra la bolsa, aunque sea chica.
        </p>
        {c.top_merchants.length > 0 && (
          <p className="text-muted-foreground">
            Donde más se fue:{" "}
            {c.top_merchants
              .slice(0, 3)
              .map(([m, n, t]) => `${m} (${money(t)}, ${n} ${n === 1 ? "compra" : "compras"})`)
              .join(", ")}
            .
          </p>
        )}
      </Chapter>

      <Chapter
        eyebrow="En cadena"
        figure={money(c.chain_total)}
        figureNote={`en ${c.chain_days} días con 3 o más compras chicas seguidas`}
        delta={<Delta now={c.chain_total} before={p.chain_total} />}
        aside={c.worst_day ? <WorstDay day={c.worst_day} /> : undefined}
      >
        <p>
          Saliste {c.outings} días en este corte (comida, café o eventos), con un costo promedio de{" "}
          {money(c.outing_avg)} por salida. En el corte anterior fueron {p.outings}.
        </p>
        <p>
          Uber Eats: {c.uber_eats.count} pedidos ({money(c.uber_eats.total)}). Uber de traslado:{" "}
          {c.uber_rides.count} viajes ({money(c.uber_rides.total)}).
        </p>
      </Chapter>

      <section aria-labelledby="budget" className="border-t py-10">
        <h2 id="budget" className="font-heading text-2xl font-semibold tracking-tight">
          Presupuesto del corte
        </h2>
        <p className="mt-1 mb-6 max-w-2xl text-sm text-muted-foreground">
          Todo lo que pasó por tus tarjetas en este corte, por rubro, contra tu tope mensual.
          {income.tope_tarjeta ? ` Tu tope total es de ${money(income.tope_tarjeta)} al mes` : ""}
          {income.ahorro ? `, después de apartar ${money(income.ahorro)} de ahorro.` : "."}
        </p>
        <BudgetTable lines={st.budget} />
      </section>

      <section aria-labelledby="advice" className="grid gap-10 border-t py-10 lg:grid-cols-2">
        <div>
          <h2 id="advice" className="font-heading text-2xl font-semibold tracking-tight">
            Para {next}
          </h2>
          <p className="mt-1 mb-6 text-sm text-muted-foreground">Sale de los números de este corte.</p>
          <Advice items={st.advice} />
        </div>
        {st.notes.tips.length > 0 && (
          <div>
            <h2 className="font-heading text-2xl font-semibold tracking-tight">Lo que hablamos</h2>
            <p className="mt-1 mb-6 text-sm text-muted-foreground">Acuerdos de este corte, fuera de los datos.</p>
            <ol className="space-y-4">
              {st.notes.tips.map((t, i) => (
                <li key={t} className="grid grid-cols-[1.5rem_1fr] gap-2 text-[15px] leading-relaxed">
                  <span className="tabular font-mono text-sm text-primary">{i + 1}.</span>
                  <span>{t}</span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>

      <section aria-labelledby="events" className="border-t py-10">
        <h2 id="events" className="mb-1 font-heading text-2xl font-semibold tracking-tight">
          Lo que viene
        </h2>
        <p className="mb-6 max-w-2xl text-sm text-muted-foreground">
          Viajes con presupuesto conservador. Cada uno se paga con lo que apartas mes a mes, nunca a
          meses. El mes del viaje, la bolsa libre baja a la mitad.
        </p>
        <Events events={st.events} month={st.next_month} />
      </section>

      <section aria-labelledby="year" className="border-t py-10">
        <h2 id="year" className="font-heading text-2xl font-semibold tracking-tight">
          Tus hábitos en 12 meses
        </h2>
        <p className="mt-1 mb-6 max-w-2xl text-sm text-muted-foreground">
          Del {shortDate(y.start)} {y.start.slice(0, 4)} al {shortDate(y.end)} {y.end.slice(0, 4)}. «Al
          mes» es el total del año entre 12.
        </p>
        <YearHabits y={y} />
      </section>
    </article>
  )
}
