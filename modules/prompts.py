import os, logging

logger = logging.getLogger("pipeline.prompts")

# Visual style templates optimized for Google Imagen 4.0
VISUAL_STYLES = [
    "photorealistic, cinematic lighting, golden hour glow, film photography aesthetic",
    "dramatic atmosphere, volumetric lighting, deep shadows, rich color palette",
    "epic composition, dynamic perspective, high contrast, professional cinematography",
    "intimate portrait style, natural soft light, emotional resonance, depth of field",
    "powerful low angle view, dramatic sky, bold composition, striking visual impact"
]

# Scene elements optimized for Imagen's strengths (realism, lighting, composition)
# Focus on human subjects demonstrating stoic principles through action
SCENE_ELEMENTS = [
    "person helping stranger in urban setting while others walk past, showing compassion in action",
    "solitary figure standing calmly on mountain peak at sunrise, symbolizing inner strength",
    "close-up of person's hands writing in leather journal by morning window light, reflecting on wisdom",
    "individual training alone at dawn while city sleeps, demonstrating discipline and focus",
    "calm person walking purposefully through chaotic crowded street, embodying stoic composure",
    "someone reading ancient philosophy book in quiet library with dust particles in light beam",
    "person standing firm as storm clears behind them on hilltop, representing resilience",
    "focused individual practicing martial arts at sunrise, showing dedication and self-mastery"
]

def generate_prompts_for_story(hook, story):
    """Generate high-quality prompts optimized for Google Imagen 4.0 Ultra.
    
    Imagen 4.0 excels at:
    - Photorealistic rendering with accurate lighting
    - Natural human poses and expressions
    - Architectural and environmental detail
    - Text-free compositions
    
    Prompt structure: [Scene] + [Style] + [Technical specs]
    """
    words = len(story.split())
    n = 2
    if words > 240:
        n = 5
    elif words > 160:
        n = 4
    elif words > 80:
        n = 3
    
    logger.debug(f'Story length {words} words -> generating {n} prompts for Imagen 4.0.')
    prompts = []
    
    # Extract key themes/words from story for context
    story_lower = story.lower()
    has_action = any(word in story_lower for word in ['fight', 'battle', 'struggle', 'challenge', 'face'])
    has_nature = any(word in story_lower for word in ['mountain', 'sea', 'storm', 'dawn', 'sky', 'forest'])
    has_introspection = any(word in story_lower for word in ['thought', 'realized', 'understood', 'mind', 'soul'])
    
    for i in range(n):
        # Rotate through visual styles for variety
        style = VISUAL_STYLES[i % len(VISUAL_STYLES)]
        
        # Select scene element based on story themes and variety
        if i == 0:
            # First image: establish mood with environment
            if has_nature:
                scene_base = SCENE_ELEMENTS[3]  # mountain/nature
            elif has_introspection:
                scene_base = SCENE_ELEMENTS[2]  # writing/journal
            else:
                scene_base = SCENE_ELEMENTS[0]  # Roman architecture
        elif i == n - 1:
            # Last image: impactful closing visual
            if has_action:
                scene_base = SCENE_ELEMENTS[7]  # athletic determination
            else:
                scene_base = SCENE_ELEMENTS[6]  # storm clearing (hope)
        else:
            # Middle images: rotate variety
            scene_base = SCENE_ELEMENTS[(i + 1) % len(SCENE_ELEMENTS)]
        
        # Build Imagen-optimized prompt
        # Note: Imagen works best with clear, descriptive language and natural phrasing
        text = (
            f"{scene_base}. "
            f"Inspired by the stoic theme: {hook[:60].rstrip('.')}. "
            f"{style}. "
            f"Vertical 9:16 portrait format. "
            f"High quality, photorealistic. "
            f"No text, no watermarks, no logos."
        )
        
        prompts.append({'text': text})
    
    logger.info(f'Generated {len(prompts)} Imagen 4.0-optimized prompts.')
    return prompts
