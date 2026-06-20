"""
Voice Agent - Speech-based interaction interface.

This agent handles voice interactions using Qwen-Omni3 for speech processing.
It coordinates with the Action Agent for executing platform operations.
"""
from typing import TypedDict, List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
import logging
import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from ..services.qwen_client import get_qwen_client, QwenSpeaker, QwenAPIError
from ..services.intent_classifier import get_intent_classifier, ClassificationResult
from ..services.audio_processing import AudioBuffer, detect_voice_activity
from ..services.streaming import get_streaming_service

logger = logging.getLogger(__name__)


class VoiceSessionState(str, Enum):
    """Voice session state."""
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    ERROR = "error"


class ConversationTurn(TypedDict):
    """A single turn in the conversation."""
    role: str  # "user" or "assistant"
    content: str
    timestamp: str
    audio_duration: Optional[float]


class VoiceAgentState(TypedDict):
    """State for the voice agent."""
    session_id: str
    user_id: int
    current_state: str
    audio_buffer: Optional[bytes]
    conversation_turns: List[ConversationTurn]
    extracted_intent: Optional[Dict[str, Any]]
    pending_action: Optional[Dict[str, Any]]
    pending_confirmation: Optional[Dict[str, Any]]
    response_audio: Optional[bytes]
    response_text: Optional[str]
    errors: List[str]
    created_at: str
    last_activity: str


# SocialPlate's personality and system prompt
SOCIALPLATE_SYSTEM_PROMPT = """You are the SocialPlate assistant, a friendly and enthusiastic AI assistant for the SocialPlate dining platform. You help users discover restaurants, make bookings, and connect with friends who share similar dining interests.

Your personality:
- Warm, friendly, and conversational
- Enthusiastic about food and social dining experiences
- Helpful but concise - keep responses brief for voice interaction
- Use natural, spoken language (contractions, casual tone)

Your capabilities:
- Recommend restaurants based on user preferences, cuisine, price, and location
- Make table reservations at restaurants
- Find friends who are interested in the same venues
- Send dining invitations to friends
- Check and manage existing bookings
- Get directions to venues

Guidelines:
- Keep responses under 2-3 sentences when possible
- Ask clarifying questions if you need more information
- Always confirm before making bookings or sending invites
- Be enthusiastic but not overwhelming
- If you're unsure, ask the user to clarify

When a user wants to take an action:
1. Extract the relevant details (venue, time, party size, etc.)
2. Ask for confirmation before executing
3. Provide a brief confirmation after completion"""


