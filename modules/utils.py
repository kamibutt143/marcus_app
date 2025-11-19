import subprocess, logging
from pathlib import Path

logger = logging.getLogger("pipeline.utils")

def get_audio_duration(path):
    import shlex
    cmd = f'ffprobe -v quiet -of csv=p=0 -show_entries format=duration "{path}"'
    res = subprocess.check_output(cmd, shell=True, text=True)
    dur = float(res.strip())
    logger.debug(f'Audio duration for {path}: {dur:.2f}s')
    return dur


def scale_image_to_9_16(input_path: str, output_path: str = None, width: int = 1080, height: int = 1920) -> str:
    """Scale and crop image to 9:16 aspect ratio using ffmpeg.
    
    Process:
    1. Crop to 9:16 aspect ratio (center crop)
    2. Scale to exact dimensions (default 1080x1920 for YouTube Shorts)
    
    Args:
        input_path: Path to input image
        output_path: Path for output image (default: {input}_scaled.png)
        width: Target width in pixels (default 1080 for YouTube Shorts)
        height: Target height in pixels (default 1920, maintains 9:16)
    
    Returns:
        Path to the scaled output image
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        logger.error(f'Input image not found: {input_path}')
        raise FileNotFoundError(f'Image not found: {input_path}')
    
    # Generate output path if not provided
    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_scaled{input_path.suffix}"
    else:
        output_path = Path(output_path)
    
    # Build ffmpeg command
    # crop=min(iw,ih*9/16):ih crops to 9:16 maintaining full height
    # scale={width}:{height} resizes to exact dimensions
    cmd = [
        'ffmpeg',
        '-i', str(input_path),
        '-vf', f'crop=min(iw\\,ih*9/16):ih,scale={width}:{height}',
        '-y',  # Overwrite output file if exists
        str(output_path)
    ]
    
    logger.debug(f'Scaling image: {input_path.name} -> {output_path.name} ({width}x{height})')
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True
        )
        logger.info(f'Image scaled successfully: {output_path}')
        return str(output_path)
    except subprocess.CalledProcessError as e:
        logger.error(f'ffmpeg scaling failed: {e.stderr}')
        raise RuntimeError(f'Image scaling failed: {e.stderr}')


def mix_with_background_music(voice_path: str, music_path: str, out_path: str, music_volume: float = 0.15) -> str:
    """Mix spoken voiceover with background music using ffmpeg.

    voice_path: path to voice audio (speech)
    music_path: path to background music (looped if shorter)
    out_path: output mixed audio path
    music_volume: relative volume for music (0.0 - 1.0), default 0.2

    Returns output path (str) on success.
    """
    voice = Path(voice_path)
    music = Path(music_path)
    out = Path(out_path)

    if not voice.exists():
        logger.error(f'Voice file not found: {voice}')
        raise FileNotFoundError(voice)
    if not music.exists():
        logger.error(f'Music file not found: {music}')
        raise FileNotFoundError(music)

    # Decide codec based on output extension to avoid container/codec mismatches
    out_suffix = out.suffix.lower()
    if out_suffix == '.mp3':
        audio_codec = 'libmp3lame'
    else:
        # default to AAC in an m4a container if not explicitly requested mp3
        audio_codec = 'aac'
        if out_suffix not in ['.m4a', '.aac', '.mp4']:
            # prefer .m4a for AAC output
            out = out.with_suffix('.m4a')

    # Build ffmpeg filter:
    # - resample both inputs to 44100 Hz to avoid stream incompatibilities
    # - adjust music volume
    # - amix inputs and stop when voice ends (duration=first)
    filter_complex = (
        f"[0:a]aresample=44100[a0];"
        f"[1:a]aresample=44100,volume={music_volume}[a1];"
        f"[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[mixout]"
    )

    cmd = [
        'ffmpeg',
        '-i', str(voice),
        '-stream_loop', '-1', '-i', str(music),  # loop music indefinitely
        '-filter_complex', filter_complex,
        '-map', '[mixout]',
        '-c:a', audio_codec,
        '-b:a', '192k',
        '-shortest',
        '-y',
        str(out)
    ]

    logger.info(f'Mixing voice and music -> {out} (music volume={music_volume}, codec={audio_codec})')
    try:
        subprocess.check_call(cmd)
        logger.info(f'Mixed audio saved: {out}')
        return str(out)
    except subprocess.CalledProcessError as e:
        logger.error(f'Audio mixing failed: {e}')
        raise

