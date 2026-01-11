import os
import logging
from pathlib import Path
import time
# load .env early so modules that import environment variables see them
from dotenv import load_dotenv
from pathlib import Path as _PathForDotenv
# Explicitly load .env from the project root (same dir as main.py)
load_dotenv(dotenv_path=_PathForDotenv(__file__).parent / '.env')
import json
from modules import captions, thumbnail
from modules import sheets, gpt_client, drive_uploader, image_gen, tts, video_builder, utils, youtube_uploader

# Logging setup
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger("pipeline")

ROOT = Path(__file__).parent
OUT = Path(os.environ.get("OUTPUT_FOLDER", "/data"))
OUT.mkdir(parents=True, exist_ok=True)

def fetch_quote():
    logger.info('Fetching pending quote...')
    quote_row = sheets.fetch_pending_quote()
    if not quote_row:
        logger.info('No pending quote found.')
        return None
    logger.info(f'Quote: {quote_row}')
    return quote_row


def generate_content(quote_row):
    logger.info('Generating hook, story, title, and tags...')
    hook, story, cta, title, tags, description, filename = gpt_client.generate_hook_and_story(quote_row)
    # logger.info(f'Hook: {hook}')
    # logger.info(f'Story: {story}')
    # logger.info(f'Title: {title}')
    # logger.info(f'Tags: {tags}')
    # logger.info(f'Description: {description}')
    # logger.info(f'Filename slug: {filename}')
    return hook, story, cta, title, tags, description, filename


def prepare_item_folders(filename):
    safe_name = filename or 'untitled'
    item_folder = OUT / safe_name
    images_folder = item_folder / 'images'
    voice_folder = item_folder / 'voiceovers'
    videos_folder = item_folder / 'videos'
    for p in (item_folder, images_folder, voice_folder, videos_folder):
        p.mkdir(parents=True, exist_ok=True)
        #logger.info(f'Ensured folder exists: {p}')
    return item_folder, images_folder, voice_folder, videos_folder


