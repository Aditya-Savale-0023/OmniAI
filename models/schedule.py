"""Scheduled Report model for recurring SQL queries + email delivery."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Boolean
from database import Base


class ScheduledReport(Base):
    __tablename__ = "scheduled_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)  # "Weekly Sales Summary"
    query_text = Column(Text, nullable=True)     # Natural language: "total recharge by district for Maharashtra"
    sql_query = Column(Text, nullable=True)      # Optional — generated at runtime via Vanna if missing
    cron_expression = Column(String(100), nullable=False)  # "0 9 * * MON"
    recipient_email = Column(String(255), nullable=False)
    report_title = Column(String(255), default="Scheduled Report")
    is_active = Column(Boolean, default=True)
    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
