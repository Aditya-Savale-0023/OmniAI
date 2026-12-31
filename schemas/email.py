"""Pydantic schemas for email endpoints."""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime


class EmailDraftRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    to_email: Optional[str] = None


class EmailDraftResponse(BaseModel):
    id: str
    to_email: Optional[str] = None
    subject: str
    body: str
    attachments: Optional[list[str]] = None
    status: str  # draft | approved | sent
    created_at: datetime
    updated_at: datetime


class EmailModifyRequest(BaseModel):
    instructions: str = Field(..., min_length=1)


class EmailSendRequest(BaseModel):
    to_email: str
    subject: str
    body: str
    attachments: Optional[list[str]] = None


class EmailUpdateRequest(BaseModel):
    to_email: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class EmailCreateRequest(BaseModel):
    to_email: Optional[str] = None
    subject: Optional[str] = "No Subject"
    body: Optional[str] = ""


class AttachReportRequest(BaseModel):
    report_filename: str = Field(..., min_length=1)
