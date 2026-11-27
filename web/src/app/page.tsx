import { redirect } from "next/navigation"

import { EmptyState } from "@/components/empty-state"
import { getSnapshot, latestMonth, latestStory } from "@/lib/data"

export default function Home() {
  const s = getSnapshot()
  if (!s) return <EmptyState />
  const story = latestStory(s)
  redirect(story ? `/historia/${story}` : `/m/${latestMonth(s)}`)
}
