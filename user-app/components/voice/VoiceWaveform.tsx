'use client'

import { useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'

interface VoiceWaveformProps {
  isActive: boolean
  audioLevel: number
  mode: 'listening' | 'speaking'
  className?: string
}

export function VoiceWaveform({ 
  isActive, 
  audioLevel, 
  mode,
  className 
}: VoiceWaveformProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const animationRef = useRef<number>()
  const barsRef = useRef<number[]>([])
  
  // Initialize bars
  useEffect(() => {
    barsRef.current = Array(40).fill(0)
  }, [])
  
  // Animate waveform
  useEffect(() => {
    if (!canvasRef.current || !isActive) return
    
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    
    const animate = () => {
      const width = canvas.width
      const height = canvas.height
      const barCount = barsRef.current.length
      const barWidth = width / barCount - 2
      const maxBarHeight = height * 0.8
      
      // Clear canvas
      ctx.clearRect(0, 0, width, height)
      
      // Update bar heights based on audio level
      barsRef.current = barsRef.current.map((bar, i) => {
        const targetHeight = isActive 
          ? (audioLevel * maxBarHeight * (0.3 + Math.random() * 0.7))
          : 2
        
        // Smooth transition
        return bar + (targetHeight - bar) * 0.3
      })
      
      // Draw bars
      const gradient = ctx.createLinearGradient(0, height, 0, 0)
      if (mode === 'listening') {
        gradient.addColorStop(0, '#22c55e')
        gradient.addColorStop(1, '#86efac')
      } else {
        gradient.addColorStop(0, '#a855f7')
        gradient.addColorStop(1, '#e879f9')
      }
      
      ctx.fillStyle = gradient
      
      barsRef.current.forEach((barHeight, i) => {
        const x = i * (barWidth + 2)
        const y = (height - barHeight) / 2
        
        // Draw bar with rounded corners
        ctx.beginPath()
        ctx.roundRect(x, y, barWidth, Math.max(barHeight, 2), 2)
        ctx.fill()
      })
      
      animationRef.current = requestAnimationFrame(animate)
    }
    
    animate()
    
    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current)
      }
    }
  }, [isActive, audioLevel, mode])
  
  return (
    <div className={cn('relative', className)}>
      <canvas
        ref={canvasRef}
        width={200}
        height={60}
        className="w-full h-full"
      />
      {!isActive && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-full h-0.5 bg-gray-300 rounded-full" />
        </div>
      )}
    </div>
  )
}

