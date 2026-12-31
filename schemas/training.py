"""
Training Schemas — Request/response models for the training API.
"""

from pydantic import BaseModel, Field
from typing import Optional


class TrainQuestionSQLRequest(BaseModel):
    """Single question-SQL training pair."""
    question: str = Field(..., min_length=3, description="Natural language question")
    sql: str = Field(..., min_length=3, description="Corresponding SQL query")


class TrainDocumentationRequest(BaseModel):
    """Documentation / business context training."""
    documentation: str = Field(..., min_length=5, description="Documentation text or business rules")


class TrainDDLRequest(BaseModel):
    """DDL statement training."""
    ddl: str = Field(..., min_length=5, description="DDL statement (CREATE TABLE, etc.)")


class TrainBulkRequest(BaseModel):
    """Bulk question-SQL training pairs."""
    pairs: list[TrainQuestionSQLRequest] = Field(..., min_length=1)


class RemoveTrainingRequest(BaseModel):
    """Remove a training entry by ID."""
    training_id: str


class TrainingResponse(BaseModel):
    """Generic training response."""
    status: str
    message: str
    successes: Optional[int] = None
    failures: Optional[int] = None
    errors: Optional[list[str]] = None
