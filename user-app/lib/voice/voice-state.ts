// Voice State Machine

import type { VoiceState } from '@/types/voice'

// State transitions
export const VOICE_STATE_TRANSITIONS: Record<VoiceState, VoiceState[]> = {
  idle: ['connecting', 'error'],
  connecting: ['idle', 'listening', 'error'],
  listening: ['processing', 'idle', 'error'],
  processing: ['speaking', 'awaiting_confirmation', 'idle', 'error'],
  speaking: ['idle', 'listening', 'awaiting_confirmation', 'error'],
  awaiting_confirmation: ['processing', 'idle', 'speaking', 'error'],
  error: ['idle'],
}

export function canTransition(from: VoiceState, to: VoiceState): boolean {
  return VOICE_STATE_TRANSITIONS[from]?.includes(to) ?? false
}

export function getStateLabel(state: VoiceState): string {
  switch (state) {
    case 'idle':
      return 'Ready'
    case 'connecting':
      return 'Connecting...'
    case 'listening':
      return 'Listening...'
    case 'processing':
      return 'Thinking...'
    case 'speaking':
      return 'Speaking...'
    case 'awaiting_confirmation':
      return 'Confirm Action'
    case 'error':
      return 'Error'
    default:
      return 'Unknown'
  }
}

export function getStateColor(state: VoiceState): string {
  switch (state) {
    case 'idle':
      return 'bg-gray-500'
    case 'connecting':
      return 'bg-yellow-500'
    case 'listening':
      return 'bg-green-500'
    case 'processing':
      return 'bg-blue-500'
    case 'speaking':
      return 'bg-purple-500'
    case 'awaiting_confirmation':
      return 'bg-orange-500'
    case 'error':
      return 'bg-red-500'
    default:
      return 'bg-gray-500'
  }
}

export function isActiveState(state: VoiceState): boolean {
  return ['listening', 'processing', 'speaking', 'awaiting_confirmation'].includes(state)
}

export function shouldShowWaveform(state: VoiceState): boolean {
  return ['listening', 'speaking'].includes(state)
}

