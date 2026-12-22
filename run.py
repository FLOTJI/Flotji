import os
import signal
import subprocess
import sys
import time

processes = []

def stop_all(*_):
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()

if __name__ == "__main__":
    if not os.getenv("BOT_TOKEN"):
        print("WARNING: BOT_TOKEN is not set; Telegram bot will not start.", flush=True)
        processes.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", str(os.getenv("PORT", "10000"))]))
    else:
        bot = subprocess.Popen([sys.executable, "bot.py"])
        processes.append(bot)
        web = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", str(os.getenv("PORT", "10000"))])
        processes.append(web)

    signal.signal(signal.SIGTERM, stop_all)
    signal.signal(signal.SIGINT, stop_all)

    try:
        while all(p.poll() is None for p in processes):
            time.sleep(1)
    finally:
        stop_all()
