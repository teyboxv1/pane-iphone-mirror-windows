# SPDX-License-Identifier: GPL-3.0-only
"""Embedded AirPlay audio receiver (Shairport4w) for Windows."""

from __future__ import annotations

import atexit
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

_PROCESS: subprocess.Popen | None = None
_ATEXIT_REGISTERED = False
_LOCK = threading.Lock()
_STOP = threading.Event()
_WATCH: threading.Thread | None = None
RAOP_PORT = 5000
# Shairport4w waits for this many audio frames before it plays.
# 282 is its default, about 2.3 seconds. 50 is about 0.4 seconds.
_START_FILL = "50"

_SHAIRPORT_NAME = "shairport.exe"


def user_bin_dir() -> Path:
    """Where a user of Pane.exe may put shairport.exe: writable by that Windows user only."""
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Pane" / "bin"


def _find_shairport_bin() -> Path | None:
    # Never the folder Pane.exe was started from (usually Downloads) or the
    # current directory: a file planted there would run as the user.
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "handset" / "bin" / _SHAIRPORT_NAME)
    else:
        candidates.append(Path(__file__).resolve().parent / "bin" / _SHAIRPORT_NAME)
    candidates.append(user_bin_dir() / _SHAIRPORT_NAME)
    for path in candidates:
        if path.is_file():
            return path
    return None


def airplay_available() -> bool:
    return _find_shairport_bin() is not None


def configure_registry() -> None:
    """Best-effort Shairport4w registry as 'Pane Audio'."""
    try:
        import winreg

        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Shairport4w")
        winreg.SetValueEx(key, "ApName", 0, winreg.REG_SZ, "Pane Audio")
        winreg.SetValueEx(key, "StartMinimized", 0, winreg.REG_SZ, "yes")
        winreg.SetValueEx(key, "Tray", 0, winreg.REG_SZ, "yes")
        winreg.SetValueEx(key, "TrayTrackInfo", 0, winreg.REG_SZ, "no")
        winreg.SetValueEx(key, "InfoPanel", 0, winreg.REG_SZ, "no")
        winreg.SetValueEx(key, "StartFillPos", 0, winreg.REG_SZ, _START_FILL)
        winreg.CloseKey(key)
        logger.info("Configured Shairport4w registry as Pane Audio")
    except Exception as error:
        logger.warning("Could not set Shairport4w registry: %s", error)


def _running_pid() -> int | None:
    if _PROCESS is not None and _PROCESS.poll() is None:
        return _PROCESS.pid
    try:
        import psutil
    except ImportError:
        return None
    for proc in psutil.process_iter(["name"]):
        if (proc.info.get("name") or "").lower() == _SHAIRPORT_NAME:
            return int(proc.pid)
    return None


def _hide_windows(pid: int) -> None:
    """Leave Shairport in the tray. The close button quits it; the tray icon does not."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    owner = wintypes.DWORD()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            user32.ShowWindow(hwnd, 0)
        return True

    user32.EnumWindows(visit, 0)


def _hide_later(pid: int) -> None:
    def run() -> None:
        if _STOP.wait(0.8):
            return
        try:
            _hide_windows(pid)
        except Exception:
            logger.debug("Could not hide the Pane Audio window", exc_info=True)

    threading.Thread(target=run, name="pane-audio-hide", daemon=True).start()


def _launch() -> bool:
    global _PROCESS
    exe = _find_shairport_bin()
    if exe is None:
        logger.warning("AirPlay receiver binary not found (expected handset/bin/%s)", _SHAIRPORT_NAME)
        return False
    with _LOCK:
        if _STOP.is_set():
            return False
        if _PROCESS is not None and _PROCESS.poll() is None:
            return True
        existing = _running_pid()
        if existing is not None:
            _hide_later(existing)
            return True
        configure_registry()
        try:
            _PROCESS = subprocess.Popen(
                [str(exe)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as error:
            logger.error("Failed to start AirPlay receiver: %s", error)
            _PROCESS = None
            return False
        pid = _PROCESS.pid
    logger.info("AirPlay audio receiver started (PID %s) as Pane Audio", pid)
    _hide_later(pid)
    return True


def _watch() -> None:
    while not _STOP.wait(2):
        if _find_shairport_bin() is None or _running_pid() is not None:
            continue
        logger.info("Pane Audio closed; starting it again")
        _launch()


def start_airplay_receiver() -> bool:
    global _ATEXIT_REGISTERED, _WATCH
    _STOP.clear()
    started = _launch()
    with _LOCK:
        if _WATCH is None or not _WATCH.is_alive():
            _WATCH = threading.Thread(target=_watch, name="pane-audio", daemon=True)
            _WATCH.start()
    if not _ATEXIT_REGISTERED:
        atexit.register(stop_airplay_receiver)
        _ATEXIT_REGISTERED = True
    return started


def is_airplay_connected() -> bool:
    pid = _running_pid()
    if pid is None:
        return False
    try:
        import psutil

        proc = psutil.Process(pid)
        for conn in proc.net_connections(kind="tcp"):
            status = conn.status
            if status in (psutil.CONN_ESTABLISHED, "ESTABLISHED") and getattr(conn.laddr, "port", None) == RAOP_PORT:
                return True
    except Exception:
        pass
    return False


def stop_airplay_receiver() -> None:
    global _PROCESS
    _STOP.set()
    with _LOCK:
        proc = _PROCESS
        _PROCESS = None
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    try:
        import psutil

        for found in psutil.process_iter(["name"]):
            if (found.info.get("name") or "").lower() == _SHAIRPORT_NAME:
                found.terminate()
    except Exception:
        pass
    logger.info("AirPlay audio receiver stopped")


def airplay_status() -> dict:
    available = airplay_available()
    running = _running_pid() is not None
    return {
        "available": available,
        "running": running,
        "connected": is_airplay_connected() if running else False,
    }