# FLOTJI AI starter

## Files
Upload the files/folders in this archive into the root of your GitHub repository:
- `app.py`
- `bot.py`
- `run.py`
- `requirements.txt`
- `web/index.html`

Do NOT upload the ZIP file itself in place of these files.

## Render Web Service
Build Command: `pip install -r requirements.txt`
Start Command: `python run.py`
Environment:
- `BOT_TOKEN` = Telegram bot token from BotFather (keep secret)
- `APP_URL` = `https://flotji.onrender.com`
- `OPENAI_API_KEY` = OpenAI API key (optional; real AI chat and AI frame analysis require it)
- `OPENAI_MODEL` = `gpt-4.1-mini` (optional)
- `OPENAI_VISION_MODEL` = `gpt-4.1-mini` (optional)

FFmpeg and ffprobe must be available in the Render environment. On Render Python services, system packages may not be installed automatically. If FFmpeg is missing, use a Docker-based service and install ffmpeg in the Dockerfile (included below) or configure an apt buildpack.

## Dockerfile
FROM python:3.11-slim
RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python","run.py"]

## Notes
- OpenAI API usage may incur separate charges; ChatGPT subscription does not include API credits.
- Video analysis samples frames, so it may miss brief events and does not understand audio yet.
- Free Render instances sleep and have ephemeral storage/resource limits; large videos may time out or run out of memory/disk.
- Telegram Mini App frontend uses the hosted HTTPS service. Bot and web service in one process is a test setup, not recommended for reliable production.
