import { CircleCheck, Eye, TriangleAlert } from "lucide-react"
import type { ReactNode } from "react"

import type { BudgetLine, Insight, PlannedEvent, StoryMetrics } from "@/lib/data"
import { money, monthLabel, monthName, shortDate } from "@/lib/format"

const DOW = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]

/** Change against the previous cut. For spending, down is good. */
export function Delta({ now, before, unit = "money" }: { now: number; before: number; unit?: "money" | "count" }) {
  const diff = now - before
  if (Math.abs(diff) < (unit === "money" ? 1 : 0.5)) {
    return <span className="text-xs text-muted-foreground">igual que el corte anterior</span>
  }
  const up = diff > 0
  const amount = unit === "money" ? money(Math.abs(diff)) : Math.abs(Math.round(diff)).toString()
  return (
    <span className={`text-xs font-medium ${up ? "text-sello" : "text-abono"}`}>
      {up ? "▲" : "▼"} {amount} {up ? "más" : "menos"} que el corte anterior
    </span>
  )
}

/** One chapter of the story: a number, what it means, and the evidence. */
export function Chapter({
  eyebrow,
  figure,
  figureNote,
  delta,
  children,
  aside,
}: {
  eyebrow: string
  figure: string
  figureNote: string
  delta?: ReactNode
  children: ReactNode
  aside?: ReactNode
}) {
  return (
    <section className="grid gap-x-10 gap-y-5 border-t py-10 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div>
        <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{eyebrow}</p>
        <p className="tabular mt-2 font-heading text-5xl font-semibold tracking-tight">{figure}</p>
        <p className="mt-1 text-sm text-muted-foreground">{figureNote}</p>
        {delta && <p className="mt-2">{delta}</p>}
        <div className="mt-4 max-w-prose space-y-3 text-[15px] leading-relaxed text-pretty">{children}</div>
      </div>
      {aside && <div className="self-center">{aside}</div>}
    </section>
  )
}

/** Horizontal bars with the previous cut as a tick. */
export function Bars({
  rows,
  highlight,
  caption,
}: {
  rows: { label: string; value: number; previous?: number; note?: string }[]
  highlight: (i: number) => boolean
  caption: string
}) {
  const scale = Math.max(...rows.flatMap((r) => [r.value, r.previous ?? 0]), 1)
  return (
    <figure>
      <ul className="space-y-2">
        {rows.map((r, i) => (
          <li key={r.label} className="grid grid-cols-[6.5rem_1fr_5.5rem] items-center gap-3 text-sm">
            <span className="truncate text-muted-foreground">{r.label}</span>
            <span className="relative h-3.5 rounded-sm bg-muted" aria-hidden>
              <span
                className={`absolute inset-y-0 left-0 rounded-sm ${highlight(i) ? "bg-primary" : "bg-chart-2"}`}
                style={{ width: `${(r.value / scale) * 100}%` }}
              />
              {r.previous !== undefined && (
                <span className="absolute -inset-y-1 w-0.5 bg-foreground" style={{ left: `${(r.previous / scale) * 100}%` }} />
              )}
            </span>
            <span className="tabular text-right">
              {money(r.value)}
              {r.note && <span className="block text-[11px] text-muted-foreground">{r.note}</span>}
            </span>
          </li>
        ))}
      </ul>
      <figcaption className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {caption}
        {rows.some((r) => r.previous !== undefined) && (
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-0.5 bg-foreground" /> corte anterior
          </span>
        )}
      </figcaption>
    </figure>
  )
}

export function DowBars({ cur, prev }: { cur: StoryMetrics; prev: StoryMetrics }) {
  return (
    <Bars
      rows={DOW.map((d, i) => ({ label: d, value: cur.dow[i], previous: prev.dow[i] }))}
      highlight={(i) => i >= 4}
      caption="Gastos chicos por día de la semana en este corte. En azul, viernes a domingo."
    />
  )
}

export function TicketBars({ m }: { m: StoryMetrics }) {
  const top = Math.max(...m.tickets.map((t) => t.total))
  return (
    <Bars
      rows={m.tickets.map((t) => ({ label: t.label, value: t.total, note: `${t.count} compras` }))}
      highlight={(i) => m.tickets[i].total === top}
      caption="Cuánto sumó cada tamaño de compra en este corte."
    />
  )
}

