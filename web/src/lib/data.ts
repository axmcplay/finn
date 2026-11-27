import "server-only"

import fs from "node:fs"
import path from "node:path"

// Shapes produced by `finn snapshot` (src/finn/snapshot.py). Keep in sync.

export type Tone = "alerta" | "ojo" | "bien"

export interface Insight {
  tone: Tone
  title: string
  detail: string
}

export interface Cut {
  title: string
  detail: string
  monthly_saving: number
  effort: "Fácil" | "Media" | "Difícil"
}

export interface CategoryLine {
  category: string
  this_month: number
  average: number
}

export interface Recurring {
  service: string
  family: string
  monthly: number
  months_active: number
  previous_typical: number | null
  active_now: boolean
}

export interface Plan {
  card: string
  merchant: string
  original: number
  paid_n: number
  total_n: number
  monthly: number
  pending: number
  ends: string
}

export interface Goal {
  title: string
  target: string
  target_value: number | null
  actual: number
  met: boolean
}

export interface MonthReport {
  month: string
  total: number
  baseline_avg: number
  baseline_months: string[]
  history: [string, number][]
  categories: CategoryLine[]
  recurring: Recurring[]
  small_count: number
  small_total: number
  small_avg_count: number
  small_avg_total: number
  small_top: [string, number, number][]
  eating_out_count: number
  eating_out_total: number
  eating_out_avg_total: number
  plans: Plan[]
  deferred_lump: Plan[]
  bank_cost_month: number
  fees_12m: number
  interest_12m: number
  balance: number
  credit_limit: number
  pay_no_interest: number
  big_purchases: [string, string, number, string][]
  uncategorized: [string, string, number][]
  new_services: [string, number][]
  insights: Insight[]
  cuts: Cut[]
  delta_pct: number
  committed_monthly: number
  recurring_monthly: number
  total_saving: number
  goals: Goal[]
}

export interface Transaction {
  statement_id: string
  date: string
  month: string
  card: string
  merchant: string
  description: string
  amount: number
  category: string
  type: string
  installment: string
  is_spend: boolean
  original_amount: number | null
  original_currency: string | null
  service: string | null
}

/** One billing cycle (estado de cuenta) as the bank closed it. Amounts come from its summary. */
export interface Cycle {
  id: string
  card: string
  last4: string
  period_start: string
  period_end: string
  cut_date: string
  due_date: string | null
  previous_balance: number
  payments_total: number
  regular_charges_total: number
  installment_charges_total: number
  interest_total: number
  fees_total: number
  iva_total: number
  no_interest_payment: number
  installment_balance: number
  current_balance: number
  minimum_payment: number
  credit_limit: number
  previous_due: number | null
}

export interface StoryMetrics {
  start: string
  end: string
  days: number
  total: number
  count: number
  spend_days: number
  dow: number[] // lun..dom
  weekend_share: number
  sundays: number
  sundays_with_spend: number
  tickets: { label: string; total: number; count: number }[]
  chain_days: number
  chain_total: number
  worst_day: { date: string; total: number; items: [string, number][] } | null
  outings: number
  outing_avg: number
  uber_eats: { count: number; total: number }
  uber_rides: { count: number; total: number }
  first_week_per_day: number
  rest_per_day: number
  top_merchants: [string, number, number][]
}

export interface BudgetLine {
  key: string
  label: string
  cap: number | null
  actual: number
  previous: number
}

export interface PlannedEvent {
  name: string
  month: string
  when: string
  budget: number
  monthly: number
  months_left: number
  reference: string
  items: { concept: string; amount: number }[]
  tips: string[]
}

export interface Story {
  key: string // cut month, e.g. "2026-11"
  previous_key: string
  next_month: string
  current: StoryMetrics
  previous: StoryMetrics
  year: StoryMetrics
  budget: BudgetLine[]
  events: PlannedEvent[]
  advice: Insight[]
  notes: { context: string; tips: string[] }
}

export interface Snapshot {
  schema: number
  generated_at: string
  cards: string[]
  months: string[]
  reports: Record<string, MonthReport>
  cycles: Cycle[]
  plan: { income: { mensual?: number; ahorro?: number; tope_tarjeta?: number; situacion?: string } }
  stories: Record<string, Story>
  transactions: Transaction[]
}

const DATA_FILE = path.join(process.cwd(), "data", "finn.json")

let cached: { mtime: number; data: Snapshot } | null = null

/**
 * The snapshot written by `finn snapshot`, or null when it has not been generated.
 * Re-read whenever the file changes, so a running `pnpm dev` picks up each new month.
 */
export function getSnapshot(): Snapshot | null {
  try {
    const mtime = fs.statSync(DATA_FILE).mtimeMs
    if (cached?.mtime !== mtime) {
      cached = { mtime, data: JSON.parse(fs.readFileSync(DATA_FILE, "utf-8")) as Snapshot }
    }
    return cached.data
  } catch {
    return null
  }
}

export function latestStory(s: Snapshot): string | null {
  const keys = Object.keys(s.stories ?? {}).sort()
  return keys.length ? keys[keys.length - 1] : null
}

export function latestMonth(s: Snapshot): string {
  return s.months[s.months.length - 1]
}
