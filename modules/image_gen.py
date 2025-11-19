import os
import base64
import logging
import time
import random
from typing import List
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

try:
    import requests
except Exception:
    requests = None

IMAGE_URL = os.environ.get('BYTEZ_API_URL')
IMAGE_KEY = os.environ.get('BYTEZ_API_KEY')
IMAGE_TIMEOUT = float(os.environ.get('IMAGE_TIMEOUT', '30'))
IMAGE_MAX_ATTEMPTS = int(os.environ.get('IMAGE_MAX_ATTEMPTS', '3'))


def _parse_timeout(value):
    """Parse timeout env which may be a single float or 'connect,read' pair."""
    if not value:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value)
    if ',' in s:
        parts = [p.strip() for p in s.split(',', 1)]
        try:
            return (float(parts[0]), float(parts[1]))
        except Exception:
            return float(parts[0])
    try:
        return float(s)
    except Exception:
        return None

logger = logging.getLogger("pipeline.image")


def _save_bytes(path: str, data: bytes):
    with open(path, 'wb') as f:
        f.write(data)


def _decode_b64_maybe(b64):
    if isinstance(b64, bytes):
        return b64
    if isinstance(b64, str):
        if b64.startswith('data:'):
            # data URI
            try:
                return base64.b64decode(b64.split(',', 1)[1])
            except Exception:
                return base64.b64decode(b64)
        return base64.b64decode(b64)
    raise TypeError('unsupported image payload')


def _looks_like_base64_image(s: str) -> bool:
    if not isinstance(s, str):
        return False
    # data URI
    if s.startswith('data:image/'):
        return True
    # heuristic: long base64 string (>200 chars) and contains only base64 chars
    b64chars = set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\n\r')
    if len(s) > 200 and set(s).issubset(b64chars):
        return True
    return False


def _find_base64_image(obj):
    # Recursively walk dict/list looking for base64 image candidates
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (str, bytes)) and _looks_like_base64_image(v):
                return v
            res = _find_base64_image(v)
            if res:
                return res
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (str, bytes)) and _looks_like_base64_image(item):
                return item
            res = _find_base64_image(item)
            if res:
                return res
    return None


# Bytez SDK removed: only HTTP-based generation is supported now.


def _generate_with_http(prompt_text, prompt_id, images_folder, max_attempts=None):
    """Generate one image via HTTP API fallback. Returns path or None."""
    if not requests:
        logger.error('requests library not available')
        return None
    if not IMAGE_URL or not IMAGE_KEY:
        logger.error('IMAGE_URL/IMAGE_KEY not configured')
        return None
    if max_attempts is None:
        max_attempts = IMAGE_MAX_ATTEMPTS
    BYTEZ_IMAGE_MODEL = os.environ.get('BYTEZ_IMAGE_MODEL', 'imagen-4.0')
    url = IMAGE_URL.rstrip('/') + f"/{BYTEZ_IMAGE_MODEL}"
    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        try:
            headers = {
                'Authorization': IMAGE_KEY,
                'Content-Type': 'application/json',
                'Accept': 'image/png',
            }
            payload = {'params':{'aspectRatio':'9:16', 'imageSize':'2k'}, 'text': prompt_text}
            logger.debug('HTTP image API request for prompt id=%s (attempt %d)', prompt_id, attempt)
            timeout_param = _parse_timeout(os.environ.get('IMAGE_TIMEOUT', IMAGE_TIMEOUT))
            r = requests.post(url, headers=headers, json=payload, timeout=timeout_param)
            r.raise_for_status()

            if r.headers.get('Content-Type', '').startswith('image/') and r.content:
                ext = r.headers.get('Content-Type').split('/')[-1].split(';')[0] or 'png'
                filename = f'image_{prompt_id}.{ext}'
                path = os.path.join(images_folder, filename)
                _save_bytes(path, r.content)
                logger.info('Image saved (http): %s', path)
                return path

            body = None
            try:
                body = r.json()
            except Exception:
                logger.debug('HTTP response not JSON; len=%d', len(r.content))

            b64 = None
            if body:
                b64 = (
                    body.get('generatedImages', [{}])[0]
                    .get('image', {})
                    .get('imageBytes')
                ) if isinstance(body.get('generatedImages'), list) else None
                if not b64:
                    b64 = body.get('image_base64') or body.get('image') or body.get('data') or body.get('b64') or body.get('base64')

            if not b64:
                # Some APIs (like Bytez HTTP wrapper) return a remote URL in 'output'
                # e.g. {'error': None, 'output': 'https://cdn.bytez.com/.../image.png'}
                output_url = None
                if isinstance(body, dict):
                    output_url = body.get('output') or body.get('url') or body.get('image_url')
                if output_url and isinstance(output_url, str) and output_url.startswith('http'):
                    try:
                        logger.info('Downloading remote image from URL: %s', output_url)
                        dr = requests.get(output_url, timeout=IMAGE_TIMEOUT)
                        dr.raise_for_status()
                        filename = f'image_{prompt_id}.png'
                        path = os.path.join(images_folder, filename)
                        _save_bytes(path, dr.content)
                        logger.info('Downloaded and saved remote image: %s', path)
                        return path
                    except Exception:
                        logger.exception('Failed to download remote image from output URL')
                candidate = _find_base64_image(body) if body else None
                if candidate:
                    b64 = candidate
                    logger.debug('Found base64 candidate via recursive search')
                else:
                    logger.error('Image API returned unexpected body: %s', (body if body else r.text[:1000]))
                    raise ValueError('No image bytes returned')

            decoded = _decode_b64_maybe(b64)
            filename = f'image_{prompt_id}.png'
            path = os.path.join(images_folder, filename)
            _save_bytes(path, decoded)
            logger.info('Image saved (http-b64): %s', path)
            return path
        except Exception:
            logger.exception('Attempt %d failed for prompt id=%s', attempt, prompt_id)
            if attempt < max_attempts:
                # jittered exponential backoff capped at 30s
                base = min(30, 2 ** attempt)
                jitter = random.uniform(0, min(5, base * 0.5))
                backoff = base + jitter
                logger.info('Retrying after %.1fs...', backoff)
                time.sleep(backoff)
            else:
                logger.error('Max attempts reached for prompt id=%s. Skipping.', prompt_id)
                return None


def generate_images(prompts: List[dict], images_folder: str) -> List[str]:
    os.makedirs(images_folder, exist_ok=True)
    paths = []

    logger.info('Initializing image generation model...')

    if not IMAGE_URL or not IMAGE_KEY or not requests:
        logger.error('No HTTP image provider configured (IMAGE_API_URL+IMAGE_API_KEY). Skipping image generation.')
        return []

    logger.info('Starting image generation for %d prompts.', len(prompts))
    total = len(prompts)
    for idx, p in enumerate(prompts, start=1):
        prompt_text = p.get('text') or p.get('prompt') or ''
        prompt_id = p.get('id') or int(time.time() * 1000)

        logger.info('Generating image for prompt id=%s (%d/%d)', prompt_id, idx, total)
        # Generate using HTTP provider
        path = _generate_with_http(prompt_text, prompt_id, images_folder)

        if path:
            paths.append(path)

        # wait 10s between prompts (unless this was the last prompt)
        if idx < total:
            logger.debug('Sleeping 10s before next prompt to avoid rate limits')
            time.sleep(10)

    logger.info('Generated %d images.', len(paths))
    return paths
