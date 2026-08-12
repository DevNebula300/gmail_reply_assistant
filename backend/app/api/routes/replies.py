import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.api.routes.threads import _build_thread_context
from app.db.database import get_db
from app.dependencies import check_rate_limit, get_current_user
from app.models.metric import MetricEvent
from app.models.preference import Preference
from app.schemas import (
    GenerateRepliesRequest,
    GenerateRepliesResponse,
    Length,
    RewriteDraftRequest,
    StyleProfile,
    Tone,
    UserSession,
)
from app.services.ai import generate_suggestions
from app.services.ai import rewrite_draft as ai_rewrite_draft
from app.services.gmail import build_gmail_service, fetch_raw_thread, get_credentials_for_user

router = APIRouter(prefix="/replies", tags=["replies"])


@router.post(
    "/generate",
    response_model=GenerateRepliesResponse,
    dependencies=[Depends(check_rate_limit)],
)
async def generate_replies(
    payload: GenerateRepliesRequest,
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    credentials = await get_credentials_for_user(user.user_id, db)
    service = build_gmail_service(credentials)
    raw = fetch_raw_thread(service, payload.thread_id)
    thread_ctx = _build_thread_context(raw)

    result = await db.execute(select(Preference).where(Preference.user_id == user.user_id))
    pref = result.scalars().first()

    style_profile = StyleProfile()
    if pref:
        style_profile = StyleProfile(
            default_tone=pref.default_tone or Tone.PROFESSIONAL,
            default_length=pref.default_length or Length.MEDIUM,
            greeting=pref.greeting,
            sign_off=pref.sign_off,
            formality=pref.formality,
            directness=pref.directness,
            phrases_to_avoid=pref.phrases_to_avoid or [],
        )

    suggestions = await generate_suggestions(thread_ctx, payload, style_profile)

    db.add(
        MetricEvent(
            event_type="ai_generation",
            user_id=user.user_id,
            metadata_={"thread_id": payload.thread_id, "suggestions_count": len(suggestions)},
        )
    )

    for s in suggestions:
        if s.warnings:
            db.add(
                MetricEvent(
                    event_type="safety_flag",
                    user_id=user.user_id,
                    metadata_={
                        "suggestion_id": s.id,
                        "warnings": [{"code": w.code, "message": w.message} for w in s.warnings],
                    },
                )
            )

    await db.commit()

    return GenerateRepliesResponse(
        request_id=f"req_{uuid.uuid4().hex[:12]}",
        suggestions=suggestions,
        thread_fingerprint=payload.thread_fingerprint,
    )


@router.post("/rewrite")
async def rewrite_draft(
    payload: RewriteDraftRequest,
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await ai_rewrite_draft(payload)
    db.add(
        MetricEvent(
            event_type="draft_rewritten",
            user_id=user.user_id,
            metadata_={
                "mode": payload.mode.value if hasattr(payload.mode, "value") else payload.mode
            },
        )
    )
    await db.commit()
    return result
