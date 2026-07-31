"""Draft routes — Phase 5: Gmail draft create/update."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies import get_current_user
from app.models.metric import MetricEvent
from app.schemas import UpsertDraftRequest, UpsertDraftResponse, UserSession

router = APIRouter(prefix="/drafts", tags=["replies"])


@router.post("", response_model=UpsertDraftResponse)
async def upsert_draft(
    payload: UpsertDraftRequest,
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UpsertDraftResponse:
    draft_id = payload.draft_id or f"draft_{uuid.uuid4().hex[:12]}"
    
    db.add(
        MetricEvent(
            event_type="draft_created",
            user_id=user.user_id,
            metadata_={"thread_id": payload.thread_id, "draft_id": draft_id},
        )
    )
    await db.commit()
    
    return UpsertDraftResponse(draft_id=draft_id, thread_id=payload.thread_id)
