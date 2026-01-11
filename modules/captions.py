import os
import json
import logging
from pathlib import Path
import subprocess
import re
import platform # Added platform import

# Set up basic logging
logger = logging.getLogger("pipeline.captions")
# If running in an environment without external configuration, ensure log level is set
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)

# Emoji mapping for common motivational keywords
EMOJI_MAP = {
    # Positive emotions
    'success': '✨', 'win': '🏆', 'victory': '🎯', 'achieve': '💪',
    'strong': '💪', 'power': '⚡', 'energy': '⚡', 'fire': '🔥',
    'love': '❤️', 'heart': '❤️', 'passion': '❤️‍🔥',
    'happy': '😊', 'smile': '😊', 'joy': '😄',
    'think': '🤔', 'mind': '🧠', 'brain': '🧠', 'wisdom': '🧠',
    'focus': '🎯', 'goal': '🎯', 'target': '🎯',
    'grow': '🌱', 'growth': '📈', 'rise': '📈', 'improve': '📈',
    'change': '🔄', 'transform': '✨', 'new': '✨',

    # Challenges/obstacles
    'fight': '⚔️', 'battle': '⚔️', 'struggle': '💪', 'challenge': '🔥',
    'fail': '❌', 'mistake': '⚠️', 'problem': '⚠️',
    'fear': '😰', 'worry': '😰', 'anxiety': '😰',
    'pain': '💔', 'hurt': '💔', 'difficult': '⛰️',
    'stop': '🛑', 'quit': '🚫', 'no': '❌',
    'chaos': '🌀', 'argue': '💬', 'debate': '🗣️',

    # Actions
    'start': '🚀', 'begin': '🚀', 'launch': '🚀',
    'work': '💼', 'build': '🏗️', 'create': '🎨',
    'learn': '📚', 'study': '📖', 'read': '📖',
    'speak': '🗣️', 'talk': '💬', 'say': '💬',
    'listen': '👂', 'hear': '👂',
    'see': '👀', 'watch': '👁️', 'look': '👀',
    'walk': '🚶', 'move': '🏃', 'run': '🏃',
    'shut': '🚪', 'close': '🚪', 'open': '🔓',
    'fix': '🔧', 'fixed': '✅', 'repair': '🔧',
    'send': '📨', 'sent': '✉️', 'message': '💬',
    'calm': '🧘', 'calmed': '☮️', 'peace': '☮️',
    'being': '✨', 'action': '💥', 'did': '✅',
    'rolled': '💪', 'sleeves': '💪',

    # Time/urgency
    'now': '⏰', 'today': '📅', 'time': '⏰',
    'fast': '⚡', 'quick': '⚡', 'speed': '💨',
    'wait': '⏳', 'patience': '⏳',

    # Philosophy/stoicism
    'stoic': '🏛️', 'philosophy': '📜', 'wisdom': '🦉',
    'truth': '💎', 'reality': '🌍', 'life': '🌟',
    'death': '⚰️', 'eternal': '♾️',

    # Results
    'money': '💰', 'rich': '💰', 'wealth': '💸',
    'free': '🕊️', 'freedom': '🗽', 'liberty': '🕊️',
    'peace': '☮️', 'quiet': '🤫',
    'won': '🏆', 'clear': '💎'
}


def add_emojis_to_text(text: str, emoji_density: str = "medium") -> str:
    """Adds emojis after relevant keywords in a text string."""
    words = text.split()
    result_words = []
    emojis_added = 0
    max_emojis = {"light": 1, "medium": 3, "heavy": 999}.get(emoji_density, 3)

    for word in words:
        result_words.append(word)
        # Remove punctuation for matching
        clean_word = re.sub(r'[^\w\s]', '', word.lower()) 

        if clean_word in EMOJI_MAP and emojis_added < max_emojis:
            result_words.append(EMOJI_MAP[clean_word])
            emojis_added += 1

    return ' '.join(result_words)


