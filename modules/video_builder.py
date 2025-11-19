import subprocess, os, shlex, logging
from pathlib import Path

logger = logging.getLogger("pipeline.video")

def build_video(image_paths, audio_path, videos_folder, filename_slug):
    """Build a vertical 9:16 video optimized for YouTube Shorts, TikTok, and Instagram Reels.
    
    Output specs:
    - Resolution: 1080x1920 (9:16 aspect ratio)
    - Codec: H.264 (maximum compatibility)
    - Audio: AAC
    - Frame rate: 30fps
    """
    os.makedirs(videos_folder, exist_ok=True)
    n = len(image_paths)
    if n == 0:
        logger.error('No images provided; cannot build video.')
        return None
    
    # Get audio duration
    audio_len = float(subprocess.check_output(
        f'ffprobe -v quiet -of csv=p=0 -show_entries format=duration "{audio_path}"', 
        shell=True, text=True
    ).strip())
    per = audio_len / max(1, n)
    
    logger.info(f'Building video with {n} images, audio length {audio_len:.2f}s, per-image duration {per:.2f}s')
    
    # Build ffmpeg inputs and filters
    inputs = []
    filter_parts = []

    # Define cinematic filter variations (widely supported filters)
    filters = [
        'vignette=PI/4',                                          # Dark edges (vignette)
        'eq=contrast=1.1:brightness=0.04:saturation=1.15',         # Enhanced contrast + saturation
        'curves=preset=vintage',                                  # Vintage film look (ffmpeg preset)
        'vignette=PI/3,eq=saturation=0.9',                        # Subtle vignette + desaturated
        'colorlevels=rimin=0:gimin=0:bimin=0:romin=0.02:gomin=0.02:bomin=0.02'  # Slight warm lift
    ]

    for i, p in enumerate(image_paths):
        inputs += ['-loop', '1', '-t', str(per), '-i', str(p)]
        # Scale each image to fit 9:16 while preserving aspect, apply light per-image grade
        selected_filter = filters[i % len(filters)]
        filter_parts.append(
            f'[{i}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,{selected_filter}[v{i}]'
        )

    # Concatenate all video streams into a single stream named [concatv]
    concat_inputs = ''.join(f'[v{i}]' for i in range(n))
    concat_part = concat_inputs + f'concat=n={n}:v=1:a=0[concatv]'

    # Choose a final post-concat filter strength based on number of images
    if n == 1:
        # Single image: stronger cinematic treatment
        final_filters = 'eq=contrast=1.15:brightness=0.03:saturation=1.2,unsharp=5:5:0.8,vignette=PI/3'
    elif n <= 3:
        # Few images: moderate treatment
        final_filters = 'eq=contrast=1.12:brightness=0.03:saturation=1.15,unsharp=3:3:0.6,vignette=PI/4'
    else:
        # Many images: subtle treatment to keep consistency
        final_filters = 'eq=contrast=1.08:brightness=0.02:saturation=1.05,vignette=PI/5'

    # Apply final filters to concatenated stream and produce [outv]
    filter_complex = ';'.join(filter_parts + [concat_part, f'[concatv]{final_filters}[outv]'])
    
    outpath = Path(videos_folder) / f"{filename_slug}.mp4"
    
    # Build final ffmpeg command
    logger.info(f'Filter complex: {filter_complex}')

    cmd = [
        'ffmpeg',
        *inputs,
        '-i', audio_path,
        '-filter_complex', filter_complex,
        '-map', '[outv]',
        '-map', f'{len(image_paths)}:a:0',  # Map audio from last input (explicit audio stream)
        '-c:v', 'libx264',           # H.264 codec (universal compatibility)
        '-preset', 'medium',         # Encoding speed/quality balance
        '-crf', '23',                # Quality (18-28, lower=better, 23=default good quality)
        '-pix_fmt', 'yuv420p',       # Pixel format (required for compatibility)
        '-c:a', 'aac',               # AAC audio codec
        '-b:a', '192k',              # Audio bitrate
        '-r', '30',                  # Frame rate (30fps standard for shorts)
        '-shortest',                 # Stop when audio ends
        '-y',                        # Overwrite output
        str(outpath)
    ]
    
    logger.debug('Running ffmpeg command: ' + ' '.join(cmd))
    
    try:
        subprocess.check_call(cmd, stderr=subprocess.PIPE)
        logger.info(f'Video created: {outpath}')
        return str(outpath)
    except subprocess.CalledProcessError as e:
        logger.error(f'ffmpeg video building failed: {e}')
        raise
