# Marcus Aurelius Video Pipeline (Python + Docker)

This project is a self-contained local Python application that replicates the n8n workflow you provided.
It fetches a quote, generates a short hook+story, creates image prompts, generates images, creates a TTS voiceover,
computes audio length, and builds a final vertical/cinematic video using `ffmpeg`.

## Features
- Modular Python code (gpt, image, tts, sheets, video)
- Dockerfile and docker-compose for local execution
- Uses environment variables for credentials
- Saves outputs under `data/` (mounted volume)

## Important
This scaffold contains **working code structure** and HTTP call placeholders. You must add your API keys and verify endpoints
for the models you use (GPT endpoint, image generation endpoint, TTS endpoint). See `.env.example`.

## How to run (development)
1. Copy `.env.example` to `.env` and fill values.
2. Build and run with Docker Compose:
   ```bash
   docker compose build
   docker compose up
   ```
3. The container will run `main.py` and place outputs under `data/`.

## Local run (without docker)
Create a virtualenv, install requirements, and run:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

