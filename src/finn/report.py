"""Render a MonthReport as a single self-contained HTML file (no external assets)."""

from __future__ import annotations

from datetime import date
from html import escape

from finn.insights import MonthReport, money, month_label

TONE = {
    "alerta": ("critical", "▲", "Alerta"),
    "ojo": ("warning", "!", "Ojo"),
    "bien": ("good", "✓", "Bien"),
}


def _e(v: object) -> str:
    return escape(str(v), quote=True)


def _rounded_top_bar(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    """Bar path with rounded data-end (top) and a square baseline."""
    r = min(r, w / 2, h)
    if h <= 0:
        return ""
    return (
        f"M{x:.1f},{y + h:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
        f"H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} V{y + h:.1f} Z"
    )


def _rounded_right_bar(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    r = min(r, h / 2, w)
    if w <= 0:
        return ""
    return (
        f"M{x:.1f},{y:.1f} H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} "
        f"V{y + h - r:.1f} Q{x + w:.1f},{y + h:.1f} {x + w - r:.1f},{y + h:.1f} H{x:.1f} Z"
    )


def _nice_max(v: float) -> float:
    for step in (5_000, 10_000, 20_000, 25_000, 50_000, 100_000):
        if v <= step * 5:
            return step * (int(v // step) + 1)
    return v * 1.1


def history_chart(r: MonthReport) -> str:
    W, H, L, R, T, B = 720, 260, 56, 12, 16, 30
    data = r.history
    top = _nice_max(max([v for _, v in data] + [r.baseline_avg]) * 1.05)
    pw, ph = W - L - R, H - T - B
    slot = pw / len(data)
    bw = min(34, slot * 0.6)

    def y(v: float) -> float:
        return T + ph - (v / top) * ph

    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="hist-title" class="chart">']
    ticks = 4
    for i in range(ticks + 1):
        v = top * i / ticks
        parts.append(
            f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
            f'<text x="{L - 8}" y="{y(v) + 4:.1f}" class="axis" text-anchor="end">'
            f"{'$' + format(int(v / 1000), ',') + 'k' if v else '$0'}</text>"
        )
    for i, (m, v) in enumerate(data):
        cx = L + slot * i + slot / 2
        current = m == r.month
        cls = "bar-current" if current else "bar"
        tip = f"{month_label(m)}|Gasto {money(v)}"
        if r.baseline_avg:
            tip += f"|vs promedio {'+' if v >= r.baseline_avg else ''}{money(v - r.baseline_avg)}"
        parts.append(
            f'<g class="hit" data-tip="{_e(tip)}">'
            f'<rect x="{cx - slot / 2:.1f}" y="{T}" width="{slot:.1f}" height="{ph}" '
            f'fill="transparent"/>'
            f'<path d="{_rounded_top_bar(cx - bw / 2, y(v), bw, y(0) - y(v))}" class="{cls}"/>'
            f"</g>"
            f'<text x="{cx:.1f}" y="{H - 10}" class="axis{" axis-strong" if current else ""}" '
            f'text-anchor="middle">{_e(month_label(m, short=True))}</text>'
        )
        if current:
            parts.append(
                f'<text x="{cx:.1f}" y="{y(v) - 8:.1f}" class="value" text-anchor="middle">'
                f"{money(v)}</text>"
            )
    if r.baseline_avg:
        ya = y(r.baseline_avg)
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{ya:.1f}" y2="{ya:.1f}" class="avg-line"/>')
    parts.append("</svg>")
    return "".join(parts)


def category_chart(r: MonthReport, limit: int = 10) -> str:
    cats = [c for c in r.categories if c.this_month > 0 or c.average > 0][:limit]
    W, L, R, row = 720, 210, 90, 30
    H = row * len(cats) + 8
    top = max(max(c.this_month for c in cats), max(c.average for c in cats)) * 1.05
    pw = W - L - R

    def x(v: float) -> float:
        return L + max(v, 0) / top * pw

    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="cat-title" class="chart">']
    for i, c in enumerate(cats):
        y0 = i * row + 4
        bh = 16
        diff = c.diff
        tip = (
            f"{c.category}|Este mes {money(c.this_month)}|Promedio {money(c.average)}"
            f"|Diferencia {'+' if diff >= 0 else ''}{money(diff)}"
        )
        parts.append(
            f'<g class="hit" data-tip="{_e(tip)}">'
            f'<rect x="0" y="{y0 - 3}" width="{W}" height="{row}" fill="transparent"/>'
            f'<text x="{L - 10}" y="{y0 + 12}" class="label" text-anchor="end">'
            f"{_e(c.category)}</text>"
            f'<path d="{_rounded_right_bar(L, y0, x(c.this_month) - L, bh)}" class="bar-current"/>'
            f'<line x1="{x(c.average):.1f}" x2="{x(c.average):.1f}" y1="{y0 - 3}" '
            f'y2="{y0 + bh + 3}" class="avg-tick"/>'
            f'<text x="{max(x(c.this_month), x(c.average)) + 8:.1f}" y="{y0 + 12}" '
            f'class="value-sm">{money(c.this_month)}</text>'
            f"</g>"
        )
    parts.append("</svg>")
    return "".join(parts)


def _kpi(label: str, value: str, note: str = "") -> str:
    return (
        f'<div class="kpi"><div class="kpi-label">{_e(label)}</div>'
        f'<div class="kpi-value">{_e(value)}</div>'
        f'<div class="kpi-note">{_e(note)}</div></div>'
    )


def render(r: MonthReport, cards: str = "") -> str:
    label = month_label(r.month)
    pct = r.delta_pct
    delta_cls = "up" if pct > 0.05 else "down" if pct < -0.05 else "flat"
    delta_txt = f"{'+' if pct >= 0 else '−'}{abs(pct):.0%} vs tu promedio"

    kpis = "".join([
        _kpi("Promedio mensual", money(r.baseline_avg), f"últimos {len(r.baseline_months)} meses"),
        _kpi("Comprometido a meses", f"{money(r.committed_monthly)}/mes",
             f"{money(sum(p.pending for p in r.plans))} por pagar"),
        _kpi("Servicios recurrentes", f"{money(r.recurring_monthly)}/mes",
             f"{money(r.recurring_monthly * 12)} al año"),
        _kpi("Uso de tu línea", f"{r.balance / r.credit_limit:.0%}" if r.credit_limit else "—",
             f"{money(r.balance)} de {money(r.credit_limit)}"),
    ])  # fmt: skip

    cuts = "".join(
        f'<li class="cut"><div class="cut-main"><div class="cut-title">{_e(c.title)}</div>'
        f'<div class="cut-detail">{_e(c.detail)}</div></div>'
        f'<div class="cut-side"><div class="cut-saving">{money(c.monthly_saving)}<span>/mes</span>'
        f'</div><div class="chip">{_e(c.effort)}</div></div></li>'
        for c in r.cuts
    )
    insights = "".join(
        f'<li class="insight"><span class="status status-{TONE[i.tone][0]}" '
        f'aria-label="{TONE[i.tone][2]}"><span aria-hidden="true">{TONE[i.tone][1]}</span>'
        f'{TONE[i.tone][2]}</span><div><div class="insight-title">{_e(i.title)}</div>'
        f'<div class="insight-detail">{_e(i.detail)}</div></div></li>'
        for i in r.insights
    )
    recurring_rows = "".join(
        f"<tr><td>{_e(s.service)}</td><td class=muted>{_e(s.family)}</td>"
        f"<td class=num>{money(s.monthly)}</td><td class=num>{money(s.monthly * 12)}</td>"
        f"<td class=muted>"
        + (
            f"antes {money(s.previous_typical)}"
            if s.previous_typical and s.monthly > 1.4 * s.previous_typical
            else ""
        )
        + "</td></tr>"
        for s in r.recurring
        if s.active_now
    )
    plan_rows = "".join(
        f"<tr><td>{_e(p.merchant)}<div class=muted>{_e(p.card)}</div></td>"
        f"<td class=num>{money(p.monthly)}</td><td class=num>{money(p.pending)}</td>"
        f'<td><div class="progress" data-tip="{_e(p.merchant)}|Pago {p.paid_n} de {p.total_n}'
        f'|Faltan {p.months_left} meses"><div style="width:{p.paid_n / p.total_n:.0%}"></div>'
        f"</div><div class=muted>{p.paid_n} de {p.total_n}</div></td>"
        f"<td>{_e(month_label(p.ends))}</td></tr>"
        for p in r.plans
    ) + "".join(
        f"<tr class=lump><td>{_e(p.merchant)}<div class=muted>compre ahora, pague después</div>"
        f"</td><td class=num>—</td><td class=num>{money(p.pending)}</td>"
        f"<td colspan=2>Pago único pendiente</td></tr>"
        for p in r.deferred_lump
    )
    small_rows = "".join(
        f"<tr><td>{_e(m)}</td><td class=num>{n}</td><td class=num>{money(t)}</td></tr>"
        for m, n, t in r.small_top
    )
    cat_rows = "".join(
        f"<tr><td>{_e(c.category)}</td><td class=num>{money(c.this_month)}</td>"
        f"<td class=num>{money(c.average)}</td>"
        f"<td class=num>{'+' if c.diff >= 0 else ''}{money(c.diff)}</td></tr>"
        for c in r.categories
    )
    uncategorized = (
        "<section><h2>Por etiquetar</h2><p class=lede>No reconocí estos comercios. "
        "Dime qué son y los agrego a las reglas.</p><table><tbody>"
        + "".join(
            f"<tr><td>{_e(d)}</td><td>{_e(desc)}</td><td class=num>{money(a)}</td></tr>"
            for d, desc, a in r.uncategorized
        )
        + "</tbody></table></section>"
        if r.uncategorized
        else ""
    )

    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Finn · {_e(label)}</title>
<style>{CSS}</style></head>
<body><main class="viz-root">
<header>
  <div class="eyebrow">Finn · reporte mensual{(" · " + _e(cards)) if cards else ""}</div>
  <h1>{_e(label.capitalize())}</h1>
</header>

<section class="hero">
  <div>
    <div class="hero-label">Gastaste</div>
    <div class="hero-value">{money(r.total)}</div>
    <div class="delta delta-{delta_cls}">{delta_txt} ({money(r.baseline_avg)})</div>
  </div>
  <div class="hero-save">
    <div class="hero-label">Podrías ahorrar</div>
    <div class="hero-value save">{money(r.total_saving)}<span>/mes</span></div>
    <div class="muted">{money(r.total_saving * 12)} al año con los {len(r.cuts)} recortes
    de abajo</div>
  </div>
</section>

<section class="kpis">{kpis}</section>

<section>
  <h2>Qué recortar</h2>
  <p class="lede">Ordenado por cuánto te ahorra. Los "fáciles" son una cancelación de 5 minutos.</p>
  <ol class="cuts">{cuts}</ol>
</section>

<section>
  <h2>Lo que vimos este mes</h2>
  <ul class="insights">{insights}</ul>
</section>

<section>
  <h2 id="hist-title">Gasto mensual</h2>
  <p class="lede">Gasto real de cada mes: compras, mensualidades, comisiones e intereses,
  menos devoluciones. No incluye el monto completo de compras a meses.</p>
  <div class="legend"><span><i class="sw sw-bar"></i>{_e(label.capitalize())}</span>
  <span><i class="sw sw-bar sw-faded"></i>Meses anteriores</span>
  <span><i class="sw sw-dash"></i>Promedio 6 meses: {money(r.baseline_avg)}</span></div>
  {history_chart(r)}
</section>

<section>
  <h2 id="cat-title">Por categoría: {_e(label)} vs tu promedio</h2>
  <div class="legend"><span><i class="sw sw-bar"></i>{_e(label.capitalize())}</span>
  <span><i class="sw sw-tick"></i>Promedio de 6 meses</span></div>
  {category_chart(r)}
  <details><summary>Ver tabla completa</summary><table>
  <thead><tr><th>Categoría</th><th class=num>Este mes</th><th class=num>Promedio</th>
  <th class=num>Diferencia</th></tr></thead><tbody>{cat_rows}</tbody></table></details>
</section>

<section>
  <h2>Servicios recurrentes</h2>
  <p class="lede">Lo que se cobra solo cada mes. Al año suma {money(r.recurring_monthly * 12)}.</p>
  <table><thead><tr><th>Servicio</th><th>Tipo</th><th class=num>Al mes</th>
  <th class=num>Al año</th><th></th></tr></thead><tbody>{recurring_rows}</tbody></table>
</section>

<section>
  <h2>Compras a meses</h2>
  <p class="lede">Cada mensualidad es dinero de tu sueldo futuro que ya está gastado.</p>
  <table><thead><tr><th>Compra</th><th class=num>Al mes</th><th class=num>Por pagar</th>
  <th>Avance</th><th>Termina</th></tr></thead><tbody>{plan_rows}</tbody></table>
</section>

<section>
  <h2>Compras chicas que más se repiten</h2>
  <p class="lede">{r.small_count} compras de menos de $300 este mes, {money(r.small_total)} en total
  (promedio: {r.small_avg_count:.0f} compras, {money(r.small_avg_total)}).</p>
  <table><thead><tr><th>Comercio</th><th class=num>Veces</th><th class=num>Total</th></tr>
  </thead><tbody>{small_rows}</tbody></table>
</section>

{uncategorized}

<footer>Generado el {date.today().isoformat()} a partir de tus estados de cuenta, procesados en tu
computadora. Los ahorros son estimaciones con tu promedio de los últimos meses.</footer>
</main>
<div id="tip" role="tooltip" hidden></div>
<script>{JS}</script>
</body></html>"""


CSS = """
.viz-root{color-scheme:light;--surface:#fcfcfb;--surface-2:#f4f3f0;--line:#e4e2dc;
--text-primary:#0b0b0b;--text-secondary:#52514e;--text-muted:#7a7974;--series-1:#2a78d6;
--good:#0ca30c;--good-text:#006300;--warning:#fab219;--critical:#d03b3b;--save:#006300}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{
color-scheme:dark;--surface:#1a1a19;--surface-2:#242422;--line:#383835;--text-primary:#f0efec;
--text-secondary:#c3c2b7;--text-muted:#94938b;--series-1:#3987e5;--good-text:#4cc44c;
--save:#4cc44c}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface:#1a1a19;--surface-2:#242422;
--line:#383835;--text-primary:#f0efec;--text-secondary:#c3c2b7;--text-muted:#94938b;
--series-1:#3987e5;--good-text:#4cc44c;--save:#4cc44c}
*{box-sizing:border-box}
html,body{margin:0;background:#fcfcfb}
@media (prefers-color-scheme:dark){html:where(:not([data-theme="light"])),
html:where(:not([data-theme="light"])) body{background:#1a1a19}}
.viz-root{max-width:880px;margin:0 auto;padding:48px 24px 80px;background:var(--surface);
color:var(--text-primary);font:15px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
font-variant-numeric:tabular-nums}
.eyebrow{color:var(--text-muted);font-size:13px;letter-spacing:.04em;text-transform:uppercase}
h1{font-size:40px;line-height:1.1;margin:6px 0 28px;letter-spacing:-.02em}
h2{font-size:20px;margin:0 0 4px;letter-spacing:-.01em}
section{margin:0 0 44px}
.lede,.muted{color:var(--text-secondary)}
.lede{margin:0 0 16px}
.muted{font-size:13px}
.hero{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:24px;border:1px solid var(--line);
border-radius:14px;background:var(--surface-2)}
.hero-label{color:var(--text-secondary);font-size:14px}
.hero-value{font-size:48px;font-weight:650;letter-spacing:-.03em;line-height:1.1}
.hero-value span,.cut-saving span{font-size:.45em;font-weight:500;color:var(--text-secondary)}
.hero-value.save{color:var(--save)}
.delta{display:inline-block;margin-top:6px;font-size:14px;color:var(--text-secondary)}
.delta-up::before{content:"▲ ";color:var(--critical)}
.delta-down::before{content:"▼ ";color:var(--good)}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.kpi{padding:14px 16px;border:1px solid var(--line);border-radius:12px}
.kpi-label{font-size:13px;color:var(--text-secondary)}
.kpi-value{font-size:22px;font-weight:600;margin:2px 0}
.kpi-note{font-size:12px;color:var(--text-muted)}
.cuts{list-style:none;padding:0;margin:0;counter-reset:cut}
.cut{display:flex;gap:16px;justify-content:space-between;padding:14px 0;
border-top:1px solid var(--line);counter-increment:cut}
.cut-main{display:flex;flex-direction:column}
.cut-title{font-weight:600}
.cut-title::before{content:counter(cut) ". ";color:var(--text-muted)}
.cut-detail{color:var(--text-secondary);font-size:14px}
.cut-side{text-align:right;white-space:nowrap}
.cut-saving{font-size:20px;font-weight:650;color:var(--save)}
.chip{display:inline-block;font-size:12px;padding:1px 8px;border:1px solid var(--line);
border-radius:99px;color:var(--text-secondary)}
.insights{list-style:none;padding:0;margin:0}
.insight{display:grid;grid-template-columns:76px 1fr;gap:12px;padding:12px 0;
border-top:1px solid var(--line)}
.insight-title{font-weight:600}
.insight-detail{color:var(--text-secondary);font-size:14px}
.status{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;
color:var(--text-secondary);height:22px}
.status span{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;
font-size:11px;color:#fff}
.status-critical span{background:var(--critical)}
.status-warning span{background:var(--warning);color:#0b0b0b}
.status-good span{background:var(--good)}
.chart{width:100%;height:auto;display:block;overflow:visible}
.grid{stroke:var(--line);stroke-width:1}
.axis{fill:var(--text-muted);font-size:12px}
.axis-strong{fill:var(--text-primary);font-weight:600}
.label{fill:var(--text-primary);font-size:13px}
.value{fill:var(--text-primary);font-size:13px;font-weight:600}
.value-sm{fill:var(--text-secondary);font-size:12px}
.bar{fill:var(--series-1);opacity:.42}
.bar-current{fill:var(--series-1)}
.hit:hover .bar{opacity:.7}
.hit:hover .bar-current{filter:brightness(1.1)}
.avg-line{stroke:var(--text-primary);stroke-width:1.5;stroke-dasharray:4 4;opacity:.7}
.avg-tick{stroke:var(--text-primary);stroke-width:2;stroke-linecap:round}
.legend{display:flex;gap:18px;font-size:13px;color:var(--text-secondary);margin:0 0 8px}
.sw{display:inline-block;vertical-align:middle;margin-right:6px}
.sw-bar{width:14px;height:10px;border-radius:2px;background:var(--series-1)}
.sw-faded{opacity:.42}
.sw-dash{width:18px;height:0;border-top:2px dashed var(--text-primary);opacity:.7}
.sw-tick{width:2px;height:14px;background:var(--text-primary)}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-weight:500;color:var(--text-muted);font-size:12px;padding:6px 8px;
border-bottom:1px solid var(--line)}
td{padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:top}
.num{text-align:right}
tr.lump td{background:var(--surface-2)}
.progress{height:6px;border-radius:3px;background:var(--line);overflow:hidden;width:110px;
margin:6px 0 4px}
.progress div{height:100%;background:var(--series-1);border-radius:3px}
details{margin-top:12px}
summary{cursor:pointer;color:var(--text-secondary);font-size:14px}
footer{color:var(--text-muted);font-size:12px;border-top:1px solid var(--line);padding-top:16px}
#tip{position:fixed;pointer-events:none;z-index:10;background:var(--text-primary);
color:var(--surface);padding:8px 10px;border-radius:8px;font:12px/1.45 system-ui,sans-serif;
max-width:260px;box-shadow:0 4px 16px rgba(0,0,0,.18)}
#tip b{display:block;font-size:13px}
@media (max-width:720px){.hero,.kpis{grid-template-columns:1fr 1fr}.hero-value{font-size:34px}
.insight{grid-template-columns:1fr}h1{font-size:32px}}
"""

JS = """
(()=>{const tip=document.getElementById('tip');
document.querySelectorAll('[data-tip]').forEach(el=>{
el.addEventListener('mousemove',e=>{const [t,...rest]=el.dataset.tip.split('|');
tip.innerHTML='<b></b>'+rest.map(()=>'<div></div>').join('');
tip.firstChild.textContent=t;[...tip.querySelectorAll('div')].forEach((d,i)=>d.textContent=rest[i]);
tip.hidden=false;const w=tip.offsetWidth;
tip.style.left=Math.min(e.clientX+14,innerWidth-w-8)+'px';tip.style.top=(e.clientY+14)+'px';});
el.addEventListener('mouseleave',()=>tip.hidden=true);});})();
"""
