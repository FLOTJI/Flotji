import os, uuid, shutil, subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import yt_dlp

BASE=Path(__file__).parent
WORK=BASE/"work"; OUT=BASE/"outputs"
WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
app=FastAPI(title="FLOTJI Telegram Mini App")
app.mount("/outputs",StaticFiles(directory=OUT),name="outputs")
app.mount("/",StaticFiles(directory=BASE/"web",html=True),name="web")

def run(cmd):
    p=subprocess.run(cmd,capture_output=True,text=True)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-2500:])

def get_duration(path):
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True)
    if p.returncode: raise RuntimeError("FFprobe не смог определить длительность")
    return int(float(p.stdout.strip()))

@app.post("/api/clip")
async def clip(video:UploadFile|None=File(default=None),url:str=Form(default=""),clip_seconds:int=Form(...),format:str=Form(default="vertical")):
    if clip_seconds<1 or clip_seconds>3600: raise HTTPException(400,"Длина клипа должна быть 1–3600 секунд")
    job=uuid.uuid4().hex; folder=WORK/job; folder.mkdir()
    source=folder/"source.mp4"
    try:
        if video and video.filename:
            with source.open("wb") as f: shutil.copyfileobj(video.file,f)
        elif url.strip():
            opts={"outtmpl":str(folder/"download.%(ext)s"),"format":"bestvideo*+bestaudio/best","merge_output_format":"mp4","noplaylist":True,"quiet":True}
            with yt_dlp.YoutubeDL(opts) as y: y.download([url.strip()])
            candidates=list(folder.glob("download.*"))
            if not candidates: raise RuntimeError("yt-dlp не создал видеофайл")
            source=candidates[0]
        else: raise HTTPException(400,"Нужно загрузить видео или указать URL")
        duration=get_duration(source)
        if duration<=0: raise RuntimeError("Пустое или неподдерживаемое видео")
        count=(duration+clip_seconds-1)//clip_seconds; clips=[]
        for i in range(count):
            start=i*clip_seconds; length=min(clip_seconds,duration-start); dest=OUT/f"{job}_{i+1}.mp4"
            cmd=["ffmpeg","-y","-ss",str(start),"-i",str(source),"-t",str(length)]
            if format=="vertical":
                # Center-crop to 9:16; no face tracking in this starter version.
                cmd += ["-vf","scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"]
            cmd += ["-c:v","libx264","-preset","veryfast","-crf","23","-c:a","aac","-b:a","128k","-movflags","+faststart",str(dest)]
            run(cmd); clips.append({"url":f"/outputs/{dest.name}","seconds":length})
        return {"duration":duration,"clips":clips}
    except HTTPException: raise
    except Exception as e: raise HTTPException(500,str(e))
    finally:
        shutil.rmtree(folder,ignore_errors=True)

@app.get("/health")
def health(): return {"status":"ok","service":"FLOTJI"}
