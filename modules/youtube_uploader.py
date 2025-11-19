import json
import logging
import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger("youtube")

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]


def get_youtube_credentials_with_refresh_token(client_id, client_secret, refresh_token):
    """Return valid YouTube OAuth credentials from refresh token only."""
    creds = Credentials(
        None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=YOUTUBE_SCOPES
    )
    creds.refresh(Request())
    return creds


def upload_to_youtube(
    video_path,
    title,
    description,
    tags,
    privacy_status="private",
    category_id="22",        # NEW
    publish_at=None          # NEW (ISO8601 UTC, e.g. "2025-11-20T15:00:00Z")
):
    """Upload to YouTube using ONLY refresh token, with category + scheduling."""
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    client_id = os.environ.get("CLIENT_ID")
    client_secret = os.environ.get("CLIENT_SECRET")
    if not refresh_token:
        raise ValueError("refresh_token is required for YouTube upload")

    creds = get_youtube_credentials_with_refresh_token(
        client_id=client_id,
        client_secret=client_secret,
        refresh_token=refresh_token
    )

    youtube = build("youtube", "v3", credentials=creds)

    # --- Build status object ---
    status_obj = {
        "privacyStatus": privacy_status,
        "selfDeclaredMadeForKids": False
    }

    # Scheduling allowed only if privacy=private
    if publish_at:
        status_obj["privacyStatus"] = "private"  # MUST be private
        status_obj["publishAt"] = publish_at

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": category_id          # NEW
        },
        "status": status_obj
    }

    media = MediaFileUpload(
        video_path,
        chunksize=-1,
        resumable=True,
        mimetype="video/mp4"
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info(f"Upload progress: {int(status.progress() * 100)}%")

    return response["id"]
