"""
Documents Router — Upload, list, query (RAG), and delete endpoints.
"""

import os
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.document import Document
from schemas.document import DocumentQueryRequest, DocumentQueryResponse
from services import rag_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

UPLOAD_DIR = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "txt"}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Upload and ingest a document for RAG."""
    # Validate file type
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}. Allowed: {ALLOWED_EXTENSIONS}")

    # Save file
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_id = str(uuid.uuid4())
    stored_name = f"{file_id}.{ext}"
    file_path = os.path.join(UPLOAD_DIR, stored_name)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Create document record
    doc = Document(
        id=file_id,
        filename=stored_name,
        original_filename=file.filename,
        file_path=file_path,
        file_type=ext,
        file_size=len(content),
    )
    db.add(doc)
    await db.flush()

    # Ingest in background
    try:
        chunks = await rag_service.ingest_document(file_id, file_path, ext, db)
        return {
            "status": "success",
            "message": f"Document uploaded and indexed ({chunks} chunks)",
            "document": {
                "id": doc.id,
                "filename": doc.original_filename,
                "file_type": doc.file_type,
                "file_size": doc.file_size,
                "chunk_count": chunks,
                "embedded": True,
            },
        }
    except Exception as e:
        logger.error(f"Document ingestion failed: {e}")
        return {
            "status": "partial",
            "message": f"Document uploaded but indexing failed: {e}",
            "document": {
                "id": doc.id,
                "filename": doc.original_filename,
                "file_type": doc.file_type,
                "file_size": doc.file_size,
                "chunk_count": 0,
                "embedded": False,
            },
        }


@router.get("")
async def list_documents(db: AsyncSession = Depends(get_db)):
    """List all uploaded documents."""
    stmt = select(Document).order_by(Document.created_at.desc())
    result = await db.execute(stmt)
    docs = result.scalars().all()

    return {
        "status": "success",
        "documents": [
            {
                "id": d.id,
                "filename": d.original_filename,
                "file_type": d.file_type,
                "file_size": d.file_size,
                "chunk_count": d.chunk_count,
                "embedded": d.embedded,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
    }


@router.post("/query", response_model=DocumentQueryResponse)
async def query_documents(request: DocumentQueryRequest):
    """Query uploaded documents using RAG."""
    result = await rag_service.query_documents(request.question)
    return DocumentQueryResponse(**result)


@router.delete("/{document_id}")
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a document and its vectors."""
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete vectors
    await rag_service.delete_document_vectors(document_id)

    # Delete file
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    await db.delete(doc)
    return {"status": "success", "message": "Document deleted"}
