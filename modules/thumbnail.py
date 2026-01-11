"""Thumbnail prompt generator for YouTube Shorts.

Provides a function that formats a prompt specifically for
`google/imagen-4-0-ultra-generate-001` following the template you supplied.
"""

import json
import os, requests

import logging

logger = logging.getLogger("thumbnail")

def generate_thumbnail_prompt(hook: str, script: str) -> str:
    """
    Build a prompt for generating a YouTube Short thumbnail.

    If `model` suggests Imagen Ultra, returns the exact template requested.
    Otherwise returns a concise cinematic prompt useful for imagen models.
    """
    # Ensure hook is used verbatim (strip surrounding quotes/spaces but do not add quotes)
    hook_clean = hook.strip()
    # Choose a vibrant color for the text
    color = os.environ.get('CAPTION_COLOR_SCHEME', 'yellow')
    prompt = (
    "Generate a single YouTube Short thumbnail image prompt for google/imagen-4-0-ultra-generate-001. "
    f"Vertical 9:16 aspect ratio. Create a hyper-realistic, cinematic scene based on this story: {script} "
    f"Integrate the text '{hook_clean}' prominently in the image using vibrant '{color}' bold font that's highly legible on mobile. "
    "Focus on key symbolic elements from the story, use dramatic lighting, and create emotional resonance. "
    "Return only the final clean image prompt without any explanations or additional text."
    )

    payload = {
        'model': 'gpt-5-mini',
        'messages': [{
            "role": "system", 
            "content": "You MUST return a JSON array with exactly one object containing a 'text' field. Example: [{'text': 'your prompt here'}]"
        },{'role': 'user', 'content': prompt}]
    }
    GPT_URL = os.getenv('GPT_API_URL')
    GPT_KEY = os.getenv('GPT_API_KEY')
    if not GPT_URL or not GPT_KEY:
        logger.error('GPT_URL or GPT_KEY not set in environment.')
        exit(0)

    headers = {'Authorization': f'Bearer {GPT_KEY}', 'Content-Type': 'application/json'}
    try:
        r = requests.post(GPT_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        res = r.json()
        content = res['choices'][0]['message']['content']
        
        # Try to parse as JSON first
        try:
            parsed = json.loads(content)
            # If it's a list, take the first item's text
            if isinstance(parsed, list) and len(parsed) > 0:
                if isinstance(parsed[0], dict) and 'text' in parsed[0]:
                    prompt_text = parsed[0]['text']
                else:
                    prompt_text = str(parsed[0])
            # If it's a single object with 'text' field
            elif isinstance(parsed, dict) and 'text' in parsed:
                prompt_text = parsed['text']
            else:
                prompt_text = content  # Fallback to raw content
        except json.JSONDecodeError:
            # Content is plain text - use it directly
            prompt_text = content
        
        # Clean up and return ONLY the text string
        prompt_text = prompt_text.strip()
        logger.info(f'Generated 1 prompt via GPT.')
        return prompt_text  # ← Just return the string
        
    except Exception as e:
        logger.warning(f'GPT prompt generation failed: {e} — falling back to local generator')
        return ""  # Return empty string as fallback

def create_thumbnail(hook: str, script: str, folderPath: str) -> str | None:
    """Create a thumbnail image using the generated prompt.

    Returns the path to the saved thumbnail image, or None on failure.
    """
    prompt = generate_thumbnail_prompt(hook, script)
    # logger.info(f'Generated thumbnail prompt: {prompt}')
    # exit(0)
    if not prompt:
        logger.error('Failed to generate thumbnail prompt.')
        return None

    from modules.image_gen import _generate_with_http

    thumbnail_path = _generate_with_http(
        prompt_text=prompt,
        prompt_id='thumbnail',
        images_folder=folderPath,
        max_attempts=3
    )

    if thumbnail_path:
        logger.info(f'Thumbnail generated at: {thumbnail_path}')
    else:
        logger.error('Thumbnail generation failed.')

    return thumbnail_path