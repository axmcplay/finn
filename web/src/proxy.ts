import { type NextRequest, NextResponse } from "next/server"

import { SESSION_COOKIE, safeEqual, sessionToken } from "@/lib/auth"

export async function proxy(req: NextRequest) {
  const password = process.env.FINN_PASSWORD
  if (!password) return NextResponse.next()

  const cookie = req.cookies.get(SESSION_COOKIE)?.value ?? ""
  if (safeEqual(cookie, await sessionToken(password))) return NextResponse.next()

  const url = new URL("/entrar", req.url)
  url.searchParams.set("next", req.nextUrl.pathname)
  return NextResponse.redirect(url)
}

export const config = {
  // everything except the login page and static assets
  matcher: ["/((?!entrar|_next/static|_next/image|favicon.ico).*)"],
}
