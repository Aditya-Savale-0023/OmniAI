"""Pydantic schemas for document and RAG endpoints."""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    chunk_count: int
    embedded: bool
    created_at: datetime


class DocumentQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


class DocumentQueryResponse(BaseModel):
    status: str = "success"
    answer: str = ""
    sources: list[dict] = []  # [{filename, chunk_text, relevance_score}]
    error: Optional[str] = None


class PinCreateRequest(BaseModel):
    title: str = Field("Untitled", max_length=255)
    pin_type: str = Field("chart", pattern="^(chart|report)$")
    data: Optional[dict] = None
    query: Optional[str] = None
    dashboard_id: Optional[str] = None  # If None, pins to default "General" dashboard


class PinResponse(BaseModel):
    id: str
    title: str
    pin_type: str
    data: Optional[dict] = None
    query: Optional[str] = None
    dashboard_id: Optional[str] = None
    created_at: datetime
