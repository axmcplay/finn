"use client"

import { ChevronLeft, ChevronRight } from "lucide-react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"

import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { monthLabel } from "@/lib/format"

export function MonthSwitcher({ months, current }: { months: string[]; current: string }) {
  const router = useRouter()
  const pathname = usePathname()
  const i = months.indexOf(current)
  const prev = months[i - 1]
  const next = months[i + 1]
  // keep the section (movimientos, meses…) when changing month
  const to = (m: string) => pathname.replace(`/m/${current}`, `/m/${m}`)

  return (
    <div className="flex items-center gap-1">
      <Button variant="ghost" size="icon" asChild={!!prev} disabled={!prev} aria-label="Mes anterior">
        {prev ? (
          <Link href={to(prev)}>
            <ChevronLeft />
          </Link>
        ) : (
          <ChevronLeft />
        )}
      </Button>
      <Select value={current} onValueChange={(m) => router.push(to(m))}>
        <SelectTrigger className="w-44 font-medium" aria-label="Elegir mes">
          <SelectValue>{monthLabel(current)}</SelectValue>
        </SelectTrigger>
        <SelectContent>
          {[...months].reverse().map((m) => (
            <SelectItem key={m} value={m}>
              {monthLabel(m)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <Button variant="ghost" size="icon" asChild={!!next} disabled={!next} aria-label="Mes siguiente">
        {next ? (
          <Link href={to(next)}>
            <ChevronRight />
          </Link>
        ) : (
          <ChevronRight />
        )}
      </Button>
    </div>
  )
}
