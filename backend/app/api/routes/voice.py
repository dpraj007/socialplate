"""
Voice API Routes - WebSocket and REST endpoints for voice interactions.

This module provides:
- WebSocket endpoint for real-time voice sessions
- REST endpoints for session management
- Voice health check endpoint
"""
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
import asyncio
import uuid
import logging
import json

from ...core.database import get_db
from ...agents.voice_agent import VoiceAgent, VoiceSessionState
from ...agents.action_agent import ActionAgent
from ...services.qwen_client import get_qwen_client, QwenSpeaker
from ...services.audio_processing import base64_to_wav, wav_to_base64
from ...services.streaming import get_streaming_service

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
# Session Management
# ============================================================================

class VoiceSessionStore:
    """
    In-memory store for active voice sessions.
    
    For production, this should use Redis or similar for persistence.
    """
    
    def __init__(self):
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._user_sessions: Dict[int, str] = {}  # user_id -> session_id
        self._session_timeout = timedelta(minutes=5)
    
    def create_session(self, user_id: int) -> str:
        """Create a new voice session."""
        # Close existing session for user if any
        if user_id in self._user_sessions:
            old_session_id = self._user_sessions[user_id]
            self.close_session(old_session_id)
        
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = {
            "session_id": session_id,
            "user_id": user_id,
            "state": VoiceSessionState.IDLE.value,
            "created_at": datetime.utcnow(),
            "last_activity": datetime.utcnow(),
            "voice_agent": None,
            "action_agent": None,
            "websocket": None,
        }
        self._user_sessions[user_id] = session_id
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get a session by ID."""
        session = self._sessions.get(session_id)
        if session:
            # Check timeout
            if datetime.utcnow() - session["last_activity"] > self._session_timeout:
                self.close_session(session_id)
                return None
        return session
    
    def update_session(self, session_id: str, updates: Dict[str, Any]):
        """Update session data."""
        if session_id in self._sessions:
            self._sessions[session_id].update(updates)
            self._sessions[session_id]["last_activity"] = datetime.utcnow()
    
    def close_session(self, session_id: str):
        """Close and remove a session."""
        session = self._sessions.pop(session_id, None)
        if session:
            user_id = session.get("user_id")
            if user_id and self._user_sessions.get(user_id) == session_id:
                del self._user_sessions[user_id]
    
    def get_user_session(self, user_id: int) -> Optional[str]:
        """Get active session ID for a user."""
        return self._user_sessions.get(user_id)
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all active sessions."""
        return [
            {
                "session_id": s["session_id"],
                "user_id": s["user_id"],
                "state": s["state"],
                "created_at": s["created_at"].isoformat(),
                "last_activity": s["last_activity"].isoformat(),
            }
            for s in self._sessions.values()
        ]
    
    def cleanup_stale_sessions(self):
        """Remove timed-out sessions."""
        now = datetime.utcnow()
        stale = [
            sid for sid, s in self._sessions.items()
            if now - s["last_activity"] > self._session_timeout
        ]
        for sid in stale:
            self.close_session(sid)


# Global session store
session_store = VoiceSessionStore()


# ============================================================================
# Pydantic Models
# ============================================================================

class VoiceSessionResponse(BaseModel):
    """Response for voice session operations."""
    session_id: str
    user_id: int
    state: str
    created_at: str


class VoiceMessageRequest(BaseModel):
    """Request for text-based voice interaction."""
    text: str
    include_audio: bool = True


class VoiceAudioRequest(BaseModel):
    """Request with audio data."""
    audio_base64: str
    text_hint: Optional[str] = None


class ConfirmationRequest(BaseModel):
    """Request to confirm/deny an action."""
    confirmed: bool


class VoiceCapabilities(BaseModel):
    """Voice system capabilities."""
    actions: List[str]
    speakers: List[str]
    supported_audio_format: str


# ============================================================================
# REST Endpoints
# ============================================================================

