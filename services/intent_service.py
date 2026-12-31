"""
Intent Detection Service — Replaces the old orchestrator/router.py.
Uses fast regex for obvious intents, falls back to Gemini for ambiguous cases.
"""

import json
import re
import logging
from core.llm import gemini_model

logger = logging.getLogger(__name__)

INTENTS = ["chat", "sql", "email", "report", "document_query", "schedule"]

# ---- Fast-path patterns (no LLM call needed) ----
# Simple greetings / chitchat → instant "chat" classification
GREETING_PATTERNS = re.compile(
    r"^(hi|hello|hey|howdy|hola|good\s*(morning|afternoon|evening|night)|"
    r"what'?s?\s*up|sup|yo|thanks|thank\s*you|bye|goodbye|ok|okay|yes|no|sure|"
    r"how\s*are\s*you|nice|cool|great|awesome|hmm+|lol|haha|help)[\s!?.]*$",
    re.IGNORECASE,
)

# Strong SQL keywords → instant "sql" classification
SQL_STRONG_PATTERNS = re.compile(
    r"\b(show\s+me|how\s+many|total|count|average|sum|top\s+\d|"
    r"list\s+(all|the)|by\s+district|by\s+state|by\s+year|revenue|sales|"
    r"recharge|growth|trend|compare|highest|lowest|statistics|select\s+)\b",
    re.IGNORECASE,
)

# Strong email keywords
EMAIL_STRONG_PATTERNS = re.compile(
    r"\b(draft\s+(an?\s+)?email|write\s+(an?\s+)?email|send\s+(an?\s+)?email|"
    r"send\s+this\s+(as|via|by)\s+email|send\s+(this|it)\s+to|email\s+(this|it)\s+to|"
    r"compose\s+(an?\s+)?email|email\s+to|email\s+this|send\s+report\s+(as|via)\s+email|"
    r"mail\s+(this|it)|forward\s+(this|it))\b",
    re.IGNORECASE,
)

# Strong report keywords
REPORT_STRONG_PATTERNS = re.compile(
    r"\b(generate\s+(a\s+)?report|create\s+(a\s+)?report|make\s+(a\s+)?report|"
    r"export\s+(to\s+)?pdf|download\s+report|save\s+(as|this\s+as|it\s+as)\s+(a\s+)?(report|pdf)|"
    r"save\s+report|save\s+this\s+report|save\s+as\s+report|pdf\s+report|"
    r"(give|get|show)\s+me\s+(a\s+)?(report|pdf)|convert\s+to\s+pdf|"
    r"print\s+to\s+pdf|save\s+to\s+pdf)\b|^\s*pdf\s*$",
    re.IGNORECASE,
)

# Strong document keywords
DOC_STRONG_PATTERNS = re.compile(
    r"\b(uploaded?\s+document|in\s+the\s+(document|file|pdf)|"
    r"what\s+does\s+the\s+(document|file|pdf)\s+say|according\s+to\s+the|"
    r"from\s+the\s+document)\b",
    re.IGNORECASE,
)

# Strong schedule keywords
SCHEDULE_STRONG_PATTERNS = re.compile(
    r"\b(schedule\s+(a\s+)?report|every\s+(monday|tuesday|wednesday|thursday|friday|"
    r"saturday|sunday|day|week|month|morning)|recurring|set\s+up\s+a?\s*schedule)\b",
    re.IGNORECASE,
)


async def detect_intent(user_input: str, has_documents: bool = False) -> dict:
    """
    Classify user intent. Uses fast regex first, only calls Gemini for ambiguous cases.

    Returns:
        dict: {"intent": str, "parameters": dict}
    """
    stripped = user_input.strip()

    # --- Fast path: instant classification for obvious patterns ---
    if GREETING_PATTERNS.match(stripped):
        logger.info(f"Fast intent: chat (greeting) for: {stripped[:30]}")
        return {"intent": "chat", "parameters": {}}

    if EMAIL_STRONG_PATTERNS.search(stripped):
        logger.info(f"Fast intent: email for: {stripped[:30]}")
        return {"intent": "email", "parameters": {"prompt": stripped}}

    if REPORT_STRONG_PATTERNS.search(stripped):
        logger.info(f"Fast intent: report for: {stripped[:30]}")
        return {"intent": "report", "parameters": {}}

    if SCHEDULE_STRONG_PATTERNS.search(stripped):
        logger.info(f"Fast intent: schedule for: {stripped[:30]}")
        return {"intent": "schedule", "parameters": {}}

    if DOC_STRONG_PATTERNS.search(stripped):
        logger.info(f"Fast intent: document_query for: {stripped[:30]}")
        return {"intent": "document_query", "parameters": {}}

    if SQL_STRONG_PATTERNS.search(stripped):
        logger.info(f"Fast intent: sql for: {stripped[:30]}")
        return {"intent": "sql", "parameters": {"question": stripped}}

    # --- Short messages without clear keywords → check patterns first, then chat ---
    if len(stripped.split()) <= 3:
        # Short messages still might match strong patterns (e.g. "save as report", "pdf")
        # Pattern checks above already ran, so if we're here, it's genuinely chat
        logger.info(f"Fast intent: chat (short message) for: {stripped[:30]}")
        return {"intent": "chat", "parameters": {}}

    # --- Ambiguous messages: use Gemini LLM ---
    try:
        prompt = f"""Classify the user's intent into exactly ONE of these categories:
- "sql": User wants to query data, see statistics, get numbers, generate charts, or ask about database content.
- "email": User wants to draft, send, or manage an email.
- "report": User wants to generate/export/save a PDF report from previous results.
- "document_query": User wants to ask questions about uploaded documents/files.
- "schedule": User wants to set up a recurring/scheduled report or alert.
- "chat": General conversation, greetings, or anything that doesn't fit above.

RULES:
1. If input mentions specific data (districts, sales, revenue, counts, years, etc.), classify as "sql".
2. Only classify as "report" for pure report generation requests.
3. Greetings and small talk are always "chat".

Return ONLY a valid JSON object: {{"intent": "<category>", "parameters": {{}}}}

User input: "{user_input}"
"""

        response = gemini_model.generate_content(prompt)
        text = response.text.strip()

        # Clean markdown code blocks
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        result = json.loads(text)
        intent = result.get("intent", "chat")

        if intent not in INTENTS:
            intent = "chat"

        logger.info(f"LLM intent: {intent} for: {user_input[:50]}...")
        return {"intent": intent, "parameters": result.get("parameters", {})}

    except (json.JSONDecodeError, Exception) as e:
        logger.warning(f"Intent detection failed: {e}, using fallback")
        return {"intent": "chat", "parameters": {}}
