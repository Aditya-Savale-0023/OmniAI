"""
Schedules Router — CRUD for scheduled reports.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from schemas.schedule import ScheduleCreateRequest, ScheduleUpdateRequest
from services import scheduler_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/schedules", tags=["schedules"])


@router.post("/parse")
async def parse_schedule_description(body: dict):
    """Parse a natural language schedule description into structured fields."""
    description = body.get("description", "")
    if not description:
        return {"status": "error", "error": "No description provided"}
    parsed = await scheduler_service.parse_natural_schedule(description)
    return {"status": "success", "parsed": parsed}


@router.post("")
async def create_schedule(request: ScheduleCreateRequest, db: AsyncSession = Depends(get_db)):
    """Create a new scheduled report."""
    query_text = request.query_text or ""
    sql_query = request.sql_query or ""
    cron_expr = request.cron_expression

    # If no cron/query provided, use AI to parse the description
    if not cron_expr or (not sql_query and not query_text):
        parsed = await scheduler_service.parse_natural_schedule(request.description or request.name)
        cron_expr = cron_expr or parsed.get("cron_expression", "0 9 * * 1")
        query_text = query_text or parsed.get("query_text", "")
        sql_query = sql_query or parsed.get("sql_query", "")

    schedule = await scheduler_service.create_schedule(
        name=request.name,
        cron_expression=cron_expr,
        recipient_email=request.recipient_email,
        report_title=request.report_title,
        db=db,
        query_text=query_text,
        sql_query=sql_query,
    )
    return {"status": "success", "schedule": schedule}


@router.get("")
async def list_schedules(db: AsyncSession = Depends(get_db)):
    """List all schedules."""
    schedules = await scheduler_service.list_schedules(db)
    return {"status": "success", "schedules": schedules}


@router.put("/{schedule_id}")
async def update_schedule(schedule_id: str, request: ScheduleUpdateRequest, db: AsyncSession = Depends(get_db)):
    """Update a schedule."""
    try:
        schedule = await scheduler_service.update_schedule(schedule_id, request.model_dump(exclude_none=True), db)
        return {"status": "success", "schedule": schedule}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{schedule_id}")
async def delete_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a schedule."""
    success = await scheduler_service.delete_schedule(schedule_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"status": "success", "message": "Schedule deleted"}


@router.post("/{schedule_id}/toggle")
async def toggle_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    """Toggle schedule active/inactive."""
    try:
        schedule = await scheduler_service.toggle_schedule(schedule_id, db)
        return {"status": "success", "schedule": schedule}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
