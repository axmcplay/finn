import { redirect } from "next/navigation"

import { EmptyState } from "@/components/empty-state"
import { getSnapshot, latestStory } from "@/lib/data"

export default function HistoriaIndex() {
  const s = getSnapshot()
  const key = s && latestStory(s)
  if (!key) return <EmptyState />
  redirect(`/historia/${key}`)
}
