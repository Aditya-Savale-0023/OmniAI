"""Email Draft model for the approval workflow."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey
from database import Base


class EmailDraft(Base):
    __tablename__ = "email_drafts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True)
    to_email = Column(String(255), nullable=True)
    subject = Column(String(500), default="No Subject")
    body = Column(Text, default="")
    attachments = Column(JSON, nullable=True)  # List of file paths
    status = Column(String(20), default="draft")  # draft | approved | sent
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
