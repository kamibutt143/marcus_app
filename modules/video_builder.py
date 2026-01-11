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
    # ADJUSTED: Removed heavy vignette effects and reduced saturation/contrast for better caption color
    filters = [
        'eq=contrast=1.05:brightness=0.02:saturation=1.1',         # Enhanced contrast + saturation
        'curves=preset=vintage',                                  # Vintage film look (ffmpeg preset)
        'eq=saturation=1.05',                                     # Subtle saturation boost
        'colorlevels=rimin=0:gimin=0:bimin=0:romin=0.02:gomin=0.02:bomin=0.02'  # Slight warm lift
    ]

    for i, p in enumerate(image_paths):
        inputs += ['-loop', '1', '-t', str(per), '-i', str(p)]
        # Scale each image to fit 9:16 while preserving aspect, apply light per-image grade
        selected_filter = filters[i % len(filters)]
        filter_parts.append(
            # Apply initial fit and pad (to 1080x1920) - Removed trailing semicolon
            f'[{i}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[p{i}];'
            # Apply Zoompan and per-image filter, outputting to [v{i}]
            f'[p{i}]zoompan=z=\'min(zoom+0.001,1.1)\':d=1:x=iw/2-(iw/zoom)/2:y=ih/2-(ih/zoom)/2:s=1080x1920:d={int(per*30)}:fps=30,{selected_filter}[v{i}]'
        )

    # --- START XFADE (TRANSITION) LOGIC ---
    
    # Choose a final post-concat filter strength based on number of images
    # ADJUSTED: Reduced overall cinematic filtering, especially vignette intensity
    if n == 1:
        # Single image: stronger cinematic treatment (reduced contrast/vignette)
        final_filters = 'eq=contrast=1.1:brightness=0.03:saturation=1.15,unsharp=5:5:0.8,vignette=PI/4'
    elif n <= 3:
        # Few images: moderate treatment (reduced contrast/vignette)
        final_filters = 'eq=contrast=1.08:brightness=0.03:saturation=1.1,unsharp=3:3:0.6,vignette=PI/5'
    else:
        # Many images: subtle treatment (reduced contrast/vignette)
        final_filters = 'eq=contrast=1.05:brightness=0.02:saturation=1.05,vignette=PI/6'
        
    xfade_chain_parts = []
    
    if n > 1:
        transition_duration = 0.3
        transition_type = 'dissolve'

        # 1. Start the xfade chain explicitly with the first transition ([v0] + [v1])
        transition_offset = per - transition_duration
        current_stream_name = f'[v_fade1]' 
        
        # Build the first xfade filter definition
        xfade_chain_parts.append(
            f'[v0][v1]' # Two inputs streams
            f'xfade=transition={transition_type}:duration={transition_duration}:offset={transition_offset}'
            f'{current_stream_name}' # Output stream name: [v_fade1]
        )
    
        # 2. Iterate through the remaining images (from the third image onwards, i=2)
        for i in range(2, n):
            # i=2 means previous stream is [v_fade1] and new image is [v2]
            transition_offset = (i * per) - transition_duration
            previous_stream_name = current_stream_name
            current_stream_name = f'[v_fade{i}]'
            
            # Build subsequent xfade filters
            xfade_chain_parts.append(
                f'{previous_stream_name}[v{i}]' # Previous xfade output + new image input
                f'xfade=transition={transition_type}:duration={transition_duration}:offset={transition_offset}'
                f'{current_stream_name}' # Output stream name: [v_fade2], [v_fade3], etc.
            )
        
        # 3. Final filter application stream for n > 1
        # The final stream to apply filters to is the output of the last xfade (e.g., [v_fade4])
        final_video_stream = f'{current_stream_name}'
    
    else: # n == 1
        # The final stream to apply filters to is the single image stream [v0]
        final_video_stream = f'[v0]'

    # Combine all image processing, the xfade chain, and the final output
    # The final segment takes the last stream, applies final filters, adds trim, and renames it to [outv]
    # FIXED: Added 'trim=duration={audio_len}' to ensure video stops exactly when the audio ends.
    final_output_segment = f'{final_video_stream}{final_filters},trim=duration={audio_len}[outv]'
    
    # Combine all parts with a semicolon separator
    filter_complex = ';'.join(filter_parts + xfade_chain_parts + [final_output_segment])
    
    # --- END XFADE (TRANSITION) LOGIC ---
    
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
        # We redirect stderr to a pipe, so we need to capture and check it on error
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        logger.info(f'Video created: {outpath}')
        return str(outpath)
    except subprocess.CalledProcessError as e:
        logger.error(f'ffmpeg video building failed: {e.returncode}')
        # Log the actual FFmpeg error output
        logger.error(f'FFmpeg Error Output:\n{e.stderr}') 
        # Log the failed command again for easy copy-paste debugging
        logger.error(f'Failed command was: {" ".join(cmd)}')
        raise

def add_thumbnail_cover(video_path, thumbnail_path):
    """
    Adds a thumbnail image as an attached cover to an MP4 video.
    Overwrites the original video safely.
    """
    temp_output = video_path + ".tmp.mp4"

    # FFmpeg command
    cmd = [
        "ffmpeg",
        "-i", video_path,          # main video input
        "-i", thumbnail_path,      # thumbnail image input

        # Map only main video, main audio, and the thumbnail image
        "-map", "0:v:0",           # main video
        "-map", "0:a:0",           # main audio
        "-map", "1:v:0",           # thumbnail image

        # Copy streams without re-encoding
        "-c", "copy",

        # Set the thumbnail as an attached picture
        "-disposition:v:1", "attached_pic",
        "-metadata:s:v:1", "title=Cover",

        # Overwrite output file if exists
        "-y",
        temp_output
    ]

    # Run FFmpeg
    subprocess.check_call(cmd)

    # Replace original video safely
    os.replace(temp_output, video_path)
    print(f"Thumbnail attached successfully: {video_path}")