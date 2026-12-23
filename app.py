import os, uuid, zipfile, shutil, subprocess, random, hmac, sqlite3, json
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE=Path(__file__).resolve().parent
WEB=BASE/"web"; DATA=BASE/"data"; UPLOADS=DATA/"uploads"; OUTPUTS=DATA/"outputs"
for p in (UPLOADS,OUTPUTS): p.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="FLOTJI AI")
if WEB.exists(): app.mount("/web",StaticFiles(directory=str(WEB),html=True),name="web")

@app.get("/")
async def home():
    if not (WEB/"index.html").exists(): raise HTTPException(404,"web/index.html not found")
    return FileResponse(WEB/"index.html")

@app.get("/health")
async def health(): return {"ok":True,"service":"FLOTJI AI"}

def run_command(args):
    r=subprocess.run(args,capture_output=True,text=True)
    if r.returncode: raise RuntimeError((r.stderr or r.stdout or "FFmpeg failed")[-3500:])
    return r.stdout.strip()

def get_duration(path):
    try:
        d=float(run_command(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)]))
        if d<=0: raise ValueError("Invalid duration")
        return d
    except FileNotFoundError: raise RuntimeError("На сервере нет FFmpeg/ffprobe. Разверни проект через Dockerfile.")
    except Exception as e: raise RuntimeError(f"Не удалось определить длительность: {e}")

def segments(duration,count,length):
    length=min(float(length),duration)
    if duration<=length: return [(0,duration)]
    count=max(1,min(count,12))
    space=duration-length
    starts=[space/2] if count==1 else [space*i/(count-1) for i in range(count)]
    return [(s,s+length) for s in starts]

def watermark_filter(duration, enabled):
    if not enabled: return ""
    # New fixed position each 5-15 seconds; intervals are generated for this export.
    positions=[("x=24:y=24"),("x=w-text_w-24:y=24"),("x=24:y=h-text_h-24"),("x=w-text_w-24:y=h-text_h-24"),("x=(w-text_w)/2:y=24"),("x=(w-text_w)/2:y=h-text_h-24")]
    pieces=[]; t=0.0
    while t < duration:
        nxt=min(duration,t+random.randint(5,15))
        pos=random.choice(positions)
        pieces.append(f"drawtext=text='@FLOTJIwebBot':fontcolor=white@0.92:fontsize=22:shadowcolor=black@0.8:shadowx=2:shadowy=2:{pos}:enable='between(t,{t:.2f},{nxt:.2f})'")
        t=nxt
    return ",".join(pieces)

@app.post("/api/promo/validate")
async def validate_promo(payload:dict):
    code=str(payload.get("code","")).strip()
    expected=os.getenv("WATERMARK_PROMO_CODE","topFLOTJI26")
    return {"valid":bool(code) and hmac.compare_digest(code,expected)}

@app.post("/api/process")
async def process_video(video:UploadFile=File(...),prompt:str=Form(""),count:int=Form(5),clip_len:int=Form(30),video_format:str=Form("vertical"),title_text:str=Form("Часть"),promo_code:str=Form("")):
    if not video.filename: raise HTTPException(400,"Файл не выбран")
    ext=Path(video.filename).suffix.lower()
    if ext not in {".mp4",".mov",".m4v",".webm",".mkv",".avi"}: ext=".mp4"
    job=uuid.uuid4().hex; src=UPLOADS/f"{job}{ext}"; folder=OUTPUTS/job; folder.mkdir(parents=True,exist_ok=True)
    try:
        with src.open("wb") as f: shutil.copyfileobj(video.file,f)
        duration=get_duration(src); count=max(1,min(int(count),12)); clip_len=max(5,min(int(clip_len),300))
        parts=segments(duration,count,clip_len); promo=os.getenv("WATERMARK_PROMO_CODE","topFLOTJI26")
        no_mark=bool(promo_code.strip()) and hmac.compare_digest(promo_code.strip(),promo)
        clips=[]
        for i,(start,end) in enumerate(parts,1):
            out=folder/f"clip_{i:02d}.mp4"; actual=max(.5,end-start)
            vf=[]
            if video_format=="vertical":
                vf.append("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920")
            elif video_format=="square":
                vf.append("scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080")
            else:
                vf.append("scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080")
            safe_title=(title_text or "Часть").replace("\\","\\\\").replace(":","\\:").replace("'","")
            vf.append(f"drawtext=text='{safe_title} {i}':fontcolor=white:fontsize=34:box=1:boxcolor=black@0.45:boxborderw=12:x=24:y=24")
            wm=watermark_filter(actual,not no_mark)
            if wm: vf.append(wm)
            run_command(["ffmpeg","-y","-ss",f"{start:.3f}","-i",str(src),"-t",f"{actual:.3f}","-vf",",".join(vf),"-map","0:v:0","-map","0:a?","-c:v","libx264","-preset","veryfast","-crf","23","-c:a","aac","-b:a","128k","-movflags","+faststart",str(out)])
            clips.append({"name":f"Клип {i}","start":round(start,1),"end":round(end,1),"url":f"/files/{job}/{out.name}"})
        archive=folder/"FLOTJI_clips.zip"
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
            for f in sorted(folder.glob("clip_*.mp4")): z.write(f,f.name)
        return {"duration":round(duration,1),"ai":False,"watermark_removed":no_mark,"zip":f"/files/{job}/{archive.name}","clips":clips}
    except (RuntimeError,FileNotFoundError) as e: raise HTTPException(500,str(e))
    except Exception as e: raise HTTPException(500,f"Ошибка обработки: {e}")
    finally:
        await video.close()
        try: src.unlink(missing_ok=True)
        except: pass

@app.get("/files/{job}/{filename}")
async def get_file(job:str,filename:str):
    if not job.isalnum() or Path(filename).name!=filename: raise HTTPException(400,"Invalid file path")
    path=OUTPUTS/job/filename
    if not path.is_file(): raise HTTPException(404,"Файл не найден")
    return FileResponse(path,filename=filename)

class AssistantRequest(BaseModel): message:str
@app.post("/api/assistant")
async def assistant(req:AssistantRequest):
    message=req.message.strip()
    if not message: raise HTTPException(400,"Пустое сообщение")
    key=os.getenv("OPENAI_API_KEY")
    if not key: return {"reply":"Для подключения ИИ-помощника добавь OPENAI_API_KEY в переменные окружения Render. Пока могу помочь с идеями и настройками монтажа."}
    try:
        from openai import OpenAI
        r=OpenAI(api_key=key).responses.create(model=os.getenv("OPENAI_MODEL","gpt-4.1-mini"),input=[{"role":"system","content":"Ты помощник FLOTJI AI, отвечай кратко на русском, помогай с короткими видео."},{"role":"user","content":message}])
        return {"reply":r.output_text}
    except Exception as e: return {"reply":f"Ошибка ИИ: {e}"}
