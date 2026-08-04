from __future__ import annotations

import logging
from datetime import UTC
import base64
from email.message import EmailMessage


from fastapi import HTTPException
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config import get_settings
from app.models.oauth_token import OAuthToken
from app.security import decrypt_token, encrypt_token

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


async def get_credentials_for_user(user_id: str, db: AsyncSession) -> Credentials:
    """Load, (optionally refresh), and return Google OAuth credentials.

    Raises
    ------
    HTTPException(401)  — user has no stored token (not connected to Gmail).
    HTTPException(401)  — stored token cannot be refreshed.
    """
    settings = get_settings()

    result = await db.execute(select(OAuthToken).where(OAuthToken.user_id == user_id))
    token_row: OAuthToken | None = result.scalars().first()

    if not token_row:
        raise HTTPException(
            status_code=401,
            detail="Gmail not connected. Please complete the OAuth flow first.",
        )

    refresh_token: str | None = None
    if token_row.refresh_token:
        try:
            refresh_token = decrypt_token(token_row.refresh_token)
        except Exception:
            logger.warning("Could not decrypt refresh token for user %s", user_id)

    credentials = Credentials(
        token=token_row.access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=settings.gmail_scope_list,
    )
    if credentials.expired or not credentials.valid:
        if not refresh_token:
            raise HTTPException(
                status_code=401,
                detail="Access token expired and no refresh token available. Re-authenticate.",
            )
        try:
            credentials.refresh(GoogleRequest())
        except Exception as exc:
            logger.error("Token refresh failed for user %s: %s", user_id, exc)
            raise HTTPException(
                status_code=401,
                detail="Failed to refresh Gmail access token. Re-authenticate.",
            ) from exc
        token_row.access_token = credentials.token
        if credentials.expiry:
            token_row.expires_at = credentials.expiry.replace(tzinfo=UTC)
        if credentials.refresh_token:
            token_row.refresh_token = encrypt_token(credentials.refresh_token)
        await db.commit()
        logger.info("Refreshed access token for user %s", user_id)

    return credentials


def build_gmail_service(credentials: Credentials):
    """Build and return a Gmail API service resource."""
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)


def fetch_raw_thread(service, thread_id: str) -> dict:
    """Fetch a full Gmail thread.

    Parameters
    ----------
    service:
        Gmail API resource built by :func:`build_gmail_service`.
    thread_id:
        Gmail thread ID (as provided by the extension via the URL/DOM).

    Returns
    -------
    dict
        Raw Gmail API ``Thread`` resource with ``format=full`` MIME payloads.

    Raises
    ------
    HTTPException(404)  — thread not found or not accessible.
    HTTPException(502)  — unexpected Gmail API error.
    """
    try:
        return service.users().threads().get(userId="me", id=thread_id, format="full").execute()
    except HttpError as exc:
        if exc.resp.status == 404:
            raise HTTPException(
                status_code=404,
                detail=f"Thread '{thread_id}' not found.",
            ) from exc
        logger.error("Gmail API error fetching thread %s: %s", thread_id, exc)
        raise HTTPException(
            status_code=502,
            detail="Gmail API returned an unexpected error.",
        ) from exc


def upsert_gmail_draft(service, thread_id: str, body: str, draft_id: str | None = None) -> str:
    """Create or update a Gmail draft in the specified thread."""
    thread = fetch_raw_thread(service, thread_id)
    messages = thread.get("messages", [])
    if not messages:
        raise HTTPException(status_code=400, detail="Thread is empty")

    last_message = messages[-1]
    headers_list = last_message.get("payload", {}).get("headers", [])
    headers = {h["name"].lower(): h["value"] for h in headers_list}

    msg = EmailMessage()
    
    html_body = body.replace("\n", "<br>") if "<" not in body else body
    msg.set_content(html_body, subtype="html")

    subject = headers.get("subject", "")
    if subject and not subject.lower().startswith("re:"):
        subject = "Re: " + subject
    if subject:
        msg["Subject"] = subject

    reply_to = headers.get("reply-to")
    sender = headers.get("from")
    if reply_to:
        msg["To"] = reply_to
    elif sender:
        msg["To"] = sender

    msg_id = headers.get("message-id")
    if msg_id:
        msg["In-Reply-To"] = msg_id
        references = headers.get("references", "")
        msg["References"] = f"{references} {msg_id}".strip()

    raw_msg = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

    draft_body = {
        "message": {
            "threadId": thread_id,
            "raw": raw_msg
        }
    }

    try:
        if draft_id:
            draft = service.users().drafts().update(userId="me", id=draft_id, body=draft_body).execute()
        else:
            draft = service.users().drafts().create(userId="me", body=draft_body).execute()
        return draft["id"]
    except HttpError as exc:
        logger.error("Gmail API error upserting draft: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Gmail API returned an unexpected error while saving draft.",
        ) from exc

