// WebSocket Client for Voice Communication

import type { 
  InboundVoiceMessage, 
  OutboundVoiceMessage,
  VoiceState 
} from '@/types/voice'

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000'

export interface WebSocketClientOptions {
  userId: number
  onMessage: (message: InboundVoiceMessage) => void
  onStateChange: (state: 'connecting' | 'connected' | 'disconnected' | 'error') => void
  onError: (error: Error) => void
  autoReconnect?: boolean
  maxReconnectAttempts?: number
}

export class VoiceWebSocketClient {
  private ws: WebSocket | null = null
  private options: WebSocketClientOptions
  private reconnectAttempts = 0
  private reconnectTimeout: NodeJS.Timeout | null = null
  private isClosing = false
  
  constructor(options: WebSocketClientOptions) {
    this.options = {
      autoReconnect: true,
      maxReconnectAttempts: 5,
      ...options,
    }
  }
  
  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      return
    }
    
    this.isClosing = false
    this.options.onStateChange('connecting')
    
    const url = `${WS_BASE_URL}/api/v1/voice/connect?user_id=${this.options.userId}`
    
    try {
      this.ws = new WebSocket(url)
      
      this.ws.onopen = () => {
        this.reconnectAttempts = 0
        this.options.onStateChange('connected')
      }
      
      this.ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data) as InboundVoiceMessage
          this.options.onMessage(message)
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error)
        }
      }
      
      this.ws.onerror = () => {
        // Don't report errors if we're intentionally closing
        if (!this.isClosing) {
          this.options.onStateChange('error')
          this.options.onError(new Error('WebSocket error'))
        }
      }
      
      this.ws.onclose = () => {
        // Don't trigger state changes if we're intentionally closing
        if (!this.isClosing) {
          this.options.onStateChange('disconnected')
          
          if (this.options.autoReconnect) {
            this.attemptReconnect()
          }
        }
      }
    } catch (error) {
      this.options.onStateChange('error')
      this.options.onError(error instanceof Error ? error : new Error('Failed to connect'))
    }
  }
  
  disconnect(): void {
    this.isClosing = true
    
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout)
      this.reconnectTimeout = null
    }
    
    if (this.ws) {
      const readyState = this.ws.readyState
      
      // Clear event handlers to prevent callbacks during intentional close
      this.ws.onopen = null
      this.ws.onmessage = null
      this.ws.onerror = null
      this.ws.onclose = null
      
      // Only send end_session and close if the WebSocket is actually connected
      if (readyState === WebSocket.OPEN) {
        this.send({ type: 'end_session' })
        this.ws.close()
      } else if (readyState === WebSocket.CONNECTING) {
        // For CONNECTING state, set up a one-time handler to close when it opens
        // This avoids the "WebSocket is closed before the connection is established" warning
        const ws = this.ws
        ws.onopen = () => {
          ws.close()
        }
        // If it errors, it will close automatically
      } else {
        // CLOSING or CLOSED - just close to be safe
        this.ws.close()
      }
      
      this.ws = null
    }
  }
  
  send(message: OutboundVoiceMessage): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message))
    } else {
      // Only warn for messages that aren't expected during cleanup/initialization
      if (message.type !== 'start_session' && message.type !== 'end_session') {
        console.warn('WebSocket not connected, cannot send message:', message.type)
        this.options.onError(new Error('WebSocket not connected, cannot send message'))
      }
    }
  }
  
  startSession(speaker?: 'Ethan' | 'Lily'): void {
    this.send({ type: 'start_session', speaker })
  }
  
  startListening(): void {
    this.send({ type: 'start_listening' })
  }
  
  stopListening(): void {
    this.send({ type: 'stop_listening' })
  }
  
  sendAudioChunk(audioBase64: string, textHint?: string): void {
    this.send({ 
      type: 'audio_chunk', 
      audio_base64: audioBase64,
      text_hint: textHint,
    })
  }
  
  sendTextMessage(text: string): void {
    this.send({ type: 'text_message', text })
  }
  
  confirmAction(confirmed: boolean): void {
    this.send({ type: 'confirm_action', confirmed })
  }
  
  interrupt(): void {
    this.send({ type: 'interrupt' })
  }
  
  endSession(): void {
    this.send({ type: 'end_session' })
  }
  
  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN
  }
  
  private attemptReconnect(): void {
    if (this.reconnectAttempts >= (this.options.maxReconnectAttempts ?? 5)) {
      this.options.onError(new Error('Max reconnection attempts reached'))
      return
    }
    
    this.reconnectAttempts++
    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts - 1), 30000)
    
    this.reconnectTimeout = setTimeout(() => {
      this.connect()
    }, delay)
  }
}

export function createVoiceWebSocket(options: WebSocketClientOptions): VoiceWebSocketClient {
  return new VoiceWebSocketClient(options)
}

