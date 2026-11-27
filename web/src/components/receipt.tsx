import type { Cut } from "@/lib/data"
import { money, monthName } from "@/lib/format"

/** The month's suggested cuts, itemized like a thermal receipt: the bill for your habits. */
export function Receipt({ month, cuts, total }: { month: string; cuts: Cut[]; total: number }) {
  const year = month.slice(0, 4)
  return (
    <figure
      aria-label={`Recortes sugeridos para ${monthName(month)}`}
      className="print-in relative mx-auto w-full max-w-sm drop-shadow-[0_18px_24px_rgb(14_16_32/0.14)]"
    >
      <div className="ticket-edge-bottom bg-ticket px-6 pt-7 pb-10 font-mono text-[13px] leading-relaxed text-ticket-ink">
        <header className="text-center">
          <p className="font-semibold tracking-[0.3em]">FINN</p>
          <p className="text-[11px] tracking-widest uppercase opacity-70">
            Corte de {monthName(month)} {year}
          </p>
        </header>
        <p className="ticket-rule mt-4 pt-3 text-[11px] tracking-widest uppercase opacity-70">
          Hábitos que te están costando
        </p>

        {cuts.length === 0 ? (
          <p className="py-6 text-center">Sin recortes que sugerir este mes.</p>
        ) : (
          <ol className="mt-3 space-y-3">
            {cuts.map((c) => (
              <li key={c.title}>
                <div className="flex items-end gap-2">
                  <span className="max-w-[70%] font-medium">{c.title}</span>
                  <span aria-hidden className="leader" />
                  <span className="tabular shrink-0 font-semibold">{money(c.monthly_saving)}</span>
                </div>
                <p className="mt-0.5 text-[11.5px] leading-snug opacity-65">{c.detail}</p>
              </li>
            ))}
          </ol>
        )}

        <div className="ticket-rule mt-5 space-y-1 pt-3">
          <div className="flex items-baseline justify-between text-[15px] font-semibold">
            <span>AHORRO POSIBLE / MES</span>
            <span className="tabular">{money(total)}</span>
          </div>
          <div className="flex items-baseline justify-between opacity-70">
            <span>AL AÑO</span>
            <span className="tabular">{money(total * 12)}</span>
          </div>
        </div>
        <p className="mt-5 text-center text-[11px] leading-snug opacity-60">
          Conserva este ticket. En el próximo corte
          <br />
          te digo cuáles cumpliste.
        </p>
      </div>
    </figure>
  )
}
