'use client'

import { useState, useCallback } from 'react'
import { Mic } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useVoice } from '@/hooks/useVoice'
import { VoiceOverlay } from './VoiceOverlay'

interface VoiceButtonProps {
  userId: number
  className?: string
}

export function VoiceButton({ userId, className }: VoiceButtonProps) {
  const [isOverlayOpen, setIsOverlayOpen] = useState(false)
  
  const voice = useVoice({
    userId,
    onActionResult: (result) => {
      console.log('Action result:', result)
    },
  })
  
  // Handle opening the overlay
  const handleOpen = useCallback(() => {
    setIsOverlayOpen(true)
    if (!voice.isConnected) {
      voice.connect()
    }
  }, [voice])
  
  // Handle closing the overlay
  const handleClose = useCallback(() => {
    setIsOverlayOpen(false)
    if (voice.isListening) {
      voice.stopListening()
    }
    voice.interrupt()
  }, [voice])
  
  // Handle confirm action
  const handleConfirm = useCallback(() => {
    voice.confirmAction(true)
  }, [voice])
  
  // Handle cancel action
  const handleCancel = useCallback(() => {
    voice.confirmAction(false)
  }, [voice])
  
  return (
    <>
      {/* Floating Voice Button */}
      <button
        onClick={handleOpen}
        className={cn(
          'fixed bottom-24 right-4 z-40',
          'w-14 h-14 rounded-full',
          'bg-gradient-to-br from-violet-500 to-fuchsia-500',
          'text-white shadow-lg',
          'flex items-center justify-center',
          'hover:scale-105 active:scale-95',
          'transition-transform duration-200',
          'focus:outline-none focus:ring-4 focus:ring-violet-300',
          className
        )}
        aria-label="Open voice assistant"
      >
        <Mic className="w-6 h-6" />
        
        {/* Connection indicator */}
        {voice.isConnected && (
          <span className="absolute top-0 right-0 w-3 h-3 bg-green-400 rounded-full border-2 border-white" />
        )}
        
        {/* Pulsing animation when active */}
        {(voice.isListening || voice.isSpeaking) && (
          <span className="absolute inset-0 rounded-full animate-ping bg-violet-400 opacity-40" />
        )}
      </button>
      
      {/* Voice Overlay */}
      <VoiceOverlay
        isOpen={isOverlayOpen}
        onClose={handleClose}
        state={voice.state}
        isConnected={voice.isConnected}
        audioLevel={voice.audioLevel}
        transcripts={voice.transcripts}
        pendingConfirmation={voice.pendingConfirmation}
        error={voice.error}
        isListening={voice.isListening}
        onStartListening={voice.startListening}
        onStopListening={voice.stopListening}
        onConfirm={handleConfirm}
        onCancel={handleCancel}
        onInterrupt={voice.interrupt}
        onSendText={voice.sendTextMessage}
        onClearError={voice.clearError}
      />
    </>
  )
}

