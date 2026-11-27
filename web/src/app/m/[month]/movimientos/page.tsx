import { notFound } from "next/navigation"

import { type CutGroup, MovementsView } from "@/components/movements-view"
import { getSnapshot, latestMonth } from "@/lib/data"
import { addMonths } from "@/lib/format"

export default async function Movimientos({ params }: PageProps<"/m/[month]/movimientos">) {
  const { month } = await params
  const s = getSnapshot()
  if (!s?.reports[month]) notFound()

  // A calendar month's purchases land in two cuts: the one that closes this month and the
  // next one. Offer both; on the latest month start with the newest (the bill to pay now).
  const cutMonths = [month, addMonths(month, 1)]
  const groups: CutGroup[] = cutMonths
    .map((m) => ({ cutMonth: m, cycles: (s.cycles ?? []).filter((c) => c.cut_date.startsWith(m)) }))
    .filter((g) => g.cycles.length > 0)
  const isLatest = month === latestMonth(s)
  const defaultCut =
    (isLatest ? groups[groups.length - 1] : (groups.find((g) => g.cutMonth === month) ?? groups[0]))
      ?.cutMonth ?? null

  const ids = new Set(groups.flatMap((g) => g.cycles.map((c) => c.id)))
  const cycleRows = s.transactions.filter((t) => ids.has(t.statement_id))
  const monthRows = s.transactions.filter((t) => t.month === month)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-4xl font-semibold tracking-tight">Movimientos</h1>
        <p className="mt-1 max-w-2xl text-muted-foreground">
          El banco no cobra por mes calendario: cobra lo que entra entre una fecha de corte y la
          siguiente, y te da unos 20 días para pagarlo.
        </p>
      </div>
      <MovementsView
        month={month}
        groups={groups}
        defaultCut={defaultCut}
        cycleRows={cycleRows}
        monthRows={monthRows}
      />
    </div>
  )
}
