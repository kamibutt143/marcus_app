import os
import json
import logging
from pathlib import Path
import subprocess
import re

logger = logging.getLogger("pipeline.captions")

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
    words = text.split()
    result_words = []
    emojis_added = 0
    max_emojis = {"light": 1, "medium": 3, "heavy": 999}.get(emoji_density, 3)

    for word in words:
        result_words.append(word)
        clean_word = re.sub(r'[^\w\s]', '', word.lower())

        if clean_word in EMOJI_MAP and emojis_added < max_emojis:
            result_words.append(EMOJI_MAP[clean_word])
            emojis_added += 1

    return ' '.join(result_words)


def get_emoji_for_word(word: str) -> str:
    clean_word = re.sub(r'[^\w\s]', '', word.lower())
    return EMOJI_MAP.get(clean_word, '')


def generate_word_timestamps(audio_path: str, transcript: str) -> list[dict]:
    try:
        import whisper
    except ImportError:
        logger.error("openai-whisper not installed.")
        return []

    model = whisper.load_model("base")
    result = model.transcribe(audio_path, word_timestamps=True)

    word_timings = []
    for segment in result.get("segments", []):
        for w in segment.get("words", []):
            word_timings.append({
                "word": w["word"].strip(),
                "start": w["start"],
                "end": w["end"]
            })

    return word_timings


