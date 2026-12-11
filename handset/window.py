# SPDX-License-Identifier: GPL-3.0-only
"""Windows API helpers for the Chrome/Edge app window."""

from __future__ import annotations

import ctypes
import threading
import time
from pathlib import Path
from threading import Thread

_user32 = ctypes.windll.user32

_RESIZE_MIN_W = 320
_RESIZE_MAX_W = 2560
_RESIZE_MIN_H = 480
_RESIZE_MAX_H = 1600

ALLOWED_ACTIONS = frozenset({"minimize", "close", "resize", "drag"})

_BROWSER_NAMES = frozenset({"chrome.exe", "msedge.exe"})
_PID_CACHE_SECONDS = 3.0
_profile_dir: str | None = None
_pid_lock = threading.Lock()
_pid_cache: dict = {"at": 0.0, "pids": frozenset()}


def set_profile_dir(path: Path | str) -> None:
    """The --user-data-dir Pane gives its browser window; only that browser's windows are touched."""
    global _profile_dir
    _profile_dir = str(path)
    with _pid_lock:
        _pid_cache.update(at=0.0, pids=frozenset())


def _scan_profile_pids() -> frozenset[int]:
    if not _profile_dir:
        return frozenset()
    try:
        import psutil
    except ImportError:
        return frozenset()
    marker = f"--user-data-dir={_profile_dir}".lower()
    pids = set()
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            if (proc.info.get("name") or "").lower() not in _BROWSER_NAMES:
                continue
            if any(str(arg).lower() == marker for arg in proc.info.get("cmdline") or ()):
                pids.add(proc.pid)
        except Exception:
            continue
    return frozenset(pids)


def _profile_pids(refresh: bool = False) -> frozenset[int]:
    with _pid_lock:
        fresh = time.monotonic() - _pid_cache["at"] < _PID_CACHE_SECONDS
        if fresh and not refresh and _pid_cache["pids"]:
            return _pid_cache["pids"]
        pids = _scan_profile_pids()
        _pid_cache.update(at=time.monotonic(), pids=pids)
        return pids


def _window_pid(hwnd) -> int:
    pid = ctypes.c_ulong()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _get_window_long(hwnd: int, index: int) -> int:
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return _user32.GetWindowLongPtrW(hwnd, index)
    return _user32.GetWindowLongW(hwnd, index)


def _set_window_long(hwnd: int, index: int, value: int) -> int:
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return _user32.SetWindowLongPtrW(hwnd, index, value)
    return _user32.SetWindowLongW(hwnd, index, value)


def find_pane_hwnd() -> int | None:
    """Pane's app window: a visible "Pane…" window of the browser running Pane's own profile.

    Matching on the title alone could pick a web page called "Pane" in the
    user's everyday browser.
    """
    hwnd = _find_hwnd(_profile_pids())
    if hwnd is None:
        hwnd = _find_hwnd(_profile_pids(refresh=True))
    return hwnd


def _find_hwnd(pids: frozenset[int]) -> int | None:
    if not pids:
        return None
    found: list[int] = []

    def enum_cb(hwnd, _):
        if not _user32.IsWindowVisible(hwnd):
            return True
        if _window_pid(hwnd) not in pids:
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        title = ""
        if length > 0:
            buff = ctypes.create_unicode_buffer(length + 1)
            _user32.GetWindowTextW(hwnd, buff, length + 1)
            title = buff.value
        if not title.startswith("Pane"):
            return True
        class_buff = ctypes.create_unicode_buffer(256)
        _user32.GetClassNameW(hwnd, class_buff, 256)
        cls = class_buff.value
        if "Chrome" in cls or "Widget" in cls:
            found.append(hwnd)
            return False
        return True

    CMPFUNC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    _user32.EnumWindows(CMPFUNC(enum_cb), 0)
    return found[0] if found else None


def strip_window_caption() -> bool:
    hwnd = find_pane_hwnd()
    if not hwnd:
        return False
    GWL_STYLE = -16
    WS_CAPTION = 0x00C00000
    SWP_FRAMECHANGED = 0x0020
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOZORDER = 0x0004
    style = _get_window_long(hwnd, GWL_STYLE)
    if style & WS_CAPTION:
        style &= ~WS_CAPTION
        _set_window_long(hwnd, GWL_STYLE, style)
        _user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0, SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER
        )
    return True


def start_caption_stripper(max_duration: float = 10.0) -> None:
    def _worker() -> None:
        start = time.time()
        while time.time() - start < max_duration:
            if strip_window_caption():
                for _ in range(5):
                    time.sleep(0.3)
                    strip_window_caption()
                break
            time.sleep(0.2)

    Thread(target=_worker, name="caption-stripper", daemon=True).start()


def _clamp_size(width: int, height: int) -> tuple[int, int]:
    w = max(_RESIZE_MIN_W, min(_RESIZE_MAX_W, int(width)))
    h = max(_RESIZE_MIN_H, min(_RESIZE_MAX_H, int(height)))
    return w, h


def window_action(action: str, width: int = 0, height: int = 0) -> bool:
    if action not in ALLOWED_ACTIONS:
        return False
    hwnd = find_pane_hwnd()
    if not hwnd:
        return False
    if action == "drag":
        _user32.ReleaseCapture()
        _user32.SendMessageW(hwnd, 0x0112, 0xF012, 0)
        return True
    if action == "minimize":
        _user32.ShowWindow(hwnd, 6)
        return True
    if action == "close":
        _user32.PostMessageW(hwnd, 0x0010, 0, 0)
        return True
    if action == "resize" and width and height:
        w, h = _clamp_size(width, height)
        SWP_NOMOVE = 0x0002
        SWP_NOZORDER = 0x0004
        _user32.SetWindowPos(hwnd, 0, 0, 0, w, h, SWP_NOMOVE | SWP_NOZORDER)
        return True
    return False