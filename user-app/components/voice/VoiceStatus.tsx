'use client'

import { cn } from '@/lib/utils'
import type { VoiceState } from '@/types/voice'
import { getStateLabel, getStateColor } from '@/lib/voice/voice-state'
import { Mic, MicOff, Volume2, Loader2, AlertCircle, Check } from 'lucide-react'

interface VoiceStatusProps {
  state: VoiceState
  className?: string
}

function getStateIcon(state: VoiceState) {
  switch (state) {
    case 'idle':
      return <Mic className="w-5 h-5" />
    case 'connecting':
      return <Loader2 className="w-5 h-5 animate-spin" />
    case 'listening':
      return <Mic className="w-5 h-5 animate-pulse" />
    case 'processing':
      return <Loader2 className="w-5 h-5 animate-spin" />
    case 'speaking':
      return <Volume2 className="w-5 h-5 animate-pulse" />
    case 'awaiting_confirmation':
      return <Check className="w-5 h-5" />
    case 'error':
      return <AlertCircle className="w-5 h-5" />
    default:
      return <MicOff className="w-5 h-5" />
  }
}

export function VoiceStatus({ state, className }: VoiceStatusProps) {
  const label = getStateLabel(state)
  const colorClass = getStateColor(state)
  const icon = getStateIcon(state)
  
  return (
    <div className={cn('flex items-center gap-2', className)}>
      <div className={cn(
        'p-2 rounded-full text-white transition-colors',
        colorClass
      )}>
        {icon}
      </div>
      <span className="text-sm font-medium text-gray-700">{label}</span>
      
      {/* Pulsing indicator for active states */}
      {['listening', 'processing', 'speaking'].includes(state) && (
        <span className="relative flex h-2 w-2">
          <span className={cn(
            'animate-ping absolute inline-flex h-full w-full rounded-full opacity-75',
            colorClass
          )} />
          <span className={cn(
            'relative inline-flex rounded-full h-2 w-2',
            colorClass
          )} />
        </span>
      )}
    </div>
  )
}

