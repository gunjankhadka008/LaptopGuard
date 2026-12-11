import json, os, pathlib, subprocess, threading, time
import requests

BASE = pathlib.Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text())
CMD_STREAM = f"https://ntfy.sh/{CFG['cmd_topic']}/json?since=120s"
ALERT_URL = f"https://ntfy.sh/{CFG['topic']}"
SEEN = BASE / "seen.txt"

SPEAK = True      # also read the message out loud
MAX_AGE = 120     # ignore commands older than this many seconds

APPLESCRIPT = '''
on run argv
    tell current application
        activate
        display dialog (item 1 of argv) with title "Message from the owner" buttons {"OK"} default button "OK" with icon caution giving up after 600
    end tell
end run
'''


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def notify_phone(text):
    try:
        requests.post(ALERT_URL, data=text.encode(), timeout=5,
                      headers={"Title": "Laptop Guard"})
    except requests.RequestException:
        pass


def show_message(text):
    subprocess.Popen(["osascript", "-e", APPLESCRIPT, text])
    if SPEAK:
        subprocess.Popen(["say", text])


def shut_down():
    notify_phone("Shutting down your Mac now.")
    subprocess.run(["sudo", "-n", "/sbin/shutdown", "-h", "now"])


def handle(text):
    if text.lower() == "shutdown":
        shut_down()
    elif text:
        show_message(text)
        notify_phone("Message shown on your Mac.")


def listen():
    with requests.get(CMD_STREAM, stream=True, timeout=(10, 60)) as r:
        r.raise_for_status()
        log("connected")
        for line in r.iter_lines(chunk_size=1):
            if not line:
                continue
            msg = json.loads(line)
            if msg.get("event") != "message":
                continue
            age = time.time() - msg.get("time", 0)
            seen = SEEN.read_text().split() if SEEN.exists() else []
            if age > MAX_AGE or msg["id"] in seen:
                continue
            SEEN.write_text("\n".join((seen + [msg["id"]])[-50:]))
            log(f"command received {age:.0f}s after sending")
            handle(msg.get("message", "").strip())


def restart_after_sleep():
    last = time.time()
    while True:
        time.sleep(2)
        if time.time() - last > 10:
            log("Mac was asleep, restarting")
            os._exit(1)   # launchd starts it again
        last = time.time()


threading.Thread(target=restart_after_sleep, daemon=True).start()

while True:
    try:
        listen()
    except Exception as e:
        log("disconnected:", type(e).__name__)
    time.sleep(5)
