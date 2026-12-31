"""
Voice Router — STT and TTS endpoints (optional).
"""

import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from services import voice_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    """Convert audio to text."""
    if not voice_service.is_available():
        raise HTTPException(status_code=503, detail="Voice features not available (ElevenLabs API key not set)")

    audio_data = await audio.read()
    text = voice_service.speech_to_text(audio_data, audio.filename, audio.content_type)

    if text:
        return {"status": "success", "text": text}
    raise HTTPException(status_code=500, detail="Speech-to-text failed")


@router.post("/tts")
async def text_to_speech(text: str):
    """Convert text to speech."""
    if not voice_service.is_available():
        raise HTTPException(status_code=503, detail="Voice features not available")

    audio_url = voice_service.text_to_speech(text)
    if audio_url:
        return {"status": "success", "audio_url": audio_url}
    raise HTTPException(status_code=500, detail="Text-to-speech failed")


@router.get("/status")
async def voice_status():
    """Check if voice features are available."""
    return {"available": voice_service.is_available()}
