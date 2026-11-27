"use client"

import { Search } from "lucide-react"
import { useMemo, useState } from "react"

import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import type { Transaction } from "@/lib/data"
import { moneyCents, shortDate } from "@/lib/format"

const ALL = "__all"

const TYPE_LABEL: Record<string, string> = {
  payment: "Pago a la tarjeta",
  msi_purchase: "Compra a meses (se cobra en mensualidades)",
  msi: "Mensualidad",
  credit: "Devolución",
}

export function TransactionsTable({ rows }: { rows: Transaction[] }) {
  const [query, setQuery] = useState("")
  const [category, setCategory] = useState(ALL)
  const [scope, setScope] = useState<"spend" | "all">("spend")

  const categories = useMemo(
    () => [...new Set(rows.map((r) => r.category))].sort((a, b) => a.localeCompare(b, "es")),
    [rows],
  )
  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return rows.filter(
      (r) =>
        (scope === "all" || r.is_spend) &&
        (category === ALL || r.category === category) &&
        (!q || r.merchant.toLowerCase().includes(q) || r.description.toLowerCase().includes(q)),
    )
  }, [rows, query, category, scope])
  const total = visible.filter((r) => r.is_spend).reduce((s, r) => s + r.amount, 0)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar comercio"
            aria-label="Buscar comercio"
            className="pl-8"
          />
        </div>
        <Select value={category} onValueChange={setCategory}>
          <SelectTrigger className="w-60" aria-label="Filtrar por categoría">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Todas las categorías</SelectItem>
            {categories.map((c) => (
              <SelectItem key={c} value={c}>
                {c}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={scope} onValueChange={(v) => setScope(v as "spend" | "all")}>
          <SelectTrigger className="w-64" aria-label="Qué movimientos mostrar">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="spend">Solo lo que cuenta como gasto</SelectItem>
            <SelectItem value="all">Todo, con pagos y compras a meses</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="overflow-hidden rounded-xl bg-card ring-1 ring-border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-20">Fecha</TableHead>
              <TableHead>Comercio</TableHead>
              <TableHead className="hidden md:table-cell">Categoría</TableHead>
              <TableHead className="hidden lg:table-cell">Tarjeta</TableHead>
              <TableHead className="text-right">Monto</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visible.length === 0 ? (
              <TableRow>
                <TableCell colSpan={5} className="py-10 text-center text-muted-foreground">
                  Ningún movimiento coincide. Prueba con otra búsqueda o categoría.
                </TableCell>
              </TableRow>
            ) : (
              visible.map((r, i) => (
                <TableRow key={`${r.date}-${r.description}-${i}`} className={r.is_spend ? "" : "text-muted-foreground"}>
                  <TableCell className="tabular whitespace-nowrap">{shortDate(r.date)}</TableCell>
                  <TableCell className="max-w-72">
                    <p className="truncate font-medium">{r.merchant}</p>
                    <p className="truncate text-xs text-muted-foreground md:hidden">{r.category}</p>
                    {(TYPE_LABEL[r.type] || r.installment || r.original_currency) && (
                      <p className="truncate text-xs text-muted-foreground">
                        {[
                          TYPE_LABEL[r.type],
                          r.installment && `pago ${r.installment}`,
                          r.original_currency &&
                            r.original_amount &&
                            `${r.original_amount.toFixed(2)} ${r.original_currency}`,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    )}
                  </TableCell>
                  <TableCell className="hidden md:table-cell">
                    <span className={r.category === "Sin categoría" ? "text-ambar" : ""}>{r.category}</span>
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground lg:table-cell">{r.card}</TableCell>
                  <TableCell className={`tabular text-right whitespace-nowrap ${r.amount < 0 ? "text-abono" : ""}`}>
                    {moneyCents(r.amount)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
          <TableFooter>
            <TableRow>
              <TableCell colSpan={4} className="hidden md:table-cell">
                {visible.length} movimientos · total de gasto
              </TableCell>
              <TableCell className="md:hidden">Total de gasto</TableCell>
              <TableCell className="tabular text-right font-semibold">{moneyCents(total)}</TableCell>
            </TableRow>
          </TableFooter>
        </Table>
      </div>
      <p className="text-xs text-muted-foreground">
        ¿Un comercio sin categoría o mal clasificado? Etiquétalo con{" "}
        <code className="font-mono">finn label &quot;Comercio&quot; &quot;Categoría&quot;</code> y vuelve a correr{" "}
        <code className="font-mono">finn snapshot</code>.
      </p>
    </div>
  )
}
