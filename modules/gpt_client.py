import os, requests, json, logging, re

logger = logging.getLogger("pipeline.gpt")


def _get_env_any(names):
    """Return first non-empty environment variable from the list of names."""
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return None


# Support multiple possible env var names for portability
GPT_URL = _get_env_any(['GPT_API_URL', 'GPT_URL', 'GPT_API', 'GPT_ENDPOINT'])
GPT_KEY = _get_env_any(['GPT_API_KEY', 'GPT_KEY', 'OPENAI_API_KEY'])

# Debug log masked values for troubleshooting
def _mask(s):
    if not s:
        return None
    s = str(s)
    if len(s) <= 8:
        return s[:2] + '...' 
    return s[:6] + '...' + s[-2:]

logger.debug(f'GPT_URL={_mask(GPT_URL)} GPT_KEY={_mask(GPT_KEY)}')

def _slugify(text: str, max_len: int = 60) -> str:
    # Lowercase, remove quotes, non-word chars -> underscore collapse
    text = text.lower().replace("'", "").replace('"', '')
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip('_')
    return text[:max_len] or "video"

def generate_hook_and_story(quote_row):
    # Build system prompt using the quote and context fields
    prompt = (
        "You are a viral YouTube Shorts scriptwriter specializing in Stoic philosophy, Marcus Aurelius, and ancient wisdom.\n"
        "Your mission: Transform the quote below into a cinematic, emotionally gripping, high-retention 60-second YouTube Short.\n\n"

        "====================================================\n"
        "CREATE THESE 5 ELEMENTS (IN THIS EXACT ORDER)\n"
        "====================================================\n\n"

        "1) HOOK (0–3 seconds, 5–10 words)\n"
        "Purpose: Stop the scroll instantly. Use multiple hook types:\n"
        "- Bold Statement: Shocking or counterintuitive claim, e.g., 'Most people fail without knowing why...'\n"
        "- Relatable Problem: Tap into a common struggle, e.g., 'Feeling stuck while everyone else succeeds?'\n"
        "- Countdown/List: Promise actionable items, e.g., '3 habits that changed my life in 90 days...'\n"
        "- Challenge/Question: Engage curiosity, e.g., 'Can you handle 30 seconds of brutal honesty?'\n"
        "- Story Hook: Personal or cinematic mini-story, e.g., 'I was broke, depressed, ready to quit...'\n"
        "- Urgency Hook: Create FOMO, e.g., 'Stop scrolling. Your future self is begging...'\n"
        "Requirements:\n"
        "- Active voice, present tense\n"
        "- Curiosity gap\n"
        "- Relatable to fear, stress, control, discipline\n"
        "- Pick 1–2 styles per video\n\n"

        "2) STORY (4–55 seconds, 55–75 words)\n"
        "Structure: Scene, conflict, wisdom-in-action, transformation. Use vivid 5–8 word sentences. Cinematic, modern, emotional tone.\n"
        "Final line must be punchy (under 8 words).\n\n"

        "3) TITLE (40–70 characters)\n"
        "Format: [Emotional Hook] | [Curiosity] | [Authority]. Start with Stoic, Marcus Aurelius, or Ancient Wisdom. Use power words.\n\n"

        "4) TAGS (8–12 tags)\n"
        "Include broad, niche, trending. Comma-separated, lowercase.\n\n"

        "5) DESCRIPTION WITH EMOJIS (UNDER 1000 CHARACTERS)\n"
        "6–12 emojis, poetic, inspiring, mention discipline, perspective, ancient wisdom, Marcus Aurelius. Soft CTA to subscribe.\n\n"

        "====================================================\n"
        "SOURCE MATERIAL\n"
        "====================================================\n"
        f"Quote: \"{quote_row.get('quotes')}\"\n"
        f"Theme: {quote_row.get('Theme')}\n"
        f"Application: {quote_row.get('Application')}\n"
        f"Historical Context: {quote_row.get('Context')}\n\n"

        "====================================================\n"
        "OUTPUT FORMAT (EXACT)\n"
        "====================================================\n"
        "Hook: [text]\n"
        "Story: [text]\n"
        "Title: [text]\n"
        "Tags: [tag1, tag2, ...]\n"
        "Description: [text with emojis]\n\n"

        "Tone:\n"
        "- Write like texting a friend profound advice.\n"
        "- No clichés, no generic motivation.\n"
        "- High visuals, high emotion, high retention.\n\n"

        "Now create the viral short:"
    )

    payload = {
        'model': 'gpt-5-mini',
        'messages': [{'role': 'user', 'content': prompt}]
    }

    if not GPT_URL or not GPT_KEY:
        logger.error('GPT_URL or GPT_KEY not set in environment.')
        return None, None, None, None, None

    headers = {'Authorization': f'Bearer {GPT_KEY}'}
    r = requests.post(GPT_URL, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    body = r.json()

    try:
        content = body['choices'][0]['message']['content']
    except (KeyError, IndexError):
        logger.error('Unexpected GPT response structure: %s', body)
        raise

    # Parse Output Fields
    lines = content.strip()

    def extract_block(start_key, end_key=None):
        if start_key not in lines:
            return ""
        start = lines.find(start_key) + len(start_key)
        if end_key and end_key in lines[start:]:
            end = lines.find(end_key, start)
            return lines[start:end].strip()
        else:
            # return until end of text
            return lines[start:].strip()

    hook = extract_block("Hook:", "Story:")
    story = extract_block("Story:", "Title:")
    title = extract_block("Title:", "Tags:")
    tags = extract_block("Tags:", "Description:")
    description = extract_block("Description:", None)
    
    # Parse tags more leniently
    if "Tags:" in lines:
        tags_section = lines.split("Tags:", 1)[1].strip()
        tags = tags_section.split("\n")[0].strip()
    else:
        theme = quote_row.get('Theme', '').lower()
        tags = f"stoicism, motivation, wisdom, {theme}, self improvement, philosophy, mindset, personal growth"

    filename = _slugify(hook)

    logger.debug(
        f'Generated hook: {hook} | title: {title} | tags: {tags[:40]}...'
    )

    return hook, story, title, tags, description, filename
