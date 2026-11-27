import { TrendingUp } from "lucide-react"
import { notFound } from "next/navigation"

import { getSnapshot, type Recurring } from "@/lib/data"
import { money, monthName } from "@/lib/format"

// Families where two services at once usually means paying twice (finn/services.py)
const OVERLAP = new Set(["Asistente de IA", "Celular", "Streaming"])

export default async function Suscripciones({ params }: PageProps<"/m/[month]/suscripciones">) {
  const { month } = await params
  const r = getSnapshot()?.reports[month]
  if (!r) notFound()

  const active = r.recurring.filter((s) => s.active_now)
  const inactive = r.recurring.filter((s) => !s.active_now)
  const families = new Map<string, Recurring[]>()
  for (const s of active) families.set(s.family, [...(families.get(s.family) ?? []), s])
  const groups = [...families.entries()].sort(
    (a, b) => sum(b[1]) - sum(a[1]),
  )

  return (
    <div className="space-y-10">
      <div>
        <h1 className="font-heading text-4xl font-semibold tracking-tight">Suscripciones</h1>
        <p className="mt-2 max-w-2xl text-lg text-muted-foreground">
          Pagas <strong className="font-semibold text-foreground">{active.length} servicios</strong> que
          se cobran solos: <strong className="tabular font-semibold text-foreground">{money(r.recurring_monthly)}</strong>{" "}
          al mes, {money(r.recurring_monthly * 12)} al año.
        </p>
      </div>

      {r.new_services.length > 0 && (
        <div className="rounded-xl bg-ambar/10 p-4 text-sm ring-1 ring-ambar/30">
          <p className="font-medium">Cargos nuevos en {monthName(month)}</p>
          <p className="text-muted-foreground">
            {r.new_services.map(([s, v]) => `${s} ${money(v)}`).join(" · ")}. Si son
            suscripciones, se sumarán aquí el próximo mes.
          </p>
        </div>
      )}

      <div className="grid gap-5 md:grid-cols-2">
        {groups.map(([family, svcs]) => {
          const dup = OVERLAP.has(family) && svcs.length > 1
          return (
            <section key={family} className="rounded-xl bg-card p-5 ring-1 ring-border">
              <header className="flex items-baseline justify-between gap-3">
                <h2 className="font-heading text-lg font-semibold">{family}</h2>
                <span className="tabular text-sm text-muted-foreground">{money(sum(svcs))}/mes</span>
              </header>
              {dup && (
                <p className="mt-1 text-xs font-medium text-sello">
                  Pagas {svcs.length} para lo mismo. Quédate con uno.
                </p>
              )}
              <ul className="mt-3 divide-y">
                {svcs.map((s) => {
                  const jump = s.previous_typical && s.monthly > s.previous_typical * 1.4 && s.monthly - s.previous_typical > 200
                  return (
                    <li key={s.service} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                      <div>
                        <p className="font-medium">{s.service}</p>
                        <p className="text-xs text-muted-foreground">
                          {s.months_active} de los últimos meses
                          {jump && s.previous_typical ? (
                            <span className="ml-1.5 inline-flex items-center gap-1 text-sello">
                              <TrendingUp className="size-3" aria-hidden />
                              antes {money(s.previous_typical)}
                            </span>
                          ) : null}
                        </p>
                      </div>
                      <span className="tabular font-medium">{money(s.monthly)}</span>
                    </li>
                  )
                })}
              </ul>
            </section>
          )
        })}
      </div>

      {inactive.length > 0 && (
        <section>
          <h2 className="font-heading text-lg font-semibold">Ya no se cobraron</h2>
          <p className="text-sm text-muted-foreground">
            Aparecieron en meses anteriores pero no en {monthName(month)}. Si las cancelaste, bien hecho.
          </p>
          <p className="mt-2 text-sm">
            {inactive.map((s) => `${s.service} (${money(s.monthly)})`).join(" · ")}
          </p>
        </section>
      )}
    </div>
  )
}

const sum = (xs: Recurring[]) => xs.reduce((s, x) => s + x.monthly, 0)
