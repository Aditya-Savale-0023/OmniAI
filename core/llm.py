"""
Gemini LLM client — singleton wrapper for google.generativeai.
"""

import google.generativeai as genai
from config import settings

# Configure once
genai.configure(api_key=settings.GEMINI_API_KEY)


def get_gemini_model(model_name: str | None = None) -> genai.GenerativeModel:
    """Get a Gemini GenerativeModel instance."""
    return genai.GenerativeModel(model_name or settings.GEMINI_MODEL)


# Default model instance
gemini_model = get_gemini_model()
