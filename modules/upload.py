import os
import logging
from pathlib import Path
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle

logger = logging.getLogger("pipeline.upload")

# OAuth 2.0 scopes
YOUTUBE_SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
DRIVE_SCOPES = ['https://www.googleapis.com/auth/drive.file']

def get_credentials(scopes, token_file='token.pickle', credentials_file='credentials.json'):
    """Get or refresh OAuth2 credentials for Google APIs."""
    creds = None
    token_path = Path(token_file)
    
    # Load existing token if available
    if token_path.exists():
        with open(token_path, 'rb') as token:
            creds = pickle.load(token)
    
    # Refresh or get new credentials if needed
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired credentials...")
            creds.refresh(Request())
        else:
            logger.info("Getting new credentials...")
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, scopes)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open(token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return creds


def upload_to_youtube(
    video_path: str,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "22",  # 22 = People & Blogs
    privacy_status: str = "private",  # private, unlisted, or public
    credentials_file: str = "credentials.json",
    token_file: str = "youtube_token.pickle"
) -> str:
    """Upload video to YouTube.
    
    Args:
        video_path: Path to video file
        title: Video title (max 100 chars)
        description: Video description (max 5000 chars)
        tags: List of tags (max 500 chars total)
        category_id: YouTube category ID (default: 22 = People & Blogs)
        privacy_status: "private", "unlisted", or "public"
        credentials_file: Path to OAuth2 credentials JSON
        token_file: Path to save OAuth2 token
    
    Returns:
        YouTube video ID
    """
    logger.info(f"Uploading to YouTube: {video_path}")
    
    # Get credentials
    creds = get_credentials(YOUTUBE_SCOPES, token_file, credentials_file)
    youtube = build('youtube', 'v3', credentials=creds)
    
    # Prepare video metadata
    body = {
        'snippet': {
            'title': title[:100],  # YouTube max title length
            'description': description[:5000],  # YouTube max description length
            'tags': tags,
            'categoryId': category_id
        },
        'status': {
            'privacyStatus': privacy_status,
            'selfDeclaredMadeForKids': False
        }
    }
    
    # Upload video
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype='video/mp4')
    
    request = youtube.videos().insert(
        part='snippet,status',
        body=body,
        media_body=media
    )
    
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info(f"Upload progress: {int(status.progress() * 100)}%")
    
    video_id = response['id']
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    logger.info(f"Video uploaded successfully: {video_url}")
    
    return video_id


def upload_to_drive(
    file_path: str,
    folder_id: str = None,
    file_name: str = None,
    credentials_file: str = "credentials.json",
    token_file: str = "drive_token.pickle"
) -> str:
    """Upload file to Google Drive.
    
    Args:
        file_path: Path to file to upload
        folder_id: Google Drive folder ID (optional, uses root if None)
        file_name: Custom filename (optional, uses original if None)
        credentials_file: Path to OAuth2 credentials JSON
        token_file: Path to save OAuth2 token
    
    Returns:
        Google Drive file ID
    """
    logger.info(f"Uploading to Google Drive: {file_path}")
    
    # Get credentials
    creds = get_credentials(DRIVE_SCOPES, token_file, credentials_file)
    drive = build('drive', 'v3', credentials=creds)
    
    # Prepare file metadata
    file_metadata = {
        'name': file_name or Path(file_path).name
    }
    
    if folder_id:
        file_metadata['parents'] = [folder_id]
    
    # Upload file
    media = MediaFileUpload(file_path, resumable=True, mimetype='video/mp4')
    
    request = drive.files().create(
        body=file_metadata,
        media_body=media,
        fields='id,webViewLink'
    )
    
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info(f"Upload progress: {int(status.progress() * 100)}%")
    
    file_id = response['id']
    web_link = response.get('webViewLink', f"https://drive.google.com/file/d/{file_id}/view")
    logger.info(f"File uploaded successfully: {web_link}")
    
    return file_id


def upload_video(
    video_path: str,
    title: str,
    description: str,
    tags: str,
    upload_youtube: bool = True,
    upload_drive: bool = True,
    youtube_privacy: str = "private",
    drive_folder_id: str = None
) -> dict:
    """Upload video to YouTube and/or Google Drive.
    
    Args:
        video_path: Path to video file
        title: Video title
        description: Video description
        tags: Comma-separated tags string
        upload_youtube: Upload to YouTube (default True)
        upload_drive: Upload to Google Drive (default True)
        youtube_privacy: YouTube privacy status (default "private")
        drive_folder_id: Google Drive folder ID (optional)
    
    Returns:
        Dict with upload results: {'youtube_id': str, 'drive_id': str, 'youtube_url': str, 'drive_url': str}
    """
    results = {}
    
    # Parse tags
    tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()]
    
    try:
        if upload_youtube:
            logger.info("Starting YouTube upload...")
            video_id = upload_to_youtube(
                video_path=video_path,
                title=title,
                description=description,
                tags=tag_list,
                privacy_status=youtube_privacy
            )
            results['youtube_id'] = video_id
            results['youtube_url'] = f"https://www.youtube.com/watch?v={video_id}"
    except Exception as e:
        logger.error(f"YouTube upload failed: {e}")
        results['youtube_error'] = str(e)
    
    try:
        if upload_drive:
            logger.info("Starting Google Drive upload...")
            file_id = upload_to_drive(
                file_path=video_path,
                folder_id=drive_folder_id
            )
            results['drive_id'] = file_id
            results['drive_url'] = f"https://drive.google.com/file/d/{file_id}/view"
    except Exception as e:
        logger.error(f"Google Drive upload failed: {e}")
        results['drive_error'] = str(e)
    
    return results
