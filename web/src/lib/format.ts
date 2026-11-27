const MONTHS = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

const mxn = new Intl.NumberFormat("es-MX", {
  style: "currency",
  currency: "MXN",
  maximumFractionDigits: 0,
})
const mxnCents = new Intl.NumberFormat("es-MX", {
  style: "currency",
  currency: "MXN",
  minimumFractionDigits: 2,
})

export const money = (v: number) => mxn.format(Math.round(v))
export const moneyCents = (v: number) => mxnCents.format(v)
export const pct = (v: number) => `${v > 0 ? "+" : ""}${Math.round(v * 100)}%`

/** "2026-10" → "octubre" (or "oct" when short). */
export function monthName(month: string, short = false): string {
  const name = MONTHS[Number(month.slice(5, 7)) - 1]
  return short ? name.slice(0, 3) : name
}

/** "2026-10" → "Octubre 2026". */
export function monthLabel(month: string): string {
  const name = monthName(month)
  return `${name[0].toUpperCase()}${name.slice(1)} ${month.slice(0, 4)}`
}

export function addMonths(month: string, n: number): string {
  const y = Number(month.slice(0, 4))
  const m = Number(month.slice(5, 7)) - 1 + n
  const ny = y + Math.floor(m / 12)
  const nm = ((m % 12) + 12) % 12
  return `${ny}-${String(nm + 1).padStart(2, "0")}`
}

/** "2026-10-06" → "6 oct". */
export function shortDate(iso: string): string {
  return `${Number(iso.slice(8, 10))} ${monthName(iso.slice(0, 7), true)}`
}
