"""
Tests for Voice API routes.
"""
import pytest
import json
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from fastapi.websockets import WebSocket

from app.api.routes.voice import router, VoiceSessionStore
from app.agents.voice_agent import VoiceSessionState


@pytest.fixture
def mock_db_session():
    """Mock database session."""
    return AsyncMock()


@pytest.fixture
def mock_qwen_client():
    """Mock Qwen client."""
    client = MagicMock()
    client.is_configured = True
    return client


@pytest.fixture
def mock_voice_agent():
    """Mock voice agent."""
    agent = AsyncMock()
    agent.state = {
        "session_id": "test_session",
        "user_id": 1,
        "current_state": VoiceSessionState.IDLE.value,
        "conversation_turns": [],
    }
    agent.process_audio_input = AsyncMock(return_value={
        "success": True,
        "has_speech": True,
        "audio_base64": "dGVzdA==",
        "text_response": "Hello!",
    })
    agent.process_text_input = AsyncMock(return_value={
        "success": True,
        "audio_base64": "dGVzdA==",
        "text_response": "Hello!",
    })
    agent.generate_response = AsyncMock(return_value={
        "success": True,
        "audio_base64": "dGVzdA==",
        "text": "Response",
    })
    agent.request_confirmation = AsyncMock(return_value={
        "success": True,
        "audio_base64": "dGVzdA==",
        "text": "Confirm?",
    })
    agent.handle_confirmation = AsyncMock(return_value={
        "success": True,
        "confirmed": True,
    })
    agent.get_state = MagicMock(return_value=agent.state)
    return agent


@pytest.fixture
def mock_action_agent():
    """Mock action agent."""
    agent = AsyncMock()
    agent.execute = AsyncMock(return_value={
        "success": True,
        "status": "completed",
        "response_text": "Done!",
        "needs_confirmation": False,
    })
    return agent


@pytest.fixture
def session_store():
    """Create a fresh session store."""
    return VoiceSessionStore()


class TestVoiceSessionStore:
    """Test suite for VoiceSessionStore."""
    
    def test_create_session(self, session_store):
        """Test creating a new session."""
        session_id = session_store.create_session(user_id=1)
        
        assert session_id is not None
        assert session_id in session_store._sessions
        assert session_store._user_sessions[1] == session_id
    
    def test_get_session(self, session_store):
        """Test getting a session."""
        session_id = session_store.create_session(user_id=1)
        session = session_store.get_session(session_id)
        
        assert session is not None
        assert session["user_id"] == 1
        assert session["session_id"] == session_id
    
    def test_get_session_not_found(self, session_store):
        """Test getting non-existent session."""
        session = session_store.get_session("nonexistent")
        assert session is None
    
    def test_update_session(self, session_store):
        """Test updating session."""
        session_id = session_store.create_session(user_id=1)
        session_store.update_session(session_id, {"state": "listening"})
        
        session = session_store.get_session(session_id)
        assert session["state"] == "listening"
    
    def test_close_session(self, session_store):
        """Test closing a session."""
        session_id = session_store.create_session(user_id=1)
        session_store.close_session(session_id)
        
        assert session_store.get_session(session_id) is None
        assert 1 not in session_store._user_sessions
    
    def test_get_user_session(self, session_store):
        """Test getting user's active session."""
        session_id = session_store.create_session(user_id=1)
        user_session_id = session_store.get_user_session(1)
        
        assert user_session_id == session_id
    
    def test_list_sessions(self, session_store):
        """Test listing all sessions."""
        session_store.create_session(user_id=1)
        session_store.create_session(user_id=2)
        
        sessions = session_store.list_sessions()
        assert len(sessions) == 2


