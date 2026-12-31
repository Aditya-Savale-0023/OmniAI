"""FastAPI dependencies for dependency injection."""

from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db


# Re-export get_db for use as Depends(get_db)
__all__ = ["get_db"]
