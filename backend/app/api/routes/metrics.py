from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config import get_settings
from app.db.database import get_db
from app.models.metric import MetricEvent
from app.models.preference import Preference

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/dashboard")
async def get_metrics_dashboard(
    db: AsyncSession = Depends(get_db),
):
    """
    Returns aggregated metrics for the dashboard.
    """
    settings = get_settings()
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
        draft_rewritten_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "draft_rewritten")
        )
        style_profile_updated_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(
                MetricEvent.event_type == "style_profile_updated"
            )
        )
        rate_limit_hit_count = await db.scalar(
            select(func.count(MetricEvent.id)).where(MetricEvent.event_type == "rate_limit_hit")
        )
        total_profiles = await db.scalar(select(func.count(Preference.id)))
        avg_formality = await db.scalar(select(func.avg(Preference.formality)))
        avg_directness = await db.scalar(select(func.avg(Preference.directness)))

        recent_events_result = await db.execute(
            select(MetricEvent).order_by(MetricEvent.timestamp.desc()).limit(10)
        )
        recent_events = recent_events_result.scalars().all()
        events_data = [
            {
                "id": event.id,
                "event_type": event.event_type,
                "user_id": event.user_id,
                "timestamp": event.timestamp.isoformat() if event.timestamp else None,
                "metadata": event.metadata_,
            }
            for event in recent_events
        ]
    except Exception:
        ai_gen_count = 0
        safety_flag_count = 0
        draft_created_count = 0
        draft_rewritten_count = 0
        style_profile_updated_count = 0
        rate_limit_hit_count = 0
        total_profiles = 0
        avg_formality = None
        avg_directness = None
        events_data = []

    return {
        "status": "success",
        "data": {
            "ai_generations_total": ai_gen_count or 0,
            "safety_flags_total": safety_flag_count or 0,
            "drafts_created_total": draft_created_count or 0,
            "drafts_rewritten_total": draft_rewritten_count or 0,
            "style_profiles_updated_total": style_profile_updated_count or 0,
            "rate_limit_hits_total": rate_limit_hit_count or 0,
            "rate_limit_per_hour": settings.rate_limit_generate_per_hour,
            "total_profiles_configured": total_profiles or 0,
            "average_formality": round(float(avg_formality), 1)
            if avg_formality is not None
            else None,
            "average_directness": round(float(avg_directness), 1)
            if avg_directness is not None
            else None,
            "recent_events": events_data,
        },
    }
