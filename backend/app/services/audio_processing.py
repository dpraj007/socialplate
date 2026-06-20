"""
Audio Processing Utilities for Voice Agent.

This module provides audio handling utilities for the voice agent system:
- WAV file handling
- Base64 encoding/decoding
- Voice activity detection (VAD)
- Audio normalization
"""
import base64
import struct
import logging
from typing import Optional, Tuple
from io import BytesIO

logger = logging.getLogger(__name__)


def wav_to_base64(audio_bytes: bytes) -> str:
    """
    Encode WAV audio bytes to base64 string for API transmission.
    
    Args:
        audio_bytes: Raw WAV audio bytes
        
    Returns:
        Base64 encoded string
    """
    return base64.b64encode(audio_bytes).decode('utf-8')


def base64_to_wav(audio_base64: str) -> bytes:
    """
    Decode base64 string to WAV audio bytes.
    
    Args:
        audio_base64: Base64 encoded audio string
        
    Returns:
        Raw WAV audio bytes
    """
    return base64.b64decode(audio_base64)


def create_wav_header(
    sample_rate: int = 24000,
    bits_per_sample: int = 16,
    num_channels: int = 1,
    data_size: int = 0
) -> bytes:
    """
    Create a WAV file header.
    
    Args:
        sample_rate: Audio sample rate (default: 24000 Hz)
        bits_per_sample: Bits per sample (default: 16)
        num_channels: Number of audio channels (default: 1 for mono)
        data_size: Size of audio data in bytes
        
    Returns:
        WAV header bytes (44 bytes)
    """
    byte_rate = sample_rate * num_channels * bits_per_sample // 8
    block_align = num_channels * bits_per_sample // 8
    
    # RIFF header
    header = b'RIFF'
    header += struct.pack('<I', 36 + data_size)  # File size - 8
    header += b'WAVE'
    
    # fmt chunk
    header += b'fmt '
    header += struct.pack('<I', 16)  # Chunk size
    header += struct.pack('<H', 1)   # Audio format (1 = PCM)
    header += struct.pack('<H', num_channels)
    header += struct.pack('<I', sample_rate)
    header += struct.pack('<I', byte_rate)
    header += struct.pack('<H', block_align)
    header += struct.pack('<H', bits_per_sample)
    
    # data chunk
    header += b'data'
    header += struct.pack('<I', data_size)
    
    return header


def create_silence_wav(
    duration_seconds: float = 1.0,
    sample_rate: int = 24000,
    bits_per_sample: int = 16,
    num_channels: int = 1
) -> bytes:
    """
    Generate a silent WAV audio file.
    
    Args:
        duration_seconds: Duration of silence in seconds
        sample_rate: Audio sample rate
        bits_per_sample: Bits per sample
        num_channels: Number of audio channels
        
    Returns:
        WAV file bytes containing silence
    """
    num_samples = int(sample_rate * duration_seconds)
    bytes_per_sample = bits_per_sample // 8
    data_size = num_samples * num_channels * bytes_per_sample
    
    # Create header
    header = create_wav_header(sample_rate, bits_per_sample, num_channels, data_size)
    
    # Create silent audio data (zeros)
    silence = bytes(data_size)
    
    return header + silence


def parse_wav_header(audio_bytes: bytes) -> dict:
    """
    Parse WAV file header to extract audio parameters.
    
    Args:
        audio_bytes: WAV file bytes
        
    Returns:
        Dictionary with sample_rate, bits_per_sample, num_channels, data_size
    """
    if len(audio_bytes) < 44:
        raise ValueError("Invalid WAV file: too short")
    
    # Check RIFF header
    if audio_bytes[:4] != b'RIFF' or audio_bytes[8:12] != b'WAVE':
        raise ValueError("Invalid WAV file: missing RIFF/WAVE header")
    
    # Parse fmt chunk (assuming it starts at byte 12)
    if audio_bytes[12:16] != b'fmt ':
        raise ValueError("Invalid WAV file: missing fmt chunk")
    
    fmt_size = struct.unpack('<I', audio_bytes[16:20])[0]
    audio_format = struct.unpack('<H', audio_bytes[20:22])[0]
    num_channels = struct.unpack('<H', audio_bytes[22:24])[0]
    sample_rate = struct.unpack('<I', audio_bytes[24:28])[0]
    byte_rate = struct.unpack('<I', audio_bytes[28:32])[0]
    block_align = struct.unpack('<H', audio_bytes[32:34])[0]
    bits_per_sample = struct.unpack('<H', audio_bytes[34:36])[0]
    
    # Find data chunk
    data_offset = 36 + (fmt_size - 16)  # Skip extra fmt data if present
    while data_offset < len(audio_bytes) - 8:
        chunk_id = audio_bytes[data_offset:data_offset + 4]
        chunk_size = struct.unpack('<I', audio_bytes[data_offset + 4:data_offset + 8])[0]
        if chunk_id == b'data':
            return {
                'sample_rate': sample_rate,
                'bits_per_sample': bits_per_sample,
                'num_channels': num_channels,
                'data_size': chunk_size,
                'data_offset': data_offset + 8,
                'audio_format': audio_format,
            }
        data_offset += 8 + chunk_size
    
    raise ValueError("Invalid WAV file: missing data chunk")


