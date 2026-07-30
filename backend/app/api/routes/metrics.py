from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.database import get_db
from app.dependencies import get_current_user
from app.models.metric import MetricEvent
from app.schemas import UserSession

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/dashboard")
async def get_metrics_dashboard(
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns aggregated metrics for the dashboard.
    """
    ai_gen_count = await db.scalar(
        select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "ai_generation")
    )
    safety_flag_count = await db.scalar(
        select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "safety_flag")
    )
    return {
        "status": "success",
        "data": {
            "ai_generations_total": ai_gen_count or 0,
            "safety_flags_total": safety_flag_count or 0,
        },
    }
