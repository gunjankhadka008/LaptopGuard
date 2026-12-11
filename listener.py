"""Wait for commands from the phone: show a message or shut down."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time

import requests

from common import BASE, CMD_URL, DRY_RUN, log, notify_phone

WINDOWS = sys.platform == "win32"
SPEAK = True      # also read messages out loud
MAX_AGE = 120     # ignore commands older than this many seconds
SEEN = BASE / "seen.txt"

DIALOG = '''
on run argv
    tell current application
        activate
        display dialog (item 1 of argv) with title "Message from the owner" buttons {"OK"} default button "OK" with icon caution giving up after 600
    end tell
end run
'''


def show_message(text):
    if WINDOWS:
        # 0x1030: warning icon, stays on top
        threading.Thread(target=ctypes.windll.user32.MessageBoxW,
                         args=(None, text, "Message from the owner", 0x1030),
                         daemon=True).start()
        if SPEAK:
            speak = ("Add-Type -AssemblyName System.Speech; "
                     "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
                     ".Speak($env:GUARD_TEXT)")
            subprocess.Popen(["powershell", "-NoProfile", "-Command", speak],
                             env={**os.environ, "GUARD_TEXT": text})
    else:
        subprocess.Popen(["osascript", "-e", DIALOG, text])
        if SPEAK:
            subprocess.Popen(["say", text])


def start_followup():
    """Check again shortly, to see whether the person left."""
    if WINDOWS:
        subprocess.Popen([sys.executable, str(BASE / "followup.py")])
    else:
        # through Terminal, which already has camera permission
        subprocess.Popen(["open", "-g", "-j", "-a", "Terminal",
                          str(BASE / "followup.command")])


def shut_down():
    if DRY_RUN:
        log("dry run: would shut down")
        notify_phone("Test mode: the computer would shut down now.")
        return
    notify_phone("Shutting down your computer now.")
    if WINDOWS:
        subprocess.run(["shutdown", "/s", "/t", "0"])
    else:
        subprocess.run(["sudo", "-n", "/sbin/shutdown", "-h", "now"])


def handle(text):
    if text == "itsme":
        (BASE / "itsme.txt").write_text(str(time.time()))
        notify_phone("OK, it's you. No follow-up check.")
    elif text.lower() == "shutdown":
        shut_down()
    elif text:
        show_message(text)
        notify_phone("Message shown. Checking again shortly.")
        start_followup()


def is_new(message):
    """True once per recent command, so nothing runs twice."""
    seen = SEEN.read_text().split() if SEEN.exists() else []
    if time.time() - message.get("time", 0) > MAX_AGE or message["id"] in seen:
        return False
    SEEN.write_text("\n".join((seen + [message["id"]])[-50:]))
    return True


def listen():
    url = f"{CMD_URL}/json?since={MAX_AGE}s"
    with requests.get(url, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        log("connected")
        for line in response.iter_lines(chunk_size=1):
            if not line:
                continue
            message = json.loads(line)
            if message.get("event") == "message" and is_new(message):
                age = time.time() - message["time"]
                log(f"command received {age:.0f}s after sending")
                handle(message.get("message", "").strip())


def restart_after_sleep():
    """A jump in the clock means the Mac slept and the connection is stale."""
    last = time.time()
    while True:
        time.sleep(2)
        if time.time() - last > 10:
            log("Mac was asleep, restarting")
            os._exit(1)  # launchd or run_listener.bat restarts it
        last = time.time()


def main():
    threading.Thread(target=restart_after_sleep, daemon=True).start()
    while True:
        try:
            listen()
        except Exception as error:  # keep running through network drops
            log("disconnected:", type(error).__name__)
        time.sleep(5)


if __name__ == "__main__":
    main()