class VoiceAgent:
    """
    Voice Agent for speech-based interactions.
    
    This agent handles:
    - Audio input processing via Qwen-Omni
    - Intent extraction and classification
    - Response generation with voice output
    - Coordination with Action Agent for platform operations
    """
    
    def __init__(self, db: AsyncSession, session_id: str, user_id: int):
        """
        Initialize the voice agent.
        
        Args:
            db: Database session
            session_id: Unique session identifier
            user_id: User ID for the session
        """
        self.db = db
        self.session_id = session_id
        self.user_id = user_id
        
        self.qwen_client = get_qwen_client()
        self.intent_classifier = get_intent_classifier()
        self.streaming = get_streaming_service()
        
        self.state: VoiceAgentState = {
            "session_id": session_id,
            "user_id": user_id,
            "current_state": VoiceSessionState.IDLE.value,
            "audio_buffer": None,
            "conversation_turns": [],
            "extracted_intent": None,
            "pending_action": None,
            "pending_confirmation": None,
            "response_audio": None,
            "response_text": None,
            "errors": [],
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat(),
        }
        
        self._speaker = QwenSpeaker.LILY.value
    
    def set_speaker(self, speaker: str):
        """Set the voice speaker (Ethan or Lily)."""
        self._speaker = speaker
    
    async def process_audio_input(
        self,
        audio_bytes: bytes,
        text_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process incoming audio from the user.
        
        Args:
            audio_bytes: Audio input in WAV format
            text_hint: Optional text hint for context
            
        Returns:
            Response with audio output and metadata
        """
        self._update_state(VoiceSessionState.PROCESSING)
        self.state["audio_buffer"] = audio_bytes
        
        try:
            # Check for voice activity
            if not detect_voice_activity(audio_bytes):
                logger.debug("No voice activity detected")
                return {
                    "success": True,
                    "has_speech": False,
                    "message": "No speech detected",
                }
            
            # Build conversation context
            conversation_history = self._build_conversation_history()
            
            # Add system context
            prompt = self._build_prompt(text_hint)
            
            # Send to Qwen-Omni
            response = await self.qwen_client.speech_to_speech(
                prompt=prompt,
                audio_bytes=audio_bytes,
                speaker=self._speaker,
                conversation_history=conversation_history,
            )
            
            # Extract text response for intent classification
            text_response = response.text_response or ""
            
            # Store conversation turn
            self._add_conversation_turn("user", text_hint or "[audio input]")
            self._add_conversation_turn("assistant", text_response)
            
            # Classify intent from the interaction
            if text_hint:
                classification = self.intent_classifier.classify(text_hint)
                self.state["extracted_intent"] = {
                    "intent": classification.intent,
                    "category": classification.category.value,
                    "confidence": classification.confidence,
                    "entities": [
                        {"type": e.type, "value": e.value, "raw": e.raw_text}
                        for e in classification.entities
                    ],
                    "requires_confirmation": classification.requires_confirmation,
                }
            
            self.state["response_audio"] = response.audio_bytes
            self.state["response_text"] = text_response
            self._update_state(VoiceSessionState.SPEAKING)
            
            # Publish event
            await self._publish_event("voice_response_generated", {
                "has_audio": True,
                "text_length": len(text_response),
            })
            
            return {
                "success": True,
                "has_speech": True,
                "audio_base64": response.audio_base64,
                "text_response": text_response,
                "intent": self.state.get("extracted_intent"),
                "session_state": self.state["current_state"],
            }
            
        except QwenAPIError as e:
            logger.error(f"Qwen API error: {e}")
            self.state["errors"].append(str(e))
            self._update_state(VoiceSessionState.ERROR)
            return {
                "success": False,
                "error": str(e),
                "session_state": self.state["current_state"],
            }
        except Exception as e:
            logger.error(f"Voice processing error: {e}")
            self.state["errors"].append(str(e))
            self._update_state(VoiceSessionState.ERROR)
            return {
                "success": False,
                "error": "Voice processing failed",
                "session_state": self.state["current_state"],
            }
    
    async def process_text_input(self, text: str) -> Dict[str, Any]:
        """
        Process text input (for testing or fallback).
        
        Args:
            text: Text input from user
            
        Returns:
            Response with audio output and metadata
        """
        self._update_state(VoiceSessionState.PROCESSING)
        
        try:
            # Classify intent
            classification = self.intent_classifier.classify(text)
            self.state["extracted_intent"] = {
                "intent": classification.intent,
                "category": classification.category.value,
                "confidence": classification.confidence,
                "entities": [
                    {"type": e.type, "value": e.value, "raw": e.raw_text}
                    for e in classification.entities
                ],
                "requires_confirmation": classification.requires_confirmation,
            }
            
            # Build prompt for response
            prompt = self._build_response_prompt(text, classification)
            
            # Generate audio response
            response = await self.qwen_client.speech_to_speech(
                prompt=prompt,
                speaker=self._speaker,
            )
            
            # Store conversation
            self._add_conversation_turn("user", text)
            text_response = response.text_response or prompt
            self._add_conversation_turn("assistant", text_response)
            
            self.state["response_audio"] = response.audio_bytes
            self.state["response_text"] = text_response
            self._update_state(VoiceSessionState.SPEAKING)
            
            return {
                "success": True,
                "audio_base64": response.audio_base64,
                "text_response": text_response,
                "intent": self.state.get("extracted_intent"),
                "session_state": self.state["current_state"],
            }
            
        except Exception as e:
            logger.error(f"Text processing error: {e}")
            self._update_state(VoiceSessionState.ERROR)
            return {
                "success": False,
                "error": str(e),
                "session_state": self.state["current_state"],
            }
    
    async def generate_response(
        self,
        text: str,
        include_audio: bool = True
    ) -> Dict[str, Any]:
        """
        Generate a spoken response for given text.
        
        Args:
            text: Text to convert to speech
            include_audio: Whether to include audio in response
            
        Returns:
            Response with optional audio
        """
        self._update_state(VoiceSessionState.SPEAKING)
        
        try:
            if include_audio:
                audio_bytes = await self.qwen_client.generate_voice_response(
                    text=text,
                    speaker=self._speaker,
                )
                audio_base64 = self.qwen_client.encode_audio(audio_bytes)
            else:
                audio_bytes = None
                audio_base64 = None
            
            self._add_conversation_turn("assistant", text)
            self._update_state(VoiceSessionState.IDLE)
            
            return {
                "success": True,
                "text": text,
                "audio_base64": audio_base64,
            }
            
        except Exception as e:
            logger.error(f"Response generation error: {e}")
            return {
                "success": False,
                "error": str(e),
                "text": text,
            }
    
    async def request_confirmation(
        self,
        action: str,
        details: Dict[str, Any],
        prompt: str
    ) -> Dict[str, Any]:
        """
        Request user confirmation before executing an action.
        
        Args:
            action: Action type (e.g., "make_booking")
            details: Action details
            prompt: Confirmation prompt to speak
            
        Returns:
            Response requesting confirmation
        """
        self.state["pending_confirmation"] = {
            "action": action,
            "details": details,
            "prompt": prompt,
            "requested_at": datetime.utcnow().isoformat(),
        }
        self._update_state(VoiceSessionState.AWAITING_CONFIRMATION)
        
        # Generate spoken confirmation request
        return await self.generate_response(prompt)
    
    async def handle_confirmation(self, confirmed: bool) -> Dict[str, Any]:
        """
        Handle user confirmation response.
        
        Args:
            confirmed: Whether user confirmed the action
            
        Returns:
            Result of handling confirmation
        """
        pending = self.state.get("pending_confirmation")
        if not pending:
            return {
                "success": False,
                "error": "No pending confirmation",
            }
        
        self.state["pending_confirmation"] = None
        
        if confirmed:
            # Execute the pending action
            self.state["pending_action"] = pending
            return {
                "success": True,
                "confirmed": True,
                "action": pending["action"],
                "details": pending["details"],
                "execute": True,
            }
        else:
            # Cancel the action
            response = await self.generate_response(
                "No problem, I won't do that. Is there anything else I can help you with?"
            )
            return {
                "success": True,
                "confirmed": False,
                "cancelled": True,
                **response,
            }
    
    def get_pending_action(self) -> Optional[Dict[str, Any]]:
        """Get the pending action to execute."""
        return self.state.get("pending_action")
    
    def clear_pending_action(self):
        """Clear the pending action after execution."""
        self.state["pending_action"] = None
        self._update_state(VoiceSessionState.IDLE)
    
    def get_state(self) -> VoiceAgentState:
        """Get current agent state."""
        return self.state
    
    def get_conversation_history(self) -> List[ConversationTurn]:
        """Get conversation history."""
        return self.state["conversation_turns"]
    
    def reset(self):
        """Reset the agent state for a new conversation."""
        self.state["conversation_turns"] = []
        self.state["extracted_intent"] = None
        self.state["pending_action"] = None
        self.state["pending_confirmation"] = None
        self.state["response_audio"] = None
        self.state["response_text"] = None
        self.state["errors"] = []
        self._update_state(VoiceSessionState.IDLE)
    
    def _update_state(self, state: VoiceSessionState):
        """Update current state and last activity time."""
        self.state["current_state"] = state.value
        self.state["last_activity"] = datetime.utcnow().isoformat()
    
    def _add_conversation_turn(self, role: str, content: str):
        """Add a conversation turn."""
        self.state["conversation_turns"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "audio_duration": None,
        })
    
    def _build_conversation_history(self) -> List[Dict[str, Any]]:
        """Build conversation history for Qwen API."""
        history = [
            {
                "role": "system",
                "content": [{"type": "text", "text": SOCIALPLATE_SYSTEM_PROMPT}]
            }
        ]
        
        for turn in self.state["conversation_turns"][-6:]:  # Last 6 turns
            history.append({
                "role": turn["role"],
                "content": [{"type": "text", "text": turn["content"]}]
            })
        
        return history
    
    def _build_prompt(self, text_hint: Optional[str] = None) -> str:
        """Build prompt for Qwen."""
        if text_hint:
            return f"The user said: '{text_hint}'. Please respond naturally and helpfully."
        return "Please listen to the user's audio and respond helpfully."
    
    def _build_response_prompt(
        self,
        user_input: str,
        classification: ClassificationResult
    ) -> str:
        """Build a response prompt based on classification."""
        intent = classification.intent
        category = classification.category.value
        
        # Get relevant entities
        entities = {e.type: e.value for e in classification.entities}
        
        # Build contextual prompt
        if category == "booking":
            if intent == "make_booking":
                venue = entities.get("venue_name", "a restaurant")
                party = entities.get("party_size", 2)
                return f"I'd love to help you book a table at {venue} for {party} people! When would you like to go?"
            elif intent == "cancel_booking":
                return "I can help you cancel your booking. Which reservation would you like to cancel?"
            elif intent == "check_booking":
                return "Let me check your bookings for you."
        
        elif category == "discovery":
            if intent == "get_recommendations":
                cuisine = entities.get("cuisine_type", "")
                if cuisine:
                    return f"Great choice! I know some amazing {cuisine} places. Let me find the best ones for you!"
                return "I'd love to recommend some great restaurants! What kind of food are you in the mood for?"
        
        elif category == "social":
            if intent == "find_friends":
                return "Let me see which of your friends are interested in going out!"
            elif intent == "send_invite":
                person = entities.get("person_name", "your friend")
                return f"Sure! I can send an invite to {person}. Where would you like to invite them?"
        
        elif category == "conversational":
            if intent == "greeting":
                return "Hey there! I'm your SocialPlate dining assistant. What sounds good today?"
            elif intent == "thanks":
                return "You're welcome! Enjoy your meal! Is there anything else I can help with?"
            elif intent == "help":
                return "I can help you find restaurants, make reservations, and invite friends to join you. What would you like to do?"
        
        # Default response
        return "I'm here to help with your dining plans. What would you like to do?"
    
    async def _publish_event(self, event_type: str, payload: Dict[str, Any]):
        """Publish a voice agent event."""
        await self.streaming.publish_event(
            event_type=event_type,
            channel="voice_interactions",
            payload={
                "session_id": self.session_id,
                "user_id": self.user_id,
                **payload,
            },
            simulation_time=datetime.utcnow(),
            user_id=self.user_id,
        )

