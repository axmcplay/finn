import { notFound } from "next/navigation"

import { Progress } from "@/components/ui/progress"
import { getSnapshot } from "@/lib/data"
import { addMonths, money, monthLabel, monthName } from "@/lib/format"

export default async function Meses({ params }: PageProps<"/m/[month]/meses">) {
  const { month } = await params
  const r = getSnapshot()?.reports[month]
  if (!r) notFound()

  const plans = [...r.plans].sort((a, b) => b.pending - a.pending)
  const owed = plans.reduce((s, p) => s + p.pending, 0)
  // How the monthly commitment shrinks as plans finish
  const ahead = Array.from({ length: 12 }, (_, i) => addMonths(month, i + 1)).map((m) => ({
    month: m,
    amount: plans.filter((p) => p.ends >= m).reduce((s, p) => s + p.monthly, 0),
  }))
  const peak = Math.max(...ahead.map((a) => a.amount), 1)

  return (
    <div className="space-y-10">
      <div>
        <h1 className="font-heading text-4xl font-semibold tracking-tight">Compras a meses</h1>
        <p className="mt-2 max-w-2xl text-lg text-muted-foreground">
          Debes <strong className="tabular font-semibold text-foreground">{money(owed)}</strong> en{" "}
          {plans.length} compras. Cada mes ya tienes{" "}
          <strong className="tabular font-semibold text-foreground">{money(r.committed_monthly)}</strong>{" "}
          apartados antes de gastar un peso.
        </p>
      </div>

      {r.deferred_lump.length > 0 && (
        <section className="rounded-xl bg-sello/8 p-5 ring-1 ring-sello/30">
          <h2 className="font-heading text-lg font-semibold text-sello">Compre ahora, pague después</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Estas compras no se cobran a meses: llega todo el monto en un solo pago. Revisa la fecha en
            la app de tu banco para que no te tome por sorpresa.
          </p>
          <ul className="mt-3 space-y-1 text-sm">
            {r.deferred_lump.map((p) => (
              <li key={p.merchant + p.original} className="flex justify-between gap-4">
                <span>{p.merchant}</span>
                <span className="tabular font-semibold">{money(p.pending)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="font-heading text-xl font-semibold">Cuándo se libera tu dinero</h2>
        <p className="mb-4 text-sm text-muted-foreground">
          Lo que pagarás de mensualidades cada mes si no compras nada nuevo a meses.
        </p>
        <ul className="grid grid-cols-12 items-end gap-1.5" style={{ height: "9rem" }}>
          {ahead.map((a) => (
            <li key={a.month} className="flex h-full flex-col items-center justify-end gap-1 text-center" title={`${monthLabel(a.month)}: ${money(a.amount)}`}>
              <span className="tabular hidden text-[10px] text-muted-foreground sm:block">
                {a.amount ? `${Math.round(a.amount / 1000)}k` : "0"}
              </span>
              <span className="w-full max-w-7 rounded-t bg-primary" style={{ height: `${(a.amount / peak) * 100}%`, minHeight: a.amount ? 2 : 0 }} />
              <span className="text-[10px] text-muted-foreground">{monthName(a.month, true)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="overflow-hidden rounded-xl bg-card ring-1 ring-border">
        <ul className="divide-y">
          {plans.map((p) => (
            <li key={p.merchant + p.original} className="grid gap-2 p-5 sm:grid-cols-[1fr_12rem_8rem] sm:items-center sm:gap-6">
              <div>
                <p className="font-medium">{p.merchant}</p>
                <p className="text-xs text-muted-foreground">
                  {p.card} · compra de {money(p.original)} · termina en {monthLabel(p.ends).toLowerCase()}
                </p>
              </div>
              <div>
                <Progress value={(p.paid_n / p.total_n) * 100} aria-label={`${p.paid_n} de ${p.total_n} pagos`} />
                <p className="tabular mt-1 text-xs text-muted-foreground">
                  {p.paid_n} de {p.total_n} pagos · {money(p.monthly)}/mes
                </p>
              </div>
              <p className="tabular text-right font-heading text-lg font-semibold">
                {money(p.pending)}
                <span className="block text-xs font-normal text-muted-foreground">por pagar</span>
              </p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
