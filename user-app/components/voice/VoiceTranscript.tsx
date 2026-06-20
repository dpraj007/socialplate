'use client'

import { useRef, useEffect } from 'react'
import { cn } from '@/lib/utils'
import type { TranscriptEntry } from '@/types/voice'
import { User, Sparkles } from 'lucide-react'

interface VoiceTranscriptProps {
  transcripts: TranscriptEntry[]
  className?: string
}

export function VoiceTranscript({ transcripts, className }: VoiceTranscriptProps) {
  const scrollRef = useRef<HTMLDivElement>(null)
  
  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [transcripts])
  
  if (transcripts.length === 0) {
    return (
      <div className={cn(
        'flex items-center justify-center text-gray-400 text-sm h-32',
        className
      )}>
        <div className="text-center">
          <Sparkles className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>Start talking to SocialPlate...</p>
        </div>
      </div>
    )
  }
  
  return (
    <div 
      ref={scrollRef}
      className={cn(
        'space-y-3 overflow-y-auto max-h-64 px-1',
        className
      )}
    >
      {transcripts.map((entry, index) => (
        <div
          key={index}
          className={cn(
            'flex gap-2',
            entry.role === 'user' ? 'justify-end' : 'justify-start'
          )}
        >
          {entry.role === 'assistant' && (
            <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
          )}
          
          <div className={cn(
            'max-w-[80%] rounded-2xl px-4 py-2 text-sm',
            entry.role === 'user'
              ? 'bg-violet-600 text-white rounded-br-none'
              : 'bg-gray-100 text-gray-800 rounded-bl-none'
          )}>
            <p>{entry.text}</p>
            <span className={cn(
              'text-xs mt-1 block',
              entry.role === 'user' ? 'text-violet-200' : 'text-gray-400'
            )}>
              {formatTime(entry.timestamp)}
            </span>
          </div>
          
          {entry.role === 'user' && (
            <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gray-200 flex items-center justify-center">
              <User className="w-4 h-4 text-gray-600" />
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

function formatTime(date: Date): string {
  return date.toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  })
}

