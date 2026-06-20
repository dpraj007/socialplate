// Audio Capture Utilities for Voice Agent

export interface AudioCaptureOptions {
  onAudioData: (base64Audio: string) => void
  onError: (error: Error) => void
  sampleRate?: number
  channelCount?: number
}

export class AudioCapture {
  private stream: MediaStream | null = null
  private mediaRecorder: MediaRecorder | null = null
  private audioContext: AudioContext | null = null
  private analyser: AnalyserNode | null = null
  private options: AudioCaptureOptions
  private isCapturing = false
  private chunks: Blob[] = []
  
  constructor(options: AudioCaptureOptions) {
    this.options = {
      sampleRate: 24000,
      channelCount: 1,
      ...options,
    }
  }
  
  async requestPermission(): Promise<boolean> {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          sampleRate: this.options.sampleRate,
          channelCount: this.options.channelCount,
        }
      })
      
      // Stop the test stream immediately
      stream.getTracks().forEach(track => track.stop())
      return true
    } catch (error) {
      console.error('Microphone permission denied:', error)
      return false
    }
  }
  
  async start(): Promise<void> {
    if (this.isCapturing) return
    
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          sampleRate: this.options.sampleRate,
          channelCount: this.options.channelCount,
        }
      })
      
      // Set up audio context for visualization
      this.audioContext = new AudioContext()
      const source = this.audioContext.createMediaStreamSource(this.stream)
      this.analyser = this.audioContext.createAnalyser()
      this.analyser.fftSize = 256
      source.connect(this.analyser)
      
      // Set up MediaRecorder
      const mimeType = this.getSupportedMimeType()
      this.mediaRecorder = new MediaRecorder(this.stream, { mimeType })
      this.chunks = []
      
      this.mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          this.chunks.push(event.data)
        }
      }
      
      this.mediaRecorder.onstop = async () => {
        if (this.chunks.length > 0) {
          const blob = new Blob(this.chunks, { type: mimeType })
          const base64 = await this.blobToBase64(blob)
          this.options.onAudioData(base64)
          this.chunks = []
        }
      }
      
      // Record in chunks (every 250ms)
      this.mediaRecorder.start()
      this.isCapturing = true
      
    } catch (error) {
      this.options.onError(error instanceof Error ? error : new Error('Failed to start audio capture'))
    }
  }
  
  stop(): void {
    if (!this.isCapturing) return
    
    this.isCapturing = false
    
    if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
      this.mediaRecorder.stop()
    }
    
    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop())
      this.stream = null
    }
    
    if (this.audioContext && this.audioContext.state !== 'closed') {
      this.audioContext.close()
      this.audioContext = null
    }
    
    this.analyser = null
    this.mediaRecorder = null
  }
  
  getAudioLevel(): number {
    if (!this.analyser) return 0
    
    const dataArray = new Uint8Array(this.analyser.frequencyBinCount)
    this.analyser.getByteFrequencyData(dataArray)
    
    // Calculate average amplitude
    const sum = dataArray.reduce((acc, val) => acc + val, 0)
    const average = sum / dataArray.length
    
    // Normalize to 0-1
    return Math.min(average / 128, 1)
  }
  
  get isActive(): boolean {
    return this.isCapturing
  }
  
  private getSupportedMimeType(): string {
    const mimeTypes = [
      'audio/webm;codecs=opus',
      'audio/webm',
      'audio/ogg;codecs=opus',
      'audio/mp4',
    ]
    
    for (const mimeType of mimeTypes) {
      if (MediaRecorder.isTypeSupported(mimeType)) {
        return mimeType
      }
    }
    
    return 'audio/webm'
  }
  
  private blobToBase64(blob: Blob): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onloadend = () => {
        const base64 = reader.result as string
        // Remove data URL prefix
        const base64Data = base64.split(',')[1]
        resolve(base64Data)
      }
      reader.onerror = reject
      reader.readAsDataURL(blob)
    })
  }
}

export function createAudioCapture(options: AudioCaptureOptions): AudioCapture {
  return new AudioCapture(options)
}

