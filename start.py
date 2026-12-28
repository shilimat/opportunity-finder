"""Sets up and runs the whole app: python start.py

The first run installs everything into this folder. Press Ctrl+C to stop.
"""

import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def in_use(port: int) -> bool:
    try:
        socket.create_connection(("localhost", port), timeout=1).close()
        return True
    except OSError:
        return False


def install(name: str, listed_in: Path, folder: Path, command: list) -> None:
    """Skipped while the list of packages is the one installed last time."""
    stamp = folder / ".installed"
    wanted = hashlib.sha256(listed_in.read_bytes()).hexdigest()
    if stamp.exists() and stamp.read_text() == wanted:
        return
    print(f"Installing {name} packages. This can take a few minutes the first time.", flush=True)
    subprocess.run(command, cwd=listed_in.parent, check=True)
    stamp.write_text(wanted)


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is needed: https://www.python.org/downloads/")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        sys.exit("Node.js 22 or newer is needed: https://nodejs.org/")
    for port in (8000, 5173):
        if in_use(port):
            sys.exit(f"Port {port} is already in use. Is the app running in another window?")

    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    install("Python", BACKEND / "requirements.txt", VENV, [PYTHON, "-m", "pip", "install", "-q", "-r", "requirements.txt"])
    install("JavaScript", FRONTEND / "package-lock.json", FRONTEND / "node_modules", [npm, "ci"])

    running = []
    try:
        running.append(subprocess.Popen([PYTHON, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=BACKEND))
        print("Starting...", flush=True)
        while not in_use(8000) and running[0].poll() is None:  # the page needs it from the first moment
            time.sleep(0.5)
        running.append(subprocess.Popen([node, "node_modules/vite/bin/vite.js", "--strictPort"], cwd=FRONTEND))
        while not in_use(5173) and all(p.poll() is None for p in running):
            time.sleep(0.5)
        if all(p.poll() is None for p in running):
            print("\nOpen http://localhost:5173 (Ctrl+C stops the app)\n", flush=True)
        while all(p.poll() is None for p in running):
            time.sleep(0.5)
        sys.exit("The app stopped. The messages above say why.")
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        for process in running:
            process.terminate()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("Installing failed. The messages above say why.")
