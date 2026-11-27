import type { CategoryLine } from "@/lib/data"
import { money } from "@/lib/format"

/** This month vs the 6-month average, per category. One bar plus an average tick. */
export function CategoryBars({ lines, max = 10 }: { lines: CategoryLine[]; max?: number }) {
  const rows = lines.filter((l) => l.this_month > 0 || l.average > 0).slice(0, max)
  const scale = Math.max(...rows.map((r) => Math.max(r.this_month, r.average)), 1)
  return (
    <div>
      <p className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-primary" /> este mes
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-3 w-0.5 bg-foreground" /> tu promedio
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-sello" /> 25% o más arriba del promedio
        </span>
      </p>
      <ul className="space-y-3">
        {rows.map((r) => {
          const over = r.average > 0 && r.this_month > r.average * 1.25 && r.this_month - r.average > 500
          const diff = r.this_month - r.average
          return (
            <li key={r.category} className="grid grid-cols-[minmax(0,10rem)_1fr_auto] items-center gap-3 text-sm sm:grid-cols-[13rem_1fr_9rem]">
              <span className="truncate" title={r.category}>
                {r.category}
              </span>
              <span className="relative h-3 rounded-sm bg-muted" aria-hidden>
                <span
                  className={`absolute inset-y-0 left-0 rounded-sm ${over ? "bg-sello" : "bg-primary"}`}
                  style={{ width: `${(r.this_month / scale) * 100}%` }}
                />
                {r.average > 0 && (
                  <span
                    className="absolute -inset-y-1 w-0.5 bg-foreground"
                    style={{ left: `${(r.average / scale) * 100}%` }}
                  />
                )}
              </span>
              <span className="tabular text-right">
                <span className="font-medium">{money(r.this_month)}</span>
                <span className={`ml-1.5 text-xs ${over ? "text-sello" : "text-muted-foreground"}`}>
                  {r.average > 0 ? `${diff >= 0 ? "+" : "−"}${money(Math.abs(diff))}` : "nuevo"}
                </span>
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
