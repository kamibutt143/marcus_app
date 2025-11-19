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
        "You are a viral YouTube Shorts scriptwriter specializing in stoic philosophy and ancient wisdom content.\n\n"
        "**Your Mission:**\n"
        "Craft a 60-second viral short that turns this quote into an unforgettable moment.\n\n"
        "**Create 4 Elements:**\n\n"
        "1) **HOOK** (0-3 seconds, 5-10 words):\n"
        "   Format options:\n"
        "   - Shocking question: \"What if everything you fear is a lie?\"\n"
        "   - Bold claim: \"This ancient trick stops anxiety instantly.\"\n"
        "   - Surprising stat: \"Marcus Aurelius did this every morning.\"\n"
        "   Requirements:\n"
        "   - Pattern interrupt (stop the scroll)\n"
        "   - Create curiosity gap\n"
        "   - Active voice, present tense\n"
        "   - Relatable pain point or desire\n\n"
        "2) **STORY** (4-55 seconds, 35-55 words):\n"
        "   Structure: Setup → Conflict → Resolution\n"
        "   - Open with a vivid scene (sensory details)\n"
        "   - Introduce tension or contradiction\n"
        "   - Show the wisdom in action (concrete example)\n"
        "   - Connect to modern life (work, relationships, stress)\n"
        "   - End with insight or transformation\n"
        "   Style:\n"
        "   - Short sentences (5-8 words avg)\n"
        "   - Contractions, conversational tone\n"
        "   - Visual verbs (grabbed, whispered, shattered)\n"
        "   - No abstract philosophy—paint a picture\n\n"
        "3) **TITLE** (40-70 characters):\n"
        "   Formula: [Emotional Hook] | [Benefit/Curiosity] | [Authority]\n"
        "   Examples:\n"
        "   - \"The Stoic Secret to Instant Calm | Marcus Aurelius\"\n"
        "   - \"Why Smart People Stay Quiet | Ancient Wisdom Explained\"\n"
        "   Requirements:\n"
        "   - Front-load keywords (first 3-4 words)\n"
        "   - Use power words (secret, mistake, truth, why)\n"
        "   - Capitalize major words\n\n"
        "4) **TAGS** (8-12 tags):\n"
        "   Strategy: 40% broad + 40% niche + 20% trending\n"
        "   Broad: stoicism, philosophy, motivation, self improvement\n"
        "   Niche: marcus aurelius, epictetus, stoic quotes, ancient wisdom\n"
        "   Trending: mindset, personal growth, mental health, productivity\n"
        "   Format: comma-separated, lowercase\n\n"
        "**Source Quote:**\n"
        f"Quote: \"{quote_row.get('quotes')}\"\n"
        f"Theme: {quote_row.get('Theme')}\n"
        f"Application: {quote_row.get('Application')}\n"
        f"Historical Context: {quote_row.get('Context')}\n\n"
        "**Output Format (exact):**\n"
        "Hook: [hook]\n"
        "Story: [story]\n"
        "Title: [title]\n"
        "Tags: [tag1, tag2, tag3, ...]\n\n"
        "**Tone Guidelines:**\n"
        "- Write like you're texting a friend profound advice\n"
        "- Avoid: \"In today's world...\", \"It's important to...\", generic motivation\n"
        "- Use: Specific details, surprising angles, conversational wisdom\n"
        "- Test: Would this stop your scroll? Does it feel fresh?\n\n"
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
    except (KeyError, IndexError) as e:
        logger.error('Unexpected GPT response structure: %s', body)
        raise
    # parse Hook, Story, Title, and Tags
    if 'Story:' not in content:
        logger.error('Missing "Story:" separator in model output.')
        raise ValueError('Model output missing Story separator')
    
    # Extract each field
    lines = content.strip()
    hook = ''
    story = ''
    title = ''
    tags = ''
    
    # Parse Hook
    if 'Hook:' in lines:
        hook_start = lines.find('Hook:') + 5
        hook_end = lines.find('Story:')
        hook = lines[hook_start:hook_end].strip()
    
    # Parse Story
    if 'Story:' in lines:
        story_start = lines.find('Story:') + 6
        story_end = lines.find('Title:') if 'Title:' in lines else len(lines)
        story = lines[story_start:story_end].strip()
    
    # Parse Title (fallback to hook if missing)
    if 'Title:' in lines:
        title_start = lines.find('Title:') + 6
        title_end = lines.find('Tags:') if 'Tags:' in lines else len(lines)
        title = lines[title_start:title_end].strip()
    else:
        title = hook  # Use hook as title if not provided
        logger.debug('Title not provided by GPT, using hook as title')
    
    # Parse Tags
    if 'Tags:' in lines:
        tags_start = lines.find('Tags:') + 5
        tags = lines[tags_start:].strip()
    else:
        # Generate default tags based on theme
        theme = quote_row.get('Theme', '').lower()
        tags = f"stoicism, motivation, wisdom, {theme}, self improvement, philosophy, mindset, personal growth"
        logger.debug('Tags not provided by GPT, using defaults')
    
    filename = _slugify(hook)
    logger.debug(f'Generated hook: {hook} | title: {title} | filename: {filename} | tags: {tags[:50]}...')
    return hook, story, title, tags, filename
