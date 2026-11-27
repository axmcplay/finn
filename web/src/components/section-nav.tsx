"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { cn } from "@/lib/utils"

const SECTIONS = [
  { slug: "", label: "Resumen" },
  { slug: "movimientos", label: "Movimientos" },
  { slug: "suscripciones", label: "Suscripciones" },
  { slug: "meses", label: "Compras a meses" },
]

export function SectionNav({ month, story }: { month: string; story: string | null }) {
  const pathname = usePathname()
  const links = [
    ...(story ? [{ href: `/historia/${story}`, label: "Historia", match: "/historia" }] : []),
    ...SECTIONS.map(({ slug, label }) => ({
      href: slug ? `/m/${month}/${slug}` : `/m/${month}`,
      label,
      match: null,
    })),
  ]
  return (
    <nav aria-label="Secciones" className="-mx-1 flex gap-1 overflow-x-auto border-b">
      {links.map(({ href, label, match }) => {
        const active = match ? pathname.startsWith(match) : pathname === href
        return (
          <Link
            key={label}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "relative shrink-0 rounded-t-md px-3 py-2.5 text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring",
              active &&
                "font-medium text-foreground after:absolute after:inset-x-3 after:-bottom-px after:h-0.5 after:bg-primary",
            )}
          >
            {label}
          </Link>
        )
      })}
    </nav>
  )
}
