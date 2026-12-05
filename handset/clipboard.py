# SPDX-License-Identifier: GPL-3.0-only
"""Text clipboard between Windows and the iPhone pasteboard.

The pasteboard service rides the tunnel that mirroring already opened.
A second tunnel is not started.
"""

from __future__ import annotations

import asyncio
import ctypes
from typing import Any, Optional

_LOOP: asyncio.AbstractEventLoop | None = None
_RSD: Any = None


def bind_tunnel(loop: asyncio.AbstractEventLoop | None, rsd: Any) -> None:
    global _LOOP, _RSD
    _LOOP = loop
    _RSD = rsd


def clipboard_to_device(text: str | None = None) -> dict:
    """Put Windows clipboard text onto the iPhone. ``text`` overrides the clipboard."""
    if text is None:
        text = read_windows_text()
    if not text:
        return {"ok": False, "error": "The Windows clipboard has no text."}
    return _run(_set_text(text))


def clipboard_from_device() -> dict:
    """Put the iPhone pasteboard text onto the Windows clipboard."""
    result = _run(_get_text())
    if not result.get("ok"):
        return result
    if not write_windows_text(result["text"]):
        return {"ok": False, "error": "Windows did not accept the clipboard text."}
    return {"ok": True, "chars": len(result["text"])}


def _run(coro) -> dict:
    loop = _LOOP
    rsd = _RSD
    if loop is None or rsd is None or loop.is_closed():
        coro.close()
        return {"ok": False, "error": "Start mirroring first."}
    try:
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=20)
    except Exception as error:
        return {"ok": False, "error": str(error).strip() or "Clipboard failed."}


async def _get_text() -> dict:
    from pymobiledevice3.remote.core_device.pasteboard_service import (
        POLICY_PROMISE_SECONDARY,
        PasteboardService,
        snapshot_text,
    )

    async with PasteboardService(_RSD) as board:
        reply = await board.get(data_policy=POLICY_PROMISE_SECONDARY)
    text = snapshot_text(reply)
    if not text:
        return {"ok": False, "error": "The iPhone clipboard has no text."}
    return {"ok": True, "text": text}


async def _set_text(text: str) -> dict:
    from pymobiledevice3.remote.core_device.pasteboard_service import PasteboardService

    async with PasteboardService(_RSD) as board:
        await board.set_text(text)
    return {"ok": True, "chars": len(text)}


def read_windows_text() -> Optional[str]:
    CF_UNICODETEXT = 13
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return None
        try:
            return ctypes.wstring_at(pointer) or None
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def write_windows_text(text: str) -> bool:
    GMEM_MOVEABLE = 0x0002
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    data = ctypes.create_unicode_buffer(text)
    size = ctypes.sizeof(data)
    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
    if not handle:
        return False
    pointer = kernel32.GlobalLock(handle)
    if not pointer:
        kernel32.GlobalFree(handle)
        return False
    ctypes.memmove(pointer, data, size)
    kernel32.GlobalUnlock(handle)
    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(handle)
        return False
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(13, handle):
            kernel32.GlobalFree(handle)
            return False
        return True
    finally:
        user32.CloseClipboard()
