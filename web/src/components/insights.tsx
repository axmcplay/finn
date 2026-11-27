import { CircleCheck, Eye, TriangleAlert } from "lucide-react"

import type { Insight } from "@/lib/data"

const TONE = {
  alerta: { Icon: TriangleAlert, label: "Alerta", cls: "text-sello" },
  ojo: { Icon: Eye, label: "Ojo", cls: "text-ambar" },
  bien: { Icon: CircleCheck, label: "Bien", cls: "text-abono" },
} as const

export function Insights({ items }: { items: Insight[] }) {
  // the first insight repeats the headline; alerts first
  const order = { alerta: 0, ojo: 1, bien: 2 }
  const sorted = items.slice(1).sort((a, b) => order[a.tone] - order[b.tone])
  return (
    <ul className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
      {sorted.map((i) => {
        const t = TONE[i.tone]
        return (
          <li key={i.title} className="flex gap-3">
            <t.Icon className={`mt-0.5 size-4.5 shrink-0 ${t.cls}`} aria-hidden />
            <div>
              <p className="text-sm font-medium">
                <span className={`mr-1.5 text-[11px] font-semibold tracking-wide uppercase ${t.cls}`}>
                  {t.label}
                </span>
                {i.title}
              </p>
              <p className="mt-0.5 text-sm text-muted-foreground">{i.detail}</p>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
