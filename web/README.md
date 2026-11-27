# Finn web

Monthly view of your finances. **Historia** tells each billing cycle as a story (small purchases,
when they happen, chain days, budget vs caps, advice for next month, upcoming trips) and compares it
with the previous cycle. The month pages cover what each month cost, subscriptions and installments.

The analysis runs in Python (`src/finn`); this app only renders the JSON it exports.

## Update every month

From the repository root, after dropping the new PDFs in `Estados de cuenta/` (or just run
`/finn-corte` in Claude Code):

```bash
.venv/bin/finn ingest
.venv/bin/finn pending            # label anything new: finn label "Comercio" "Categoría"
.venv/bin/finn web                # writes web/data/finn.json and serves the app
```

## Plan (`data/plan.toml`)

Budget caps per bucket, income and savings, upcoming events (each with a conservative budget, split
evenly into monthly set-asides) and notes written each cycle. `[tarjetas] principal` picks the card
whose cuts define the month, `[rubros]` renames or adds budget buckets (e.g. a business), and
`[metas]` sets habit goals such as `salidas_por_corte` and `tope_por_salida`. It lives in `data/`,
outside git; `finn init` writes a commented template. `finn snapshot` reads it; edit it and re-run
the snapshot.

Your own merchant patterns go in `data/reglas.toml` (also outside git); the generic rules in
`src/finn/rules.py` are checked first, and `finn label` overrides both for one merchant. After
editing the rules, run `finn recategorize`.

## Run locally

```bash
.venv/bin/finn web               # snapshot + pnpm dev on http://localhost:3000
```

Or by hand: `pnpm --dir web install` once, then `pnpm --dir web dev`. A running dev server picks
up a new `finn snapshot` on the next page load.

Finn is local only: `web/data/finn.json` holds your transactions and never leaves your machine.
