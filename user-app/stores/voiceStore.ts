// Voice Store - Zustand store for voice agent state

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { VoiceState, TranscriptEntry, ActionConfirmation, VoiceSettings } from '@/types/voice'

interface VoiceStore {
  // Settings (persisted)
  settings: VoiceSettings
  
  // Current session state
  sessionId: string | null
  state: VoiceState
  
  // Transcripts (current session only)
  transcripts: TranscriptEntry[]
  
  // Pending confirmation
  pendingConfirmation: ActionConfirmation | null
  
  // Connection
  connectionState: 'disconnected' | 'connecting' | 'connected' | 'error'
  
  // Error
  error: string | null
  
  // Actions
  setSettings: (settings: Partial<VoiceSettings>) => void
  setSessionId: (id: string | null) => void
  setState: (state: VoiceState) => void
  setConnectionState: (state: 'disconnected' | 'connecting' | 'connected' | 'error') => void
  addTranscript: (entry: Omit<TranscriptEntry, 'timestamp'>) => void
  clearTranscripts: () => void
  setPendingConfirmation: (confirmation: ActionConfirmation | null) => void
  setError: (error: string | null) => void
  reset: () => void
}

const defaultSettings: VoiceSettings = {
  enabled: true,
  autoListen: false,
  speaker: 'Lily',
  showTranscript: true,
}

export const useVoiceStore = create<VoiceStore>()(
  persist(
    (set, get) => ({
      // Initial state
      settings: defaultSettings,
      sessionId: null,
      state: 'idle',
      transcripts: [],
      pendingConfirmation: null,
      connectionState: 'disconnected',
      error: null,
      
      // Actions
      setSettings: (newSettings) => set((state) => ({
        settings: { ...state.settings, ...newSettings },
      })),
      
      setSessionId: (id) => set({ sessionId: id }),
      
      setState: (state) => set({ state }),
      
      setConnectionState: (connectionState) => set({ connectionState }),
      
      addTranscript: (entry) => set((state) => ({
        transcripts: [
          ...state.transcripts,
          { ...entry, timestamp: new Date() },
        ].slice(-50), // Keep last 50 entries
      })),
      
      clearTranscripts: () => set({ transcripts: [] }),
      
      setPendingConfirmation: (confirmation) => set({ 
        pendingConfirmation: confirmation,
        state: confirmation ? 'awaiting_confirmation' : get().state,
      }),
      
      setError: (error) => set({ 
        error,
        state: error ? 'error' : get().state,
      }),
      
      reset: () => set({
        sessionId: null,
        state: 'idle',
        transcripts: [],
        pendingConfirmation: null,
        connectionState: 'disconnected',
        error: null,
      }),
    }),
    {
      name: 'socialplate-voice-settings',
      partialize: (state) => ({ settings: state.settings }),
    }
  )
)

