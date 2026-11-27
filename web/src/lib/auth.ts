// Single-user password gate. Off when FINN_PASSWORD is not set (local use).

export const SESSION_COOKIE = "finn_session"

/** Value stored in the cookie: a hash of the password, never the password itself. */
export async function sessionToken(password: string): Promise<string> {
  const data = new TextEncoder().encode(`finn:v1:${password}`)
  const digest = await crypto.subtle.digest("SHA-256", data)
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("")
}

export function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return diff === 0
}
