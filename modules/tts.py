import os
import requests
import json
import logging
import base64
import re

from modules.gpt_client import GPT_URL as GPT_API_URL, GPT_KEY as GPT_API_KEY

TTS_URL = os.environ.get('BYTEZ_API_URL')
VOICE = os.environ.get('TTS_VOICE', 'am_michael')

TTS_USE_V2 = os.environ.get('TTS_USE_V2', '').lower() in ('1', 'true', 'yes')
TTS_BYTEZ_KEY = os.environ.get('BYTEZ_API_KEY')

logger = logging.getLogger("pipeline.tts")


def generate_tts_v2(text: str, voice_folder: str, model: str = 'openai/tts-1-hd') -> str | None:
    """Call a Bytez-style TTS HTTP endpoint and download the returned `output` URL.

    Endpoint: POST {TTS_URL}/models/v2/{model}
    Headers: Authorization: <key>
    Body: {"text": "..."}
    Response: {"error": null, "output": "https://.../audio/12345"}
    """
    os.makedirs(voice_folder, exist_ok=True)
    if not TTS_URL:
        logger.error('TTS_API_URL not set; skipping tts v2 generation.')
        return None
    if not TTS_BYTEZ_KEY:
        logger.error('BYTEZ_KEY not set; cannot call Bytez-style TTS endpoint')
        return None

    url = TTS_URL.rstrip('/') + f"/{model}"

    headers = {'Authorization': TTS_BYTEZ_KEY, 'Content-Type': 'application/json'}
    payload = {"params":{"voice": "onyx","speed": "1"},'text': text}
    logger.debug('Calling TTS v2 at %s', url)
    
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    body = r.json()
    if not body:
        logger.error('Empty response from TTS v2')
        return None
    output = body.get('output')
    if not output:
        logger.error('TTS v2 returned no output URL: %s', body)
        return None
    # download audio
    raw_b64 = output
    audio_bytes = base64.b64decode(raw_b64)
    
    path = os.path.join(voice_folder, "voice.mp3")
    with open(path, "wb") as f:
        f.write(audio_bytes)

    logger.info('TTS v2 audio saved: %s', path)
    return path


def generate_tts(story, voice_folder, filename=None):
    # Optionally use the Bytez-style v2 endpoint
    if TTS_USE_V2:
        logger.info('Using TTS v2 (Bytez-style)')
        # default model can be overridden via env TTS_MODEL
        model = os.environ.get('TTS_MODEL', 'openai/tts-1-hd')
        return generate_tts_v2(story, voice_folder, model=model)

    # legacy TTS path
    os.makedirs(voice_folder, exist_ok=True)
    TTS_URL= os.environ.get('TTS_API_URL')
    if not TTS_URL:
        logger.error('TTS_API_URL not set; skipping tts generation.')
        return None
    
    payload = {'model': 'kokoro', 'input': story, 'voice': VOICE}
    logger.debug('Requesting TTS for story length %d words.', len(story.split()))
    r = requests.post(TTS_URL, json=payload, timeout=60)
    r.raise_for_status()
    if r.headers.get('Content-Type', '').startswith('audio/'):
        filename = f"{filename}.mp3" if filename else 'voice.mp3'
        path = os.path.join(voice_folder, filename)
        with open(path, 'wb') as f:
            f.write(r.content)
    else:
        body = r.json()
        if 'url' in body:
            dl = requests.get(body['url'])
            path = os.path.join(voice_folder, 'voice.mp3')
            with open(path, 'wb') as f:
                f.write(dl.content)
        else:
            b64 = body.get('audio', '')
            path = os.path.join(voice_folder, 'voice.mp3')
            with open(path, 'wb') as f:
                f.write(base64.b64decode(b64))
    logger.info('TTS audio saved: %s', path)
    return path