/** The most expensive day, printed as a receipt. */
export function WorstDay({ day }: { day: NonNullable<StoryMetrics["worst_day"]> }) {
  const weekday = new Date(`${day.date}T12:00:00`).toLocaleDateString("es-MX", { weekday: "long" })
  return (
    <figure className="mx-auto w-full max-w-xs drop-shadow-[0_14px_20px_rgb(14_16_32/0.12)]">
      <div className="ticket-edge-bottom bg-ticket px-5 pt-5 pb-8 font-mono text-[12.5px] leading-relaxed text-ticket-ink">
        <p className="text-center text-[11px] tracking-widest uppercase opacity-70">
          Tu día más caro · {weekday} {shortDate(day.date)}
        </p>
        <ul className="ticket-rule mt-3 space-y-1 pt-3">
          {day.items.map(([m, a], i) => (
            <li key={`${m}-${i}`} className="flex items-end gap-2">
              <span className="max-w-[65%] truncate">{m}</span>
              <span aria-hidden className="leader" />
              <span className="tabular">{money(a)}</span>
            </li>
          ))}
        </ul>
        <div className="ticket-rule mt-3 flex justify-between pt-2 font-semibold">
          <span>TOTAL DEL DÍA</span>
          <span className="tabular">{money(day.total)}</span>
        </div>
        <p className="mt-2 text-center text-[11px] opacity-60">Ninguna compra pasó de $1,000.</p>
      </div>
    </figure>
  )
}

const TONE = {
  alerta: { Icon: TriangleAlert, color: "text-sello", label: "Corrige" },
  ojo: { Icon: Eye, color: "text-ambar", label: "Ojo" },
  bien: { Icon: CircleCheck, color: "text-abono", label: "Bien" },
} as const

