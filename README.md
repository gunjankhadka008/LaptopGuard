# Laptop Guard

Checks who opened your laptop. If the face isn't yours, you get a photo on your phone and can show a warning on the screen or shut it down. After a warning, it sends a second photo 30 seconds later.

## How it works
- `guard.py` scans the camera on wake or login and sends alerts through [ntfy](https://ntfy.sh)
- `listener.py` waits for your commands and carries them out
- `common.py` holds the shared configuration

## Setup (macOS)

Run these from `~/laptop-guard`.

1. Install:

       brew install cmake sleepwatcher
       python3 -m venv venv
       ./venv/bin/pip install -r requirements.txt

2. Copy `config.example.json` to `config.json` and set two different topics. Make `cmd_topic` long and random:

       python3 -c "import secrets; print('guardcmd-' + secrets.token_urlsafe(16))"

3. Add a clear photo of your face as `me.jpg`, and subscribe to your alert topic in the ntfy app.

4. Test: `./venv/bin/python guard.py --fake-stranger`, then allow camera access.

5. Scan on wake:

       chmod +x run.command followup.command
       echo 'open -g -j "$HOME/laptop-guard/run.command"' > ~/.wakeup
       chmod +x ~/.wakeup
       brew services start sleepwatcher

6. Scan on login: add `run.command` under System Settings > General > Login Items.

7. Start the listener at login with a LaunchAgent that runs `venv/bin/python listener.py`, with `RunAtLoad` and `KeepAlive` set to true.

## Setup (Windows, not yet tested)

1. Install Python, CMake and Visual Studio Build Tools (with "Desktop development with C++").
2. In the project folder:

       py -m venv venv
       venv\Scripts\pip install -r requirements.txt

3. Add `config.json` and `me.jpg` as in the macOS steps 2 and 3.
4. Test: `venv\Scripts\python guard.py --fake-stranger`
5. In Task Scheduler, create a task that runs `run.bat` with the triggers "At log on" and "On workstation unlock", set to run only when you are logged on.
6. Create a second task that runs `run_listener.bat` "At log on". Under Settings, turn off "Stop the task if it runs longer than".

Windows needs no extra permission for shutdown; just set `"dry_run": false`.

## Remote shutdown (macOS)
`config.json` starts with `"dry_run": true`, so shutdown is only logged. To enable it, set it to `false` and allow that one command without a password (replace `YOUR_USERNAME`):

    echo 'YOUR_USERNAME ALL=(root) NOPASSWD: /sbin/shutdown -h now' | sudo tee /etc/sudoers.d/guard
    sudo chmod 440 /etc/sudoers.d/guard
    sudo visudo -c

Restart the listener after changing `config.json`.

## Alert buttons
- **This is me**: dismisses the alert and cancels any pending follow-up
- **Warn him**: shows a message on the screen, then checks again 30 seconds later
- **Shut down Mac**: shuts down, if remote shutdown is enabled

## Limitations
- Alert buttons contain the command topic, so make **both** topics long and random
- The Mac must be awake and online, and commands can take minutes
- Face matching can fail in poor light, and a photo may fool it
- Anyone who knows `cmd_topic` can control the listener
- Alert photos pass through the ntfy server, and anyone who knows `topic` can see them
