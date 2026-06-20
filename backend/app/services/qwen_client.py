"""
Qwen Omni Client Service for Hathora Speech-to-Speech API.

This module provides a unified interface for interacting with the Qwen Omni
speech-to-speech model deployed on Hathora infrastructure.

Based on working implementation: hathora_inference/test_qwen_omni.py
Verified working: December 4, 2024 (4/4 tests passed)

API Endpoint: https://app-478fb728-9258-44fd-95fc-d8f759205456.app.hathora.dev/v1/speech-to-speech
"""
import httpx
import base64
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from ..core.config import settings

logger = logging.getLogger(__name__)


class QwenSpeaker(str, Enum):
    """Available voice speakers for Qwen Omni."""
    ETHAN = "Ethan"  # Male voice
    LILY = "Lily"    # Female voice


@dataclass
class QwenSpeechResponse:
    """Response from Qwen Omni speech-to-speech API."""
    audio_base64: str
    audio_bytes: bytes
    text_response: Optional[str] = None
    raw_response: Optional[dict] = None


class QwenClientError(Exception):
    """Base exception for Qwen client errors."""
    pass


class QwenConfigurationError(QwenClientError):
    """Raised when Qwen client is not properly configured."""
    pass


class QwenAPIError(QwenClientError):
    """Raised when API request fails."""
    def __init__(self, message: str, status_code: Optional[int] = None, response: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class QwenOmniClient:
    """
    Client for Qwen Omni Speech-to-Speech API on Hathora.
    
    The Qwen Omni model is deployed on Hathora and provides:
    - Speech-to-speech conversion
    - Multiple voice outputs (Ethan, Lily)
    - Text + audio input → audio output
    
    Usage:
        client = QwenOmniClient()
        
        # Speech-to-speech with text prompt
        response = await client.speech_to_speech(
            prompt="Hello! How can I help you today?",
            audio_bytes=user_audio,
            speaker=QwenSpeaker.LILY
        )
        
        # Play response audio
        play_audio(response.audio_bytes)
    
    API Details (Verified Working):
        - Endpoint: /v1/speech-to-speech
        - Auth: x-api-key header
        - Input: JSON with conversation, speaker, max_new_tokens, audio_base64
        - Output: JSON with audio_base64 (WAV format)
    """
    
    # Default Hathora deployment details (from working test)
    DEFAULT_ENDPOINT = "https://app-478fb728-9258-44fd-95fc-d8f759205456.app.hathora.dev/v1/speech-to-speech"
    DEFAULT_API_KEY = ""  # No hardcoded secret — provide via QWEN_API_KEY env var
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        default_speaker: Optional[str] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[int] = None,
    ):
        """
        Initialize the Qwen Omni client.
        
        Args:
            api_key: Hathora API key. Defaults to settings.QWEN_API_KEY or DEFAULT_API_KEY
            endpoint: API endpoint URL. Defaults to settings.QWEN_API_ENDPOINT or DEFAULT_ENDPOINT
            default_speaker: Default voice. Defaults to settings.QWEN_DEFAULT_SPEAKER or "Lily"
            max_tokens: Max tokens in response. Defaults to settings.QWEN_MAX_TOKENS or 512
            timeout: Request timeout in seconds. Defaults to settings.QWEN_TIMEOUT_SECONDS or 60
        """
        # Use settings if available, otherwise use defaults
        self.api_key = api_key or getattr(settings, 'QWEN_API_KEY', None) or self.DEFAULT_API_KEY
        self.endpoint = endpoint or getattr(settings, 'QWEN_API_ENDPOINT', None) or self.DEFAULT_ENDPOINT
        self.default_speaker = default_speaker or getattr(settings, 'QWEN_DEFAULT_SPEAKER', None) or QwenSpeaker.LILY.value
        self.max_tokens = max_tokens or getattr(settings, 'QWEN_MAX_TOKENS', None) or 512
        self.timeout = timeout or getattr(settings, 'QWEN_TIMEOUT_SECONDS', None) or 60
        
        logger.info(f"QwenOmniClient initialized - endpoint: {self.endpoint}")
    
    @property
    def is_configured(self) -> bool:
        """Check if the client is properly configured."""
        return bool(self.api_key and self.endpoint)
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests."""
        return {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
    
    def _validate_configuration(self):
        """Validate that the client is properly configured."""
        if not self.api_key:
            raise QwenConfigurationError(
                "Qwen API key not configured. "
                "Set QWEN_API_KEY in your .env file."
            )
        if not self.endpoint:
            raise QwenConfigurationError(
                "Qwen API endpoint not configured. "
                "Set QWEN_API_ENDPOINT in your .env file or use the default endpoint."
            )
    
    @staticmethod
    def encode_audio(audio_bytes: bytes) -> str:
        """
        Encode audio bytes to base64 string for API transmission.
        
        Args:
            audio_bytes: Raw audio bytes (WAV format expected)
            
        Returns:
            Base64 encoded string
        """
        return base64.b64encode(audio_bytes).decode('utf-8')
    
    @staticmethod
    def decode_audio(audio_base64: str) -> bytes:
        """
        Decode base64 string to audio bytes.
        
        Args:
            audio_base64: Base64 encoded audio string
            
        Returns:
            Raw audio bytes (WAV format)
        """
        return base64.b64decode(audio_base64)
    
    async def speech_to_speech(
        self,
        prompt: str,
        audio_bytes: Optional[bytes] = None,
        speaker: Optional[str] = None,
        max_tokens: Optional[int] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> QwenSpeechResponse:
        """
        Send a speech-to-speech request to Qwen Omni.
        
        Args:
            prompt: Text prompt/instruction for the model
            audio_bytes: Optional input audio bytes (WAV format)
            speaker: Voice to use ("Ethan" or "Lily"). Defaults to configured default
            max_tokens: Max tokens in response. Defaults to configured default
            conversation_history: Optional conversation history for multi-turn
            
        Returns:
            QwenSpeechResponse with audio response
            
        Raises:
            QwenConfigurationError: If client is not properly configured
            QwenAPIError: If the API request fails
        """
        self._validate_configuration()
        
        # Build conversation content
        content = [
            {
                "type": "text",
                "text": prompt
            }
        ]
        
        # Build conversation array
        conversation = conversation_history.copy() if conversation_history else []
        conversation.append({
            "role": "user",
            "content": content
        })
        
        # Build request payload (matching verified working format)
        payload = {
            "conversation": conversation,
            "speaker": speaker or self.default_speaker,
            "max_new_tokens": max_tokens or self.max_tokens
        }
        
        # Add audio if provided
        if audio_bytes:
            payload["audio_base64"] = self.encode_audio(audio_bytes)
        
        logger.debug(f"Sending request to Qwen Omni - speaker: {payload['speaker']}, prompt: {prompt[:50]}...")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    self.endpoint,
                    headers=self._get_headers(),
                    json=payload
                )
                
                if response.status_code != 200:
                    error_text = response.text
                    logger.error(f"Qwen API error: {response.status_code} - {error_text}")
                    raise QwenAPIError(
                        f"Qwen API error: {error_text}",
                        status_code=response.status_code,
                        response={"error": error_text}
                    )
                
                data = response.json()
                
                # Extract audio from response
                audio_base64 = data.get('audio_base64')
                if not audio_base64:
                    raise QwenAPIError(
                        "No audio_base64 in response",
                        response=data
                    )
                
                audio_bytes_response = self.decode_audio(audio_base64)
                
                logger.info(f"Qwen response received - audio size: {len(audio_bytes_response):,} bytes")
                
                return QwenSpeechResponse(
                    audio_base64=audio_base64,
                    audio_bytes=audio_bytes_response,
                    text_response=data.get('text_response'),
                    raw_response=data
                )
                
            except httpx.TimeoutException:
                logger.error(f"Qwen request timed out after {self.timeout} seconds")
                raise QwenAPIError(f"Request timed out after {self.timeout} seconds")
            except httpx.RequestError as e:
                logger.error(f"Qwen request failed: {e}")
                raise QwenAPIError(f"Request failed: {str(e)}")
    
    def speech_to_speech_sync(
        self,
        prompt: str,
        audio_bytes: Optional[bytes] = None,
        speaker: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> QwenSpeechResponse:
        """
        Synchronous version of speech_to_speech for non-async contexts.
        
        Args:
            prompt: Text prompt/instruction for the model
            audio_bytes: Optional input audio bytes (WAV format)
            speaker: Voice to use ("Ethan" or "Lily")
            max_tokens: Max tokens in response
            
        Returns:
            QwenSpeechResponse with audio response
        """
        self._validate_configuration()
        
        # Build content
        content = [
            {
                "type": "text",
                "text": prompt
            }
        ]
        
        # Build payload
        payload = {
            "conversation": [
                {
                    "role": "user",
                    "content": content
                }
            ],
            "speaker": speaker or self.default_speaker,
            "max_new_tokens": max_tokens or self.max_tokens
        }
        
        if audio_bytes:
            payload["audio_base64"] = self.encode_audio(audio_bytes)
        
        logger.debug(f"Sending sync request to Qwen Omni - speaker: {payload['speaker']}")
        
        import requests
        
        try:
            response = requests.post(
                self.endpoint,
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                raise QwenAPIError(
                    f"Qwen API error: {response.text}",
                    status_code=response.status_code
                )
            
            data = response.json()
            audio_base64 = data.get('audio_base64')
            
            if not audio_base64:
                raise QwenAPIError("No audio_base64 in response", response=data)
            
            audio_bytes_response = self.decode_audio(audio_base64)
            
            return QwenSpeechResponse(
                audio_base64=audio_base64,
                audio_bytes=audio_bytes_response,
                text_response=data.get('text_response'),
                raw_response=data
            )
            
        except requests.Timeout:
            raise QwenAPIError(f"Request timed out after {self.timeout} seconds")
        except requests.RequestException as e:
            raise QwenAPIError(f"Request failed: {str(e)}")
    
    async def generate_voice_response(
        self,
        text: str,
        speaker: Optional[str] = None,
    ) -> bytes:
        """
        Generate a voice response from text (TTS mode).
        
        This is a convenience method for text-to-speech without input audio.
        
        Args:
            text: Text to convert to speech
            speaker: Voice to use
            
        Returns:
            Audio bytes (WAV format)
        """
        response = await self.speech_to_speech(
            prompt=text,
            speaker=speaker
        )
        return response.audio_bytes


# Singleton instance
_qwen_client: Optional[QwenOmniClient] = None


def get_qwen_client() -> QwenOmniClient:
    """
    Get the singleton Qwen client instance.
    
    Returns:
        QwenOmniClient instance
    """
    global _qwen_client
    if _qwen_client is None:
        _qwen_client = QwenOmniClient()
    return _qwen_client


def reset_qwen_client():
    """Reset the singleton instance (useful for testing)."""
    global _qwen_client
    _qwen_client = None

