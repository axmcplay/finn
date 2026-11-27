"use server"

import { cookies } from "next/headers"
import { redirect } from "next/navigation"

import { SESSION_COOKIE, safeEqual, sessionToken } from "@/lib/auth"

export async function signIn(_: string | null, form: FormData): Promise<string | null> {
  const expected = process.env.FINN_PASSWORD
  const given = String(form.get("password") ?? "")
  if (!expected) redirect("/")
  if (!safeEqual(await sessionToken(given), await sessionToken(expected))) {
    return "Contraseña incorrecta."
  }
  ;(await cookies()).set(SESSION_COOKIE, await sessionToken(expected), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 60 * 60 * 24 * 90,
  })
  const next = String(form.get("next") ?? "/")
  redirect(next.startsWith("/") && !next.startsWith("//") ? next : "/")
}
