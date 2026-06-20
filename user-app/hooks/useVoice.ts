// useVoice Hook - Main hook for voice agent interactions

import { useCallback, useEffect, useRef, useState } from 'react'
import { useVoiceStore } from '@/stores/voiceStore'
import { VoiceWebSocketClient } from '@/lib/voice/websocket-client'
import { AudioCapture } from '@/lib/voice/audio-capture'
import { AudioPlayback } from '@/lib/voice/audio-playback'
import type { 
  InboundVoiceMessage, 
  VoiceState, 
  ActionConfirmation,
  TranscriptEntry,
} from '@/types/voice'

export interface UseVoiceOptions {
  userId: number
  onActionResult?: (result: { success: boolean; result?: any; response_text?: string }) => void
}

export interface UseVoiceReturn {
  // State
  isConnected: boolean
  isListening: boolean
  isProcessing: boolean
  isSpeaking: boolean
  state: VoiceState
  
  // Session
  sessionId: string | null
  
  // Transcript
  transcripts: TranscriptEntry[]
  
  // Confirmation
  pendingConfirmation: ActionConfirmation | null
  
  // Audio level (0-1)
  audioLevel: number
  
  // Actions
  connect: () => void
  disconnect: () => void
  startListening: () => Promise<void>
  stopListening: () => void
  sendTextMessage: (text: string) => void
  confirmAction: (confirmed: boolean) => void
  interrupt: () => void
  
  // Settings
  speaker: 'Ethan' | 'Lily'
  setSpeaker: (speaker: 'Ethan' | 'Lily') => void
  
  // Error
  error: string | null
  clearError: () => void
}

