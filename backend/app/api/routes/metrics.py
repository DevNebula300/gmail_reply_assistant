from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.database import get_db
from app.models.metric import MetricEvent

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/dashboard")
async def get_metrics_dashboard(
    db: AsyncSession = Depends(get_db),
):
    """
    Returns aggregated metrics for the dashboard.
    """
    try:
        ai_gen_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "ai_generation")
        )
        safety_flag_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "safety_flag")
        )
        draft_created_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "draft_created")
        )
        style_profile_updated_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(
                MetricEvent.event_type == "style_profile_updated"
            )
        )
    except Exception:
        ai_gen_count = 0
        safety_flag_count = 0
        draft_created_count = 0
        style_profile_updated_count = 0

    return {
        "status": "success",
        "data": {
            "ai_generations_total": ai_gen_count or 0,
            "safety_flags_total": safety_flag_count or 0,
            "drafts_created_total": draft_created_count or 0,
            "style_profiles_updated_total": style_profile_updated_count or 0,
        },
    }
