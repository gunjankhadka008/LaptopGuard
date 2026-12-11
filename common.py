"""Settings and helpers shared by guard.py and listener.py."""
import json
import pathlib
import time

import requests

BASE = pathlib.Path(__file__).parent
CONFIG = json.loads((BASE / "config.json").read_text())

ALERT_URL = f"https://ntfy.sh/{CONFIG['topic']}"
CMD_URL = f"https://ntfy.sh/{CONFIG['cmd_topic']}"

# When true, "shutdown" is only logged. Handy while setting things up.
DRY_RUN = CONFIG.get("dry_run", False)


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def notify_phone(text):
    """Send a short text notification to the phone."""
    try:
        requests.post(ALERT_URL, data=text.encode(), timeout=5,
                      headers={"Title": "Laptop Guard"})
    except requests.RequestException:
        log("could not notify the phone")
