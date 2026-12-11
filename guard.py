"""Check who is in front of the Mac and alert the owner if it isn't them.

    python guard.py                   normal check
    python guard.py --fake-stranger   treat every face as unknown (testing)
"""
import sys
import time

import cv2
import face_recognition
import requests

from common import ALERT_URL, BASE, CMD_URL, log

# ---------------- SETTINGS ----------------
SCAN_SECONDS = 5
TOLERANCE = 0.5            # lower is stricter
MIN_STRANGER_CHECKS = 3    # rejections needed to report an unknown face
RETRY_SECONDS = 600        # how long to keep trying if offline
RETRY_EVERY = 3
# No commas or semicolons: they break the notification button.
WARN_TEXT = "Why did you open this laptop. Close it now or I will shut it down."
# ------------------------------------------

PENDING = BASE / "pending"    # alerts waiting to be sent

# Buttons shown under the alert on the phone.
ACTIONS = (
    f"http, This is me, {CMD_URL}, method=POST, body=itsme; "
    f"http, Warn him, {CMD_URL}, method=POST, body={WARN_TEXT}; "
    f"http, Shut down Mac, {CMD_URL}, method=POST, body=shutdown"
)


def load_owner():
    image = face_recognition.load_image_file(BASE / "me.jpg")
    encodings = face_recognition.face_encodings(image)
    if not encodings:
        sys.exit("No face found in me.jpg - use a clear, front-facing photo.")
    return encodings[0]


def scan(owner, fake_stranger=False):
    """Watch the camera. Returns (matched, reason, photo)."""
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        sys.exit("Camera could not be opened (permission issue?).")

    time.sleep(0.7)  # warm-up
    for _ in range(5):
        camera.read()

    matched, saw_face, rejections = False, False, 0
    best_frame, best_area, last_frame = None, 0, None
    start = time.time()

    while not matched and time.time() - start < SCAN_SECONDS:
        ok, frame = camera.read()
        if not ok:
            continue
        last_frame = frame
        small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        locations = face_recognition.face_locations(rgb)
        if not locations:
            continue
        saw_face = True

        # keep the frame with the biggest face for the alert photo
        for top, right, bottom, left in locations:
            area = (bottom - top) * (right - left)
            if area > best_area:
                best_area, best_frame = area, frame

        for face in face_recognition.face_encodings(rgb, locations):
            is_owner = face_recognition.compare_faces(
                [owner], face, tolerance=TOLERANCE)[0]
            if is_owner and not fake_stranger:
                matched = True
                break
            rejections += 1

    camera.release()

    if rejections >= MIN_STRANGER_CHECKS:
        reason = "Unknown face opened your laptop!"
    elif saw_face:
        reason = "Face unclear - could not verify."
    else:
        reason = "No face seen - camera covered or dark room?"
    photo = best_frame if best_frame is not None else last_frame
    return matched, reason, photo


def send_alert(path, caption):
    try:
        with open(path, "rb") as f:
            response = requests.put(ALERT_URL, data=f, timeout=10, headers={
                "Filename": "intruder.jpg",
                "Title": "Laptop Guard",
                "Message": caption,
                "Priority": "5",
                "Tags": "warning",
                "Actions": ACTIONS,
            })
        return response.ok
    except requests.RequestException:
        return False


def send_with_retry(path, caption):
    """Retry while Wi-Fi is still reconnecting."""
    deadline = time.time() + RETRY_SECONDS
    while not send_alert(path, caption):
        if time.time() + RETRY_EVERY > deadline:
            return False
        time.sleep(RETRY_EVERY)
    return True


def flush_pending():
    """Send alerts that failed on earlier runs."""
    for path in sorted(PENDING.glob("*.jpg")):
        if send_alert(path, f"Delayed alert ({path.stem})"):
            path.unlink()


def main():
    PENDING.mkdir(exist_ok=True)
    matched, reason, photo = scan(load_owner(), "--fake-stranger" in sys.argv)

    if matched:
        log("owner recognised")
    elif photo is not None:
        log(reason)
        path = PENDING / f"{time.strftime('%Y-%m-%d_%H-%M-%S')}.jpg"
        cv2.imwrite(str(path), photo)
        if send_with_retry(path, f"ALERT: {reason}"):
            path.unlink()
            log("alert sent")
        else:
            log("offline, alert saved for later")

    flush_pending()


if __name__ == "__main__":
    main()
