// Audio Playback Utilities for Voice Agent

export interface AudioPlaybackOptions {
  onPlaybackStart?: () => void
  onPlaybackEnd?: () => void
  onError?: (error: Error) => void
}

export class AudioPlayback {
  private audioContext: AudioContext | null = null
  private currentSource: AudioBufferSourceNode | null = null
  private audioQueue: string[] = []
  private isPlaying = false
  private options: AudioPlaybackOptions
  
  constructor(options: AudioPlaybackOptions = {}) {
    this.options = options
  }
  
  async play(audioBase64: string): Promise<void> {
    this.audioQueue.push(audioBase64)
    
    if (!this.isPlaying) {
      await this.processQueue()
    }
  }
  
  stop(): void {
    if (this.currentSource) {
      try {
        this.currentSource.stop()
      } catch (e) {
        // Ignore if already stopped
      }
      this.currentSource = null
    }
    
    this.audioQueue = []
    this.isPlaying = false
    this.options.onPlaybackEnd?.()
  }
  
  async playWavBase64(base64Audio: string): Promise<void> {
    try {
      // Initialize audio context if needed
      if (!this.audioContext) {
        this.audioContext = new AudioContext()
      }
      
      // Resume audio context if suspended (browser autoplay policy)
      if (this.audioContext.state === 'suspended') {
        await this.audioContext.resume()
      }
      
      // Decode base64 to array buffer
      const binaryString = atob(base64Audio)
      const bytes = new Uint8Array(binaryString.length)
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i)
      }
      
      // Decode audio data
      const audioBuffer = await this.audioContext.decodeAudioData(bytes.buffer)
      
      // Create and play source
      this.currentSource = this.audioContext.createBufferSource()
      this.currentSource.buffer = audioBuffer
      this.currentSource.connect(this.audioContext.destination)
      
      this.currentSource.onended = () => {
        this.currentSource = null
        this.isPlaying = false
        this.options.onPlaybackEnd?.()
      }
      
      this.isPlaying = true
      this.options.onPlaybackStart?.()
      this.currentSource.start(0)
      
    } catch (error) {
      console.error('Audio playback error:', error)
      this.isPlaying = false
      this.options.onError?.(error instanceof Error ? error : new Error('Playback failed'))
    }
  }
  
  private async processQueue(): Promise<void> {
    if (this.audioQueue.length === 0) {
      this.isPlaying = false
      return
    }
    
    this.isPlaying = true
    this.options.onPlaybackStart?.()
    
    while (this.audioQueue.length > 0) {
      const audioBase64 = this.audioQueue.shift()
      if (audioBase64) {
        await this.playAudioChunk(audioBase64)
      }
    }
    
    this.isPlaying = false
    this.options.onPlaybackEnd?.()
  }
  
  private async playAudioChunk(audioBase64: string): Promise<void> {
    return new Promise(async (resolve, reject) => {
      try {
        // Initialize audio context if needed
        if (!this.audioContext) {
          this.audioContext = new AudioContext()
        }
        
        // Resume audio context if suspended
        if (this.audioContext.state === 'suspended') {
          await this.audioContext.resume()
        }
        
        // Decode base64 to array buffer
        const binaryString = atob(audioBase64)
        const bytes = new Uint8Array(binaryString.length)
        for (let i = 0; i < binaryString.length; i++) {
          bytes[i] = binaryString.charCodeAt(i)
        }
        
        // Decode audio data
        const audioBuffer = await this.audioContext.decodeAudioData(bytes.buffer.slice(0))
        
        // Create and play source
        this.currentSource = this.audioContext.createBufferSource()
        this.currentSource.buffer = audioBuffer
        this.currentSource.connect(this.audioContext.destination)
        
        this.currentSource.onended = () => {
          this.currentSource = null
          resolve()
        }
        
        this.currentSource.start(0)
        
      } catch (error) {
        console.error('Audio chunk playback error:', error)
        this.options.onError?.(error instanceof Error ? error : new Error('Chunk playback failed'))
        resolve() // Continue with next chunk even on error
      }
    })
  }
  
  get playing(): boolean {
    return this.isPlaying
  }
  
  get queueLength(): number {
    return this.audioQueue.length
  }
  
  dispose(): void {
    this.stop()
    if (this.audioContext && this.audioContext.state !== 'closed') {
      this.audioContext.close()
      this.audioContext = null
    }
  }
}

export function createAudioPlayback(options?: AudioPlaybackOptions): AudioPlayback {
  return new AudioPlayback(options)
}

