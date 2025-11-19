import os
import mimetypes
import logging
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger("drive")

DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/drive"
]

def get_drive_credentials_with_refresh_token(client_id, client_secret, refresh_token):
    """Return valid Drive OAuth credentials from refresh token only."""
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=DRIVE_SCOPES
    )
    creds.refresh(Request())
    return creds


def create_drive_folder(drive, parent_id, folder_name):
    """Create a folder in Drive (or return existing one)."""
    query = f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder'"
    if parent_id:
        query += f" and '{parent_id}' in parents"

    results = drive.files().list(q=query, fields="files(id)").execute()
    files = results.get("files", [])

    if files:
        return files[0]["id"]

    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder"
    }
    if parent_id:
        metadata["parents"] = [parent_id]

    folder = drive.files().create(body=metadata, fields="id").execute()
    return folder["id"]


def upload_file(drive, file_path, parent_id):
    """Upload a single file to Google Drive."""
    file_name = os.path.basename(file_path)
    mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"

    metadata = {"name": file_name, "parents": [parent_id]}
    media = MediaFileUpload(file_path, resumable=True, mimetype=mime_type)

    request = drive.files().create(
        body=metadata,
        media_body=media,
        fields="id, webViewLink"
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info(f"{file_name} → {int(status.progress() * 100)}%")

    logger.info(f"Uploaded {file_name}: {response.get('webViewLink')}")
    return response["id"]


def upload_folder_to_drive(folder_path, drive_folder_name="Uploads", drive_parent_id=None):
    """Upload ALL FILES in a folder to Google Drive."""
    refresh_token = os.environ.get("DRIVE_REFRESH_TOKEN")
    client_id = os.environ.get("CLIENT_ID")
    client_secret = os.environ.get("CLIENT_SECRET")

    if not refresh_token:
        raise ValueError("DRIVE_REFRESH_TOKEN missing")

    # Authenticate
    creds = get_drive_credentials_with_refresh_token(
        client_id, client_secret, refresh_token
    )
    drive = build("drive", "v3", credentials=creds)

    # Create or find Drive folder
    target_folder_id = create_drive_folder(drive, drive_parent_id, drive_folder_name)

    uploaded = {}

    # Upload each file inside folder
    for file in os.listdir(folder_path):
        full_path = os.path.join(folder_path, file)
        if os.path.isfile(full_path):
            file_id = upload_file(drive, full_path, target_folder_id)
            uploaded[file] = file_id

    return uploaded