def run_once(dry_run: bool = False):
    # 1. Fetch pending quote
    quote_row = fetch_quote()
    if quote_row is None:
        return

    # 2. Generate hook, story, title, tags, and description
    hook, story, cta, title, tags, description, filename = generate_content(quote_row)
    shortTitle = gpt_client.generate_title(title, hook)
    fbtags = "#" + (tags.replace(' ', '')).replace(",", " #")

    logger.info(f'Hook: {hook}')
    logger.info(f'Story: {story}')
    logger.info(f'CTA: {cta}')
    logger.info(f'Title: {title}')
    logger.info(f'Short Title: {shortTitle}')
    logger.info(f'Tags: {tags}')
    logger.info(f'FB Tags: {fbtags}')
    logger.info(f'Description: {description}')
    logger.info(f'Filename slug: {filename}')

    exit(0)
    
    item_folder, images_folder, voice_folder, videos_folder = prepare_item_folders(filename)
    
    if dry_run:
        logger.info('Dry run enabled — exiting after folder preparation.')
        return
    
    # 3. Generate TTS audio
    voice = f"{hook} {story} {cta}"
    audio_path = tts.tts_get(
        script=voice, 
        output_file= voice_folder / f"{filename}.wav"
    )
    #logger.info(f'Audio saved to: audio_path={audio_path}')
    
    # Optional: mix background music under voiceover if configured
    bg_music = os.environ.get('BACKGROUND_MUSIC_PATH')
    music_volume = float(os.environ.get('MUSIC_VOLUME', '0.18'))
    if bg_music:
        mixed_audio = Path(voice_folder) / f"{filename}_mixed.mp3"
        try:
            utils.mix_with_background_music(audio_path, bg_music, mixed_audio, music_volume)
            audio_path = str(mixed_audio)
            logger.info(f'Using mixed audio: {audio_path}')
        except Exception as e:
            logger.error(f'Background music mix failed: {e} — continuing with original voice audio')
    #logger.info(f'Audio path: {audio_path}')
    #audio_path='./data/what_if_your_problem_is_the_path/voiceovers/what_if_your_problem_is_the_path_mixed.mp3'

    audio_length_sec = utils.get_audio_duration(audio_path)
    logger.info(f'Audio duration: {audio_length_sec:.1f}s')
    
    # 5. Generate image prompts
    prompt_items = gpt_client.generate_prompts_for_story(hook, story, cta, audio_length_sec)
    
    # prompt_items = [{'text': 'person helping stranger in urban setting while others walk past, showing compassion in action. Inspired by the stoic theme: Stop arguing. Be the example today. photorealistic, cinematic lighting, golden hour glow, film photography aesthetic. Vertical 9:16 portrait format. High quality, photorealistic. No text, no watermarks, no logos.'}, {'text': 'person standing firm as storm clears behind them on hilltop, representing resilience. Inspired by the stoic theme: Stop arguing. Be the example today. dramatic atmosphere, volumetric lighting, deep shadows, rich color palette. Vertical 9:16 portrait format. High quality, photorealistic. No text, no watermarks, no logos.'}]
    logger.info(f'Prompts: {prompt_items}')

    # 6. Generate images
    images = image_gen.generate_images(prompt_items, images_folder)    
    #logger.info(f'Generated images: {images}')

    #images=['./data/what_if_your_problem_is_the_path/images/image_1763494548794.png','./data/what_if_your_problem_is_the_path/images/image_1763494585602.png']
    
    # 8. Use scaled_images for video building
    video_path = video_builder.build_video(images, audio_path, videos_folder, filename)
    #video_path='./data/what_if_your_problem_is_the_path/videos/what_if_your_problem_is_the_path.mp4'
    
    # 9. Generate word-level timestamps for captions
    transcript = f"{hook} {story} {cta}"
    word_timings = captions.generate_word_timestamps(audio_path, transcript)
    
    #10. Create captioned video
    captioned_video = captions.create_caption_video(
        video_path,
        word_timings,
        hook_text = hook,
        cta_text = cta
    )
    #captioned_video='./data/what_if_your_problem_is_the_path/videos/what_if_your_problem_is_the_path_captioned.mp4'
    #logger.info(f'Captioned video saved to: {captioned_video}')
    
    # 11. Export captioned video to disk with metadata (no uploads)
    export_root = Path(os.environ.get('EXPORT_FOLDER', Path(__file__).parent / 'export'))
    export_item = export_root / (filename or 'untitled')
    export_item.mkdir(parents=True, exist_ok=True)

    # Copy or move the captioned video into export folder
    export_video_path = export_item / 'video.mp4'
    try:
        # Prefer move to avoid duplicate large files, fall back to copy
        try:
            from shutil import move
            move(str(captioned_video), str(export_video_path))
        except Exception:
            from shutil import copy2
            copy2(str(captioned_video), str(export_video_path))
        logger.info(f'Exported video to: {export_video_path}')
    except Exception as e:
        logger.error(f'Failed to export video: {e}')

    # Write metadata JSON next to exported video
    from datetime import datetime, timezone
    metadata = {
        'title': title,
        'description': description,
        'hook': hook,
        'cta': cta,
        'story': story,
        'tags': [t.strip() for t in tags.split(',') if t.strip()],
        'shortTitle': shortTitle,
        'fbtags': fbtags,
        'categoryId': os.environ.get('DEFAULT_YOUTUBE_CATEGORY', '22'),
        'schedule': None,
        'created_at': datetime.now(timezone.utc).isoformat()
    }
    metadata_path = export_item / 'metadata.json'
    try:
        import json as _json
        with open(metadata_path, 'w', encoding='utf-8') as fh:
            _json.dump(metadata, fh, ensure_ascii=False, indent=2)
        logger.info(f'Wrote metadata to: {metadata_path}')
    except Exception as e:
        logger.error(f'Failed to write metadata.json: {e}')

    logger.info(f'Wrote metadata to: {metadata_path}')

    thumbnail_path = thumbnail.create_thumbnail(hook=hook, script=story, folderPath=export_item)
    logger.info(f'Thumbnail created at: {thumbnail_path}')
    
    if thumbnail_path:
        video_builder.add_thumbnail_cover(str(export_video_path), str(thumbnail_path))
        logger.info(f'Added thumbnail cover to video: {export_video_path}')
    
    # Optionally upload the exported folder to Google Drive
    uploaded = drive_uploader.upload_folder_to_drive(
        folder_path=str(export_item),
        drive_folder_name=filename,
        drive_parent_id=os.environ.get('DRIVE_FOLDER_ID') or None
    )
    logger.info(f'Uploaded folder to Google Drive: {uploaded}')

    logger.info('Done.')
    sheets.mark_done(quote_row, videoFileId=uploaded['video.mp4'], thumbnailId=uploaded.get('image_thumbnail.png'), filename=filename)


def youtube_meta():
    json_path="./temp.json"
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for item in data:
        video_id = item["id"]
        title = item.get("title")
        concise_title = image_gen.generate_youtube_title(title)
        logger.info(f'Generated concise title: {concise_title}')

        description = item.get("description")
        tags = item.get("tags")

        print(f"Updating {video_id} ...")
        exit(0)

    

if __name__ == '__main__':
    # youtube_meta()
    # exit(0)
    for i in range(10):
        run_once()
        #exit(0)
        time.sleep(5)