@router.get("/health")
async def voice_health():
    """Check voice service health."""
    qwen_client = get_qwen_client()
    return {
        "status": "healthy",
        "qwen_configured": qwen_client.is_configured,
        "active_sessions": len(session_store._sessions),
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/capabilities", response_model=VoiceCapabilities)
async def get_capabilities():
    """Get voice system capabilities."""
    return VoiceCapabilities(
        actions=[
            "make_booking",
            "cancel_booking",
            "get_recommendations",
            "find_friends",
            "send_invite",
            "check_bookings",
            "get_directions",
        ],
        speakers=[QwenSpeaker.ETHAN.value, QwenSpeaker.LILY.value],
        supported_audio_format="wav",
    )


@router.post("/session/{user_id}/start", response_model=VoiceSessionResponse)
async def start_session(user_id: int, db: AsyncSession = Depends(get_db)):
    """Start a new voice session for a user."""
    session_id = session_store.create_session(user_id)
    
    # Initialize agents
    voice_agent = VoiceAgent(db, session_id, user_id)
    action_agent = ActionAgent(db)
    
    session_store.update_session(session_id, {
        "voice_agent": voice_agent,
        "action_agent": action_agent,
    })
    
    # Publish session started event
    streaming = get_streaming_service()
    await streaming.publish_event(
        event_type="voice_session_started",
        channel="voice_interactions",
        payload={
            "session_id": session_id,
            "user_id": user_id,
        },
        simulation_time=datetime.utcnow(),
        user_id=user_id,
    )
    
    return VoiceSessionResponse(
        session_id=session_id,
        user_id=user_id,
        state=VoiceSessionState.IDLE.value,
        created_at=datetime.utcnow().isoformat(),
    )


@router.get("/session/{session_id}")
async def get_session_info(session_id: str):
    """Get information about a voice session."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    voice_agent = session.get("voice_agent")
    
    return {
        "session_id": session_id,
        "user_id": session["user_id"],
        "state": session["state"],
        "created_at": session["created_at"].isoformat(),
        "last_activity": session["last_activity"].isoformat(),
        "conversation_turns": len(voice_agent.get_conversation_history()) if voice_agent else 0,
    }


@router.delete("/session/{session_id}")
async def end_session(session_id: str):
    """End a voice session."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    user_id = session["user_id"]
    session_store.close_session(session_id)
    
    # Publish session ended event
    streaming = get_streaming_service()
    await streaming.publish_event(
        event_type="voice_session_ended",
        channel="voice_interactions",
        payload={
            "session_id": session_id,
            "user_id": user_id,
        },
        simulation_time=datetime.utcnow(),
        user_id=user_id,
    )
    
    return {"success": True, "session_id": session_id}


@router.post("/session/{session_id}/message")
async def send_text_message(
    session_id: str,
    request: VoiceMessageRequest,
    db: AsyncSession = Depends(get_db)
):
    """Send a text message to the voice agent."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    voice_agent: VoiceAgent = session.get("voice_agent")
    action_agent: ActionAgent = session.get("action_agent")
    
    if not voice_agent:
        raise HTTPException(status_code=500, detail="Voice agent not initialized")
    
    # Process text input
    result = await voice_agent.process_text_input(request.text)
    
    # If action needed and confirmed, execute it
    intent = result.get("intent", {})
    if intent and intent.get("requires_confirmation"):
        session_store.update_session(session_id, {"state": VoiceSessionState.AWAITING_CONFIRMATION.value})
    elif intent and action_agent:
        # Execute action directly
        action_result = await action_agent.execute(
            session_id=session_id,
            user_id=session["user_id"],
            intent=intent.get("intent", ""),
            entities={e["type"]: e["value"] for e in intent.get("entities", [])},
            confirmed=not intent.get("requires_confirmation", False),
        )
        result["action_result"] = action_result
    
    session_store.update_session(session_id, {
        "state": voice_agent.state["current_state"],
    })
    
    return result


@router.post("/session/{session_id}/audio")
async def send_audio(
    session_id: str,
    request: VoiceAudioRequest,
    db: AsyncSession = Depends(get_db)
):
    """Send audio to the voice agent."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    voice_agent: VoiceAgent = session.get("voice_agent")
    if not voice_agent:
        raise HTTPException(status_code=500, detail="Voice agent not initialized")
    
    # Decode audio
    try:
        audio_bytes = base64_to_wav(request.audio_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid audio data: {e}")
    
    # Process audio
    result = await voice_agent.process_audio_input(
        audio_bytes=audio_bytes,
        text_hint=request.text_hint,
    )
    
    session_store.update_session(session_id, {
        "state": voice_agent.state["current_state"],
    })
    
    return result


@router.post("/session/{session_id}/confirm")
async def confirm_action(
    session_id: str,
    request: ConfirmationRequest,
    db: AsyncSession = Depends(get_db)
):
    """Confirm or deny a pending action."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    voice_agent: VoiceAgent = session.get("voice_agent")
    action_agent: ActionAgent = session.get("action_agent")
    
    if not voice_agent or not action_agent:
        raise HTTPException(status_code=500, detail="Agents not initialized")
    
    # Handle confirmation
    confirmation_result = await voice_agent.handle_confirmation(request.confirmed)
    
    # If confirmed, execute the action
    if confirmation_result.get("execute") and action_agent:
        pending = voice_agent.get_pending_action()
        if pending:
            action_result = await action_agent.execute(
                session_id=session_id,
                user_id=session["user_id"],
                intent=pending["action"],
                entities=pending["details"],
                confirmed=True,
            )
            
            # Generate spoken response for action result
            response = await voice_agent.generate_response(
                action_result.get("response_text", "Done!")
            )
            
            voice_agent.clear_pending_action()
            
            return {
                **confirmation_result,
                "action_result": action_result,
                "response": response,
            }
    
    session_store.update_session(session_id, {
        "state": voice_agent.state["current_state"],
    })
    
    return confirmation_result


@router.post("/session/{session_id}/interrupt")
async def interrupt_session(session_id: str):
    """Interrupt current voice activity."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    voice_agent: VoiceAgent = session.get("voice_agent")
    if voice_agent:
        voice_agent.reset()
    
    session_store.update_session(session_id, {
        "state": VoiceSessionState.IDLE.value,
    })
    
    return {"success": True, "state": VoiceSessionState.IDLE.value}


# ============================================================================
# WebSocket Endpoint
# ============================================================================

@router.websocket("/connect")
async def voice_websocket(
    websocket: WebSocket,
    user_id: int,
):
    """
    WebSocket endpoint for real-time voice interaction.
    
    Message types (client -> server):
    - start_session: Initialize voice session
    - start_listening: Begin audio capture
    - audio_chunk: Send audio data chunk
    - stop_listening: End audio capture
    - text_message: Send text input
    - confirm_action: Confirm/deny pending action
    - interrupt: Stop current activity
    - end_session: Close session
    
    Message types (server -> client):
    - connected: Session established
    - session_started: Voice session ready
    - status: State change notification
    - audio_chunk: Response audio chunk
    - transcript: Transcript update
    - action_confirmation: Confirm before action
    - action_result: Action execution result
    - error: Error notification
    - session_ended: Session closed
    """
    await websocket.accept()
    
    session_id = None
    voice_agent = None
    action_agent = None
    
    # Import database engine for direct session creation
    from ...core.database import AsyncSessionLocal
    
    try:
        # Send connected message
        await websocket.send_json({
            "type": "connected",
            "message": "WebSocket connected",
            "user_id": user_id,
        })
        
        # Create database session directly for WebSocket lifetime
        async with AsyncSessionLocal() as db:
            while True:
                # Receive message
                data = await websocket.receive_json()
                message_type = data.get("type")
                
                if message_type == "start_session":
                    # Create session
                    session_id = session_store.create_session(user_id)
                    voice_agent = VoiceAgent(db, session_id, user_id)
                    action_agent = ActionAgent(db)
                    
                    session_store.update_session(session_id, {
                        "voice_agent": voice_agent,
                        "action_agent": action_agent,
                        "websocket": websocket,
                    })
                    
                    # Set speaker if specified
                    if data.get("speaker"):
                        voice_agent.set_speaker(data["speaker"])
                    
                    await websocket.send_json({
                        "type": "session_started",
                        "session_id": session_id,
                        "state": VoiceSessionState.IDLE.value,
                    })
                
                elif message_type == "start_listening":
                    if voice_agent:
                        await websocket.send_json({
                            "type": "status",
                            "state": VoiceSessionState.LISTENING.value,
                        })
                
                elif message_type == "audio_chunk":
                    if voice_agent:
                        # Decode and process audio
                        audio_base64 = data.get("audio_base64")
                        text_hint = data.get("text_hint")
                        
                        if audio_base64:
                            audio_bytes = base64_to_wav(audio_base64)
                            result = await voice_agent.process_audio_input(
                                audio_bytes=audio_bytes,
                                text_hint=text_hint,
                            )
                            
                            # Send response
                            if result.get("success"):
                                if result.get("audio_base64"):
                                    await websocket.send_json({
                                        "type": "audio_chunk",
                                        "audio_base64": result["audio_base64"],
                                    })
                                
                                if result.get("text_response"):
                                    await websocket.send_json({
                                        "type": "transcript",
                                        "role": "assistant",
                                        "text": result["text_response"],
                                    })
                                
                                # Check if action needs confirmation
                                intent = result.get("intent", {})
                                if intent and intent.get("requires_confirmation"):
                                    await websocket.send_json({
                                        "type": "action_confirmation",
                                        "action": intent.get("intent"),
                                        "entities": intent.get("entities", []),
                                    })
                            else:
                                await websocket.send_json({
                                    "type": "error",
                                    "message": result.get("error", "Processing failed"),
                                })
                
                elif message_type == "stop_listening":
                    if voice_agent:
                        await websocket.send_json({
                            "type": "status",
                            "state": VoiceSessionState.PROCESSING.value,
                        })
                
                elif message_type == "text_message":
                    if voice_agent:
                        text = data.get("text", "")
                        result = await voice_agent.process_text_input(text)
                        
                        # Send transcript
                        await websocket.send_json({
                            "type": "transcript",
                            "role": "user",
                            "text": text,
                        })
                        
                        if result.get("success"):
                            if result.get("audio_base64"):
                                await websocket.send_json({
                                    "type": "audio_chunk",
                                    "audio_base64": result["audio_base64"],
                                })
                            
                            if result.get("text_response"):
                                await websocket.send_json({
                                    "type": "transcript",
                                    "role": "assistant",
                                    "text": result["text_response"],
                                })
                            
                            # Check if action execution needed
                            intent = result.get("intent", {})
                            if intent and not intent.get("requires_confirmation") and action_agent:
                                action_result = await action_agent.execute(
                                    session_id=session_id,
                                    user_id=user_id,
                                    intent=intent.get("intent", ""),
                                    entities={e["type"]: e["value"] for e in intent.get("entities", [])},
                                    confirmed=True,
                                )
                                
                                await websocket.send_json({
                                    "type": "action_result",
                                    "success": action_result.get("success"),
                                    "result": action_result.get("result"),
                                    "response_text": action_result.get("response_text"),
                                })
                            elif intent and intent.get("requires_confirmation"):
                                await websocket.send_json({
                                    "type": "action_confirmation",
                                    "action": intent.get("intent"),
                                    "entities": intent.get("entities", []),
                                })
                
                elif message_type == "confirm_action":
                    if voice_agent and action_agent:
                        confirmed = data.get("confirmed", False)
                        result = await voice_agent.handle_confirmation(confirmed)
                        
                        if result.get("execute"):
                            pending = voice_agent.get_pending_action()
                            if pending:
                                action_result = await action_agent.execute(
                                    session_id=session_id,
                                    user_id=user_id,
                                    intent=pending["action"],
                                    entities=pending["details"],
                                    confirmed=True,
                                )
                                
                                await websocket.send_json({
                                    "type": "action_result",
                                    "success": action_result.get("success"),
                                    "result": action_result.get("result"),
                                    "response_text": action_result.get("response_text"),
                                })
                                
                                voice_agent.clear_pending_action()
                        else:
                            await websocket.send_json({
                                "type": "action_cancelled",
                                "message": "Action cancelled",
                            })
                
                elif message_type == "interrupt":
                    if voice_agent:
                        voice_agent.reset()
                        await websocket.send_json({
                            "type": "status",
                            "state": VoiceSessionState.IDLE.value,
                            "interrupted": True,
                        })
                
                elif message_type == "end_session":
                    break
                
                else:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"Unknown message type: {message_type}",
                    })
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for user {user_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
            })
        except:
            pass
    finally:
        # Clean up session
        if session_id:
            session_store.close_session(session_id)
            
            # Publish session ended event
            streaming = get_streaming_service()
            await streaming.publish_event(
                event_type="voice_session_ended",
                channel="voice_interactions",
                payload={
                    "session_id": session_id,
                    "user_id": user_id,
                    "reason": "websocket_closed",
                },
                simulation_time=datetime.utcnow(),
                user_id=user_id,
            )
        
        try:
            await websocket.send_json({
                "type": "session_ended",
                "session_id": session_id,
            })
        except:
            pass

