import type { Metadata } from 'next'
import './globals.css'
import { VoiceButtonWrapper } from '@/components/voice/VoiceButtonWrapper'

export const metadata: Metadata = {
  title: 'SocialPlate - Discover Your Next Dining Experience',
  description: 'AI-powered social dining platform',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="pb-20">
        {children}
        <VoiceButtonWrapper />
      </body>
    </html>
  )
}

