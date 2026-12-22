import subprocess,sys,os,time,signal
children=[]
def stop(*args):
    for p in children:
        if p.poll() is None: p.terminate()
    sys.exit(0)
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
children.append(subprocess.Popen([sys.executable,"-u","bot.py"]))
children.append(subprocess.Popen([sys.executable,"-u","-m","uvicorn","app:app","--host","0.0.0.0","--port",os.getenv("PORT","10000")]))
while True:
    for p in children:
        if p.poll() is not None:
            stop()
    time.sleep(2)
