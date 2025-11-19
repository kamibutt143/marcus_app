# YouTube & Google Drive Upload Setup

## Prerequisites

1. **Install required packages:**
```bash
pip install google-api-python-client google-auth-oauthlib google-auth-httplib2
```

## Setup Steps

### 1. Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing)
3. Enable APIs:
   - **YouTube Data API v3** (for YouTube uploads)
   - **Google Drive API** (for Drive uploads)

### 2. Create OAuth 2.0 Credentials

1. Go to **APIs & Services > Credentials**
2. Click **Create Credentials > OAuth 2.0 Client ID**
3. Configure OAuth consent screen (if first time):
   - User Type: **External**
   - App name: Your app name
   - Add your email as test user
4. Create OAuth Client ID:
   - Application type: **Desktop app**
   - Name: Marcus App Upload
5. Download the JSON file
6. Rename to `credentials.json` and place in project root

### 3. Configure Environment Variables

Add to your `.env` file:

```bash
# Upload Settings
ENABLE_YOUTUBE_UPLOAD=true
ENABLE_DRIVE_UPLOAD=true
YOUTUBE_PRIVACY=private     # private, unlisted, or public
DRIVE_FOLDER_ID=            # Optional: Google Drive folder ID
```

### 4. First Run Authorization

When you first run the upload, it will:
1. Open your browser for authentication
2. Ask you to authorize the app
3. Save tokens (`youtube_token.pickle`, `drive_token.pickle`)
4. Future runs will use saved tokens automatically

### 5. Get Google Drive Folder ID (Optional)

To upload to a specific folder:
1. Open Google Drive in browser
2. Navigate to desired folder
3. Copy the folder ID from URL: `https://drive.google.com/drive/folders/FOLDER_ID_HERE`
4. Add to `.env`: `DRIVE_FOLDER_ID=your_folder_id`

## Usage

The upload happens automatically after video generation if enabled:

```python
python3.11 main.py
```

Upload results will be logged:
- YouTube URL: `https://www.youtube.com/watch?v=VIDEO_ID`
- Drive URL: `https://drive.google.com/file/d/FILE_ID/view`

## Privacy Settings

YouTube privacy options:
- `private` - Only you can see (default)
- `unlisted` - Anyone with link can see
- `public` - Everyone can see

## Troubleshooting

**Authentication Issues:**
- Delete token files (`youtube_token.pickle`, `drive_token.pickle`)
- Run script again to re-authenticate

**Quota Exceeded:**
- YouTube: 10,000 units/day (1 upload = ~1,600 units)
- Drive: 750 GB/day upload limit

**Scope Errors:**
- Delete token files
- Check OAuth consent screen includes required scopes
- Re-authenticate

## File Structure
```
marcus_app/
├── credentials.json          # OAuth credentials (DO NOT COMMIT)
├── youtube_token.pickle      # YouTube auth token (DO NOT COMMIT)
├── drive_token.pickle        # Drive auth token (DO NOT COMMIT)
├── .env                      # Environment config (DO NOT COMMIT)
└── modules/
    └── upload.py             # Upload functionality
```

## Security Notes

⚠️ **NEVER commit these files to git:**
- `credentials.json`
- `*_token.pickle`
- `.env`

Add to `.gitignore`:
```
credentials.json
*_token.pickle
.env
```
