# Laptop Guard

Scans the face in front of a MacBook on wake or login. If it doesn't match the owner, it sends a photo alert to the owner's phone through ntfy.

## Features
- Face check using the front camera
- Phone alert with photo and action buttons
- Show a warning message on the Mac from the phone
- Remote shutdown, only when the owner chooses it

## Setup (macOS)
1. python3 -m venv venv
2. ./venv/bin/pip install -r requirements.txt
3. Copy config.example.json to config.json and set your own topics
4. Add a clear photo of your face as me.jpg
5. Run guard.py on wake (sleepwatcher) and listener.py at login (LaunchAgent)

Remote shutdown also needs a sudoers rule allowing only /sbin/shutdown -h now.

## Limitations
- The Mac must be awake and online to receive commands, and they can be slow
- Face matching can be wrong in poor light
- Anyone who knows the command topic can control the listener, so keep it secret
