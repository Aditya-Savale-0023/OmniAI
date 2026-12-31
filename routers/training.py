"""
Training Router — API endpoints for Vanna model training management.
Provides on/off training capability: add question-SQL pairs, documentation,
DDL, view stored training data, and remove entries.
"""

import logging
from fastapi import APIRouter, HTTPException

from schemas.training import (
    TrainQuestionSQLRequest,
    TrainDocumentationRequest,
    TrainDDLRequest,
    TrainBulkRequest,
    RemoveTrainingRequest,
    TrainingResponse,
)
from services import training_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/training", tags=["training"])


@router.post("/question-sql", response_model=TrainingResponse)
async def train_question_sql(request: TrainQuestionSQLRequest):
    """Train Vanna with a single question-SQL pair."""
    result = training_service.train_question_sql(request.question, request.sql)
    return result


@router.post("/documentation", response_model=TrainingResponse)
async def train_documentation(request: TrainDocumentationRequest):
    """Train Vanna with documentation / business context."""
    result = training_service.train_documentation(request.documentation)
    return result


@router.post("/ddl", response_model=TrainingResponse)
async def train_ddl(request: TrainDDLRequest):
    """Train Vanna with a DDL statement."""
    result = training_service.train_ddl(request.ddl)
    return result


@router.post("/bulk", response_model=TrainingResponse)
async def train_bulk(request: TrainBulkRequest):
    """Train Vanna with multiple question-SQL pairs at once."""
    pairs = [{"question": p.question, "sql": p.sql} for p in request.pairs]
    result = training_service.train_bulk(pairs)
    return result


@router.get("/data")
async def get_training_data():
    """Retrieve all training data stored in Vanna's vector DB."""
    data = training_service.get_training_data()
    return {"status": "success", "data": data, "count": len(data)}


@router.get("/log")
async def get_training_log():
    """Retrieve the session training log (in-memory)."""
    log = training_service.get_training_log()
    return {"status": "success", "log": log, "count": len(log)}


@router.delete("/remove")
async def remove_training_entry(request: RemoveTrainingRequest):
    """Remove a specific training entry by ID."""
    result = training_service.remove_training_data(request.training_id)
    if result["status"] == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result
