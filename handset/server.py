# SPDX-License-Identifier: GPL-3.0-only
"""Local device window. Binds to loopback only.

Every request is checked by ``Handler._guard`` before it is routed; see
``handset.security`` for why loopback alone is not enough.
"""

from __future__ import annotations

import http.client
import json
import logging
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from handset import security
from handset.clipboard import clipboard_from_device, clipboard_to_device
from handset.device import read_handset, snapshot
from handset.mux import MuxError
from handset.airplay import airplay_enabled, airplay_status, enable_airplay, start_airplay_receiver
from handset.screen import restart_screen, screen_status, start_screen
from handset.wifi import pair_for_wifi, wifi_discovery_snapshot, wifi_paired_udids
from handset.window import ALLOWED_ACTIONS, window_action

ROOT = Path(__file__).resolve().parent / "web"
HOST = "127.0.0.1"
PORT = 8765
MIRROR_PREFIX = "/mirror"
STREAM_HOST = "127.0.0.1"
STREAM_PORT = 8766
_CLIENT_GONE = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)
_STREAM_DOWN = "Screen stream is not running."
logger = logging.getLogger(__name__)

# The screen-server routes Pane's own pages use. Everything else the screen
# server offers (clipboard, accessibility, style, rotation, debug, audio, its
# own viewer) stays unreachable through Pane.
MIRROR_ROUTES = frozenset(
    {
        ("GET", "/codec"),
        ("GET", "/stream.bin"),
        ("POST", "/touch"),
        ("POST", "/button"),
        ("POST", "/key"),
        ("POST", "/restart"),
        ("POST", "/pli"),
    }
)
MIRROR_STREAMS = frozenset({"/stream.bin"})
# Pane sets the response type itself and relays no other upstream header, so
# whatever answers on 8766 cannot serve a page, a cookie or a login prompt
# from Pane's origin.
MIRROR_TYPES = {
    "/codec": "application/json",
    "/stream.bin": "application/octet-stream",
}
MIRROR_POST_TYPE = "text/plain; charset=utf-8"

MAX_JSON_BODY = 64 * 1024
MAX_CLIPBOARD_BODY = 1024 * 1024
MAX_MIRROR_BODY = 64 * 1024

# Idle or slow clients give up their thread after this many seconds.
REQUEST_TIMEOUT = 30
# A viewer that stops reading the live stream is dropped after this long.
STREAM_CLIENT_TIMEOUT = 60
# Open connections at once; more are closed straight away.
MAX_CONNECTIONS = 64
# The Wi-Fi probe takes seconds and floods the LAN with mDNS: one at a time, reused briefly.
DISCOVER_CACHE_SECONDS = 10.0

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
    "connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'"
)

_DISCOVER_LOCK = threading.Lock()
_DISCOVER_CACHE: dict = {"at": 0.0, "result": None}


