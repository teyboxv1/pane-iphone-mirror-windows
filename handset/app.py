# SPDX-License-Identifier: GPL-3.0-only
"""Desktop launcher: runs the server and opens Pane in its own app window.

Closing the window quits Pane. Launching a second copy just opens another
window onto the running one.
"""

from __future__ import annotations

import hmac
import http.client
import json
import logging
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from handset import security
from handset.airplay import start_airplay_receiver, stop_airplay_receiver
from handset.server import HOST, PORT, Handler, SingleServer
from handset.window import start_caption_stripper

PORT = int(os.environ.get("PANE_PORT", PORT))
URL = f"http://{HOST}:{PORT}/"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Pane"
# Holds the running copy's launch key, so a second copy can open a signed-in window.
# %LOCALAPPDATA% is readable by this Windows user only.
LAUNCH_KEY_FILE = DATA_DIR / "launch.key"

BROWSERS = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
)


def _setup_logging() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(DATA_DIR / "pane.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    # A windowed exe has no console, so print() and tracebacks would be lost.
    if sys.stdout is None or sys.stderr is None:
        log = open(DATA_DIR / "pane.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def _already_running() -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((HOST, PORT)) == 0


def _write_launch_key() -> None:
    try:
        LAUNCH_KEY_FILE.write_text(f"{PORT} {security.LAUNCH_KEY}", encoding="ascii")
    except OSError:
        logging.warning("Could not write the launch key; a second Pane window will need a restart.")


def _remove_launch_key() -> None:
    try:
        if LAUNCH_KEY_FILE.read_text(encoding="ascii").split(" ", 1)[-1] == security.LAUNCH_KEY:
            LAUNCH_KEY_FILE.unlink()
    except OSError:
        pass


def _local_window_url() -> str:
    return security.bootstrap_url(HOST, PORT, security.issue_bootstrap())


PORT_BUSY_MESSAGE = (
    "Pane could not start because another program is using port {port}, "
    "or an older copy of Pane is still running.\n\n"
    "Close the other program or the older Pane, then open Pane again."
)


def _remote_window_url() -> str | None:
    """Ask the copy that is already running for a one-time sign-in link.

    Returns None unless whatever answers on the port proves it holds this
    user's launch key: a window is never opened onto another program's page.
    """
    try:
        port_text, key = LAUNCH_KEY_FILE.read_text(encoding="ascii").strip().split(" ", 1)
        if int(port_text) != PORT:
            raise ValueError("launch key is for another port")
        nonce = secrets.token_urlsafe(24)
        conn = http.client.HTTPConnection(HOST, PORT, timeout=5)
        try:
            conn.request(
                "POST",
                security.ISSUE_PATH,
                body=b"",
                headers={
                    security.NONCE_HEADER: nonce,
                    security.PROOF_HEADER: security.launch_proof(key, "client", nonce, str(PORT)),
                    "Content-Length": "0",
                },
            )
            response = conn.getresponse()
            data = json.loads(response.read() or b"{}")
        finally:
            conn.close()
        token, proof = data.get("token"), data.get("proof")
        if response.status != 200 or not isinstance(token, str) or not isinstance(proof, str):
            raise ValueError(f"running copy answered {response.status}")
        expected = security.launch_proof(key, "server", nonce, token)
        if not hmac.compare_digest(proof.encode(), expected.encode()):
            raise ValueError("the program on the port could not prove it is Pane")
        return security.bootstrap_url(HOST, PORT, token)
    except (OSError, ValueError, AttributeError, http.client.HTTPException) as error:
        logging.warning("Could not get a sign-in link from the running Pane: %s", error)
        return None


def _tell_user(text: str) -> None:
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "Pane", 0x30)  # MB_ICONWARNING
    except Exception:
        print(text, file=sys.stderr)


def _open_window(url: str) -> subprocess.Popen | None:
    for browser in BROWSERS:
        if browser.is_file():
            # A dedicated profile makes this its own process, so we can tell
            # when the user closes the window.
            proc = subprocess.Popen(
                [
                    str(browser),
                    f"--app={url}",
                    f"--user-data-dir={DATA_DIR / 'window'}",
                    "--window-size=1280,860",
                    "--no-first-run",
                    "--no-default-browser-check",
                ]
            )
            start_caption_stripper()
            return proc
    webbrowser.open(url)
    return None


def main() -> None:
    _setup_logging()
    if _already_running():
        url = _remote_window_url()
        if url is None:
            _tell_user(PORT_BUSY_MESSAGE.format(port=PORT))
        else:
            _open_window(url)
        return

    server = SingleServer((HOST, PORT), Handler)
    threading.Thread(target=server.serve_forever, name="pane-server", daemon=True).start()
    logging.info("Pane listening on %s", URL)
    _write_launch_key()

    start_airplay_receiver()

    window = _open_window(_local_window_url())
    if window is None:
        # No Chrome or Edge: the page is in the default browser; keep serving.
        while True:
            time.sleep(3600)
    window.wait()
    _remove_launch_key()
    stop_airplay_receiver()
    server.shutdown()
    os._exit(0)


if __name__ == "__main__":
    main()
