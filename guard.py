import json, sys, time, pathlib
import cv2
import face_recognition
import requests

# ---------------- SETTINGS ----------------
SCAN_SECONDS = 5
# A face must be seen AND rejected this many times to count as "unknown face".
MIN_STRANGER_CHECKS = 3
# Preset warning (no commas or semicolons in it).
WARN_TEXT = "Why did you open this laptop. Close it now or I will shut it down."
# ------------------------------------------

# Run with:  python guard.py --fake-stranger
# to pretend your own face is a stranger (for testing).
FAKE_STRANGER = "--fake-stranger" in sys.argv

BASE = pathlib.Path(__file__).parent
PENDING = BASE / "pending"
PENDING.mkdir(exist_ok=True)

# config.json: {"topic": "...", "cmd_topic": "..."}  (chmod 600 it)
CFG = json.loads((BASE / "config.json").read_text())
URL = f"https://ntfy.sh/{CFG['topic']}"
CMD_URL = f"https://ntfy.sh/{CFG['cmd_topic']}"

# Buttons shown under the alert on your phone.
ACTIONS = (
    f"http, Shut down Mac, {CMD_URL}, method=POST, body=shutdown; "
    f"http, Warn him, {CMD_URL}, method=POST, body={WARN_TEXT}; "
    f"view, Type a message, {CMD_URL}"
)


def send(path, caption):
    try:
        with open(path, "rb") as f:
            r = requests.put(URL, data=f, timeout=10, headers={
                "Filename": "intruder.jpg",
                "Title": "Laptop Guard",
                "Message": caption,
                "Priority": "5",
                "Tags": "warning",
                "Actions": ACTIONS,
            })
        return r.ok
    except requests.RequestException:
        return False


def send_with_retry(path, caption, max_seconds, every=3):
    """Try to send; if wifi isn't back yet, retry every few seconds."""
    deadline = time.time() + max_seconds
    while True:
        if send(path, caption):
            return True
        if time.time() + every > deadline:
            return False
        time.sleep(every)


def flush_pending():
    """Try to send any alerts that failed earlier (no wifi etc.)."""
    for p in sorted(PENDING.glob("*.jpg")):
        if send(p, f"Delayed alert ({p.stem})"):
            p.unlink()


# 1. Load reference face
img = face_recognition.load_image_file(BASE / "me.jpg")
encs = face_recognition.face_encodings(img)
if not encs:
    sys.exit("No face found in me.jpg - use a clearer, front-facing photo.")
my_enc = encs[0]

# 2. Scan for a few seconds
cam = cv2.VideoCapture(0)
if not cam.isOpened():
    sys.exit("Camera could not be opened (permission issue?).")

time.sleep(0.7)  # camera warm-up
for _ in range(5):
    cam.read()

start = time.time()
matched = False
saw_face = False
stranger_checks = 0
best_frame, best_area = None, 0
last_frame = None

while time.time() - start < SCAN_SECONDS:
    ok, frame = cam.read()
    if not ok:
        continue
    last_frame = frame
    small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
    locs = face_recognition.face_locations(rgb)
    if not locs:
        continue
    saw_face = True

    # keep the frame with the biggest face for the alert photo
    for (t, r, b, l) in locs:
        area = (b - t) * (r - l)
        if area > best_area:
            best_area, best_frame = area, frame

    for e in face_recognition.face_encodings(rgb, locs):
        is_me = face_recognition.compare_faces([my_enc], e, tolerance=0.5)[0]
        if FAKE_STRANGER:
            is_me = False
        if is_me:
            matched = True
            break
        stranger_checks += 1
    if matched:
        break

cam.release()

# 3. Alert if no match (you decide what happens next from your phone)
if not matched:
    photo = best_frame if best_frame is not None else last_frame
    stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
    path = PENDING / f"{stamp}.jpg"

    if photo is not None:
        cv2.imwrite(str(path), photo)
        if saw_face and stranger_checks >= MIN_STRANGER_CHECKS:
            reason = "Unknown face opened your laptop!"
        elif saw_face:
            reason = "Face unclear - could not verify."
        else:
            reason = "No face seen - camera covered or dark room?"
        if send_with_retry(path, f"ALERT: {reason}", 600):
            path.unlink()

# always try to flush older failed alerts
flush_pending()