def get_emoji_for_word(word: str) -> str:
    """Returns a single emoji for a specific word, if mapped."""
    clean_word = re.sub(r'[^\w\s]', '', word.lower())
    return EMOJI_MAP.get(clean_word, '')


def generate_word_timestamps(audio_path: str, transcript: str) -> list[dict]:
    """
    Generates word-level timestamps using OpenAI Whisper.
    NOTE: Requires 'openai-whisper' package to be installed.
    """
    try:
        import whisper
    except ImportError:
        logger.error("openai-whisper not installed. Skipping word timestamp generation.")
        return []

    # Using 'base' model for speed and general accuracy
    # In a production environment, this should handle model loading more robustly
    try:
        model = whisper.load_model("base")
    except Exception as e:
        logger.error(f"Failed to load Whisper model: {e}")
        return []

    # Transcribe the audio file
    result = model.transcribe(audio_path, word_timestamps=True, verbose=False)

    word_timings = []
    for segment in result.get("segments", []):
        for w in segment.get("words", []):
            word_timings.append({
                # Ensure word is cleaned of leading/trailing spaces/punctuation
                "word": w["word"].strip(), 
                "start": w["start"],
                "end": w["end"]
            })

    return word_timings

def _get_video_duration(video_path: str) -> float:
    """Uses ffprobe to get the duration of the input video."""
    try:
        # Command to get duration in seconds
        cmd = [
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(result.stdout.strip())
    except Exception as e:
        logger.error(f"Failed to get video duration with ffprobe: {e}")
        # Default to a safe, long duration if ffprobe fails
        return 30.0 


# ---------------------------------------------------------
#     FINAL FIXED CAPTION GENERATOR (PRECISE SYNCHRONIZATION)
# ---------------------------------------------------------

def create_caption_video(
    input_video: str,
    word_timings: list[dict],
    output_path: str = None,
    font_size: int = 90,
    stroke_width: int = 8,
    position: str = "bottom",
    add_emojis: bool = False,
    font_file: str = None,
    highlight_keywords: bool = False,
    uppercase: bool = True,
    words_per_line: int = 5,
    hook_text: str | None = None,
    hook_as_one_line: bool = True,
    hook_font_size_multiplier: float = 1.25,
    hook_animation: str = 'fade_in',  # options: 'fade_in', 'slide_up', 'none'
    cta_text: str | None = None, # NEW: Call to Action text
    cta_duration_seconds: float = 3.0, # NEW: Duration CTA should appear before end
    cta_position: str = "center", # NEW: Position for CTA (top, center, bottom)
    color_scheme: str | None = None,
) -> str:
    """
    Generates an ASS subtitle file and uses ffmpeg to burn it into the video.
    Uses a layered approach for precise word-level highlight synchronization.
    """
    input_path = Path(input_video)

    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_captioned.mp4"
    else:
        output_path = Path(output_path)

    # ---------------- FONT SELECTION ----------------
    if font_file is None:
        sysname = platform.system()

        # Simplified font selection logic for demonstration/portability
        font_file = "Arial" # Default to a generic name
        
        # In a real environment, replace these paths with available fonts
        if sysname == "Darwin":
            fonts = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Black.ttf"]
        elif sysname == "Linux":
            fonts = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        else:
            fonts = ["C:/Windows/Fonts/arialbd.ttf"]

        for f in fonts:
            if Path(f).exists():
                font_file = f
                break

    # Position mapping
    alignment_map = {"top": 8, "center": 5, "bottom": 2}
    margin_map = {"top": 80, "center": 10, "bottom": 250}

    # Main Caption Position
    alignment = alignment_map.get(position, 5)
    margin_v = margin_map.get(position, 10)
    
    # CTA Position and Margin
    cta_alignment = alignment_map.get(cta_position, 5)
    cta_margin_v = margin_map.get(cta_position, 10)

    # Use only filename for ASS style definition (ffmpeg finds it by name)
    fontname = Path(font_file).name if Path(font_file).exists() else "Arial" 

    # ---------------- ASS HEADER UTILS ----------------
    def _format_ass_timestamp(t: float):
        """Converts float seconds to ASS H:MM:SS.CC format."""
        total_cs = int(round(t * 100))
        cs = total_cs % 100
        s = (total_cs // 100) % 60
        m = (total_cs // 6000) % 60
        h = total_cs // 360000
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    # Color palettes (ASS BGR hex with &H...& format)
    # BGR format: AABBGGRR (Alpha, Blue, Green, Red)
    PALETTES = {
        'yellow': {'primary': '&H0000FFFF&', 'secondary': '&H00FFFFFF&'},  # Highlight: Yellow, Default: White
        'blue':   {'primary': '&H00FF0000&', 'secondary': '&H00FFFFFF&'},  # Highlight: Blue, Default: White
        'white':  {'primary': '&H00FFFFFF&', 'secondary': '&H00000000&'},  # Primary: White, Secondary: Black
        'green':  {'primary': '&H0000FF00&', 'secondary': '&H00FFFFFF&'},  # Highlight: Green, Default: White
        'red':    {'primary': '&H000000FF&', 'secondary': '&H00FFFFFF&'}   # Highlight: Red, Default: White
    }

    color_scheme = color_scheme or os.environ.get('CAPTION_COLOR_SCHEME', 'yellow')
    palette = PALETTES.get(color_scheme, PALETTES[color_scheme])
    
    # Inline color codes are explicitly set using \c&HBBGGRR&
    highlight_color_inline = palette['primary']
    default_color_inline = palette['secondary']
    outline = "&H00000000&" # Black outline

    highlight_words = {
        "stop", "start", "now", "never", "always", "must", "can", "will",
        "you", "your", "do", "don't", "be", "have", "get", "make", "take",
        "life", "death", "power", "strong", "weak", "win", "lose",
    }

    # Style definitions:
    # PrimaryColour is the text's default color.
    style_default = (
        f"Style: Default,{fontname},{font_size},{default_color_inline},{default_color_inline},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )

    style_highlight = (
        f"Style: Highlight,{fontname},{font_size},{highlight_color_inline},{highlight_color_inline},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )

    hook_font_size = max(int(font_size * hook_font_size_multiplier), font_size + 4)
    style_hook = (
        f"Style: Hook,{fontname},{hook_font_size},{highlight_color_inline},{highlight_color_inline},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )
    
    # NEW: CTA Style definition (uses the hook font size but separate alignment)
    style_cta = (
        f"Style: CTA,{fontname},{hook_font_size},{highlight_color_inline},{highlight_color_inline},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{cta_alignment},10,10,{cta_margin_v},1"
    )

    header = [
        "[Script Info]", "ScriptType: v4.00+",
        "PlayResX: 1080", "PlayResY: 1920", "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding",
        style_default, style_highlight, style_hook, style_cta, "", # Added style_cta
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"
    ]

    events = []

    def _clean_word(s: str) -> str:
        return re.sub(r"[^\w\s]", "", s.lower())

    # --------------------------------------------
    #         Determine the absolute end time of all voice content
    # --------------------------------------------
    # This must be done before hook processing modifies word_timings
    voice_content_end_time = 0.0
    if word_timings:
        # Get the end time of the last word from the original list
        voice_content_end_time = word_timings[-1]["end"]


    # --- Hook Text Handling (Layer 0) ---
    if hook_text and hook_as_one_line and word_timings:
        hook_display = hook_text.upper() if uppercase else hook_text

        hook_words = hook_display.split()
        match_len = len(hook_words)
        
        # Determine start and end time of the hook text span
        if match_len > 0 and match_len <= len(word_timings):
            hook_start = word_timings[0]["start"]
            hook_end = word_timings[match_len - 1]["end"]
            # Consume the words used for the hook text
            word_timings = word_timings[match_len:] 
        else:
            hook_start = 0
            hook_end = 3.0 if len(word_timings) == 0 else word_timings[min(len(word_timings), words_per_line) - 1]["end"]

        start_ts = _format_ass_timestamp(hook_start)
        end_ts = _format_ass_timestamp(hook_end)

        override = ''
        if hook_animation == 'fade_in':
            override = '{\\fad(300,0)}'
        elif hook_animation == 'slide_up':
            start_y = margin_v + 300
            end_y = margin_v
            override = f"{{\\move(540,{start_y},540,{end_y},0,500)}}"

        events.append(
            f"Dialogue: 0,{start_ts},{end_ts},Hook,,0,0,0,,{override}{hook_display}"
        )

    # --------------------------------------------
    #         Calculate CTA Start Time
    # --------------------------------------------
    cta_start = float('inf')
    video_duration = _get_video_duration(input_video)
    
    if cta_text:
        # 1. Calculate start time based on duration from end
        cta_start_by_duration = max(0.0, video_duration - cta_duration_seconds)
        
        # 2. Final CTA start time: the LATER of when the voice finishes, or the duration-based start time.
        # This prevents the CTA from appearing over the voiceover.
        cta_start = max(voice_content_end_time, cta_start_by_duration)

        # Safety check: if CTA starts too late, ensure it appears at least for a small duration
        if cta_start >= video_duration - 0.01:
             cta_start = min(voice_content_end_time, video_duration - 0.1)
             if cta_start < 0: cta_start = 0.0 # Safety check

    # --------------------------------------------
    #         FIXED: CONTINUOUS CAPTION LOGIC (Layers 0 and 1)
    # --------------------------------------------
    
    if words_per_line == 1:
        # -------- SINGLE WORD MODE ----------
        for i, w in enumerate(word_timings):
            word = w["word"]
            if uppercase:
                word = word.upper()
            if add_emojis:
                emoji = get_emoji_for_word(word)
                if emoji:
                    word = f"{word} {emoji}"

            start = w["start"]

            # Extend caption until next word begins or end of audio
            if i < len(word_timings) - 1:
                end = word_timings[i + 1]["start"]
            else:
                end = w["end"]
            
            # Apply CTA cutoff: Ensure main caption ends before the CTA starts
            end = min(end, cta_start)
            if end <= start: continue # Skip if the caption duration is zero or negative

            start_ts = _format_ass_timestamp(start)
            end_ts = _format_ass_timestamp(end)

            # In single word mode, we just use the highlight style for the duration
            events.append(
                f"Dialogue: 0,{start_ts},{end_ts},Highlight,,0,0,0,,{word}"
            )

    else:
        # -------- MULTI-WORD MODE (Layered Inline Highlight) ----------
        num_chunks = (len(word_timings) + words_per_line - 1) // words_per_line
        current_idx = 0

        for chunk_idx in range(num_chunks):
            start_idx = current_idx
            end_idx = min(len(word_timings), start_idx + words_per_line)
            
            chunk = word_timings[start_idx:end_idx]
            if not chunk: continue

            chunk_start = chunk[0]["start"]
            
            # The original chunk end time: when the FIRST word of the NEXT line starts, 
            # or when the LAST word of this line ends.
            if end_idx < len(word_timings):
                original_chunk_end = word_timings[end_idx]["start"]
            else:
                original_chunk_end = chunk[-1]["end"]
            
            # Apply CTA cutoff: Ensure the chunk disappears when the CTA starts.
            chunk_end = min(original_chunk_end, cta_start)
            
            if chunk_end <= chunk_start:
                 # If the line should have ended before it even started, skip it.
                 current_idx = end_idx
                 continue

            chunk_start_ts = _format_ass_timestamp(chunk_start)
            chunk_end_ts = _format_ass_timestamp(chunk_end)
            
            # --- 1. Create the BASE LINE (Layer 0: Default color) ---
            base_text_parts = []
            for w in chunk:
                word = w["word"].upper() if uppercase else w["word"]
                base_text_parts.append(word)
                
            base_text = " ".join(base_text_parts)
            
            # Use Layer 0 for the base text in the default color (White)
            events.append(
                f"Dialogue: 0,{chunk_start_ts},{chunk_end_ts},Default,,0,0,0,,{base_text}"
            )
            
            # --- 2. Create the HIGHLIGHT OVERLAYS (Layer 1: Highlights words one by one) ---
            # For each word, create an event that overlays the entire line,
            # but with explicit inline color tags to highlight the current word.
            
            for i, w in enumerate(chunk):
                # The start time for the highlight event is the word's start time
                word_start = w["start"]
                
                # The end time for the highlight event is the word's end time, 
                # but capped at the chunk_end (which is capped by cta_start).
                if i < len(chunk) - 1:
                    word_end = chunk[i+1]["start"]
                else:
                    # Last word in the chunk, lasts until the chunk ends
                    word_end = original_chunk_end
                
                # Apply CTA cutoff to the word-level highlight as well
                word_end = min(word_end, cta_start)

                if word_end <= word_start: continue # Skip word if it's cut off

                word_start_ts = _format_ass_timestamp(word_start)
                word_end_ts = _format_ass_timestamp(word_end)
                
                # --- Build the highlighted string for this word's duration ---
                current_line_parts = []
                for j, sub_w in enumerate(chunk):
                    w_text = sub_w["word"].upper() if uppercase else sub_w["word"]
                    
                    color = default_color_inline
                    if j == i:
                        # Current word is the highlight color
                        color = highlight_color_inline
                    # Preceding words must be the default color to ensure clean transition
                    current_line_parts.append(f"{{\\c{color}}}{w_text}{{\\c{default_color_inline}}}")
                
                # Use Layer 1 for the highlight line (overlaid on Layer 0)
                events.append(
                    f"Dialogue: 1,{word_start_ts},{word_end_ts},Default,,0,0,0,,{' '.join(current_line_parts)}"
                )

            current_idx = end_idx
            
    # --- Call to Action (CTA) Finalization and Handling (Layer 2) ---
    if cta_text and cta_start < video_duration:
        cta_end = video_duration
        cta_display = cta_text.upper() if uppercase else cta_text
        
        start_ts = _format_ass_timestamp(cta_start)
        end_ts = _format_ass_timestamp(cta_end)

        # Layer 2 ensures it sits above Layers 0 and 1 used for main captions
        events.append(
            f"Dialogue: 2,{start_ts},{end_ts},CTA,,0,0,0,,{cta_display}"
        )


    # SAVE ASS FILE
    ass_path = output_path.with_suffix(".ass")
    logger.info(f"Writing ASS subtitles to {ass_path}")

    try:
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write("\n".join(header + events))
    except IOError as e:
        logger.error(f"Failed to write ASS file: {e}")
        return str(input_path) # Return original video path on failure

    # Placeholder for font path. This MUST be an accessible path in the execution environment.
    # Replace this with the actual path to your fonts, or remove if fonts are system-available.
    emoji_font_path = '/Users/butt439423/Documents/Personal/automation/marcus_app/data/base/font'
    
    # RENDER VIDEO (Burn-in Captions)
    cmd = [
        "ffmpeg",
        "-i", str(input_path),
        "-vf", f"ass={ass_path}:fontsdir='{emoji_font_path}'",
        "-c:a", "copy",
        "-y", # Overwrite output file without asking
        str(output_path)
    ]

    logger.info(f"Running FFmpeg command: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
        logger.info(f"Successfully created captioned video at {output_path}")
        return str(output_path)
    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg failed with error:\n{e.stderr}")
        logger.error(f"FFmpeg stdout:\n{e.stdout}")
        # Return original video path if captioning fails
        return str(input_path)
    except FileNotFoundError:
        logger.error("FFmpeg executable not found. Ensure FFmpeg is installed and in PATH.")
        return str(input_path)