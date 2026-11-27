import { CircleCheck, CircleX } from "lucide-react"

import type { Goal } from "@/lib/data"
import { addMonths, money, monthName } from "@/lib/format"

export function Goals({ month, goals }: { month: string; goals: Goal[] }) {
  const prev = monthName(addMonths(month, -1))
  if (goals.length === 0) {
    return (
      <section className="rounded-xl bg-card p-6 ring-1 ring-border">
        <h2 className="font-heading text-xl font-semibold">Seguimiento</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          En {prev} no hubo recortes sugeridos, así que no hay metas que revisar este mes.
        </p>
      </section>
    )
  }
  const met = goals.filter((g) => g.met).length
  return (
    <section aria-labelledby="goals-title" className="rounded-xl bg-card p-6 ring-1 ring-border">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="goals-title" className="font-heading text-xl font-semibold">
          ¿Cumpliste lo de {prev}?
        </h2>
        <p className="tabular shrink-0 text-sm text-muted-foreground">
          <span className="font-heading text-2xl font-semibold text-foreground">{met}</span> de{" "}
          {goals.length}
        </p>
      </div>
      <ul className="mt-4 divide-y">
        {goals.map((g) => (
          <li key={g.title} className="flex gap-3 py-3">
            {g.met ? (
              <CircleCheck className="mt-0.5 size-5 shrink-0 text-abono" aria-hidden />
            ) : (
              <CircleX className="mt-0.5 size-5 shrink-0 text-sello" aria-hidden />
            )}
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">
                <span className="sr-only">{g.met ? "Cumplido: " : "No cumplido: "}</span>
                {g.target}
              </p>
              <p className="tabular text-xs text-muted-foreground">
                {g.target_value ? `Meta ${money(g.target_value)} · ` : "Meta $0 · "}
                gastaste{" "}
                <span className={g.met ? "text-abono" : "font-medium text-sello"}>
                  {money(g.actual)}
                </span>
              </p>
            </div>
            <span
              className={`h-fit shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                g.met ? "bg-abono/12 text-abono" : "bg-sello/10 text-sello"
              }`}
            >
              {g.met ? "Cumplido" : "Pendiente"}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