def _wifi_discover() -> tuple[int, dict]:
    import asyncio

    now = time.monotonic()
    cached = _DISCOVER_CACHE["result"]
    if cached is not None and now - _DISCOVER_CACHE["at"] < DISCOVER_CACHE_SECONDS:
        return 200, cached
    if not _DISCOVER_LOCK.acquire(blocking=False):
        return 429, {"error": "A Wi-Fi check is already running. Try again in a few seconds."}
    try:
        result = asyncio.run(wifi_discovery_snapshot())
        _DISCOVER_CACHE.update(at=time.monotonic(), result=result)
        return 200, result
    finally:
        _DISCOVER_LOCK.release()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = REQUEST_TIMEOUT

    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except _CLIENT_GONE:
            pass
        except Exception:
            try:
                if not self.wfile.closed:
                    self.close_connection = True
                    self._json({"error": "Internal server error."}, status=500)
            except Exception:
                pass

    # ----- request checks ------------------------------------------------

    @property
    def _port(self) -> int:
        return int(self.server.server_address[1])

    def _headers_all(self, name: str) -> list[str]:
        return self.headers.get_all(name) or []

    def _refuse(self, status: int, message: str) -> None:
        # Never reuse the connection after a refusal. Read a small unread body
        # first: closing a socket with unread data makes Windows reset it, and
        # the client would never see this reply.
        self.close_connection = True
        self._drain()
        self._json({"error": message}, status=status)

    def _drain(self) -> None:
        if getattr(self, "_body_read", True) or self.headers.get("Transfer-Encoding"):
            return
        self._body_read = True
        lengths = self._headers_all("Content-Length")
        if len(lengths) != 1 or not lengths[0].strip().isdigit():
            return
        length = int(lengths[0])
        if 0 < length <= MAX_CLIPBOARD_BODY:
            try:
                self.rfile.read(length)
            except OSError:
                pass

    def _guard(self) -> bool:
        """Host, Origin and Sec-Fetch-Site checks shared by every route."""
        if not security.host_ok(self._headers_all("Host"), self._port):
            self._refuse(403, "Pane only answers on its own address.")
            return False
        if not security.origin_ok(self._headers_all("Origin"), self._port):
            self._refuse(403, "Requests from other sites are not allowed.")
            return False
        if not security.fetch_site_ok(self._headers_all("Sec-Fetch-Site")):
            self._refuse(403, "Requests from other sites are not allowed.")
            return False
        return True

    def _signed_in(self) -> bool:
        if security.session_ok(self._headers_all("Cookie")):
            return True
        self._refuse(401, "This Pane window is not signed in. Close it and open Pane again.")
        return False

    def _read_body(self, limit: int) -> bytes | None:
        """The request body, or None after an error reply. Empty bodies need no type."""
        if self.headers.get("Transfer-Encoding"):
            self._refuse(411, "Send a Content-Length.")
            return None
        lengths = self._headers_all("Content-Length")
        if len(lengths) > 1:
            self._refuse(400, "Bad Content-Length.")
            return None
        raw = (lengths[0] if lengths else "0").strip()
        if not raw.isdigit():
            self._refuse(400, "Bad Content-Length.")
            return None
        length = int(raw)
        if length > limit:
            self._refuse(413, "Request too large.")
            return None
        if length == 0:
            self._body_read = True
            return b""
        media = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if media != "application/json":
            self._refuse(415, "Send JSON.")
            return None
        self._body_read = True
        return self.rfile.read(length)

    # ----- routing -------------------------------------------------------

    def do_GET(self) -> None:
        self._body_read = False
        if not self._guard():
            return
        split = urlsplit(self.path)
        path = split.path
        if path == security.BOOTSTRAP_PATH:
            self._bootstrap(split.query)
            return
        if path == MIRROR_PREFIX or path.startswith(f"{MIRROR_PREFIX}/") or path.startswith("/api/"):
            if not self._signed_in():
                return
        if path == MIRROR_PREFIX or path.startswith(f"{MIRROR_PREFIX}/"):
            self._proxy_mirror("GET")
            return
        if path == "/api/status":
            payload = snapshot()
            payload["screen"] = screen_status()
            payload["wifi"] = {"paired": wifi_paired_udids()}
            self._json(payload)
            return
        if path == "/api/screen":
            self._json(screen_status())
            return
        if path == "/api/airplay/status":
            self._json(airplay_status())
            return
        if path == "/api/wifi/discover":
            status, payload = _wifi_discover()
            self._json(payload, status=status)
            return
        if path.startswith("/api/devices/"):
            udid = unquote(path.removeprefix("/api/devices/")).strip("/")
            if not udid or "/" in udid:
                self._json({"error": "Missing device id."}, status=400)
                return
            self._device(udid)
            return
        if path.startswith("/api/"):
            self._json({"error": "Unknown action."}, status=404)
            return
        self._file(path)

    def do_POST(self) -> None:
        self._body_read = False
        if not self._guard():
            return
        path = urlsplit(self.path).path
        if path == security.ISSUE_PATH:
            self._issue_bootstrap()
            return
        if not self._signed_in():
            return
        if path == MIRROR_PREFIX or path.startswith(f"{MIRROR_PREFIX}/"):
            self._proxy_mirror("POST")
            return
        raw = self._read_body(MAX_CLIPBOARD_BODY if path == "/api/clipboard" else MAX_JSON_BODY)
        if raw is None:
            return
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json({"error": "Malformed JSON."}, status=400)
            return
        if not isinstance(payload, dict):
            self._json({"error": "Send a JSON object."}, status=400)
            return
        udid = payload.get("udid") if isinstance(payload.get("udid"), str) else None
        if path == "/api/screen/restart":
            self._json(restart_screen(udid))
            return
        if path == "/api/airplay/enable":
            self._json(enable_airplay())
            return
        if path == "/api/clipboard":
            direction = payload.get("direction")
            if direction == "from-device":
                self._json(clipboard_from_device())
                return
            if direction == "to-device":
                text = payload.get("text") if isinstance(payload.get("text"), str) else None
                self._json(clipboard_to_device(text))
                return
            self._json({"ok": False, "error": "Unknown clipboard direction."}, status=400)
            return
        if path == "/api/wifi/pair":
            if not udid:
                self._json({"ok": False, "error": "Plug in the iPhone first."}, status=400)
                return
            self._json(pair_for_wifi(udid))
            return
        if path.startswith("/api/window/"):
            action = path.removeprefix("/api/window/").strip("/")
            if not action or action not in ALLOWED_ACTIONS:
                self._json({"ok": False, "error": "Unknown window action."}, status=400)
                return
            try:
                width = int(payload.get("width") or 0)
                height = int(payload.get("height") or 0)
            except (TypeError, ValueError, OverflowError):
                self._json({"ok": False, "error": "Bad window size."}, status=400)
                return
            self._json({"ok": window_action(action, width, height)})
            return
        if path != "/api/screen":
            self._json({"error": "Unknown action."}, status=404)
            return
        transport = payload.get("transport")
        if transport not in {"auto", "usb", "wifi"}:
            transport = "auto"
        self._json(start_screen(udid, transport))

    def log_message(self, fmt: str, *args) -> None:
        return

    # ----- session bootstrap ---------------------------------------------

    def _bootstrap(self, query: str) -> None:
        """Trade a one-time token for the session cookie, then leave the token's URL."""
        token = (parse_qs(query).get("t") or [None])[0]
        if not security.consume_bootstrap(token):
            self._refuse(403, "This Pane link has expired. Close the window and open Pane again.")
            return
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", security.session_cookie())
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _issue_bootstrap(self) -> None:
        """A second copy of Pane asks for a window.

        Both sides prove they hold the launch key with an HMAC over a fresh
        nonce; the key itself never crosses the socket.
        """
        if self._headers_all("Origin") or self._headers_all("Cookie"):
            self._refuse(403, "Not available to web pages.")
            return
        nonce = self.headers.get(security.NONCE_HEADER)
        if not security.client_proof_ok(nonce, self.headers.get(security.PROOF_HEADER), self._port):
            self._refuse(403, "Wrong launch proof.")
            return
        if self._read_body(0) is None:
            return
        token = security.issue_bootstrap()
        proof = security.launch_proof(security.LAUNCH_KEY, "server", nonce, token)
        self._json({"token": token, "proof": proof})

    # ----- handlers ------------------------------------------------------

    def _device(self, udid: str) -> None:
        try:
            self._json(read_handset(udid))
        except MuxError as error:
            self._json({"udid": udid, "paired": False, "error": str(error)}, status=409)

    def _security_headers(self, html: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if html:
            self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
            self.send_header("X-Frame-Options", "SAMEORIGIN")

    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _write_client(self, data: bytes) -> bool:
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except _CLIENT_GONE:
            return False
        return True

    def _mirror_headers(self, method: str, target: str) -> None:
        self.send_header("Content-Type", MIRROR_TYPES.get(target, MIRROR_POST_TYPE))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()

    def _proxy_mirror_stream(self, method: str, target: str) -> None:
        """Relay the live body de-chunked; close the client connection after the stream."""
        conn = http.client.HTTPConnection(STREAM_HOST, STREAM_PORT, timeout=600)
        started = False
        self.close_connection = True
        # Longer than REQUEST_TIMEOUT: the stream only writes, and frames can pause.
        self.connection.settimeout(STREAM_CLIENT_TIMEOUT)
        try:
            conn.request(
                method,
                target,
                headers={"Connection": "close", "Authorization": security.upstream_authorization()},
            )
            response = conn.getresponse()
            self.send_response(response.status)
            self._mirror_headers(method, target)
            self.end_headers()
            started = True
            while True:
                chunk = response.read1(65536)
                if not chunk:
                    break
                if not self._write_client(chunk):
                    return
        except (OSError, http.client.HTTPException) as error:
            logger.info("Screen stream relay ended: %s", error)
            if not started:
                self._json({"error": _STREAM_DOWN}, status=503)
        finally:
            conn.close()

    def _proxy_mirror(self, method: str) -> None:
        # Match the raw path: no percent-decoding, no query string, exact routes only.
        target = urlsplit(self.path).path.removeprefix(MIRROR_PREFIX) or "/"
        if (method, target) not in MIRROR_ROUTES:
            self._refuse(404, "Not found.")
            return
        # Only talk to 8766 while Pane's own screen server holds it. If it failed
        # to start (say, another program had the port), touches, keys and the
        # upstream password must not go to whoever is listening there.
        if screen_status().get("phase") != "running":
            self._refuse(503, _STREAM_DOWN)
            return
        if target in MIRROR_STREAMS:
            self._proxy_mirror_stream(method, target)
            return

        body = None
        headers: dict[str, str] = {"Authorization": security.upstream_authorization()}
        if method == "POST":
            body = self._read_body(MAX_MIRROR_BODY)
            if body is None:
                return
            if body:
                headers["Content-Type"] = "application/json"
        accept = self.headers.get("Accept")
        if accept:
            headers["Accept"] = accept

        conn = http.client.HTTPConnection(STREAM_HOST, STREAM_PORT, timeout=120)
        started = False
        try:
            conn.request(method, target, body=body, headers=headers)
            response = conn.getresponse()
            payload = response.read()
            self.send_response(response.status)
            started = True
            self._mirror_headers(method, target)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if payload:
                self._write_client(payload)
        except (OSError, http.client.HTTPException) as error:
            logger.info("Screen server request %s %s failed: %s", method, target, error)
            if not started:
                self._json({"error": _STREAM_DOWN}, status=503)
        finally:
            conn.close()

    def _file(self, path: str) -> None:
        relative = "index.html" if path in {"", "/"} else path.lstrip("/")
        root = ROOT.resolve()
        target = (root / relative).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            self._json({"error": "Not found."}, status=404)
            return
        if not target.is_file():
            self._json({"error": "Not found."}, status=404)
            return
        kind = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
        }.get(target.suffix, "application/octet-stream")
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers(html=target.suffix == ".html")
        self.end_headers()
        self.wfile.write(body)


class SingleServer(ThreadingHTTPServer):
    # On Windows, address reuse lets a second copy bind the same port and steal requests.
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, *args, **kwargs) -> None:
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(*args, **kwargs)

    def server_bind(self) -> None:
        # Without this, another program can bind the same port with SO_REUSEADDR
        # and receive some of Pane's connections.
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            self.socket.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        super().server_bind()

    def process_request(self, request, client_address) -> None:
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def main() -> None:
    server = SingleServer((HOST, PORT), Handler)
    if airplay_enabled():
        start_airplay_receiver()
    link = security.bootstrap_url(HOST, PORT, security.issue_bootstrap(ttl=600))
    print(f"Handset listening on http://{HOST}:{PORT}", flush=True)
    print(f"Open this link within 10 minutes (it works once): {link}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
