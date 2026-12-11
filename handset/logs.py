# SPDX-License-Identifier: GPL-3.0-only
"""pane.log: size-capped, and without the contents of device requests.

The screen server logs a failing request's body, which for /key is the keys
being typed and for /clipboard the clipboard text. Those bodies are replaced
with <redacted> before anything reaches the file.
"""

from __future__ import annotations

import io
import logging
import re
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

MAX_BYTES = 1024 * 1024
BACKUPS = 4
FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# body=b'...', body="...", "bad body '...'" — a Python repr, quotes escaped inside.
_BODY = re.compile(r"""(\bbody=|\bbad body )b?(['"])(?:\\.|(?!\2).)*\2""", re.S)


def redact(message: str) -> str:
    return _BODY.sub(r"\1<redacted>", message)


class RedactBodies(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        if "body" in message:
            cleaned = redact(message)
            if cleaned != message:
                record.msg, record.args = cleaned, None
        return True


class _LogWriter(io.TextIOBase):
    """Stands in for stdout/stderr in the windowed exe, which has no console."""

    def __init__(self, logger: logging.Logger, level: int) -> None:
        super().__init__()
        self._logger = logger
        self._level = level
        self._buffer = ""
        self._busy = threading.local()

    def writable(self) -> bool:
        return True

    def write(self, text: str) -> int:
        # Logging's own error reports go to stderr; never loop back into logging.
        if getattr(self._busy, "on", False):
            return len(text)
        self._busy.on = True
        try:
            self._buffer += text
            *lines, self._buffer = self._buffer.split("\n")
            for line in lines:
                if line.strip():
                    self._logger.log(self._level, line)
        finally:
            self._busy.on = False
        return len(text)

    def flush(self) -> None:
        if self._buffer.strip():
            pending, self._buffer = self._buffer, ""
            self.write(pending + "\n")


def setup(directory: Path) -> logging.Handler:
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / "pane.log", maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setFormatter(logging.Formatter(FORMAT))
    handler.addFilter(RedactBodies())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    # One writer for the file: a second open handle would stop rotation on Windows.
    if sys.stdout is None:
        sys.stdout = _LogWriter(logging.getLogger("stdout"), logging.INFO)
    if sys.stderr is None:
        sys.stderr = _LogWriter(logging.getLogger("stderr"), logging.ERROR)
    return handler