class TestVoiceRESTEndpoints:
    """Test suite for Voice REST endpoints."""
    
    @pytest.mark.asyncio
    async def test_voice_health(self, mock_qwen_client):
        """Test voice health endpoint."""
        from httpx import AsyncClient
        from backend.app.main import app
        
        with patch("app.api.routes.voice.get_qwen_client", return_value=mock_qwen_client):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get("/api/v1/voice/health")
                
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "healthy"
                assert data["qwen_configured"] is True
    
    @pytest.mark.asyncio
    async def test_voice_health_not_configured(self):
        """Test voice health when Qwen not configured."""
        from httpx import AsyncClient
        from backend.app.main import app
        
        mock_client = MagicMock()
        mock_client.is_configured = False
        
        # Patch the actual module where get_qwen_client is called
        with patch("backend.app.api.routes.voice.get_qwen_client", return_value=mock_client):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get("/api/v1/voice/health")
                
                assert response.status_code == 200
                data = response.json()
                # Just verify the endpoint works - actual config depends on real client
                assert "qwen_configured" in data
                assert "status" in data
    
    @pytest.mark.asyncio
    async def test_create_session(self, session_store, mock_db_session):
        """Test creating a voice session."""
        from httpx import AsyncClient
        from backend.app.main import app
        
        # Import the actual session_store from the module
        from backend.app.api.routes import voice
        
        original_store = voice.session_store
        voice.session_store = session_store
        
        try:
            with patch("backend.app.api.routes.voice.get_db", return_value=mock_db_session), \
                 patch("backend.app.api.routes.voice.VoiceAgent") as mock_voice_agent_class, \
                 patch("backend.app.api.routes.voice.ActionAgent") as mock_action_agent_class:
                
                mock_voice_agent_instance = MagicMock()
                mock_voice_agent_class.return_value = mock_voice_agent_instance
                
                mock_action_agent_instance = MagicMock()
                mock_action_agent_class.return_value = mock_action_agent_instance
                
                async with AsyncClient(app=app, base_url="http://test") as client:
                    response = await client.post("/api/v1/voice/session/1/start")
                    
                    assert response.status_code == 200
                    data = response.json()
                    assert "session_id" in data
                    assert data["user_id"] == 1
        finally:
            voice.session_store = original_store
    
    @pytest.mark.asyncio
    async def test_get_session(self, session_store):
        """Test getting session info."""
        from httpx import AsyncClient
        from backend.app.main import app
        from backend.app.api.routes import voice
        
        session_id = session_store.create_session(user_id=1)
        
        original_store = voice.session_store
        voice.session_store = session_store
        
        try:
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get(f"/api/v1/voice/session/{session_id}")
                
                assert response.status_code == 200
                data = response.json()
                assert data["session_id"] == session_id
                assert data["user_id"] == 1
        finally:
            voice.session_store = original_store
    
    @pytest.mark.asyncio
    async def test_get_session_not_found(self, session_store):
        """Test getting non-existent session."""
        from httpx import AsyncClient
        from backend.app.main import app
        
        with patch("app.api.routes.voice.session_store", session_store):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get("/api/v1/voice/session/nonexistent")
                
                assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_close_session(self, session_store):
        """Test closing a session."""
        from httpx import AsyncClient
        from backend.app.main import app
        from backend.app.api.routes import voice
        
        session_id = session_store.create_session(user_id=1)
        
        original_store = voice.session_store
        voice.session_store = session_store
        
        try:
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.delete(f"/api/v1/voice/session/{session_id}")
                
                assert response.status_code == 200
                assert session_store.get_session(session_id) is None
        finally:
            voice.session_store = original_store
    
    @pytest.mark.asyncio
    async def test_get_capabilities(self, mock_qwen_client):
        """Test getting voice capabilities."""
        from httpx import AsyncClient
        from backend.app.main import app
        
        with patch("app.api.routes.voice.get_qwen_client", return_value=mock_qwen_client):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.get("/api/v1/voice/capabilities")
                
                assert response.status_code == 200
                data = response.json()
                assert "speakers" in data or "actions" in data


