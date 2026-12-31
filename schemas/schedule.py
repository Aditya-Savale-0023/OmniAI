"""Pydantic schemas for schedule endpoints."""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ScheduleCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field("", description="Natural language description for AI parsing")
    query_text: Optional[str] = None  # NL question like "total recharge by district"
    sql_query: Optional[str] = None   # Optional pre-written SQL
    cron_expression: Optional[str] = None
    recipient_email: str
    report_title: str = "Scheduled Report"


class ScheduleResponse(BaseModel):
    id: str
    name: str
    query_text: Optional[str] = None
    sql_query: Optional[str] = None
    cron_expression: str
    recipient_email: str
    report_title: str
    is_active: bool
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    created_at: datetime


class ScheduleUpdateRequest(BaseModel):
    name: Optional[str] = None
    query_text: Optional[str] = None
    sql_query: Optional[str] = None
    cron_expression: Optional[str] = None
    recipient_email: Optional[str] = None
    report_title: Optional[str] = None
    is_active: Optional[bool] = None