def tts_get_sentences(sentences: list[str], output_dir, speaker_id="p240", server_url="http://localhost:5002"):
    """
    Generate TTS audio for each sentence in the text.

    Args:
        text (str): Text to convert to speech.
        output_dir (str): Directory to save WAV files.
        speaker_id (str): Speaker ID.
        server_url (str): Coqui TTS server URL.

    Returns:
        List[str]: Paths to generated audio files.
    """
    # Ensure output directory exists
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Split text into sentences using punctuation
    #sentences = re.split(r'(?<=[.!?]) +', text.strip())

    audio_files = []

    for i, sentence in enumerate(sentences, start=1):
        out_file = Path(output_dir) / f"sentence_{i}.wav"
        payload = {
            "text": sentence,
            "speaker_id": speaker_id,
            "style_wav": "",
            "language_id": ""
        }

        response = requests.get(f"{server_url}/api/tts", params=payload, stream=True)
        if response.status_code == 200:
            with open(out_file, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"Audio saved: {out_file}")
            audio_files.append(str(out_file))
        else:
            print(f"Error {response.status_code}: {response.text}")

    return audio_files

def tts_get(script: str, output_file, speaker_id="p364", server_url="http://localhost:5002"):
    """
    Generate TTS audio for each sentence in the text.

    Args:
        text (str): Text to convert to speech.
        output_file (str): Path to save the WAV file.
        speaker_id (str): Speaker ID.
        server_url (str): Coqui TTS server URL.

    Returns:
        str: Path to the generated audio file.
    """

    payload = {
        "text": script,
        "speaker_id": speaker_id,
        "style_wav": "",
        "language_id": ""
    }

    response = requests.get(f"{server_url}/api/tts", params=payload, stream=True)
    if response.status_code == 200:
        with open(output_file, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Audio saved: {output_file}")
    else:
        print(f"Error {response.status_code}: {response.text}")

    return output_file

def suggest_voice_vibe(script: str) -> dict | None:
    """Ask the GPT API to suggest a short `voice` and `vibe` for a motivational script.

    Returns a dict like: {"voice": "am_michael", "vibe": "calm_inspiring", "notes": "..."}
    If GPT is unavailable or parsing fails, returns None.
    """
    if not GPT_API_URL or not GPT_API_KEY:
        logger.warning('GPT API not configured; unable to suggest voice/vibe.')
        return None

    prompt = (
        "You are a creative assistant that suggests the best voice and vibe for a short motivational narration.\n\n"
        "Return ONLY a JSON object with the keys: voice, vibe, and optional notes.\n"
        "- `voice`: a short handle for a TTS voice (e.g. 'am_michael', 'female_calm', 'narrator_warm').\n"
        "- `vibe`: short descriptive tag for the emotional tone (e.g. 'inspiring', 'calm_inspiring', 'urgent', 'warm_reassuring').\n"
        "- `notes`: (optional) one sentence with guidance for pacing or emphasis.\n\n"
        "Here is the script to analyze:\n\n" + script + "\n\n"
        "Keep values short. Respond only with valid JSON."
    )

    payload = {'model': 'gpt-5-mini', 'messages': [{'role': 'user', 'content': prompt}]}
    headers = {'Authorization': f'Bearer {GPT_API_KEY}'}
    try:
        r = requests.post(GPT_API_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        body = r.json()
    except Exception as e:
        logger.error('Error calling GPT for voice/vibe suggestion: %s', e)
        return None

    try:
        content = body['choices'][0]['message']['content']
    except Exception:
        logger.debug('Full GPT response: %s', body)
        logger.error('Unexpected GPT response structure while suggesting voice/vibe')
        return None

    # Try to extract a JSON object from the model output
    m = re.search(r"\{.*\}", content, re.S)
    if m:
        try:
            parsed = json.loads(m.group(0))
            # normalize keys to strings and strip values
            result = {k: (v.strip() if isinstance(v, str) else v) for k, v in parsed.items()}
            logger.debug('Parsed voice/vibe from JSON: %s', result)
            return result
        except Exception:
            logger.debug('Failed to parse JSON block; falling back to key:value parsing')

    # Fallback: parse simple lines like 'voice: am_michael' and 'vibe: inspiring'
    result = {}
    for line in content.splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            k = k.strip().lower()
            v = v.strip().strip('"')
            if k in ('voice', 'vibe', 'notes') and v:
                result[k] = v

    if result:
        logger.debug('Parsed voice/vibe from key:value: %s', result)
        return result

    logger.error('Unable to parse voice/vibe suggestion from GPT output: %s', content)
    return None
