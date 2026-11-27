"use client"

import { Bar, BarChart, Cell, ReferenceLine, XAxis, YAxis } from "recharts"

import { type ChartConfig, ChartContainer, ChartTooltip } from "@/components/ui/chart"
import { money, monthLabel, monthName } from "@/lib/format"

const config = {
  total: { label: "Gasto", color: "var(--chart-1)" },
} satisfies ChartConfig

export function HistoryChart({
  history,
  current,
  average,
}: {
  history: [string, number][]
  current: string
  average: number
}) {
  const data = history.map(([month, total]) => ({ month, total }))
  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-primary" /> {monthName(current)}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-chart-2" /> otros meses
        </span>
        {average > 0 && (
          <span className="flex items-center gap-1.5">
            <span className="w-4 border-t-2 border-dashed border-foreground/60" /> promedio de 6
            meses ({money(average)})
          </span>
        )}
      </figcaption>
      <ChartContainer config={config} className="aspect-auto h-52 w-full">
        <BarChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }} barCategoryGap={6}>
          <XAxis
            dataKey="month"
            tickLine={false}
            axisLine={false}
            tickMargin={8}
            interval={0}
            tickFormatter={(m: string) => monthName(m, true)}
            className="text-[11px]"
          />
          <YAxis hide domain={[0, "dataMax"]} />
          <ChartTooltip
            cursor={{ fill: "var(--muted)", opacity: 0.5 }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload as { month: string; total: number }
              const diff = average ? (p.total - average) / average : 0
              return (
                <div className="rounded-md bg-popover px-3 py-2 text-xs shadow-md ring-1 ring-border">
                  <p className="font-medium">{monthLabel(p.month)}</p>
                  <p className="tabular font-heading text-base font-semibold">{money(p.total)}</p>
                  {average > 0 && (
                    <p className="text-muted-foreground">
                      {diff >= 0 ? "+" : ""}
                      {Math.round(diff * 100)}% vs el promedio de {monthName(current)}
                    </p>
                  )}
                </div>
              )
            }}
          />
          {average > 0 && (
            <ReferenceLine
              y={average}
              stroke="var(--foreground)"
              strokeOpacity={0.55}
              strokeDasharray="4 4"
              ifOverflow="extendDomain"
            />
          )}
          <Bar dataKey="total" radius={[4, 4, 0, 0]}>
            {data.map((d) => (
              <Cell key={d.month} fill={d.month === current ? "var(--chart-1)" : "var(--chart-2)"} />
            ))}
          </Bar>
        </BarChart>
      </ChartContainer>
    </figure>
  )
}
