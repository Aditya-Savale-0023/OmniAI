"""Pydantic schemas for report endpoints."""

from pydantic import BaseModel, Field
from typing import Optional


class ReportGenerateRequest(BaseModel):
    title: str = Field("Data Report", max_length=255)
    confirm: bool = False


class ReportPreviewResponse(BaseModel):
    title: str
    summary: Optional[str] = None
    sql: Optional[str] = None
    data_count: int = 0
    has_chart: bool = False


class ReportResponse(BaseModel):
    status: str
    preview: Optional[ReportPreviewResponse] = None
    pdf_path: Optional[str] = None
    text: str = ""
    error: Optional[str] = None
