"""Dashboard and Pin models for multi-dashboard chart management."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import Base

# Default dashboard ID — always "general"
DEFAULT_DASHBOARD_ID = "general"


class Dashboard(Base):
    __tablename__ = "dashboards"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    icon = Column(String(20), default="bar-chart")  # Icon name (e.g., 'bar-chart', 'chart-pie')
    created_at = Column(DateTime, default=datetime.utcnow)

    pins = relationship("Pin", back_populates="dashboard", cascade="all, delete-orphan")


class Pin(Base):
    __tablename__ = "pins"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dashboard_id = Column(String(36), ForeignKey("dashboards.id"), nullable=False, default=DEFAULT_DASHBOARD_ID)
    title = Column(String(255), default="Untitled")
    pin_type = Column(String(20), default="chart")  # chart | report
    data = Column(JSON, nullable=True)  # Plotly chart data + layout
    query = Column(Text, nullable=True)  # Original SQL query
    created_at = Column(DateTime, default=datetime.utcnow)

    dashboard = relationship("Dashboard", back_populates="pins")
