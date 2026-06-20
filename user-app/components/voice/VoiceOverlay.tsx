'use client'

import { useEffect, useCallback, useState } from 'react'
import { X, Mic, MicOff, Square, Keyboard } from 'lucide-react'
import { cn } from '@/lib/utils'
import { VoiceWaveform } from './VoiceWaveform'
import { VoiceStatus } from './VoiceStatus'
import { VoiceTranscript } from './VoiceTranscript'
import { VoiceConfirmation } from './VoiceConfirmation'
import type { VoiceState, TranscriptEntry, ActionConfirmation } from '@/types/voice'

interface VoiceOverlayProps {
  isOpen: boolean
  onClose: () => void
  state: VoiceState
  isConnected: boolean
  audioLevel: number
  transcripts: TranscriptEntry[]
  pendingConfirmation: ActionConfirmation | null
  error: string | null
  isListening: boolean
  onStartListening: () => void
  onStopListening: () => void
  onConfirm: () => void
  onCancel: () => void
  onInterrupt: () => void
  onSendText: (text: string) => void
  onClearError: () => void
}

export function VoiceOverlay({
  isOpen,
  onClose,
  state,
  isConnected,
  audioLevel,
  transcripts,
  pendingConfirmation,
  error,
  isListening,
  onStartListening,
  onStopListening,
  onConfirm,
  onCancel,
  onInterrupt,
  onSendText,
  onClearError,
}: VoiceOverlayProps) {
  const [showTextInput, setShowTextInput] = useState(false)
  const [textInput, setTextInput] = useState('')
  
  // Handle keyboard shortcuts
  useEffect(() => {
    if (!isOpen) return
    
    const handleKeyDown = (e: KeyboardEvent) => {
      // Space to toggle listening (when not typing)
      if (e.code === 'Space' && !showTextInput) {
        e.preventDefault()
        if (isListening) {
          onStopListening()
        } else if (state === 'idle' && isConnected) {
          onStartListening()
        }
      }
      
      // Escape to close or cancel
      if (e.code === 'Escape') {
        if (pendingConfirmation) {
          onCancel()
        } else if (showTextInput) {
          setShowTextInput(false)
        } else {
          onClose()
        }
      }
      
      // Enter to confirm
      if (e.code === 'Enter' && pendingConfirmation) {
        onConfirm()
      }
    }
    
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, isListening, state, isConnected, pendingConfirmation, showTextInput, onStartListening, onStopListening, onConfirm, onCancel, onClose])
  
  // Handle text submit
  const handleTextSubmit = useCallback((e: React.FormEvent) => {
    e.preventDefault()
    if (textInput.trim()) {
      onSendText(textInput.trim())
      setTextInput('')
      setShowTextInput(false)
    }
  }, [textInput, onSendText])
  
  if (!isOpen) return null
  
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* Content */}
      <div className="relative w-full max-w-md mx-4 mb-4 sm:mb-0 bg-white rounded-3xl shadow-2xl overflow-hidden animate-in slide-in-from-bottom duration-300">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center">
              <span className="text-white text-lg">🌙</span>
            </div>
            <div>
              <h2 className="font-semibold text-gray-900">SocialPlate</h2>
              <VoiceStatus state={state} className="text-xs" />
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-full hover:bg-gray-100 transition-colors"
          >
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>
        
        {/* Main Content */}
        <div className="p-4 min-h-[300px] flex flex-col">
          {/* Error State */}
          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-xl">
              <p className="text-sm text-red-600">{error}</p>
              <button
                onClick={onClearError}
                className="mt-2 text-xs text-red-500 underline"
              >
                Dismiss
              </button>
            </div>
          )}
          
          {/* Confirmation Dialog */}
          {pendingConfirmation ? (
            <VoiceConfirmation
              confirmation={pendingConfirmation}
              onConfirm={onConfirm}
              onCancel={onCancel}
              className="flex-1"
            />
          ) : (
            <>
              {/* Transcript */}
              <div className="flex-1 mb-4">
                <VoiceTranscript transcripts={transcripts} />
              </div>
              
              {/* Waveform */}
              <div className="h-16 mb-4">
                <VoiceWaveform
                  isActive={['listening', 'speaking'].includes(state)}
                  audioLevel={audioLevel}
                  mode={state === 'speaking' ? 'speaking' : 'listening'}
                  className="h-full"
                />
              </div>
              
              {/* Text Input Mode */}
              {showTextInput ? (
                <form onSubmit={handleTextSubmit} className="flex gap-2">
                  <input
                    type="text"
                    value={textInput}
                    onChange={(e) => setTextInput(e.target.value)}
                    placeholder="Type your message..."
                    autoFocus
                    className="flex-1 px-4 py-3 rounded-xl border border-gray-200 focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                  <button
                    type="submit"
                    disabled={!textInput.trim()}
                    className="px-4 py-3 rounded-xl bg-violet-600 text-white font-medium disabled:opacity-50"
                  >
                    Send
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowTextInput(false)}
                    className="px-3 py-3 rounded-xl border border-gray-200"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </form>
              ) : (
                /* Voice Controls */
                <div className="flex items-center justify-center gap-4">
                  {/* Text Input Toggle */}
                  <button
                    onClick={() => setShowTextInput(true)}
                    className="p-3 rounded-full bg-gray-100 text-gray-600 hover:bg-gray-200 transition-colors"
                  >
                    <Keyboard className="w-5 h-5" />
                  </button>
                  
                  {/* Main Mic Button */}
                  {isListening ? (
                    <button
                      onClick={onStopListening}
                      className="w-16 h-16 rounded-full bg-gradient-to-br from-red-500 to-red-600 text-white flex items-center justify-center shadow-lg hover:opacity-90 transition-opacity animate-pulse"
                    >
                      <Square className="w-6 h-6" />
                    </button>
                  ) : (
                    <button
                      onClick={onStartListening}
                      disabled={!isConnected || state !== 'idle'}
                      className={cn(
                        'w-16 h-16 rounded-full flex items-center justify-center shadow-lg transition-all',
                        isConnected && state === 'idle'
                          ? 'bg-gradient-to-br from-violet-500 to-fuchsia-500 text-white hover:opacity-90'
                          : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                      )}
                    >
                      {!isConnected ? (
                        <div className="w-6 h-6 border-2 border-gray-400 border-t-transparent rounded-full animate-spin" />
                      ) : (
                        <Mic className="w-6 h-6" />
                      )}
                    </button>
                  )}
                  
                  {/* Interrupt Button (only when speaking or processing) */}
                  {['speaking', 'processing'].includes(state) && (
                    <button
                      onClick={onInterrupt}
                      className="p-3 rounded-full bg-gray-100 text-gray-600 hover:bg-gray-200 transition-colors"
                    >
                      <Square className="w-5 h-5" />
                    </button>
                  )}
                </div>
              )}
            </>
          )}
        </div>
        
        {/* Footer Hint */}
        <div className="px-4 py-2 bg-gray-50 border-t border-gray-100 text-center">
          <p className="text-xs text-gray-400">
            {!isConnected 
              ? 'Connecting to SocialPlate...'
              : isListening 
                ? 'Listening... Press Space or tap to stop'
                : 'Press Space to start talking'}
          </p>
        </div>
      </div>
    </div>
  )
}

