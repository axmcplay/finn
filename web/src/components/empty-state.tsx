export function EmptyState() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-6 px-6">
      <p className="font-heading text-5xl font-semibold tracking-tight">Finn todavía no tiene datos.</p>
      <p className="text-muted-foreground">
        Importa tus estados de cuenta y genera el archivo que lee esta página. Desde la carpeta del
        proyecto:
      </p>
      <pre className="rounded-lg bg-card p-4 font-mono text-sm leading-7 ring-1 ring-border">
        {`.venv/bin/finn ingest "Estados de cuenta"\n.venv/bin/finn snapshot`}
      </pre>
      <p className="text-sm text-muted-foreground">Después recarga esta página.</p>
    </main>
  )
}
