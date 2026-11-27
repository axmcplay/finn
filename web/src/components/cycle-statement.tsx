"use client"

import { CircleCheck, TriangleAlert } from "lucide-react"
import { useSyncExternalStore } from "react"

import type { Cycle } from "@/lib/data"
import { money, shortDate } from "@/lib/format"

const noop = () => () => {}
const todayIso = () => new Date().toLocaleDateString("en-CA") // YYYY-MM-DD, local time

/** Days from today to an ISO date. Null on the server, so the static HTML never goes stale. */
function useDaysUntil(iso: string | null): number | null {
  const today = useSyncExternalStore(noop, todayIso, () => null)
  if (!iso || !today) return null
  return Math.round((Date.parse(iso) - Date.parse(today)) / 86_400_000)
}

function Row({
  label,
  value,
  sign,
  muted,
}: {
  label: string
  value: number
  sign?: "+" | "−"
  muted?: boolean
}) {
  return (
    <div className={`flex items-baseline gap-2 ${muted ? "text-muted-foreground" : ""}`}>
      <span>{label}</span>
      <span className="leader" aria-hidden />
      <span className="tabular whitespace-nowrap">
        {sign && <span className="mr-1 text-muted-foreground">{sign}</span>}
        {money(Math.abs(value))}
      </span>
    </div>
  )
}

/**
 * A billing cycle read like the bank reads it: what you owed, what you paid, what you added,
 * and what you must pay before the due date to avoid interest.
 */
export function CycleStatement({ c }: { c: Cycle }) {
  const days = useDaysUntil(c.due_date)
  const bank = c.interest_total + c.fees_total + c.iva_total
  const carried = c.previous_balance - c.payments_total // >0: left unpaid; <0: paid ahead
  const paidPrevious = c.previous_due === null || c.payments_total >= c.previous_balance - 1

  const reasons: string[] = []
  if (c.installment_charges_total > 0)
    reasons.push(`${money(c.installment_charges_total)} de mensualidades de compras pasadas`)
  if (bank > 0) reasons.push(`${money(bank)} de intereses y comisiones`)
  if (carried > 1) reasons.push(`${money(carried)} que no cubriste del corte anterior`)

  return (
    <article className="flex flex-col rounded-xl bg-card p-5 ring-1 ring-border">
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="font-heading text-lg font-semibold">
          {c.card} <span className="font-mono text-sm font-normal text-muted-foreground">·{c.last4}</span>
        </h3>
        <p className="text-sm text-muted-foreground">
          {shortDate(c.period_start)} – {shortDate(c.period_end)}
        </p>
      </header>

      <div className="mt-4 space-y-1.5 font-mono text-[13px]">
        <Row label="Debías del corte anterior" value={c.previous_balance} muted />
        <Row label="Pagos y devoluciones" value={c.payments_total} sign="−" muted />
        <Row label="Compras del periodo" value={c.regular_charges_total} sign="+" />
        <Row label="Mensualidades a meses" value={c.installment_charges_total} sign="+" />
        {bank > 0 && <Row label="Intereses y comisiones" value={bank} sign="+" />}
      </div>

      <div className="mt-4 border-t border-dashed border-border pt-4">
        <p className="text-sm text-muted-foreground">Para no pagar intereses</p>
        <p className="tabular font-heading text-3xl font-semibold">{money(c.no_interest_payment)}</p>
        {c.due_date && (
          <p className="mt-1 text-sm">
            Antes del <strong className="font-semibold">{shortDate(c.due_date)}</strong>
            {days !== null && (
              <span className={days < 0 ? "text-muted-foreground" : days <= 5 ? "text-sello" : "text-muted-foreground"}>
                {" · "}
                {days < 0 ? "ya venció" : days === 0 ? "vence hoy" : days === 1 ? "falta 1 día" : `faltan ${days} días`}
              </span>
            )}
          </p>
        )}
      </div>

      <p className="mt-4 text-sm text-pretty text-muted-foreground">
        Compraste {money(c.regular_charges_total)} en este periodo
        {reasons.length > 0 ? `; pagas más por ${reasons.join(", ")}` : ""}
        {carried < -1 ? `, menos ${money(-carried)} que adelantaste en tu pago anterior` : ""}.
      </p>

      <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-border pt-4 text-sm">
        <div>
          <dt className="text-xs text-muted-foreground">Sigue a meses</dt>
          <dd className="tabular font-medium">{money(c.installment_balance)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Saldo total al corte</dt>
          <dd className="tabular font-medium">{money(c.current_balance)}</dd>
        </div>
      </dl>

      {c.previous_due !== null && (
        <p className={`mt-4 flex items-start gap-1.5 text-xs ${paidPrevious ? "text-abono" : "text-sello"}`}>
          {paidPrevious ? (
            <CircleCheck className="mt-px size-3.5 shrink-0" aria-hidden />
          ) : (
            <TriangleAlert className="mt-px size-3.5 shrink-0" aria-hidden />
          )}
          {paidPrevious
            ? "Cubriste completo el corte anterior."
            : `No cubriste el corte anterior: faltaron ${money(carried)}, y eso genera intereses.`}
        </p>
      )}
      <p className="mt-2 text-xs text-muted-foreground">
        El pago mínimo ({money(c.minimum_payment)}) evita el atraso, pero lo demás genera intereses.
      </p>
    </article>
  )
}
