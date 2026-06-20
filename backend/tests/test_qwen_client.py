#!/usr/bin/env python3
"""
Test script for QwenOmniClient service.

This tests the backend integration with the Hathora-deployed Qwen Omni model.
Uses the same API as hathora_inference/test_qwen_omni.py but through the backend service.

Usage:
    cd backend
    python -m tests.test_qwen_client
    
Or with pytest:
    pytest tests/test_qwen_client.py -v
"""
import asyncio
import sys
import os

# Add backend to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.qwen_client import (
    QwenOmniClient, 
    QwenSpeaker, 
    QwenSpeechResponse,
    get_qwen_client,
    QwenAPIError
)


async def test_client_initialization():
    """Test that the client initializes correctly."""
    print("\n[TEST 1] Client Initialization")
    print("=" * 50)
    
    client = get_qwen_client()
    
    assert client.is_configured, "Client should be configured with default credentials"
    assert client.api_key is not None, "API key should be set"
    assert client.endpoint is not None, "Endpoint should be set"
    assert client.default_speaker in ["Ethan", "Lily"], "Default speaker should be valid"
    
    print(f"✅ Client configured")
    print(f"   Endpoint: {client.endpoint}")
    print(f"   Default Speaker: {client.default_speaker}")
    print(f"   Max Tokens: {client.max_tokens}")
    print(f"   Timeout: {client.timeout}s")
    
    return True


async def test_speech_to_speech_basic():
    """Test basic speech-to-speech without input audio."""
    print("\n[TEST 2] Basic Speech-to-Speech (TTS mode)")
    print("=" * 50)
    
    client = get_qwen_client()
    
    prompt = "Hello! My name is the SocialPlate assistant. How can I help you today?"
    print(f"Prompt: '{prompt}'")
    print(f"Speaker: {client.default_speaker}")
    
    try:
        response = await client.speech_to_speech(
            prompt=prompt,
            speaker=QwenSpeaker.LILY.value
        )
        
        assert response is not None, "Response should not be None"
        assert response.audio_bytes is not None, "Audio bytes should not be None"
        assert len(response.audio_bytes) > 0, "Audio bytes should not be empty"
        
        print(f"✅ Response received")
        print(f"   Audio size: {len(response.audio_bytes):,} bytes")
        if response.text_response:
            print(f"   Text response: {response.text_response}")
        
        # Save audio for manual inspection
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, "test_basic.wav")
        
        with open(output_file, 'wb') as f:
            f.write(response.audio_bytes)
        print(f"   Saved to: {output_file}")
        
        return True
        
    except QwenAPIError as e:
        print(f"❌ API Error: {e}")
        return False


async def test_multiple_speakers():
    """Test both available speakers."""
    print("\n[TEST 3] Multiple Speakers")
    print("=" * 50)
    
    client = get_qwen_client()
    
    speakers = [
        (QwenSpeaker.ETHAN.value, "Hello, I'm Ethan!"),
        (QwenSpeaker.LILY.value, "Hello, I'm Lily!")
    ]
    
    results = []
    
    for speaker, prompt in speakers:
        print(f"\n  Testing speaker: {speaker}")
        print(f"  Prompt: '{prompt}'")
        
        try:
            response = await client.speech_to_speech(
                prompt=prompt,
                speaker=speaker
            )
            
            if response.audio_bytes and len(response.audio_bytes) > 0:
                print(f"  ✅ {speaker}: {len(response.audio_bytes):,} bytes")
                results.append(True)
            else:
                print(f"  ❌ {speaker}: No audio received")
                results.append(False)
                
        except QwenAPIError as e:
            print(f"  ❌ {speaker}: {e}")
            results.append(False)
    
    return all(results)


async def test_generate_voice_response():
    """Test the convenience TTS method."""
    print("\n[TEST 4] Generate Voice Response (Convenience Method)")
    print("=" * 50)
    
    client = get_qwen_client()
    
    text = "Welcome to SocialPlate! Let me help you find a great restaurant."
    print(f"Text: '{text}'")
    
    try:
        audio_bytes = await client.generate_voice_response(
            text=text,
            speaker=QwenSpeaker.LILY.value
        )
        
        assert audio_bytes is not None, "Audio bytes should not be None"
        assert len(audio_bytes) > 0, "Audio bytes should not be empty"
        
        print(f"✅ Generated audio: {len(audio_bytes):,} bytes")
        return True
        
    except QwenAPIError as e:
        print(f"❌ Error: {e}")
        return False


async def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("QwenOmniClient Test Suite")
    print("=" * 60)
    print("Testing backend integration with Hathora Qwen Omni API")
    
    tests = [
        ("Client Initialization", test_client_initialization),
        ("Basic Speech-to-Speech", test_speech_to_speech_basic),
        ("Multiple Speakers", test_multiple_speakers),
        ("Generate Voice Response", test_generate_voice_response),
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = await test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Test '{name}' failed with exception: {e}")
            results.append((name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)

