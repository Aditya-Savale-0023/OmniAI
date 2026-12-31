"""Document model for RAG over uploaded files."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer, Boolean
from database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String(255), nullable=False)  # Stored filename
    original_filename = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    file_type = Column(String(10), nullable=False)  # pdf | docx | txt
    file_size = Column(Integer, default=0)  # bytes
    chunk_count = Column(Integer, default=0)
    embedded = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