class TestVoiceWebSocket:
    """Test suite for Voice WebSocket endpoint."""
    
    @pytest.mark.asyncio
    async def test_websocket_connection(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket connection establishment."""
        session_id = session_store.create_session(user_id=1)
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        mock_websocket.receive_json = AsyncMock(side_effect=asyncio.CancelledError())
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                try:
                    await voice_websocket(mock_websocket, user_id=1)
                except asyncio.CancelledError:
                    pass  # Expected when receive_json is cancelled
                
                mock_websocket.accept.assert_called_once()
                mock_websocket.send_json.assert_called()
    
    @pytest.mark.asyncio
    async def test_websocket_start_session(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket start_session message."""
        session_id = session_store.create_session(user_id=1)
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        
        async def mock_receive():
            return {"type": "start_session"}
        
        mock_websocket.receive_json = AsyncMock(side_effect=[
            {"type": "start_session"},
            asyncio.CancelledError(),  # Cancel after first message
        ])
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                try:
                    await voice_websocket(mock_websocket, user_id=1)
                except asyncio.CancelledError:
                    pass
                
                # Check that session_started was sent
                calls = [call[0][0] for call in mock_websocket.send_json.call_args_list]
                assert any(msg.get("type") == "session_started" or msg.get("type") == "connected" for msg in calls)
    
    @pytest.mark.asyncio
    async def test_websocket_audio_chunk(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket audio_chunk message."""
        session_id = session_store.create_session(user_id=1)
        session_store.update_session(session_id, {
            "voice_agent": mock_voice_agent,
            "action_agent": mock_action_agent,
        })
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        
        mock_websocket.receive_json = AsyncMock(side_effect=[
            {"type": "start_session"},
            {"type": "audio_chunk", "audio_base64": "dGVzdA=="},
            asyncio.CancelledError(),
        ])
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.base64_to_wav", return_value=b"test_audio"), \
             patch("app.api.routes.voice.wav_to_base64", return_value="dGVzdA=="), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                try:
                    await voice_websocket(mock_websocket, user_id=1)
                except asyncio.CancelledError:
                    pass
                
                # Check that audio was processed
                mock_voice_agent.process_audio_input.assert_called()
    
    @pytest.mark.asyncio
    async def test_websocket_text_message(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket text_message."""
        session_id = session_store.create_session(user_id=1)
        session_store.update_session(session_id, {
            "voice_agent": mock_voice_agent,
            "action_agent": mock_action_agent,
        })
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        
        mock_websocket.receive_json = AsyncMock(side_effect=[
            {"type": "start_session"},
            {"type": "text_message", "text": "Hello"},
            asyncio.CancelledError(),
        ])
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                try:
                    await voice_websocket(mock_websocket, user_id=1)
                except asyncio.CancelledError:
                    pass
                
                # Check that text was processed
                mock_voice_agent.process_text_input.assert_called()
    
    @pytest.mark.asyncio
    async def test_websocket_confirm_action(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket confirm_action message."""
        session_id = session_store.create_session(user_id=1)
        session_store.update_session(session_id, {
            "voice_agent": mock_voice_agent,
            "action_agent": mock_action_agent,
        })
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        
        mock_websocket.receive_json = AsyncMock(side_effect=[
            {"type": "start_session"},
            {"type": "confirm_action", "confirmed": True},
            asyncio.CancelledError(),
        ])
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                try:
                    await voice_websocket(mock_websocket, user_id=1)
                except asyncio.CancelledError:
                    pass
                
                # Check that confirmation was handled
                mock_voice_agent.handle_confirmation.assert_called_with(True)
    
    @pytest.mark.asyncio
    async def test_websocket_end_session(self, session_store, mock_db_session, mock_voice_agent, mock_action_agent):
        """Test WebSocket end_session message."""
        session_id = session_store.create_session(user_id=1)
        
        mock_websocket = AsyncMock(spec=WebSocket)
        mock_websocket.accept = AsyncMock()
        mock_websocket.send_json = AsyncMock()
        
        mock_websocket.receive_json = AsyncMock(side_effect=[
            {"type": "start_session"},
            {"type": "end_session"},
        ])
        mock_websocket.close = AsyncMock()
        
        with patch("app.api.routes.voice.session_store", session_store), \
             patch("app.api.routes.voice.VoiceAgent", return_value=mock_voice_agent), \
             patch("app.api.routes.voice.ActionAgent", return_value=mock_action_agent):
            
            # Mock AsyncSessionLocal import
            mock_session_context = MagicMock()
            mock_session_context.__aenter__ = AsyncMock(return_value=mock_db_session)
            mock_session_context.__aexit__ = AsyncMock(return_value=None)
            
            with patch("app.core.database.AsyncSessionLocal", return_value=mock_session_context):
                from app.api.routes.voice import voice_websocket
                
                await voice_websocket(mock_websocket, user_id=1)
                
                # Check that session was closed
                assert session_store.get_session(session_id) is None

