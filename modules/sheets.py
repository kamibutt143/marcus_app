import os
from typing import Optional
import logging
import gspread
from google.oauth2.service_account import Credentials

logger = logging.getLogger("pipeline.sheets")

SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

def _client():
    creds_path = os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON_PATH', 'credentials.json')
    if not os.path.exists(creds_path):
        logger.error(f'Service account file not found at {creds_path}')
        return None
    try:
        creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
        return gspread.authorize(creds)
    except Exception as e:
        logger.exception('Failed to initialize gspread client')
        return None

def fetch_pending_quote():
    sheet_id = os.environ.get('GOOGLE_SHEET_ID')
    if not sheet_id:
        logger.warning('No sheet id set')
        return None
    gc = _client()
    if gc is None:
        return None
    logger.debug(f'Opening Google Sheet by key: {sheet_id}')
    sh = gc.open_by_key(sheet_id)
    worksheet = sh.sheet1
    rows = worksheet.get_all_records()
    logger.debug(f'Retrieved {len(rows)} rows from sheet.')
    for idx, r in enumerate(rows, start=2):
        if r.get('status') == 'Pending':
            r['_row'] = idx
            logger.info(f'Found pending quote at row {idx}')
            return r
    logger.info('No pending quote rows found.')
    return None

def mark_done(row, videoFileId=None, thumbnailId=None, filename = None):
    sheet_id = os.environ.get('GOOGLE_SHEET_ID')
    gc = _client()
    if gc is None:
        logger.error('Cannot mark done; gspread client init failed.')
        return
    sh = gc.open_by_key(sheet_id)
    worksheet = sh.sheet1
    status_cell_col = worksheet.find('status').col
    logger.debug(f'Updating status cell at row {row["_row"]}, col {status_cell_col} to Done')
    worksheet.update_cell(row['_row'], status_cell_col, 'Done')

    filename_cell_col = worksheet.find('folderName').col
    if filename is not None:
        logger.debug(f'Updating filename cell at row {row["_row"]}, col {filename_cell_col} to {filename}')
        worksheet.update_cell(row['_row'], filename_cell_col, filename)

    video_file_id_cell_col = worksheet.find('videoFileId').col
    if videoFileId is not None:
        logger.debug(f'Updating videoFileId cell at row {row["_row"]}, col {video_file_id_cell_col} to {videoFileId}')
        worksheet.update_cell(row['_row'], video_file_id_cell_col, videoFileId)
    
    thumbnail_id_cell_col = worksheet.find('thumbnailId').col
    if thumbnailId is not None:
        logger.debug(f'Updating thumbnailId cell at row {row["_row"]}, col {thumbnail_id_cell_col} to {thumbnailId}')
        worksheet.update_cell(row['_row'], thumbnail_id_cell_col, thumbnailId)
    logger.info(f'Row {row["_row"]} marked Done.')
