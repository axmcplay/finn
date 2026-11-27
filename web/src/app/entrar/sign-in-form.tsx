"use client"

import { useActionState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

import { signIn } from "./actions"

export function SignInForm({ next }: { next: string }) {
  const [error, action, pending] = useActionState(signIn, null)
  return (
    <form action={action} className="space-y-3">
      <input type="hidden" name="next" value={next} />
      <label htmlFor="password" className="text-sm font-medium">
        Contraseña
      </label>
      <Input
        id="password"
        name="password"
        type="password"
        autoComplete="current-password"
        required
        autoFocus
        aria-invalid={!!error}
        aria-describedby={error ? "password-error" : undefined}
      />
      {error && (
        <p id="password-error" role="alert" className="text-sm text-sello">
          {error}
        </p>
      )}
      <Button type="submit" className="w-full" disabled={pending}>
        {pending ? "Entrando…" : "Entrar"}
      </Button>
    </form>
  )
}
