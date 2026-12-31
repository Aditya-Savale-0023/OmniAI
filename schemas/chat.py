"""Pydantic schemas for chat and conversation endpoints."""

from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime


# --- Request Schemas ---

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    conversation_id: Optional[str] = None
    enable_tts: bool = False


# --- Response Schemas ---

class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    metadata: Optional[dict[str, Any]] = None
    created_at: datetime


class ConversationResponse(BaseModel):
    id: str
    title: str
    summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []


class ChatResponse(BaseModel):
    status: str = "success"
    text: str = ""
    conversation_id: str = ""
    intent: str = "chat"
    # Optional fields depending on intent
    sql: Optional[str] = None
    data: Optional[list[dict]] = None
    chart_config: Optional[dict] = None  # Plotly JSON spec
    draft_id: Optional[str] = None
    draft: Optional[dict] = None
    report_preview: Optional[dict] = None
    pdf_path: Optional[str] = None
    audio_url: Optional[str] = None
    error: Optional[str] = None
    # Multi-chart support
    charts: Optional[list[dict]] = None
    summary: Optional[str] = None
    show_table: bool = False
    pin_option: bool = False
    schedule: Optional[dict] = None
