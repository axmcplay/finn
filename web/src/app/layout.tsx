import type { Metadata } from "next"
import { Bricolage_Grotesque, Geist, IBM_Plex_Mono } from "next/font/google"

import { TooltipProvider } from "@/components/ui/tooltip"
import "./globals.css"

const display = Bricolage_Grotesque({ variable: "--font-display", subsets: ["latin"] })
const body = Geist({ variable: "--font-body", subsets: ["latin"] })
const mono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
})

export const metadata: Metadata = {
  title: "Finn",
  description: "Tus estados de cuenta convertidos en hábitos que corregir cada mes.",
  robots: { index: false, follow: false },
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="es-MX"
      suppressHydrationWarning
      className={`${display.variable} ${body.variable} ${mono.variable} h-full antialiased`}
    >
      <head>
        {/* follow the OS theme without a flash */}
        <script
          dangerouslySetInnerHTML={{
            __html:
              "if(matchMedia('(prefers-color-scheme: dark)').matches)document.documentElement.classList.add('dark')",
          }}
        />
      </head>
      <body className="min-h-full">
        <TooltipProvider delayDuration={150}>{children}</TooltipProvider>
      </body>
    </html>
  )
}