export function Advice({ items }: { items: Insight[] }) {
  return (
    <ol className="space-y-5">
      {items.map((a) => {
        const { Icon, color, label } = TONE[a.tone]
        return (
          <li key={a.title} className="grid grid-cols-[1.25rem_1fr] gap-3">
            <Icon className={`mt-1 size-5 ${color}`} aria-hidden />
            <div>
              <p className="font-medium">
                <span className="sr-only">{label}: </span>
                {a.title}
              </p>
              <p className="mt-0.5 text-sm leading-relaxed text-pretty text-muted-foreground">{a.detail}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}

/** Each budget line against its cap, with the previous cut for context. */
export function BudgetTable({ lines }: { lines: BudgetLine[] }) {
  const shown = lines.filter((l) => l.actual > 0 || (l.cap ?? 0) > 0)
  const capTotal = shown.reduce((s, l) => s + (l.cap ?? 0), 0)
  const total = shown.reduce((s, l) => s + l.actual, 0)
  return (
    <div className="overflow-hidden rounded-xl bg-card ring-1 ring-border">
      <ul className="divide-y">
        {shown.map((l) => {
          const cap = l.cap ?? 0
          const ratio = cap > 0 ? l.actual / cap : l.actual > 0 ? 2 : 0
          const over = l.actual > cap + 1
          return (
            <li key={l.key} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 px-5 py-3.5 sm:grid-cols-[13rem_1fr_11rem]">
              <span className="text-sm font-medium">{l.label}</span>
              <span className="tabular text-right text-sm sm:order-last">
                <span className={over ? "font-semibold text-sello" : "font-medium"}>{money(l.actual)}</span>
                <span className="text-muted-foreground"> / {cap > 0 ? money(cap) : "$0"}</span>
                <span className="block text-[11px] text-muted-foreground">antes {money(l.previous)}</span>
              </span>
              <span className="col-span-2 h-2 rounded-full bg-muted sm:col-span-1" aria-hidden>
                <span
                  className={`block h-full rounded-full ${over ? "bg-sello" : "bg-primary"}`}
                  style={{ width: `${Math.min(ratio, 1) * 100}%` }}
                />
              </span>
            </li>
          )
        })}
      </ul>
      <div className="flex items-baseline justify-between border-t bg-muted/40 px-5 py-3.5 text-sm">
        <span className="font-medium">Total del corte</span>
        <span className="tabular">
          <span className={total > capTotal ? "font-semibold text-sello" : "font-semibold"}>{money(total)}</span>
          <span className="text-muted-foreground"> / {money(capTotal)}</span>
        </span>
      </div>
    </div>
  )
}

export function Events({ events, month }: { events: PlannedEvent[]; month: string }) {
  const upcoming = events.filter((e) => e.month >= month)
  const setAside = upcoming.reduce((s, e) => s + e.monthly, 0)
  if (!upcoming.length) return <p className="text-muted-foreground">No hay eventos en el plan.</p>
  return (
    <div className="space-y-6">
      <p className="text-lg">
        En {monthName(month)} aparta <strong className="tabular font-semibold">{money(setAside)}</strong> para
        viajes, el mismo día que te paguen.
      </p>
      <ol className="grid gap-4 md:grid-cols-2">
        {upcoming.map((e) => (
          <li key={e.name} className="flex flex-col rounded-xl bg-card p-5 ring-1 ring-border">
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
              {monthLabel(e.month)} · {e.when}
            </p>
            <h3 className="mt-1 font-heading text-lg font-semibold">{e.name}</h3>
            <p className="mt-2 flex items-baseline gap-3">
              <span className="tabular font-heading text-2xl font-semibold">{money(e.budget)}</span>
              <span className="text-sm text-muted-foreground">
                tope total · {money(e.monthly)} este mes
                {e.months_left > 1 ? ` · faltan ${e.months_left} meses` : ""}
              </span>
            </p>
            <ul className="mt-3 space-y-1 font-mono text-[12.5px]">
              {e.items.map((it) => (
                <li key={it.concept} className="flex items-end gap-2">
                  <span className="max-w-[70%]">{it.concept}</span>
                  <span aria-hidden className="leader" />
                  <span className="tabular">{money(it.amount)}</span>
                </li>
              ))}
            </ul>
            {e.tips.length > 0 && (
              <ul className="mt-4 list-disc space-y-1 pl-4 text-sm text-muted-foreground marker:text-primary">
                {e.tips.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            )}
            {e.reference && <p className="mt-auto pt-4 text-xs text-muted-foreground">{e.reference}</p>}
          </li>
        ))}
      </ol>
    </div>
  )
}

/** The trailing 12 months, every figure labeled with its period. */
export function YearHabits({ y }: { y: StoryMetrics }) {
  const rows: [string, number | string, number | string, string?][] = [
    ["Gastos chicos", money(y.total), money(y.total / 12), `${y.count} compras al año, ${Math.round(y.count / 12)} al mes`],
    ["Días con 3 o más compras seguidas", money(y.chain_total), money(y.chain_total / 12), `${y.chain_days} días al año`],
    ["Días de salida (comida, café, eventos)", `${y.outings} días`, `${Math.round(y.outings / 12)} días`, `${money(y.outing_avg)} por salida`],
    ["Domingos", money(y.dow[6]), money(y.dow[6] / 12), `gastaste en ${y.sundays_with_spend} de ${y.sundays} domingos`],
    ["Sábados", money(y.dow[5]), money(y.dow[5] / 12)],
    ["Uber Eats", money(y.uber_eats.total), money(y.uber_eats.total / 12), `${y.uber_eats.count} pedidos al año`],
    ["Uber de traslado", money(y.uber_rides.total), money(y.uber_rides.total / 12), `${y.uber_rides.count} viajes al año`],
  ]
  return (
    <div className="overflow-x-auto rounded-xl bg-card ring-1 ring-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="px-5 py-3 font-medium">Hábito</th>
            <th className="px-5 py-3 text-right font-medium">Al año</th>
            <th className="px-5 py-3 text-right font-medium">Al mes</th>
            <th className="hidden px-5 py-3 font-medium md:table-cell">Detalle</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map(([label, yr, mo, note]) => (
            <tr key={label}>
              <td className="px-5 py-3">{label}</td>
              <td className="tabular px-5 py-3 text-right">{yr}</td>
              <td className="tabular px-5 py-3 text-right font-medium">{mo}</td>
              <td className="hidden px-5 py-3 text-muted-foreground md:table-cell">{note}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
