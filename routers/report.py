"""
Report Router — PDF generation and download.
"""

import os
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from schemas.report import ReportGenerateRequest
from services import report_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/report", tags=["report"])


@router.post("/generate")
async def generate_report(request: ReportGenerateRequest):
    """Generate or preview a PDF report from the last query results."""
    result = report_service.generate_report(title=request.title, confirm=request.confirm)
    return result


@router.get("/list")
async def list_reports():
    """List all stored PDF reports for attachment picker."""
    reports = report_service.list_stored_reports()
    return {"status": "success", "reports": reports}


@router.get("/download/{filename}")
async def download_report(filename: str):
    """Download a generated PDF report."""
    file_path = os.path.join("reports", filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/pdf",
    )
