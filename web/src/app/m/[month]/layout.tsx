import Link from "next/link"
import { notFound } from "next/navigation"

import { MonthSwitcher } from "@/components/month-switcher"
import { SectionNav } from "@/components/section-nav"
import { getSnapshot, latestStory } from "@/lib/data"

export function generateStaticParams() {
  return getSnapshot()?.months.map((month) => ({ month })) ?? []
}

export default async function MonthLayout({ children, params }: LayoutProps<"/m/[month]">) {
  const { month } = await params
  const s = getSnapshot()
  if (!s || !s.reports[month]) notFound()

  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col px-4 sm:px-6 lg:px-8">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-5">
        <Link
          href="/"
          className="font-heading text-xl font-bold tracking-tight focus-visible:outline-2 focus-visible:outline-ring"
        >
          finn<span className="text-primary">.</span>
        </Link>
        <MonthSwitcher months={s.months} current={month} />
      </header>
      <SectionNav month={month} story={s.stories?.[month] ? month : latestStory(s)} />
      <main className="flex-1 py-8 sm:py-10">{children}</main>
      <footer className="border-t py-6 text-xs text-muted-foreground">
        Datos de {s.cards.join(" y ")} · generados el{" "}
        {new Date(s.generated_at).toLocaleDateString("es-MX", { dateStyle: "long" })} · para
        actualizar corre <code className="font-mono">finn ingest</code> y{" "}
        <code className="font-mono">finn snapshot</code>
      </footer>
    </div>
  )
}
