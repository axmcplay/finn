"use client"

import { useState } from "react"

import { CycleStatement } from "@/components/cycle-statement"
import { TransactionsTable } from "@/components/transactions-table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { Cycle, Transaction } from "@/lib/data"
import { addMonths, money, monthLabel, monthName } from "@/lib/format"

export interface CutGroup {
  cutMonth: string // "2026-11": every card whose cut date falls in that month
  cycles: Cycle[]
}

export function MovementsView({
  month,
  groups,
  defaultCut,
  cycleRows,
  monthRows,
}: {
  month: string
  groups: CutGroup[]
  defaultCut: string | null
  cycleRows: Transaction[]
  monthRows: Transaction[]
}) {
  const [cut, setCut] = useState(defaultCut)
  const group = groups.find((g) => g.cutMonth === cut)
  const ids = new Set(group?.cycles.map((c) => c.id))
  const rows = cycleRows.filter((r) => ids.has(r.statement_id))
  const toPay = group?.cycles.reduce((s, c) => s + c.no_interest_payment, 0) ?? 0

  return (
    <Tabs defaultValue={group ? "corte" : "mes"} className="gap-6">
      <TabsList>
        <TabsTrigger value="corte" disabled={!group}>
          Por corte
        </TabsTrigger>
        <TabsTrigger value="mes">Por mes calendario</TabsTrigger>
      </TabsList>

      <TabsContent value="corte" className="space-y-6">
        {groups.length > 1 && (
          <div role="radiogroup" aria-label="Corte" className="flex flex-wrap gap-2">
            {groups.map((g) => {
              const active = g.cutMonth === cut
              return (
                <button
                  key={g.cutMonth}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setCut(g.cutMonth)}
                  className={`rounded-lg px-3 py-2 text-left text-sm ring-1 transition-colors focus-visible:outline-2 focus-visible:outline-ring ${
                    active ? "bg-primary text-primary-foreground ring-primary" : "bg-card ring-border hover:bg-accent"
                  }`}
                >
                  <span className="block font-medium">Corte de {monthName(g.cutMonth)}</span>
                  <span className={`block text-xs ${active ? "opacity-80" : "text-muted-foreground"}`}>
                    se paga en {monthName(addMonths(g.cutMonth, 1))}
                  </span>
                </button>
              )
            })}
          </div>
        )}

        {group && (
          <>
            {group.cycles.length > 1 && (
              <p className="text-lg">
                En el corte de {monthName(group.cutMonth)} pagas{" "}
                <strong className="tabular font-semibold">{money(toPay)}</strong> entre tus{" "}
                {group.cycles.length} tarjetas para no generar intereses.
              </p>
            )}
            <div className="grid gap-4 md:grid-cols-2">
              {group.cycles.map((c) => (
                <CycleStatement key={c.id} c={c} />
              ))}
            </div>
            <div>
              <h2 className="mb-1 font-heading text-xl font-semibold tracking-tight">
                Movimientos del corte
              </h2>
              <p className="mb-4 text-sm text-muted-foreground">
                Todo lo que entró en {group.cycles.length > 1 ? "estos estados de cuenta" : "este estado de cuenta"},
                aunque lo hayas comprado en otro mes.
              </p>
              <TransactionsTable key={group.cutMonth} rows={rows} />
            </div>
          </>
        )}
      </TabsContent>

      <TabsContent value="mes" className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Lo que compraste del 1 al último día de {monthLabel(month).toLowerCase()}, sin importar en qué
          corte cayó. Es la misma base que el resumen del mes.
        </p>
        <TransactionsTable rows={monthRows} />
      </TabsContent>
    </Tabs>
  )
}
