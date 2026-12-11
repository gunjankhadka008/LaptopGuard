"""Shortly after a warning, take another photo and send it to the phone."""
import time

import cv2

from common import BASE, log, notify_phone
from guard import load_owner, scan, send_alert

WAIT_SECONDS = 30


def main():
    start = time.time()
    time.sleep(WAIT_SECONDS)
    if time.time() - start > WAIT_SECONDS + 15:
        notify_phone("The computer slept after your warning.")
        return

    dismissed = BASE / "itsme.txt"
    if dismissed.exists() and float(dismissed.read_text()) >= start:
        return  # you tapped "This is me" while we were waiting

    matched, reason, photo = scan(load_owner())
    if matched:
        notify_phone("Follow-up: it looks like you at the computer now.")
        return
    if photo is None:
        notify_phone("Follow-up: still on, but the camera gave no picture.")
        return

    path = BASE / "followup.jpg"
    cv2.imwrite(str(path), photo)
    if not send_alert(path, f"Still on {WAIT_SECONDS}s after warning. {reason}"):
        log("could not send follow-up")
    path.unlink()


if __name__ == "__main__":
    main()
