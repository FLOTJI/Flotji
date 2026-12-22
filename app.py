import os, json, uuid, shutil, subprocess, zipfile, base64
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT=Path(__file__).parent
WEB=ROOT/'web'
WORK=ROOT/'work'
WORK.mkdir(exist_ok=True)
app=FastAPI(title="FLOTJI AI")
app.mount("/web", StaticFiles(directory=str(WEB), html=True), name="web")

@app.get("/")
def home():
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/web/")

@app.get("/health")
def health():
    return {"status":"ok","app":"FLOTJI"}

class AssistantRequest(BaseModel):
    message: str

@app.post("/api/assistant")
async def assistant(req: AssistantRequest):
    key=os.getenv("OPENAI_API_KEY")
    if not key:
        return {"reply":"Я FLOTJI AI! Чтобы включить полноценный ИИ, добавь OPENAI_API_KEY в Render → Environment. Пока могу помочь сформулировать задачу: например, «Нарежь 5 динамичных клипов по 30 секунд»."}
    try:
        from openai import OpenAI
        client=OpenAI(api_key=key)
        response=client.responses.create(
            model=os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
            instructions="Ты FLOTJI AI — дружелюбный помощник по видеомонтажу. Отвечай по-русски кратко и практично. Помогай выбирать формат, длину клипов, стиль, субтитры и идеи. Если пользователь хочет обработать файл, объясни, что нужно загрузить видео и нажать «Создать клипы». Не утверждай, что уже обработал видео, если этого не было.",
            input=req.message
        )
        return {"reply":response.output_text}
    except Exception as e:
        return {"reply":f"Не удалось связаться с ИИ: {str(e)[:250]}. Проверь OPENAI_API_KEY и доступ API."}

def ffmpeg(*args):
    p=subprocess.run(["ffmpeg","-y",*args],capture_output=True,text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-1500:])
    return p

def get_duration(path):
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True)
    if p.returncode: raise RuntimeError("Не удалось прочитать длительность видео. Проверьте формат файла.")
    return max(1,float(p.stdout.strip()))

async def choose_segments(video, duration, count, clip_len, prompt):
    key=os.getenv("OPENAI_API_KEY")
    # AI samples frames, then picks approximate moments. Without API, fallback to evenly spaced clips.
    if not key:
        return [{"start":round(max(0,(duration-clip_len)*i/max(1,count-1)),2),"end":round(min(duration,max(0,(duration-clip_len)*i/max(1,count-1))+clip_len),2),"reason":"Автоматический фрагмент (ИИ API не подключён)"} for i in range(count)]
    try:
        from openai import OpenAI
        client=OpenAI(api_key=key)
        frame_dir=video.parent/'frames'; frame_dir.mkdir(exist_ok=True)
        sample_n=min(12,max(6,int(duration/20)))
        content=[{"type":"input_text","text":f"Ты анализируешь видео для нарезки коротких клипов. Длительность {duration:.1f} секунд. Запрос пользователя: {prompt}. На кадрах указано время в секундах. Выбери {count} интересных/сильных моментов, каждый длиной примерно {clip_len} секунд. Верни только JSON массив объектов start,end,reason. Таймкоды в границах видео, end>start, длина не больше {clip_len+5} секунд."}]
        for i in range(sample_n):
            t=duration*i/max(1,sample_n-1)
            img=frame_dir/f"f{i}.jpg"
            ffmpeg("-ss",str(t),"-i",str(video),"-frames:v","1","-vf","scale=512:-1",str(img))
            b64=base64.b64encode(img.read_bytes()).decode()
            content.append({"type":"input_image","image_url":f"data:image/jpeg;base64,{b64}"})
        resp=client.responses.create(model=os.getenv("OPENAI_VISION_MODEL","gpt-4.1-mini"),input=[{"role":"user","content":content}])
        txt=resp.output_text.strip()
        if txt.startswith("```"): txt=txt.split("```")[1].replace("json","",1).strip()
        arr=json.loads(txt)
        out=[]
        for s in arr[:count]:
            start=max(0,min(duration-1,float(s["start"])))
            end=max(start+1,min(duration,float(s["end"])))
            out.append({"start":start,"end":end,"reason":str(s.get("reason","Лучший момент"))[:180]})
        if out: return out
    except Exception as e:
        print("AI video analysis fallback:",e)
    return [{"start":round(max(0,(duration-clip_len)*i/max(1,count-1)),2),"end":round(min(duration,max(0,(duration-clip_len)*i/max(1,count-1))+clip_len),2),"reason":"Автоматический фрагмент"} for i in range(count)]

@app.post("/api/process")
async def process_video(video: UploadFile=File(...), prompt: str=Form("Найди самые интересные моменты"), count: int=Form(5), clip_len: int=Form(30)):
    if not video.filename: raise HTTPException(400,"Не выбран файл")
    if count<1 or count>12: raise HTTPException(400,"Количество клипов: от 1 до 12")
    if clip_len<5 or clip_len>180: raise HTTPException(400,"Длина клипа: от 5 до 180 секунд")
    job=WORK/uuid.uuid4().hex; job.mkdir()
    ext=Path(video.filename).suffix or ".mp4"
    source=job/("input"+ext)
    with source.open("wb") as f:
        while chunk:=await video.read(1024*1024): f.write(chunk)
    try:
        duration=get_duration(source)
        segments=await choose_segments(source,duration,count,min(clip_len,duration),prompt)
        clips=[]
        for i,s in enumerate(segments,1):
            target=job/f"clip_{i:02}.mp4"
            ffmpeg("-ss",str(s["start"]),"-i",str(source),"-t",str(s["end"]-s["start"]),"-map","0:v:0","-map","0:a?","-c:v","libx264","-preset","veryfast","-crf","23","-c:a","aac","-movflags","+faststart",str(target))
            clips.append({"name":target.name,"start":round(s["start"],1),"end":round(s["end"],1),"reason":s["reason"],"url":f"/api/download/{job.name}/{target.name}"})
        archive=job/"FLOTJI_clips.zip"
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
            for c in clips: z.write(job/c["name"],c["name"])
        return {"job":job.name,"clips":clips,"zip":f"/api/download/{job.name}/FLOTJI_clips.zip","duration":round(duration,1),"ai":bool(os.getenv("OPENAI_API_KEY"))}
    except Exception as e:
        shutil.rmtree(job,ignore_errors=True)
        raise HTTPException(500,f"Обработка не удалась: {str(e)[:500]}")

@app.get("/api/download/{job}/{filename}")
def download(job:str,filename:str):
    path=WORK/job/filename
    if not path.exists() or path.parent.parent!=WORK: raise HTTPException(404,"Файл не найден")
    return FileResponse(path,filename=filename)