export function useVoice({ userId, onActionResult }: UseVoiceOptions): UseVoiceReturn {
  const store = useVoiceStore()
  const [audioLevel, setAudioLevel] = useState(0)
  const [hasPermission, setHasPermission] = useState<boolean | null>(null)
  
  const wsClientRef = useRef<VoiceWebSocketClient | null>(null)
  const audioCaptureRef = useRef<AudioCapture | null>(null)
  const audioPlaybackRef = useRef<AudioPlayback | null>(null)
  const audioLevelIntervalRef = useRef<number | null>(null)
  
  // Handle incoming WebSocket messages
  const handleMessage = useCallback((message: InboundVoiceMessage) => {
    switch (message.type) {
      case 'connected':
        store.setConnectionState('connected')
        // Start the voice session now that we're connected
        wsClientRef.current?.startSession(store.settings.speaker)
        break
        
      case 'session_started':
        store.setSessionId(message.session_id)
        store.setState('idle')
        break
        
      case 'status':
        store.setState(message.state)
        if (message.interrupted) {
          audioPlaybackRef.current?.stop()
        }
        break
        
      case 'audio_chunk':
        audioPlaybackRef.current?.play(message.audio_base64)
        store.setState('speaking')
        break
        
      case 'transcript':
        store.addTranscript({
          role: message.role,
          text: message.text,
        })
        break
        
      case 'action_confirmation':
        store.setPendingConfirmation({
          action: message.action,
          details: {},
          prompt: `Confirm ${message.action}?`,
          entities: message.entities,
        })
        break
        
      case 'action_result':
        onActionResult?.(message)
        store.setState('idle')
        break
        
      case 'action_cancelled':
        store.setPendingConfirmation(null)
        store.setState('idle')
        break
        
      case 'error':
        store.setError(message.message)
        break
        
      case 'session_ended':
        store.reset()
        break
    }
  }, [store, onActionResult])
  
  // Initialize WebSocket client
  useEffect(() => {
    if (!userId) return
    
    wsClientRef.current = new VoiceWebSocketClient({
      userId,
      onMessage: handleMessage,
      onStateChange: (state) => {
        if (state === 'connected') {
          store.setConnectionState('connected')
        } else if (state === 'disconnected') {
          store.setConnectionState('disconnected')
        } else if (state === 'error') {
          store.setConnectionState('error')
        } else if (state === 'connecting') {
          store.setConnectionState('connecting')
        }
      },
      onError: (error) => {
        store.setError(error.message)
      },
    })
    
    // Initialize audio playback
    audioPlaybackRef.current = new AudioPlayback({
      onPlaybackStart: () => store.setState('speaking'),
      onPlaybackEnd: () => {
        if (store.state === 'speaking') {
          store.setState('idle')
        }
      },
      onError: (error) => {
        console.error('Audio playback error:', error)
      },
    })
    
    return () => {
      wsClientRef.current?.disconnect()
      audioCaptureRef.current?.stop()
      audioPlaybackRef.current?.dispose()
      if (audioLevelIntervalRef.current) {
        clearInterval(audioLevelIntervalRef.current)
      }
    }
  }, [userId, handleMessage, store])
  
  // Connect to WebSocket
  const connect = useCallback(() => {
    if (!wsClientRef.current) return
    
    store.setConnectionState('connecting')
    wsClientRef.current.connect()
    
    // The session will be started once we receive the 'connected' message
    // See handleMessage -> case 'connected'
  }, [store])
  
  // Disconnect from WebSocket
  const disconnect = useCallback(() => {
    wsClientRef.current?.disconnect()
    audioCaptureRef.current?.stop()
    audioPlaybackRef.current?.stop()
    store.reset()
  }, [store])
  
  // Start listening
  const startListening = useCallback(async () => {
    // Ensure we're connected before trying to listen
    if (!wsClientRef.current?.isConnected) {
      store.setError('Not connected to voice service')
      return
    }
    
    // Check/request permission
    if (hasPermission === null) {
      audioCaptureRef.current = new AudioCapture({
        onAudioData: (base64Audio) => {
          // Only send audio if still connected
          if (wsClientRef.current?.isConnected) {
            wsClientRef.current.sendAudioChunk(base64Audio)
          }
        },
        onError: (error) => {
          store.setError(error.message)
          store.setState('error')
        },
      })
      
      const granted = await audioCaptureRef.current.requestPermission()
      setHasPermission(granted)
      
      if (!granted) {
        store.setError('Microphone permission denied')
        return
      }
    }
    
    if (!audioCaptureRef.current) {
      audioCaptureRef.current = new AudioCapture({
        onAudioData: (base64Audio) => {
          // Only send audio if still connected
          if (wsClientRef.current?.isConnected) {
            wsClientRef.current.sendAudioChunk(base64Audio)
          }
        },
        onError: (error) => {
          store.setError(error.message)
        },
      })
    }
    
    wsClientRef.current?.startListening()
    store.setState('listening')
    
    await audioCaptureRef.current.start()
    
    // Update audio level
    audioLevelIntervalRef.current = window.setInterval(() => {
      const level = audioCaptureRef.current?.getAudioLevel() ?? 0
      setAudioLevel(level)
    }, 50)
  }, [hasPermission, store])
  
  // Stop listening
  const stopListening = useCallback(() => {
    audioCaptureRef.current?.stop()
    wsClientRef.current?.stopListening()
    store.setState('processing')
    
    if (audioLevelIntervalRef.current) {
      clearInterval(audioLevelIntervalRef.current)
      audioLevelIntervalRef.current = null
    }
    setAudioLevel(0)
  }, [store])
  
  // Send text message
  const sendTextMessage = useCallback((text: string) => {
    if (!wsClientRef.current?.isConnected) {
      store.setError('Not connected to voice service')
      return
    }
    wsClientRef.current.sendTextMessage(text)
    store.addTranscript({ role: 'user', text })
    store.setState('processing')
  }, [store])
  
  // Confirm action
  const confirmAction = useCallback((confirmed: boolean) => {
    wsClientRef.current?.confirmAction(confirmed)
    store.setPendingConfirmation(null)
  }, [store])
  
  // Interrupt
  const interrupt = useCallback(() => {
    wsClientRef.current?.interrupt()
    audioCaptureRef.current?.stop()
    audioPlaybackRef.current?.stop()
    store.setState('idle')
    
    if (audioLevelIntervalRef.current) {
      clearInterval(audioLevelIntervalRef.current)
    }
    setAudioLevel(0)
  }, [store])
  
  // Set speaker
  const setSpeaker = useCallback((speaker: 'Ethan' | 'Lily') => {
    store.setSettings({ speaker })
  }, [store])
  
  // Clear error
  const clearError = useCallback(() => {
    store.setError(null)
    store.setState('idle')
  }, [store])
  
  return {
    // State
    isConnected: store.connectionState === 'connected',
    isListening: store.state === 'listening',
    isProcessing: store.state === 'processing',
    isSpeaking: store.state === 'speaking',
    state: store.state,
    
    // Session
    sessionId: store.sessionId,
    
    // Transcript
    transcripts: store.transcripts,
    
    // Confirmation
    pendingConfirmation: store.pendingConfirmation,
    
    // Audio level
    audioLevel,
    
    // Actions
    connect,
    disconnect,
    startListening,
    stopListening,
    sendTextMessage,
    confirmAction,
    interrupt,
    
    // Settings
    speaker: store.settings.speaker,
    setSpeaker,
    
    // Error
    error: store.error,
    clearError,
  }
}

