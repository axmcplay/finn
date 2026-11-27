import { ChevronLeft, ChevronRight } from "lucide-react"
import Link from "next/link"
import { notFound } from "next/navigation"

import { SectionNav } from "@/components/section-nav"
import { getSnapshot, latestMonth } from "@/lib/data"
import { monthLabel } from "@/lib/format"

export function generateStaticParams() {
  return Object.keys(getSnapshot()?.stories ?? {}).map((cycle) => ({ cycle }))
}

export default async function StoryLayout({ children, params }: LayoutProps<"/historia/[cycle]">) {
  const { cycle } = await params
  const s = getSnapshot()
  if (!s?.stories?.[cycle]) notFound()
  const keys = Object.keys(s.stories).sort()
  const i = keys.indexOf(cycle)
  const prev = keys[i - 1]
  const next = keys[i + 1]
  const month = s.reports[cycle] ? cycle : latestMonth(s)

  const arrow =
    "inline-flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col px-4 sm:px-6 lg:px-8">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-5">
        <Link
          href="/"
          className="font-heading text-xl font-bold tracking-tight focus-visible:outline-2 focus-visible:outline-ring"
        >
          finn<span className="text-primary">.</span>
        </Link>
        <nav aria-label="Cortes" className="flex items-center gap-1">
          {prev ? (
            <Link href={`/historia/${prev}`} className={arrow} aria-label={`Corte de ${monthLabel(prev)}`}>
              <ChevronLeft className="size-4" />
            </Link>
          ) : (
            <span className={`${arrow} opacity-30`} aria-hidden>
              <ChevronLeft className="size-4" />
            </span>
          )}
          <span className="min-w-40 text-center text-sm font-medium">Corte de {monthLabel(cycle)}</span>
          {next ? (
            <Link href={`/historia/${next}`} className={arrow} aria-label={`Corte de ${monthLabel(next)}`}>
              <ChevronRight className="size-4" />
            </Link>
          ) : (
            <span className={`${arrow} opacity-30`} aria-hidden>
              <ChevronRight className="size-4" />
            </span>
          )}
        </nav>
      </header>
      <SectionNav month={month} story={cycle} />
      <main className="flex-1 py-8 sm:py-10">{children}</main>
      <footer className="border-t py-6 text-xs text-muted-foreground">
        Cada corte va del día siguiente al corte anterior hasta la fecha de corte de tu tarjeta principal, con
        los movimientos de todas tus tarjetas. Topes, viajes y notas viven en{" "}
        <code className="font-mono">data/plan.toml</code>.
      </footer>
    </div>
  )
}
