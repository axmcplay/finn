import { SignInForm } from "./sign-in-form"

export default async function Entrar({ searchParams }: PageProps<"/entrar">) {
  const { next } = await searchParams
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-8 px-6">
      <div>
        <p className="font-heading text-3xl font-bold tracking-tight">
          finn<span className="text-primary">.</span>
        </p>
        <p className="mt-2 text-muted-foreground">Escribe tu contraseña para ver tus finanzas.</p>
      </div>
      <SignInForm next={typeof next === "string" ? next : "/"} />
    </main>
  )
}
