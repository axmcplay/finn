import Link from "next/link"
import { notFound } from "next/navigation"

import { CategoryBars } from "@/components/category-bars"
import { Goals } from "@/components/goals"
import { HistoryChart } from "@/components/history-chart"
import { Insights } from "@/components/insights"
import { Receipt } from "@/components/receipt"
import { getSnapshot } from "@/lib/data"
import { money, monthName } from "@/lib/format"

export default async function MonthSummary({ params }: PageProps<"/m/[month]">) {
  const { month } = await params
  const r = getSnapshot()?.reports[month]
  if (!r) notFound()

  const diff = r.total - r.baseline_avg
  const hasBaseline = r.baseline_avg > 0
  const usage = r.credit_limit ? r.balance / r.credit_limit : 0
  const lump = r.deferred_lump.reduce((s, p) => s + p.pending, 0)

  return (
    <div className="space-y-14">
      {/* Headline + the receipt */}
      {/* on phones the receipt comes right after the headline */}
      <section className="grid items-start gap-x-10 gap-y-8 lg:grid-cols-[1fr_minmax(0,24rem)]">
          <div className="lg:col-start-1 lg:row-start-1">
            <h1 className="font-heading text-[clamp(2.4rem,6vw,4.25rem)] leading-[1.02] font-semibold tracking-tight text-balance">
              {monthName(month)[0].toUpperCase() + monthName(month).slice(1)} te costó{" "}
              <span className="tabular whitespace-nowrap">{money(r.total)}</span>.
            </h1>
            {hasBaseline && (
              <p className="mt-4 max-w-xl text-lg text-muted-foreground">
                {diff >= 0 ? (
                  <>
                    Son{" "}
                    <strong className="font-semibold text-sello">{money(diff)} más</strong> que tu
                    promedio de los seis meses anteriores ({money(r.baseline_avg)}).
                  </>
                ) : (
                  <>
                    Son{" "}
                    <strong className="font-semibold text-abono">{money(-diff)} menos</strong> que
                    tu promedio de los seis meses anteriores ({money(r.baseline_avg)}).
                  </>
                )}
              </p>
            )}
          </div>
        <div className="lg:sticky lg:top-6 lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <Receipt month={month} cuts={r.cuts} total={r.total_saving} />
        </div>
        <div className="space-y-8 lg:col-start-1 lg:row-start-2">
          <HistoryChart history={r.history} current={month} average={r.baseline_avg} />
          <Goals month={month} goals={r.goals} />
        </div>
      </section>

      {/* Money already promised before the month starts */}
      <section aria-labelledby="commit-title">
        <h2 id="commit-title" className="font-heading text-2xl font-semibold tracking-tight">
          Lo que ya está comprometido
        </h2>
        <div className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-xl bg-border ring-1 ring-border lg:grid-cols-4">
          <Stat label="Mensualidades a meses" value={money(r.committed_monthly)} note="cada mes" href={`/m/${month}/meses`} />
          <Stat label="Suscripciones" value={money(r.recurring_monthly)} note="cada mes" href={`/m/${month}/suscripciones`} />
          <Stat
            label="Uso de tu línea"
            value={`${Math.round(usage * 100)}%`}
            note={usage > 0.3 ? "arriba de 30% afecta tu historial" : "debajo de 30%, bien"}
            tone={usage > 0.3 ? "sello" : "abono"}
          />
          <Stat
            label="Compre ahora, pague después"
            value={money(lump)}
            note={lump > 0 ? "se cobra en un solo pago" : "nada pendiente"}
            tone={lump > 0 ? "sello" : undefined}
            href={`/m/${month}/meses`}
          />
        </div>
      </section>

      <section aria-labelledby="cat-title">
        <h2 id="cat-title" className="font-heading text-2xl font-semibold tracking-tight">
          En qué se fue
        </h2>
        <p className="mt-1 mb-6 text-sm text-muted-foreground">
          Cada categoría contra tu promedio. Las rojas son las que se salieron de lo normal.
        </p>
        <CategoryBars lines={r.categories} />
        <Link
          href={`/m/${month}/movimientos`}
          className="mt-6 inline-block text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          Ver los movimientos de {monthName(month)} →
        </Link>
      </section>

      <section aria-labelledby="ins-title">
        <h2 id="ins-title" className="mb-6 font-heading text-2xl font-semibold tracking-tight">
          Lo que noté
        </h2>
        <Insights items={r.insights} />
      </section>
    </div>
  )
}

function Stat({
  label,
  value,
  note,
  tone,
  href,
}: {
  label: string
  value: string
  note: string
  tone?: "sello" | "abono"
  href?: string
}) {
  const color = tone === "sello" ? "text-sello" : tone === "abono" ? "text-abono" : "text-muted-foreground"
  const body = (
    <>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="tabular mt-1 font-heading text-2xl font-semibold">{value}</p>
      <p className={`mt-0.5 text-xs ${color}`}>{note}</p>
    </>
  )
  return href ? (
    <Link href={href} className="block bg-card p-5 transition-colors hover:bg-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring">
      {body}
    </Link>
  ) : (
    <div className="bg-card p-5">{body}</div>
  )
}
