"""
RAG Service — Document ingestion, embedding, and retrieval using ChromaDB.
Supports PDF, DOCX, and TXT files.
"""

import os
import logging
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from config import settings
from core.llm import gemini_model
from core.exceptions import DocumentError
from models.document import Document

logger = logging.getLogger(__name__)

# ChromaDB singleton
_chroma_client = None
_collection = None


def _get_collection():
    """Get or create the ChromaDB collection."""
    global _chroma_client, _collection
    if _collection is None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        os.makedirs(settings.CHROMA_PERSIST_DIR, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        _collection = _chroma_client.get_or_create_collection(
            name="omniai_documents",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(f"ChromaDB collection initialized with {_collection.count()} vectors")
    return _collection


def _extract_text(file_path: str, file_type: str) -> str:
    """Extract text from a document file."""
    if file_type == "txt":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    elif file_type == "pdf":
        try:
            import PyPDF2
            text_parts = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            return "\n".join(text_parts)
        except ImportError:
            raise DocumentError("PyPDF2 not installed. Run: pip install PyPDF2")

    elif file_type in ("docx", "doc"):
        try:
            import docx
            doc = docx.Document(file_path)
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except ImportError:
            raise DocumentError("python-docx not installed. Run: pip install python-docx")

    else:
        raise DocumentError(f"Unsupported file type: {file_type}")


def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start += chunk_size - overlap
    return chunks


def _embed_text(text: str) -> list[float]:
    """Generate embedding using Gemini."""
    import google.generativeai as genai
    result = genai.embed_content(
        model="models/gemini-embedding-001",
        content=text,
        task_type="RETRIEVAL_DOCUMENT",
    )
    return result["embedding"]


def _embed_query(text: str) -> list[float]:
    """Generate query embedding."""
    import google.generativeai as genai
    result = genai.embed_content(
        model="models/gemini-embedding-001",
        content=text,
        task_type="RETRIEVAL_QUERY",
    )
    return result["embedding"]


async def ingest_document(doc_id: str, file_path: str, file_type: str, db: AsyncSession) -> int:
    """Chunk, embed, and store a document in ChromaDB."""
    collection = _get_collection()

    # Extract text
    text = _extract_text(file_path, file_type)
    if not text.strip():
        raise DocumentError("No text could be extracted from the document")

    # Chunk
    chunks = _chunk_text(text)
    logger.info(f"Document {doc_id}: extracted {len(chunks)} chunks")

    # Embed and store
    for i, chunk in enumerate(chunks):
        chunk_id = f"{doc_id}_chunk_{i}"
        try:
            embedding = _embed_text(chunk)
            collection.add(
                ids=[chunk_id],
                embeddings=[embedding],
                documents=[chunk],
                metadatas=[{"doc_id": doc_id, "chunk_index": i, "file_path": file_path}],
            )
        except Exception as e:
            logger.error(f"Failed to embed chunk {i}: {e}")

    # Update document record
    doc = await db.get(Document, doc_id)
    if doc:
        doc.chunk_count = len(chunks)
        doc.embedded = True

    # Verify the collection count after adding
    final_count = collection.count()
    logger.info(f"Document {doc_id} ingested: {len(chunks)} chunks embedded. Collection now has {final_count} vectors")
    return len(chunks)


async def query_documents(question: str) -> dict:
    """Query documents using RAG — retrieve relevant chunks and generate answer."""
    collection = _get_collection()

    if collection.count() == 0:
        return {
            "status": "error",
            "answer": "No documents have been uploaded yet. Please upload documents first.",
            "sources": [],
        }

    try:
        # Embed query
        query_embedding = _embed_query(question)

        # Retrieve top-k chunks
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=5,
            include=["documents", "metadatas", "distances"],
        )

        if not results["documents"] or not results["documents"][0]:
            return {
                "status": "success",
                "answer": "I couldn't find relevant information in the uploaded documents.",
                "sources": [],
            }

        # Build context from retrieved chunks
        chunks = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        context = "\n\n---\n\n".join(chunks)

        # Generate answer using Gemini
        prompt = (
            "You are a helpful AI assistant. Answer the question based on the provided document context.\n"
            "If the answer is not in the context, say so clearly.\n"
            "Cite specific parts of the documents when possible.\n\n"
            f"Document Context:\n{context}\n\n"
            f"Question: {question}\n\nAnswer:"
        )

        response = gemini_model.generate_content(prompt)
        answer = response.text.strip()

        # Build sources list
        sources = []
        for meta, dist in zip(metadatas, distances):
            sources.append({
                "doc_id": meta.get("doc_id", ""),
                "chunk_index": meta.get("chunk_index", 0),
                "relevance_score": round(1 - dist, 3),  # Convert distance to similarity
            })

        return {
            "status": "success",
            "answer": answer,
            "sources": sources,
        }

    except Exception as e:
        logger.error(f"Document query failed: {e}")
        return {"status": "error", "answer": f"Query failed: {e}", "sources": []}


async def delete_document_vectors(doc_id: str):
    """Remove all vectors for a document from ChromaDB."""
    try:
        collection = _get_collection()
        # Get all chunk IDs for this document
        results = collection.get(where={"doc_id": doc_id})
        if results["ids"]:
            collection.delete(ids=results["ids"])
            logger.info(f"Deleted {len(results['ids'])} vectors for document {doc_id}")
    except Exception as e:
        logger.error(f"Failed to delete vectors for {doc_id}: {e}")
