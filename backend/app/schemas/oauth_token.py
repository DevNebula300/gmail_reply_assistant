from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OAuthTokenBase(BaseModel):
    access_token: str
    expires_at: datetime


class OAuthTokenCreate(OAuthTokenBase):
    user_id: str
    refresh_token: str | None = None


class OAuthTokenUpdate(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    expires_at: datetime | None = None


class OAuthToken(OAuthTokenBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
