'use client'

import { useEffect, useState } from 'react'
import { useUserStore } from '@/stores/userStore'
import { VoiceButton } from './VoiceButton'

/**
 * Client-side wrapper for VoiceButton that handles user state.
 * This component only renders the VoiceButton when a user is logged in.
 */
export function VoiceButtonWrapper() {
  const [mounted, setMounted] = useState(false)
  const { currentUser } = useUserStore()
  
  // Handle hydration mismatch
  useEffect(() => {
    setMounted(true)
  }, [])
  
  // Don't render on server or when not mounted
  if (!mounted) {
    return null
  }
  
  // Only show voice button if user is logged in
  if (!currentUser?.id) {
    return null
  }
  
  return <VoiceButton userId={currentUser.id} />
}

