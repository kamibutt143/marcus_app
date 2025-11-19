import os, logging

logger = logging.getLogger("pipeline.prompts")

# Visual styles optimized for Imagen 4.0 Ultra clarity & human realism
VISUAL_STYLES = [
    "cinematic soft lighting, warm highlights, subtle contrast, filmic realism",
    "golden hour side lighting, shallow depth of field, high dynamic range",
    "moody atmospheric lighting, soft shadows, natural tones",
    "clean minimal composition, balanced contrast, photorealistic clarity",
    "dramatic rim lighting, deep shadows, contemplative mood"
]

# Expanded philosophical-stoic scene elements (NO horror, NO chaos)
SCENE_ELEMENTS = [
    # Stoic discipline & calm in action
    "a calm person standing still in a busy street, composed and focused",
    "an individual journaling beside a softly lit window at dawn, reflective mood",
    "a lone figure walking steadily through morning fog, disciplined purpose",
    "a person reading an ancient philosophy book in a quiet library",
    "a figure meditating on a cliff at sunrise, serene atmosphere",
    "a person training alone in early morning light, showing inner discipline",
    "a thoughtful person gazing at the horizon, hands behind back, contemplative",
    "a figure standing strong as winds blow lightly, symbolizing inner resilience",
    
    # Stronger closing visuals
    "a silhouette standing atop a hill as first light breaks, hopeful and grounded",
    "a person closing their eyes and breathing deeply, peaceful transformation"
]

def generate_prompts_for_story(hook, story, audio_seconds=25):
    """
    Generate high-quality prompts optimized for Google Imagen 4.0 Ultra.
    Improved logic:
    - Uses audio length instead of word count.
    - Smarter scene selection (emotionally matched).
    """

    # Determine how many images to generate based on audio duration
    if audio_seconds <= 20:
        n = 2
    elif audio_seconds <= 40:
        n = 4
    elif audio_seconds <= 60:
        n = 6
    else:
        n = 7

    logger.debug(f'Audio length {audio_seconds}s -> generating {n} prompts.')

    prompts = []

    story_lower = story.lower()

    # Thematic signals
    has_nature = any(w in story_lower for w in ["mountain", "sky", "sunrise", "dawn", "wind", "nature"])
    has_introspection = any(w in story_lower for w in ["think", "mind", "reflect", "realize", "understand", "breath"])
    has_action = any(w in story_lower for w in ["walk", "run", "fight", "move", "train", "push"])

    for i in range(n):
        # STYLE ROTATION
        style = VISUAL_STYLES[i % len(VISUAL_STYLES)]

        # SCENE SELECTION LOGIC
        if i == 0:
            # Opening image → mood-setter
            if has_introspection:
                scene = SCENE_ELEMENTS[1]   # journaling
            elif has_nature:
                scene = SCENE_ELEMENTS[4]   # meditating at sunrise
            else:
                scene = SCENE_ELEMENTS[0]   # calm in chaos
        elif i == n - 1:
            # Closing image → transformation symbol
            if has_action:
                scene = SCENE_ELEMENTS[5]   # training discipline
            else:
                scene = SCENE_ELEMENTS[8]   # silhouette sunrise
        else:
            # Middle frames → variety but aligned
            if has_nature:
                scene = SCENE_ELEMENTS[2]   # walking through fog
            elif has_introspection:
                scene = SCENE_ELEMENTS[6]   # gazing at horizon
            else:
                scene = SCENE_ELEMENTS[3]   # reading philosophy

        # Build final prompt
        prompt_text = (
            f"{scene}. "
            f"Inspired by the stoic theme: {hook[:60].rstrip('.')}. "
            f"{style}. "
            f"Vertical 9:16 aspect ratio. "
            f"Ultra-realistic, cinematic, soft natural lighting. "
            f"No text, no watermarks, no distortions."
        )

        prompts.append({"text": prompt_text})

    logger.info(f'Generated {len(prompts)} Imagen 4.0-optimized prompts.')
    return prompts
