"""Shared FastAPI dependencies."""

import time

from fastapi import Depends, Header, HTTPException
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_db
from app.db.redis import get_redis
from app.models.metric import MetricEvent
from app.schemas import UserSession
from app.security import decode_access_token


async def get_optional_user(
    authorization: str | None = Header(default=None),
) -> UserSession | None:
    """Extract user from Bearer token, returns None if missing/invalid."""
    if not authorization or not authorization.startswith("Bearer "):
        return None

    token = authorization.removeprefix("Bearer ").strip()
    if not token or token == "invalid":
        return None

    decoded = decode_access_token(token)
    if not decoded:
        return None

    return UserSession(
        user_id=decoded.get("sub"),
        email=decoded.get("email"),
        gmail_connected=decoded.get("gmail_connected", False),
        display_name=decoded.get("name"),
    )


async def get_current_user(
    authorization: str | None = Header(default=None),
) -> UserSession:
    """Extract user from Bearer token, raises HTTP 401 if missing/invalid."""
    user = await get_optional_user(authorization)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_admin_user(
    user: UserSession = Depends(get_current_user),
) -> UserSession:
    """Extract user from Bearer token, raises HTTP 403 if not admin."""
    if user.email != "mindvista@admin.com":
        raise HTTPException(status_code=403, detail="Forbidden. Admin access required.")
    return user


async def check_rate_limit(
    user: UserSession = Depends(get_current_user),
    redis_client: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    limit = settings.rate_limit_generate_per_hour

    current_hour = int(time.time() // 3600)
    key = f"rate_limit:{user.user_id}:{current_hour}"

    try:
        current_count = await redis_client.incr(key)
        if current_count == 1:
            await redis_client.expire(key, 3600)

        if current_count > limit:
            db.add(MetricEvent(event_type="rate_limit_hit", user_id=user.user_id))
            await db.commit()
            raise HTTPException(
                status_code=429, detail=f"Rate limit exceeded. Maximum {limit} requests per hour."
            )
    except HTTPException:
        raise
    except Exception as e:
        import logging

        logging.getLogger(__name__).warning(
            f"Redis rate limit check failed: {e}. Bypassing rate limit."
        )
