"""
Dashboard Router — Multi-dashboard management with pin CRUD.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.pin import Dashboard, Pin, DEFAULT_DASHBOARD_ID
from schemas.document import PinCreateRequest, PinResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


# ──────────────────────────────────────────
# Dashboard CRUD
# ──────────────────────────────────────────

@router.get("/boards")
async def list_dashboards(db: AsyncSession = Depends(get_db)):
    """List all dashboards."""
    stmt = select(Dashboard).order_by(Dashboard.created_at.asc())
    result = await db.execute(stmt)
    boards = result.scalars().all()

    return {
        "status": "success",
        "dashboards": [
            {
                "id": b.id,
                "name": b.name,
                "description": b.description,
                "icon": b.icon,
                "created_at": b.created_at.isoformat(),
            }
            for b in boards
        ],
    }


@router.post("/boards")
async def create_dashboard(
    name: str,
    description: str = "",
    icon: str = "📊",
    db: AsyncSession = Depends(get_db),
):
    """Create a new dashboard."""
    # Check for duplicate name
    stmt = select(Dashboard).where(Dashboard.name == name)
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail=f"Dashboard '{name}' already exists")

    board = Dashboard(name=name, description=description, icon=icon)
    db.add(board)
    await db.flush()

    return {
        "status": "success",
        "message": f"Dashboard '{name}' created",
        "dashboard": {
            "id": board.id,
            "name": board.name,
            "description": board.description,
            "icon": board.icon,
            "created_at": board.created_at.isoformat(),
        },
    }


@router.put("/boards/{board_id}")
async def update_dashboard(
    board_id: str,
    name: str = None,
    description: str = None,
    icon: str = None,
    db: AsyncSession = Depends(get_db),
):
    """Update a dashboard's name, description, or icon."""
    board = await db.get(Dashboard, board_id)
    if not board:
        raise HTTPException(status_code=404, detail="Dashboard not found")

    if name is not None:
        board.name = name
    if description is not None:
        board.description = description
    if icon is not None:
        board.icon = icon

    return {
        "status": "success",
        "message": "Dashboard updated",
        "dashboard": {
            "id": board.id,
            "name": board.name,
            "description": board.description,
            "icon": board.icon,
        },
    }


@router.delete("/boards/{board_id}")
async def delete_dashboard(board_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a dashboard and all its pins. Cannot delete the default 'General' dashboard."""
    if board_id == DEFAULT_DASHBOARD_ID:
        raise HTTPException(status_code=400, detail="Cannot delete the default dashboard")

    board = await db.get(Dashboard, board_id)
    if not board:
        raise HTTPException(status_code=404, detail="Dashboard not found")

    await db.delete(board)
    return {"status": "success", "message": f"Dashboard '{board.name}' deleted"}


# ──────────────────────────────────────────
# Pin CRUD (now scoped to dashboards)
# ──────────────────────────────────────────

@router.post("/pins")
async def create_pin(request: PinCreateRequest, db: AsyncSession = Depends(get_db)):
    """Pin a chart or report to a dashboard."""
    dashboard_id = request.dashboard_id or DEFAULT_DASHBOARD_ID

    # Verify dashboard exists
    board = await db.get(Dashboard, dashboard_id)
    if not board:
        raise HTTPException(status_code=404, detail="Dashboard not found")

    pin = Pin(
        title=request.title,
        pin_type=request.pin_type,
        data=request.data,
        query=request.query,
        dashboard_id=dashboard_id,
    )
    db.add(pin)
    await db.flush()

    return {
        "status": "success",
        "message": f"Pinned to '{board.name}'",
        "pin": {
            "id": pin.id,
            "title": pin.title,
            "pin_type": pin.pin_type,
            "dashboard_id": pin.dashboard_id,
            "created_at": pin.created_at.isoformat(),
        },
    }


@router.get("/pins")
async def get_pins(
    dashboard_id: str = Query(None, description="Filter pins by dashboard ID"),
    db: AsyncSession = Depends(get_db),
):
    """Get pinned items, optionally filtered by dashboard."""
    stmt = select(Pin).order_by(Pin.created_at.desc())
    if dashboard_id:
        stmt = stmt.where(Pin.dashboard_id == dashboard_id)

    result = await db.execute(stmt)
    pins = result.scalars().all()

    return {
        "status": "success",
        "pins": [
            {
                "id": p.id,
                "title": p.title,
                "pin_type": p.pin_type,
                "data": p.data,
                "query": p.query,
                "dashboard_id": p.dashboard_id,
                "created_at": p.created_at.isoformat(),
            }
            for p in pins
        ],
    }


@router.delete("/pins/{pin_id}")
async def delete_pin(pin_id: str, db: AsyncSession = Depends(get_db)):
    """Remove a pin from a dashboard."""
    pin = await db.get(Pin, pin_id)
    if not pin:
        raise HTTPException(status_code=404, detail="Pin not found")
    await db.delete(pin)
    return {"status": "success", "message": "Pin removed"}


# ──────────────────────────────────────────
# Seed default dashboard
# ──────────────────────────────────────────

async def ensure_default_dashboard(db: AsyncSession):
    """Create the default 'General' dashboard if it doesn't exist."""
    existing = await db.get(Dashboard, DEFAULT_DASHBOARD_ID)
    if not existing:
        default = Dashboard(
            id=DEFAULT_DASHBOARD_ID,
            name="General",
            description="Default dashboard",
            icon="📊",
        )
        db.add(default)
        await db.commit()
        logger.info("Created default 'General' dashboard")
