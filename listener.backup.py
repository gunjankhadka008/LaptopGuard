import json, pathlib, subprocess, time
import requests

BASE = pathlib.Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text())
CMD_STREAM = f"https://ntfy.sh/{CFG['cmd_topic']}/json"
ALERT_URL = f"https://ntfy.sh/{CFG['topic']}"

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
    log("command:", text)
    if text.lower() == "shutdown":
        shut_down()
    elif text:
        show_message(text)
        notify_phone("Message shown on your Mac.")


def listen():
    with requests.get(CMD_STREAM, stream=True, timeout=(10, 60)) as r:
        log("connected")
        for line in r.iter_lines():
            if not line:
                continue
            msg = json.loads(line)
            if msg.get("event") != "message":
                continue
            if time.time() - msg.get("time", 0) > MAX_AGE:
                continue  # stale, ignore
            handle(msg.get("message", "").strip())


while True:
    try:
        listen()
    except Exception as e:
        log("disconnected:", e)
    time.sleep(3)
