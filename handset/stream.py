"""Pane's display geometry adapter for the pymobiledevice3 screen stream."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional

from pymobiledevice3.remote.core_device.device_info import display_rotation
from pymobiledevice3.remote.core_device.hevc_rps import parse_sps
from pymobiledevice3.remote.core_device.screen_stream import ScreenStreamServer, _hevc_rbsp

from handset.security import allowed_hosts, allowed_origins


_FORBIDDEN = b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"

# Pending touch/button/key requests. Pane's pages send touches one at a time
# and collapse moves, so a real user stays far below this.
HID_QUEUE_LIMIT = 256

logger = logging.getLogger(__name__)


class _DroppingQueue(asyncio.Queue):
    """Upstream calls put_nowait for each HID request; drop new ones when full instead of growing."""

    dropped = 0

    def put_nowait(self, item) -> None:
        if self.full():
            # Log the first drop and then every 1000th, so a flood cannot fill pane.log.
            if self.dropped % 1000 == 0:
                logger.warning("HID queue full (%d); dropping requests (%d so far)", self.maxsize, self.dropped + 1)
            self.dropped += 1
            return
        super().put_nowait(item)


class PaneStreamServer(ScreenStreamServer):
    _touch_rotation = 0

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._hid_queue = _DroppingQueue(maxsize=HID_QUEUE_LIMIT)

    def _refuse_request(self, headers: dict[str, str]) -> Optional[bytes]:
        """Tighter than upstream: Host must be this server, and ``Origin: null`` is refused.

        Upstream lets a missing or ``null`` Origin through and compares Origin only with
        whatever Host the client sent, which a DNS-rebound page controls. Its password
        check still runs afterwards.
        """
        host = headers.get("host", "").strip().lower()
        if host not in allowed_hosts(self._http_port):
            return _FORBIDDEN
        origin = headers.get("origin")
        if origin is not None and origin.strip().lower() not in allowed_origins(self._http_port):
            return _FORBIDDEN
        return super()._refuse_request(headers)

    def _apply_display(self, display: dict) -> bool:
        native = display_rotation({"currentOrientation": display.get("nativeOrientation")})
        self._touch_rotation = (native + display_rotation(display)) % 360
        return super()._apply_display(display)

    def _decoder_config(self, description_b64: str) -> dict:
        config = super()._decoder_config(description_b64)
        if self._sps_nal:
            try:
                sps = parse_sps(_hevc_rbsp(self._sps_nal))
            except (IndexError, ValueError):
                return config
            config["codedWidth"] = sps.pic_width_in_luma_samples
            config["codedHeight"] = sps.pic_height_in_luma_samples
        return config

    async def _handle_touch(self, body: bytes) -> tuple[int, bytes]:
        # Pane sends upright display coordinates, not raw digitizer coordinates.
        rotation = self._touch_rotation
        if rotation:
            try:
                data = json.loads(body)
                x, y = int(data["x"]), int(data["y"])
            except (KeyError, TypeError, ValueError):
                return await super()._handle_touch(body)
            if rotation == 90:
                x, y = y, 65535 - x
            elif rotation == 180:
                x, y = 65535 - x, 65535 - y
            elif rotation == 270:
                x, y = 65535 - y, x
            data["x"], data["y"] = x, y
            body = json.dumps(data).encode()
        return await super()._handle_touch(body)
