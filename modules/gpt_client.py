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
        "You are a viral YouTube Shorts scriptwriter specializing in Stoic philosophy and high-retention storytelling. "
        "Your goal is to fix the common 'slow pacing' trap by creating a script designed for rapid visual cuts and a perfect psychological loop.\n\n"

        "====================================================\n"
        "CRITICAL GUIDELINES FOR RETENTION:\n"
        "====================================================\n"
        "- PACING: Write in 'micro-sentences' (2-4 words). Every sentence must represent a new visual cut or camera zoom.\n"
        "- NO FILLER: Avoid 'In the world of...' or 'Imagine if...'—get straight to the punch.\n"
        "- THE LOOP: The final word of the script must flow seamlessly into the first word of the Hook to create a 100%+ retention loop.\n\n"

        "====================================================\n"
        "DELIVER THESE 6 ELEMENTS IN THIS EXACT ORDER:\n"
        "====================================================\n\n"

        "1) HOOK (0–2s, max 8 words)\n"
        "Must be the direct 'payoff' or 'answer' to the ending's loop. Start with a visceral problem or a jarring truth.\n\n"

        "2) STORY (3–15s, **30–40 words**)\n"
        "Structure: Rapid Problem → Stoic Insight → Immediate Action. \n"
        "Crucial: Use 'staccato' phrasing. Each sentence must be a 'beat' for an editor to cut to a new visual (every 1.5 seconds).\n\n"
        
        "3) CTA (16–20s, max 10 words)\n"
        "DO NOT use generic 'Follow' or 'Like' prompts. Instead, ask a specific, challenging question related to the theme to trigger the comment algorithm (e.g., 'What are you avoiding?').\n\n"

        "4) TITLE (40–70 characters)\n"
        "Format: [Stoic Figure/Topic] | [High-Stakes Hook] | [Curiosity Gap]\n\n"

        "5) TAGS (8–12 tags)\n"
        "Broad + niche + trending, comma-separated.\n\n"

        "6) DESCRIPTION (Under 1000 chars)\n"
        "Reflective journal entry style. Include 6–12 emojis and a soft 'Join the path' CTA.\n\n"

        "====================================================\n"
        "SOURCE\n"
        "====================================================\n"
        f"Quote: \"{quote_row.get('quotes')}\"\n"
        f"Theme: {quote_row.get('Theme')}\n"
        f"Application: {quote_row.get('Application')}\n\n"

        "====================================================\n"
        "OUTPUT FORMAT\n"
        "====================================================\n"
        "Hook: [text]\n"
        "Story: [text]\n"
        "CTA: [text]\n"
        "Title: [text]\n"
        "Tags: [tag1, tag2, ...]\n"
        "Description: [text]\n\n"

        "Tone: Cold, cinematic, urgent, yet wise. No fluff. Write the script now."
    )

    payload = {
        # Ensure you use a high-reasoning model for complex script logic
        'model': 'gpt-4o', 
        'messages': [{'role': 'user', 'content': prompt}],
        
        # TEMPERATURE: 0.7 - 0.8 is ideal for 'Cinematic/Emotional' writing. 
        # Too low (0.2) makes it robotic; too high (1.0) might break your exact formatting.
        'temperature': 0.75, 
        
        # MAX_TOKENS: Ensure enough room for the description and tags.
        'max_tokens': 500,
        
        # TOP_P: Helps maintain variety in word choice for the 'Story' section.
        'top_p': 0.95,
        
        # PRESENCE_PENALTY: Prevents the AI from repeating the same Stoic cliches.
        'presence_penalty': 0.1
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
    story = extract_block("Story:", "CTA:")
    cta = extract_block("CTA:", "Title:")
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

    return hook, story, cta, title, tags, description, filename


def generate_title(title, hook) -> str:
    """Generate a concise title using GPT based on the provided title string."""
    if not GPT_URL or not GPT_KEY:
        logger.error('GPT_URL or GPT_KEY not set in environment.')
        return title  # Fallback to original title

    prompt = (
        "You are a creative assistant that generates concise, engaging YouTube short titles. "
        "Based on the input title and hook, create a shorter, viral title. Target the format: [Topic] | [Emotional Hook] "
        "**Include 1-2 relevant emojis (e.g., 🧠, 🛡️, 💪) to maximize appeal.**\n\n"
        "Also, generate **8-10** relevant hashtags for the video, always including #lightofdiscipline. "
        "Output the title and hashtags in a single line, and ensure the **total length does not exceed 100 characters.**\n\n"
        f"Input Title: {title}\n\n"
        f"Input Hook: {hook}\n\n"
        "Output:"
    )

    payload = {
        'model': 'gpt-5-mini',
        'messages': [{'role': 'user', 'content': prompt}]
    }

    headers = {'Authorization': f'Bearer {GPT_KEY}', 'Content-Type': 'application/json'}
    try:
        r = requests.post(GPT_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        res = r.json()
        content = res['choices'][0]['message']['content']
        concise_title = content.strip()
        logger.info(f'Generated concise title via GPT: {concise_title}')
        return concise_title
    except Exception as e:
        logger.warning(f'GPT title generation failed: {e} — falling back to original title')
        return title  # Fallback to original title
    
def generate_prompts_for_story(hook, story, cta, audio_seconds=25):
    """
    Generate high-quality prompts optimized for Google Imagen 4.0 Ultra.
    If GPT is configured (via `modules.gpt_client`), this will call the GPT endpoint
    to have the model author a JSON array of prompts. If GPT is not available or
    the call fails, it falls back to the local heuristic generator.
    """

    # Try AI-generated prompts first (if GPT configured)
    try:
        from modules import gpt_client
        GPT_URL =  os.environ.get('GPT_API_URL') #getattr(gpt_client, 'GPT_API_URL', None)
        GPT_KEY = os.environ.get('GPT_API_KEY') #getattr(gpt_client, 'GPT_API_KEY', None)
    except Exception:
        GPT_URL = None
        GPT_KEY = None

    if not GPT_URL or not GPT_KEY:
        logger.error('GPT_URL or GPT_KEY not set; using fallback prompt generator.')
        return None
    
    character_description = infer_character_description(story)

    # Build a clear instruction for the model to output a JSON array
    instruction = (
        "You are a prompt engineer for image generation, producing prompts optimized for Google Imagen 4.0 Ultra. Your task is to generate **EXACTLY FIVE (5) distinct, high-quality image prompt strings** tailored to the narrative flow. Each prompt must be tailored for **vertical 9:16 portrait**, photorealistic, cinematic, no text or logos. "
        f"Hook: {hook} Story: {story} CTA: {cta} Audio length seconds: {audio_seconds}\n"
        
        "**Character Consistency Directive:** "
        f"For Scene 1, introduce the protagonist with a precise, distinctive description: "
        f"{character_description}. Strong jawline, consistent facial proportions, the same hairstyle in all scenes, subtle eye bags that show discipline and struggle, and a small identifying detail (like a thin leather wristband).\n"
        "For Scenes 2–5:\n\n"
        "- Always depict **the exact same character**.\n"
        "- Preserve identical: face shape, jawline, nose structure, skin texture, hairstyle, build, and clothing.\n"
        "- Do NOT alter age, scars, accessories, or hair style.\n"
        "- Maintain the same color palette and overall visual tone.\n"
        "- Never generate alternate versions or different people.\n"
        "- Ensure continuity in lighting and mood to reflect the story progression.\n"
        "- No identity drift — maintain strict continuity throughout all scenes.\n\n"        
        
        f"**Visual Flow and Pacing for {audio_seconds}s Audio:** "
        
        "**Cinematic Scene Requirements (All Scenes):**"
        "- 9:16 vertical portrait orientation"
        "- Photorealistic, cinematic composition"
        "- Soft depth of field (optional: 85mm portrait lens look)"
        "- High dynamic range lighting"
        "- No text, logos, UI elements, timestamps, or watermarks"
        "- Emotion-driven framing"

        f"**Scene Structure for {audio_seconds}s audio:**"
        "- Scene 1 (Hook): High-contrast, emotionally intense, thumb-stopping image. A moment of tension."
        "- Scene 2 (Conflict): Visual metaphor of internal struggle (harsh lighting, fractured shadows, empty space)."
        "- Scene 3 (Stoic Insight): Calm but powerful composition; soft golden light; symbolic reflection or clarity."
        "- Scene 4 (Transformation): Emotional rise, stability, or empowerment; balanced composition."
        "- Scene 5 (CTA): Strong, iconic closing visual; silhouette, horizon, or symbolic object.\n\n"

        "Be specific about camera, lighting, mood, and composition for all 5 scenes.\n\n"
        
        "**OUTPUT FORMAT (MANDATORY)**:\n"
        "Output ONLY a valid JSON array containing EXACTLY 5 objects. Do not include any surrounding explanation or text.\n"
        "Example of the required structure:\n"
        "[\n"
        "  {\"text\": \"[Scene 1: Hook image prompt with detailed character and conflict, vertical 9:16]\"},\n"
        "  {\"text\": \"[Scene 2: Story image prompt building tension, same character, vertical 9:16]\"},\n"
        "  {\"text\": \"[Scene 3: Story image prompt delivering core wisdom, same character, vertical 9:16]\"},\n"
        "  {\"text\": \"[Scene 4: Story image prompt showing emotional transformation, same character, vertical 9:16]\"},\n"
        "  {\"text\": \"[Scene 5: CTA image prompt with action-oriented visual, same character, vertical 9:16]\"}\n"
        "]\n"
    )

    payload = {
        'model': 'gpt-5-mini',
        'messages': [{'role': 'user', 'content': instruction}]
    }

    headers = {'Authorization': f'Bearer {GPT_KEY}', 'Content-Type': 'application/json'}
    try:
        import requests
        r = requests.post(GPT_URL, headers=headers, json=payload, timeout=120)
        r.raise_for_status()
        res = r.json()
        content = res['choices'][0]['message']['content']

        # Expect a JSON array
        try:
            parsed = json.loads(content)
            # Validate list of dicts
            if isinstance(parsed, list):
                prompts = []
                for item in parsed:
                    if isinstance(item, dict) and 'text' in item:
                        prompts.append({'text': item['text']})
                    elif isinstance(item, str):
                        prompts.append({'text': item})
                if prompts:
                    logger.info(f'Generated {len(prompts)} prompts via GPT.')
                    return prompts
        except Exception:
            # If parsing failed, fall back to naive line-splitting
            lines = [l.strip() for l in content.splitlines() if l.strip()]
            prompts = [{'text': l} for l in lines[:7]]
            if prompts:
                logger.info(f'Generated {len(prompts)} prompts via GPT (line fallback).')
                return prompts
    except Exception as e:
        logger.warning(f'GPT prompt generation failed: {e} — falling back to local generator')

    return  None

def infer_character_description(story: str) -> str:
    """
    Generate a dynamic, descriptive character template extracted from the story.
    This avoids calling GPT and uses simple heuristics.
    """
    story_lower = story.lower()

    # Gender detection (rough heuristic)
    if "her " in story_lower or "she " in story_lower:
        gender = "female"
    else:
        gender = "male"

    # Age inference
    if any(x in story_lower for x in ["old", "elder", "aged"]):
        age = "older"
    elif any(x in story_lower for x in ["young", "youth"]):
        age = "young"
    else:
        age = "mid-30s"

    # Emotion/inference
    if any(x in story_lower for x in ["struggle", "pressure", "pain"]):
        mood = "carrying quiet tension"
    elif any(x in story_lower for x in ["calm", "peace", "clarity"]):
        mood = "calm and focused"
    else:
        mood = "thoughtful and determined"

    # Clothing inference
    if "ancient" in story_lower or "stoic" in story_lower:
        clothing = "simple grey ancient-style robes"
    else:
        clothing = "minimalist modern clothing"

    return (
        f"A {gender} figure in their {age}, with a {mood} expression, wearing {clothing}. "
        f"Short dark hair, defined features, presence of inner discipline and resolve."
    )

def generate_youtube_title(title) -> str:
    """Generate a concise title using GPT based on the provided title string."""
    if not GPT_URL or not GPT_KEY:
        logger.error('GPT_URL or GPT_KEY not set in environment.')
        return title  # Fallback to original title

    prompt = (
        "You are a creative assistant that generates concise, engaging YouTube Short titles. "
        "Based on the input title and hook, create a shorter, viral title in the format: "
        "[Topic] | [Emotional Hook]. Add 1–2 fitting emojis for extra appeal.\n\n"

        "The generated **title must automatically include the tags** "
        "#motivation #quotes #inspiration at the end.\n\n"

        "Next, generate **8–10 relevant hashtags** for the video, always including #lightofdiscipline.\n"
        "Output the final title and hashtags in a **single line**, with a **maximum total length of 100 characters**.\n\n"

        f"Input Title: {title}\n\n"
        "Output:"
    )

    payload = {
        'model': 'gpt-5-mini',
        'messages': [{'role': 'user', 'content': prompt}]
    }

    headers = {'Authorization': f'Bearer {GPT_KEY}', 'Content-Type': 'application/json'}
    try:
        r = requests.post(GPT_URL, headers=headers, json=payload, timeout=60)
        r.raise_for_status()
        res = r.json()
        content = res['choices'][0]['message']['content']
        concise_title = content.strip()
        logger.info(f'Generated concise title via GPT: {concise_title}')
        return concise_title
    except Exception as e:
        logger.warning(f'GPT title generation failed: {e} — falling back to original title')
        return title  # Fallback to original title
 

