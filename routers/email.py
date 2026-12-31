"""
Email Router — Draft CRUD, AI modification, attachments, and send endpoints.
"""

import os
import logging
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from schemas.email import EmailModifyRequest, EmailUpdateRequest, EmailCreateRequest, AttachReportRequest
from services import email_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["email"])

UPLOAD_ATTACHMENTS_DIR = "uploads/attachments"
os.makedirs(UPLOAD_ATTACHMENTS_DIR, exist_ok=True)


@router.get("/drafts")
async def list_drafts(status: str | None = None, db: AsyncSession = Depends(get_db)):
    """List all email drafts, optionally filtered by status."""
    drafts = await email_service.list_drafts(db, status_filter=status)
    return {"status": "success", "drafts": drafts}


@router.post("/drafts")
async def create_draft(request: EmailCreateRequest, db: AsyncSession = Depends(get_db)):
    """Create a new email draft manually."""
    draft = await email_service.create_draft(request.model_dump(), db)
    return {"status": "success", "draft": draft}


@router.get("/drafts/{draft_id}")
async def get_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    """Get a specific draft."""
    try:
        draft = await email_service.get_draft(draft_id, db)
        return {"status": "success", "draft": draft}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/drafts/{draft_id}")
async def update_draft(draft_id: str, request: EmailUpdateRequest, db: AsyncSession = Depends(get_db)):
    """Manually update draft fields."""
    try:
        draft = await email_service.update_draft(draft_id, request.model_dump(exclude_none=True), db)
        return {"status": "success", "draft": draft}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/drafts/{draft_id}/modify")
async def modify_draft(draft_id: str, request: EmailModifyRequest, db: AsyncSession = Depends(get_db)):
    """AI-modify a draft with instructions."""
    try:
        draft = await email_service.modify_draft(draft_id, request.instructions, db)
        return {"status": "success", "draft": draft}
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/drafts/{draft_id}/send")
async def send_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    """Approve and send a draft."""
    try:
        result = await email_service.send_draft(draft_id, db)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/drafts/{draft_id}/attachments/upload")
async def upload_attachment(draft_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Upload a file from device and attach to a draft."""
    # Save to disk
    safe_name = file.filename.replace(" ", "_")
    file_path = os.path.join(UPLOAD_ATTACHMENTS_DIR, f"{draft_id}_{safe_name}")
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        result = await email_service.add_attachment(draft_id, file_path, db)
        return {"status": "success", **result}
    except Exception as e:
        # Cleanup on failure
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/drafts/{draft_id}/attachments/report")
async def attach_report(draft_id: str, request: AttachReportRequest, db: AsyncSession = Depends(get_db)):
    """Attach a system-generated report PDF to a draft."""
    report_path = os.path.join("reports", request.report_filename)
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="Report file not found")

    try:
        result = await email_service.add_attachment(draft_id, report_path, db)
        return {"status": "success", **result}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/drafts/{draft_id}/attachments/{filename}")
async def remove_attachment(draft_id: str, filename: str, db: AsyncSession = Depends(get_db)):
    """Remove an attachment from a draft."""
    try:
        result = await email_service.remove_attachment(draft_id, filename, db)
        return {"status": "success", **result}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/drafts/{draft_id}")
async def delete_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a draft."""
    success = await email_service.delete_draft(draft_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"status": "success", "message": "Draft deleted"}
