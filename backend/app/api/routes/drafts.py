"""Draft routes — Phase 5: Gmail draft create/update."""

import uuid

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies import get_current_user
from app.models.metric import MetricEvent
from app.schemas import UpsertDraftRequest, UpsertDraftResponse, UserSession
from app.services.gmail import build_gmail_service, get_credentials_for_user, upsert_gmail_draft

router = APIRouter(prefix="/drafts", tags=["replies"])


@router.post("", response_model=UpsertDraftResponse)
async def upsert_draft(
    payload: UpsertDraftRequest,
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UpsertDraftResponse:
    credentials = await get_credentials_for_user(user.user_id, db)
    service = build_gmail_service(credentials)

    draft_id = await run_in_threadpool(
        upsert_gmail_draft,
        service,
        payload.thread_id,
        payload.body,
        payload.draft_id,
    )

    db.add(
        MetricEvent(
            event_type="draft_created",
            user_id=user.user_id,
            metadata_={"thread_id": payload.thread_id, "draft_id": draft_id},
        )
    )
    await db.commit()

    return UpsertDraftResponse(draft_id=draft_id, thread_id=payload.thread_id)
