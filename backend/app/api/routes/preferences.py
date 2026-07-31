"""User preferences — Phase 5: persist style profiles."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.database import get_db
from app.dependencies import get_current_user
from app.models.metric import MetricEvent
from app.models.preference import Preference
from app.schemas import Length, StyleProfile, Tone, UserSession

router = APIRouter(prefix="/preferences", tags=["preferences"])
_DEFAULT_PROFILE = StyleProfile(
    default_tone=Tone.PROFESSIONAL,
    default_length=Length.MEDIUM,
    greeting="Hi",
    sign_off="Best regards",
    formality=3,
    directness=3,
    phrases_to_avoid=[],
)


@router.get("/style", response_model=StyleProfile)
async def get_style_profile(
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StyleProfile:
    result = await db.execute(select(Preference).where(Preference.user_id == user.user_id))
    pref = result.scalars().first()
    if pref:
        return StyleProfile(
            default_tone=pref.default_tone,
            default_length=pref.default_length,
            greeting=pref.greeting,
            sign_off=pref.sign_off,
            formality=pref.formality,
            directness=pref.directness,
            phrases_to_avoid=pref.phrases_to_avoid or [],
        )
    return _DEFAULT_PROFILE


@router.put("/style", response_model=StyleProfile)
async def update_style_profile(
    profile: StyleProfile,
    user: UserSession = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StyleProfile:
    result = await db.execute(select(Preference).where(Preference.user_id == user.user_id))
    pref = result.scalars().first()
    if not pref:
        pref = Preference(user_id=user.user_id)
        db.add(pref)
    pref.default_tone = profile.default_tone
    pref.default_length = profile.default_length
    pref.greeting = profile.greeting
    pref.sign_off = profile.sign_off
    pref.formality = profile.formality
    pref.directness = profile.directness
    pref.phrases_to_avoid = profile.phrases_to_avoid
    
    db.add(MetricEvent(event_type="style_profile_updated", user_id=user.user_id))
    
    await db.commit()
    await db.refresh(pref)
    return profile
