import os
import uuid
import zipfile
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
WEB = BASE / "web"
DATA = BASE / "data"
UPLOADS = DATA / "uploads"
OUTPUTS = DATA / "outputs"
for folder in (UPLOADS, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="FLOTJI AI")

if WEB.exists():
    app.mount("/web", StaticFiles(directory=str(WEB), html=True), name="web")


@app.get("/")
async def home():
    index = WEB / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="web/index.html not found")
    return FileResponse(index)


@app.get("/health")
async def health():
    return {"ok": True, "service": "FLOTJI AI"}


def run_command(args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "FFmpeg failed")[-3000:]
        raise RuntimeError(message)
    return result.stdout.strip()


def get_duration(path: Path) -> float:
    try:
        output = run_command([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path)
        ])
        duration = float(output)
        if duration <= 0:
            raise ValueError("Invalid video duration")
        return duration
    except FileNotFoundError:
        raise RuntimeError("На сервере не найден ffprobe. Используйте Dockerfile для установки FFmpeg.")
    except Exception as exc:
        raise RuntimeError(f"Не удалось определить длительность видео: {exc}")


def choose_segments(duration: float, count: int, clip_len: int):
    length = min(float(clip_len), duration)
    if count == 1:
        return [(max(0.0, (duration - length) / 2), min(duration, (duration + length) / 2))]
    if duration <= length:
        return [(0.0, duration)]
    available = duration - length
    if count == 1:
        starts = [available / 2]
    else:
        starts = [available * i / (count - 1) for i in range(count)]
    return [(start, start + length) for start in starts]


@app.post("/api/process")
async def process_video(
    video: UploadFile = File(...),
    prompt: str = Form(""),
    count: int = Form(5),
    clip_len: int = Form(30),
):
    if not video.filename:
        raise HTTPException(status_code=400, detail="Файл не выбран")
    ext = Path(video.filename).suffix.lower()
    allowed = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
    if ext not in allowed:
        ext = ".mp4"

    job_id = uuid.uuid4().hex
    source = UPLOADS / f"{job_id}{ext}"
    job_dir = OUTPUTS / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    zip_path = job_dir / "FLOTJI_clips.zip"

    try:
        with source.open("wb") as target:
            shutil.copyfileobj(video.file, target)

        duration = get_duration(source)
        count = max(1, min(int(count), 12))
        clip_len = max(5, min(int(clip_len), 180))
        segments = choose_segments(duration, count, clip_len)
        clips = []

        for index, (start, end) in enumerate(segments, start=1):
            output = job_dir / f"clip_{index:02d}.mp4"
            actual_len = max(0.5, end - start)
            run_command([
                "ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", str(source),
                "-t", f"{actual_len:.3f}", "-map", "0:v:0", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                str(output)
            ])
            clips.append({
                "name": f"Клип {index}",
                "start": round(start, 1),
                "end": round(end, 1),
                "reason": "Автоматический фрагмент",
                "url": f"/files/{job_id}/{output.name}",
            })

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for clip_file in sorted(job_dir.glob("clip_*.mp4")):
                archive.write(clip_file, arcname=clip_file.name)

        # This starter currently uses evenly distributed segments.
        # OPENAI_API_KEY is not yet wired to visual scene analysis.
        return {
            "duration": round(duration, 1),
            "ai": False,
            "zip": f"/files/{job_id}/FLOTJI_clips.zip",
            "clips": clips,
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ошибка обработки: {exc}")
    finally:
        await video.close()
        try:
            source.unlink(missing_ok=True)
        except Exception:
            pass


@app.get("/files/{job_id}/{filename}")
async def get_file(job_id: str, filename: str):
    if not job_id.isalnum() or Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid file path")
    path = OUTPUTS / job_id / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(path, filename=filename)


class AssistantRequest(BaseModel):
    message: str


@app.post("/api/assistant")
async def assistant(request: AssistantRequest):
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Пустое сообщение")

    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            response = client.responses.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                input=[
                    {"role": "system", "content": "Ты дружелюбный помощник приложения FLOTJI AI. Отвечай кратко на русском, помогай с идеями для коротких видео."},
                    {"role": "user", "content": message},
                ],
            )
            return {"reply": response.output_text}
        except Exception as exc:
            return {"reply": f"Не удалось обратиться к ИИ: {exc}. Пока могу подсказать общие идеи для монтажа."}

    return {
        "reply": "Я могу помочь придумать идею для клипа! Попробуй запрос: «Найди эмоциональные моменты, яркие реакции и динамичные сцены». Для настоящих ответов ИИ добавь OPENAI_API_KEY в переменные окружения Render."
    }