def get_audio_duration(audio_bytes: bytes) -> float:
    """
    Get the duration of a WAV audio file in seconds.
    
    Args:
        audio_bytes: WAV file bytes
        
    Returns:
        Duration in seconds
    """
    try:
        info = parse_wav_header(audio_bytes)
        bytes_per_sample = info['bits_per_sample'] // 8
        samples = info['data_size'] // (bytes_per_sample * info['num_channels'])
        return samples / info['sample_rate']
    except Exception as e:
        logger.warning(f"Could not parse WAV duration: {e}")
        return 0.0


def normalize_audio(
    audio_bytes: bytes,
    target_level: float = 0.9
) -> bytes:
    """
    Normalize audio level to target amplitude.
    
    Args:
        audio_bytes: WAV file bytes
        target_level: Target peak level (0.0 to 1.0)
        
    Returns:
        Normalized WAV file bytes
    """
    try:
        info = parse_wav_header(audio_bytes)
        data_offset = info['data_offset']
        data_size = info['data_size']
        
        # Extract audio data
        audio_data = audio_bytes[data_offset:data_offset + data_size]
        
        # Convert to samples (assuming 16-bit)
        if info['bits_per_sample'] == 16:
            num_samples = len(audio_data) // 2
            samples = list(struct.unpack(f'<{num_samples}h', audio_data))
            
            # Find peak
            peak = max(abs(min(samples)), abs(max(samples)))
            if peak == 0:
                return audio_bytes
            
            # Calculate scale factor
            max_val = 32767
            scale = (target_level * max_val) / peak
            
            # Apply normalization
            normalized = [int(s * scale) for s in samples]
            normalized = [max(-32768, min(32767, s)) for s in normalized]
            
            # Reconstruct WAV
            new_data = struct.pack(f'<{len(normalized)}h', *normalized)
            return audio_bytes[:data_offset] + new_data
        
        return audio_bytes
    except Exception as e:
        logger.warning(f"Audio normalization failed: {e}")
        return audio_bytes


def detect_voice_activity(
    audio_bytes: bytes,
    threshold: float = 0.02,
    min_speech_duration: float = 0.1
) -> bool:
    """
    Simple voice activity detection based on energy threshold.
    
    Args:
        audio_bytes: WAV file bytes
        threshold: Energy threshold (0.0 to 1.0)
        min_speech_duration: Minimum duration of speech to detect (seconds)
        
    Returns:
        True if voice activity detected, False otherwise
    """
    try:
        info = parse_wav_header(audio_bytes)
        data_offset = info['data_offset']
        data_size = info['data_size']
        sample_rate = info['sample_rate']
        
        # Extract audio data
        audio_data = audio_bytes[data_offset:data_offset + data_size]
        
        # Convert to samples (assuming 16-bit)
        if info['bits_per_sample'] == 16:
            num_samples = len(audio_data) // 2
            samples = struct.unpack(f'<{num_samples}h', audio_data)
            
            # Calculate RMS energy in windows
            window_size = int(sample_rate * 0.02)  # 20ms windows
            min_speech_samples = int(sample_rate * min_speech_duration)
            speech_samples = 0
            
            max_val = 32767.0
            for i in range(0, len(samples) - window_size, window_size):
                window = samples[i:i + window_size]
                # Calculate RMS
                rms = (sum(s * s for s in window) / len(window)) ** 0.5
                energy = rms / max_val
                
                if energy > threshold:
                    speech_samples += window_size
            
            return speech_samples >= min_speech_samples
        
        return False
    except Exception as e:
        logger.warning(f"VAD failed: {e}")
        return False


class AudioBuffer:
    """
    Buffer for accumulating audio chunks for streaming.
    """
    
    def __init__(
        self,
        sample_rate: int = 24000,
        bits_per_sample: int = 16,
        num_channels: int = 1
    ):
        """
        Initialize audio buffer.
        
        Args:
            sample_rate: Audio sample rate
            bits_per_sample: Bits per sample
            num_channels: Number of audio channels
        """
        self.sample_rate = sample_rate
        self.bits_per_sample = bits_per_sample
        self.num_channels = num_channels
        self.chunks: list[bytes] = []
        self._total_size = 0
    
    def add_chunk(self, chunk: bytes):
        """Add an audio chunk to the buffer."""
        self.chunks.append(chunk)
        self._total_size += len(chunk)
    
    def get_wav(self) -> bytes:
        """
        Get complete WAV file from buffered chunks.
        
        Returns:
            Complete WAV file bytes
        """
        data = b''.join(self.chunks)
        header = create_wav_header(
            self.sample_rate,
            self.bits_per_sample,
            self.num_channels,
            len(data)
        )
        return header + data
    
    def get_base64(self) -> str:
        """Get base64-encoded WAV file from buffered chunks."""
        return wav_to_base64(self.get_wav())
    
    def clear(self):
        """Clear the buffer."""
        self.chunks = []
        self._total_size = 0
    
    @property
    def duration_seconds(self) -> float:
        """Get duration of buffered audio in seconds."""
        bytes_per_sample = self.bits_per_sample // 8
        samples = self._total_size // (bytes_per_sample * self.num_channels)
        return samples / self.sample_rate
    
    @property
    def is_empty(self) -> bool:
        """Check if buffer is empty."""
        return len(self.chunks) == 0

