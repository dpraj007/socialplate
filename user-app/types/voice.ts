// Voice Agent Types for SocialPlate

// Session state enum
export type VoiceState = 
  | 'idle' 
  | 'connecting' 
  | 'listening' 
  | 'processing' 
  | 'speaking' 
  | 'awaiting_confirmation'
  | 'error'

// WebSocket message types
export interface VoiceMessageBase {
  type: string
}

// Inbound messages (server -> client)
export interface ConnectedMessage extends VoiceMessageBase {
  type: 'connected'
  message: string
  user_id: number
}

export interface SessionStartedMessage extends VoiceMessageBase {
  type: 'session_started'
  session_id: string
  state: VoiceState
}

export interface StatusMessage extends VoiceMessageBase {
  type: 'status'
  state: VoiceState
  interrupted?: boolean
}

export interface AudioChunkMessage extends VoiceMessageBase {
  type: 'audio_chunk'
  audio_base64: string
}

export interface TranscriptMessage extends VoiceMessageBase {
  type: 'transcript'
  role: 'user' | 'assistant'
  text: string
}

export interface ActionConfirmationMessage extends VoiceMessageBase {
  type: 'action_confirmation'
  action: string
  entities: Array<{ type: string; value: any; raw?: string }>
}

export interface ActionResultMessage extends VoiceMessageBase {
  type: 'action_result'
  success: boolean
  result?: any
  response_text?: string
}

export interface ActionCancelledMessage extends VoiceMessageBase {
  type: 'action_cancelled'
  message: string
}

export interface ErrorMessage extends VoiceMessageBase {
  type: 'error'
  message: string
}

export interface SessionEndedMessage extends VoiceMessageBase {
  type: 'session_ended'
  session_id: string
}

export type InboundVoiceMessage = 
  | ConnectedMessage
  | SessionStartedMessage
  | StatusMessage
  | AudioChunkMessage
  | TranscriptMessage
  | ActionConfirmationMessage
  | ActionResultMessage
  | ActionCancelledMessage
  | ErrorMessage
  | SessionEndedMessage

// Outbound messages (client -> server)
export interface StartSessionMessage extends VoiceMessageBase {
  type: 'start_session'
  speaker?: 'Ethan' | 'Lily'
}

export interface StartListeningMessage extends VoiceMessageBase {
  type: 'start_listening'
}

export interface AudioChunkOutMessage extends VoiceMessageBase {
  type: 'audio_chunk'
  audio_base64: string
  text_hint?: string
}

export interface StopListeningMessage extends VoiceMessageBase {
  type: 'stop_listening'
}

export interface TextMessageOut extends VoiceMessageBase {
  type: 'text_message'
  text: string
}

export interface ConfirmActionMessage extends VoiceMessageBase {
  type: 'confirm_action'
  confirmed: boolean
}

export interface InterruptMessage extends VoiceMessageBase {
  type: 'interrupt'
}

export interface EndSessionMessage extends VoiceMessageBase {
  type: 'end_session'
}

export type OutboundVoiceMessage =
  | StartSessionMessage
  | StartListeningMessage
  | AudioChunkOutMessage
  | StopListeningMessage
  | TextMessageOut
  | ConfirmActionMessage
  | InterruptMessage
  | EndSessionMessage

// Action confirmation details
export interface ActionConfirmation {
  action: string
  details: Record<string, any>
  prompt: string
  entities?: Array<{ type: string; value: any }>
}

// Voice session info
export interface VoiceSession {
  id: string
  userId: number
  state: VoiceState
  createdAt: Date
  lastActivity?: Date
}

// Transcript entry
export interface TranscriptEntry {
  role: 'user' | 'assistant'
  text: string
  timestamp: Date
}

// Voice capabilities
export interface VoiceCapabilities {
  actions: string[]
  speakers: string[]
  supported_audio_format: string
}

// Voice settings
export interface VoiceSettings {
  enabled: boolean
  autoListen: boolean
  speaker: 'Ethan' | 'Lily'
  showTranscript: boolean
}

