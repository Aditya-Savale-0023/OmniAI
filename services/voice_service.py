"""
Voice Service — Optional TTS/STT via ElevenLabs.
Gracefully degrades if API key is not set.
"""

import os
import logging
from config import settings

logger = logging.getLogger(__name__)

_elevenlabs_client = None


def _get_client():
    """Get the ElevenLabs client (lazy init)."""
    global _elevenlabs_client
    if _elevenlabs_client is None:
        if not settings.ELEVENLABS_API_KEY:
            return None
        try:
            from elevenlabs.client import ElevenLabs
            _elevenlabs_client = ElevenLabs(api_key=settings.ELEVENLABS_API_KEY)
            logger.info("ElevenLabs client initialized")
        except Exception as e:
            logger.warning(f"ElevenLabs init failed: {e}")
            return None
    return _elevenlabs_client


def is_available() -> bool:
    """Check if voice features are available."""
    return _get_client() is not None


def speech_to_text(audio_data: bytes, filename: str, content_type: str) -> str | None:
    """Convert audio to text."""
    client = _get_client()
    if not client:
        return None

    try:
        result = client.speech_to_text.convert(
            model_id="scribe_v1",
            file=(filename, audio_data, content_type),
        )
        return result.text if hasattr(result, "text") else str(result)
    except Exception as e:
        logger.error(f"STT error: {e}")
        return None


def text_to_speech(text: str) -> str | None:
    """Convert text to speech, save as MP3, return URL path."""
    client = _get_client()
    if not client:
        return None

    try:
        audio = client.text_to_speech.convert(
            text=text,
            voice_id="JBFqnCBsd6RMkjVDRZzb",
            model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128",
        )

        audio_path = "static/audio/response.mp3"
        os.makedirs("static/audio", exist_ok=True)

        with open(audio_path, "wb") as f:
            for chunk in audio:
                f.write(chunk)

        return f"/static/audio/response.mp3"
    except Exception as e:
        logger.error(f"TTS error: {e}")
        return None
