
import subprocess
import sys
import time
import signal

processes = []

def stop_all(*args):
    for p in processes:
        if p.poll() is None:
            p.terminate()
    for p in processes:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    sys.exit(0)

signal.signal(signal.SIGTERM, stop_all)
signal.signal(signal.SIGINT, stop_all)

processes.append(
    subprocess.Popen([sys.executable, "-u", "bot.py"])
)

processes.append(
    subprocess.Popen([
        sys.executable, "-u", "-m", "uvicorn",
        "app:app", "--host", "0.0.0.0",
        "--port", str(__import__("os").environ.get("PORT", "10000"))
    ])
)

while True:
    for p in processes:
        code = p.poll()
        if code is not None:
            stop_all()
    time.sleep(2)
