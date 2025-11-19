import os
import logging
from pathlib import Path
# load .env early so modules that import environment variables see them
from dotenv import load_dotenv
from pathlib import Path as _PathForDotenv
# Explicitly load .env from the project root (same dir as main.py)
load_dotenv(dotenv_path=_PathForDotenv(__file__).parent / '.env')

from modules import captions
from modules import sheets, gpt_client, prompts, image_gen, tts, video_builder, utils, upload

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
    hook, story, title, tags, filename = gpt_client.generate_hook_and_story(quote_row)
    logger.info(f'Hook: {hook}')
    logger.info(f'Story: {story}')
    logger.info(f'Title: {title}')
    logger.info(f'Tags: {tags}')
    logger.info(f'Filename slug: {filename}')
    return hook, story, title, tags, filename


def prepare_item_folders(filename):
    safe_name = filename or 'untitled'
    item_folder = OUT / safe_name
    images_folder = item_folder / 'images'
    voice_folder = item_folder / 'voiceovers'
    videos_folder = item_folder / 'videos'
    for p in (item_folder, images_folder, voice_folder, videos_folder):
        p.mkdir(parents=True, exist_ok=True)
        logger.info(f'Ensured folder exists: {p}')
    return item_folder, images_folder, voice_folder, videos_folder


def run_once(dry_run: bool = False):
    # 1. Fetch pending quote
    # quote_row = fetch_quote()
    # if quote_row is None:
    #     return

    # 2. Generate hook, story, title, and tags
    #hook, story, title, tags, filename = generate_content(quote_row)
    hook = 'What if your problem is the path?'
    story = "Rain slapped the window at midnight. His pitch blew up on screen. Slides froze. Boss rubbed his temple. Every door felt like it closed. He stayed up and rebuilt it. Sent it again—calmer, sharper, clearer. Three clients signed. He learned: the obstacle is the way."
    title = ' The Obstacle Is The Way | Turn Problems Into Wins | Marcus Aurelius'
    tags = 'stoicism, philosophy, motivation, self improvement, marcus aurelius, epictetus, stoic quotes, ancient wisdom, mindset, personal growth'
    filename = 'what_if_your_problem_is_the_path'
    
    logger.info(f'Hook: {hook}')
    logger.info(f'Story: {story}')
    logger.info(f'Title: {title}')
    logger.info(f'Tags: {tags}')
    logger.info(f'Filename slug: {filename}')
    
    item_folder, images_folder, voice_folder, videos_folder = prepare_item_folders(filename)
    
    if dry_run:
        logger.info('Dry run enabled — exiting after folder preparation.')
        return
    
    # 3. Generate TTS audio
    #audio_path = tts.generate_tts(story, voice_folder, filename)
    audio_path='./data/what_if_your_problem_is_the_path/voiceovers/what_if_your_problem_is_the_path_mixed.mp3'
    logger.info(f'Audio saved to: audio_path={audio_path}')
    
    # 4. Get audio duration
    audio_len = utils.get_audio_duration(audio_path)
    #audio_len = 14.136

    # Optional: mix background music under voiceover if configured
    # bg_music = os.environ.get('BACKGROUND_MUSIC_PATH')
    # music_volume = float(os.environ.get('MUSIC_VOLUME', '0.18'))
    # if bg_music:
    #     mixed_audio = Path(voice_folder) / f"{filename}_mixed.mp3"
    #     try:
    #         utils.mix_with_background_music(audio_path, bg_music, mixed_audio, music_volume)
    #         audio_path = str(mixed_audio)
    #         logger.info(f'Using mixed audio: {audio_path}')
    #     except Exception as e:
    #         logger.error(f'Background music mix failed: {e} — continuing with original voice audio')
    # logger.info(f'Audio path: {audio_path}')
    
    # 5. Generate image prompts
    #prompt_items = prompts.generate_prompts_for_story(hook, story)
    
    # prompt_items = [{'text': 'person helping stranger in urban setting while others walk past, showing compassion in action. Inspired by the stoic theme: Stop arguing. Be the example today. photorealistic, cinematic lighting, golden hour glow, film photography aesthetic. Vertical 9:16 portrait format. High quality, photorealistic. No text, no watermarks, no logos.'}, {'text': 'person standing firm as storm clears behind them on hilltop, representing resilience. Inspired by the stoic theme: Stop arguing. Be the example today. dramatic atmosphere, volumetric lighting, deep shadows, rich color palette. Vertical 9:16 portrait format. High quality, photorealistic. No text, no watermarks, no logos.'}]
    #logger.info(f'Prompts: {prompt_items}')

    # 6. Generate images
    #images = image_gen.generate_images(prompt_items, images_folder)    
    #logger.info(f'Generated images: {images}')

    # 7. Scale images to consistent 9:16 dimensions
    # scaled_images = []
    # for img_path in images:
    #     scaled = utils.scale_image_to_9_16(img_path)
    #     scaled_images.append(scaled)

    images=['./data/what_if_your_problem_is_the_path/images/image_1763494548794.png','./data/what_if_your_problem_is_the_path/images/image_1763494585602.png']
    
    # 8. Use scaled_images for video building
    #video_path = video_builder.build_video(images, audio_path, videos_folder, filename)
    video_path='./data/what_if_your_problem_is_the_path/videos/what_if_your_problem_is_the_path.mp4'
    
    # 9. Generate word-level timestamps for captions
    #word_timings = captions.generate_word_timestamps(audio_path, story)
    
    # 10. Create captioned video
    # captioned_video = captions.create_caption_video(
    #     video_path,
    #     word_timings,
    #     position="bottom",  # Bottom positioning
    #     font_size=90,  # Large, bold text
    #     stroke_width=8,  # Thick outline for chunky look
    #     highlight_keywords=False,  # Disable keyword-based highlighting (we use karaoke style instead)
    #     uppercase=True,  # All caps for impact
    #     words_per_line=5,  # Show 5 words at a time, current word highlighted in yellow
    #     add_emojis=False
    # )
    captioned_video='./data/what_if_your_problem_is_the_path/videos/what_if_your_problem_is_the_path_captioned.mp4'
    logger.info(f'Captioned video saved to: {captioned_video}')
    
    # 11. Upload to YouTube and Google Drive (optional)
    enable_youtube = os.environ.get('ENABLE_YOUTUBE_UPLOAD', 'false').lower() == 'true'
    enable_drive = os.environ.get('ENABLE_DRIVE_UPLOAD', 'false').lower() == 'true'
    
    if enable_youtube or enable_drive:
        logger.info('Starting upload process...')
        
        # Build full description
        full_description = f"{hook}\n\n{story}\n\n{tags}"
        
        upload_results = upload.upload_video(
            video_path=captioned_video,
            title=title,
            description=full_description,
            tags=tags,
            upload_youtube=enable_youtube,
            upload_drive=enable_drive,
            youtube_privacy=os.environ.get('YOUTUBE_PRIVACY', 'private'),
            drive_folder_id=os.environ.get('DRIVE_FOLDER_ID')
        )
        
        logger.info(f'Upload results: {upload_results}')
        
        # Save upload info to metadata
        if upload_results.get('youtube_url'):
            logger.info(f'YouTube: {upload_results["youtube_url"]}')
        if upload_results.get('drive_url'):
            logger.info(f'Google Drive: {upload_results["drive_url"]}')
    
    #sheets.mark_done(quote_row)
    logger.info('Done.')

if __name__ == '__main__':
    run_once()