# ---------------------------------------------------------
#     FINAL FIXED CAPTION GENERATOR (NO DISAPPEARING)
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
    color_scheme: str | None = None,
) -> str:

    input_path = Path(input_video)

    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_captioned.mp4"
    else:
        output_path = Path(output_path)

    # ---------------- FONT SELECTION ----------------
    if font_file is None:
        import platform
        sysname = platform.system()

        if sysname == "Darwin":
            fonts = [
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/Library/Fonts/Arial Black.ttf",
                "/System/Library/Fonts/Helvetica.ttc"
            ]
        elif sysname == "Linux":
            fonts = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
            ]
        else:
            fonts = [
                "C:/Windows/Fonts/arialbd.ttf",
                "C:/Windows/Fonts/arial.ttf"
            ]

        for f in fonts:
            if Path(f).exists():
                font_file = f
                break

    # Position mapping
    alignment_map = {"top": 8, "center": 5, "bottom": 2}
    margin_map = {"top": 80, "center": 10, "bottom": 250}

    alignment = alignment_map.get(position, 5)
    margin_v = margin_map.get(position, 10)
    fontname = Path(font_file).name if font_file else "Arial"

    # ---------------- ASS HEADER ----------------
    def _format_ass_timestamp(t: float):
        total_cs = int(round(t * 100))
        cs = total_cs % 100
        s = (total_cs // 100) % 60
        m = (total_cs // 6000) % 60
        h = total_cs // 360000
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    # Color palettes (ASS BGR hex with &H...& format)
    PALETTES = {
        'yellow': {'primary': '&H0000FFFF&', 'secondary': '&H00FFFF00&'},
        'blue': {'primary': '&H00FF0000&', 'secondary': '&H00FF00FF&'},
        'green': {'primary': '&H0000FF00&', 'secondary': '&H00FF00FF&'},
        'red': {'primary': '&H0000FF00&', 'secondary': '&H0000FFFF&'},
        'purple': {'primary': '&H00FF00FF&', 'secondary': '&H00FFFF00&'},
        'white': {'primary': '&H00FFFFFF&', 'secondary': '&H00000000&'}
    }

    # color_scheme can be passed per-call or via env var
    color_scheme = color_scheme or os.environ.get('CAPTION_COLOR_SCHEME', 'yellow')
    palette = PALETTES.get(color_scheme, PALETTES['yellow'])
    primary_white = '&H00FFFFFF&'
    primary_yellow = palette['primary']
    outline = "&H00000000&"

    highlight_words = {
        "stop", "start", "now", "never", "always", "must", "can", "will",
        "you", "your", "do", "don't", "be", "have", "get", "make", "take",
        "good", "bad", "best", "worst", "right", "wrong", "true", "false",
        "life", "death", "power", "strong", "weak", "win", "lose",
        "style", "of", "the"
    }

    style_default = (
        f"Style: Default,{fontname},{font_size},{primary_white},{primary_white},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )

    style_highlight = (
        f"Style: Highlight,{fontname},{font_size},{primary_yellow},{primary_yellow},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )

    # Hook style (larger font, same alignment)
    hook_font_size = max(int(font_size * hook_font_size_multiplier), font_size + 4)
    style_hook = (
        f"Style: Hook,{fontname},{hook_font_size},{primary_yellow},{primary_yellow},"
        f"{outline},&H00000000&,-1,0,0,0,100,100,0,0,1,{stroke_width},2,"
        f"{alignment},10,10,{margin_v},1"
    )

    header = [
        "[Script Info]", "ScriptType: v4.00+",
        "PlayResX: 1080", "PlayResY: 1920", "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding",
        style_default, style_highlight, style_hook, "",
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"
    ]

    events = []

    # If user supplied a hook_text and wants it shown as a single line,
    # attempt to find the hook prefix in the word timings and emit one
    # ASS event covering that span. Then continue building events for
    # the remainder of the transcript.
    def _clean_word(s: str) -> str:
        return re.sub(r"[^\w\s]", "", s.lower())

    if hook_text and hook_as_one_line and word_timings:
        hook_words = [w for w in hook_text.split() if w.strip()]
        hook_clean = [_clean_word(w) for w in hook_words]

        # Build a cleaned prefix of the word_timings to compare
        prefix_clean = [_clean_word(wt["word"]) for wt in word_timings[: len(hook_clean)]]

        # Determine how many words of the hook match the transcript prefix.
        match_len = 0
        for a, b in zip(hook_clean, prefix_clean):
            if a == b:
                match_len += 1
            else:
                break

        # Fallback: if no words matched, still use the hook_word count if transcript long enough
        if match_len == 0 and len(hook_clean) <= len(word_timings):
            match_len = len(hook_clean)

        if match_len > 0:
            # Compute start and end timestamps for the hook span
            hook_start = word_timings[0]["start"]
            if match_len < len(word_timings):
                hook_end = word_timings[match_len]["start"]
            else:
                hook_end = word_timings[match_len - 1]["end"]

            start_ts = _format_ass_timestamp(hook_start)
            end_ts = _format_ass_timestamp(hook_end)

            hook_display = hook_text.upper() if uppercase else hook_text
            # Choose the Hook style and optionally add ASS override tags for animation
            hook_text_escaped = hook_display.replace('{', '\{').replace('}', '\}')
            override = ''
            if hook_animation == 'fade_in':
                # fade in for 300ms
                override = '{\\fad(300,0)}'
            elif hook_animation == 'slide_up':
                # slide up from a little lower to final position (approx values)
                # Use center X (540) and move from start_y to end_y
                start_y = margin_v + 300
                end_y = margin_v
                override = f"{{\\move(540,{start_y},540,{end_y})}}"

            events.append(
                f"Dialogue: 0,{start_ts},{end_ts},Hook,,0,0,0,,{override}{hook_text_escaped}"
            )

            # Trim the used word timings so normal caption logic handles the rest
            word_timings = word_timings[match_len:]

    # --------------------------------------------
    #         FIXED: CONTINUOUS CAPTION LOGIC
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

            # FIX: extend caption until next word begins
            if i < len(word_timings) - 1:
                end = word_timings[i + 1]["start"]
            else:
                end = w["end"]

            start_ts = _format_ass_timestamp(start)
            end_ts = _format_ass_timestamp(end)

            clean = re.sub(r"[^\w\s]", "", w["word"].lower())
            style = "Highlight" if (highlight_keywords and clean in highlight_words) else "Default"

            events.append(
                f"Dialogue: 0,{start_ts},{end_ts},{style},,0,0,0,,{word}"
            )

    else:
        # -------- MULTI-WORD MODE (KARAOKE STYLE) ----------
        num_chunks = (len(word_timings) + words_per_line - 1) // words_per_line

        for chunk_idx in range(num_chunks):
            start_idx = chunk_idx * words_per_line
            end_idx = min(len(word_timings), start_idx + words_per_line)

            chunk_start = word_timings[start_idx]["start"]

            if end_idx < len(word_timings):
                chunk_end = word_timings[end_idx]["start"]
            else:
                chunk_end = word_timings[end_idx - 1]["end"]

            for i in range(start_idx, end_idx):
                w = word_timings[i]

                start_ts = _format_ass_timestamp(w["start"])

                if i + 1 < len(word_timings):
                    end_ts = _format_ass_timestamp(word_timings[i + 1]["start"])
                else:
                    end_ts = _format_ass_timestamp(chunk_end)

                caption_parts = []
                for j in range(start_idx, end_idx):
                    word = word_timings[j]["word"].upper() if uppercase else word_timings[j]["word"]

                    if j == i:
                        # Inline color for the currently-spoken word using palette primary
                        caption_parts.append("{\\c" + primary_yellow + "}" + word + "{\\c}")
                    else:
                        caption_parts.append(word)

                text = " ".join(caption_parts)
                events.append(
                    f"Dialogue: 0,{start_ts},{end_ts},Default,,0,0,0,,{text}"
                )

    # SAVE ASS FILE
    ass_path = output_path.with_suffix(".ass")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(header + events))

    emoji_font_path = '/Users/butt439423/Documents/Personal/automation/marcus_app/data/base/font'
    # RENDER VIDEO
    cmd = [
        "ffmpeg",
        "-i", str(input_path),
        "-vf", f"ass={ass_path}:fontsdir='{emoji_font_path}'",
        "-c:a", "copy",
        "-y",
        str(output_path)
    ]

    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return str(output_path)


# ------------------------------------------------------
# SIMPLE STATIC TEXT CAPTIONS
# ------------------------------------------------------

def create_simple_captions(
    input_video: str,
    full_text: str,
    output_path: str = None,
    font_size: int = 60,
    max_chars_per_line: int = 30
) -> str:

    input_path = Path(input_video)

    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_captioned.mp4"
    else:
        output_path = Path(output_path)

    escaped_text = full_text.replace("'", "'\\''").replace(":", "\\:")

    words = escaped_text.split()
    lines = []
    current = []
    length = 0

    for word in words:
        if length + len(word) + 1 > max_chars_per_line and current:
            lines.append(" ".join(current))
            current = [word]
            length = len(word)
        else:
            current.append(word)
            length += len(word) + 1

    if current:
        lines.append(" ".join(current))

    text_with_breaks = "\\n".join(lines)
    emoji_font_path = '/Users/butt439423/Documents/Personal/automation/marcus_app/data/base/font/NotoColorEmoji_WindowsCompatible.ttf'
    cmd = [
        "ffmpeg",
        "-i", str(input_path),
        "-vf",
        (
            f"drawtext=text='{text_with_breaks}':"
            f"fontfile='{emoji_font_path}':"
            f"fontsize={font_size}:"
            f"fontcolor=white:borderw=3:bordercolor=black:"
            f"x=(w-text_w)/2:y=h*0.75"
        ),
        "-c:a", "copy",
        "-y",
        str(output_path)
    ]

    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return str(output_path)

