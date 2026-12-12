"""Security tests for Pane's local servers (stdlib only, no iPhone, no windows).

Pane's handler runs on a random loopback port. A recording stand-in replaces the
pymobiledevice3 screen server, and every device or window function is patched out.
"""

from __future__ import annotations

import base64
import http.client
import json
import socket
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from handset import security
from handset import server as srv
from handset.stream import PaneStreamServer


class _Upstream(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen: list[dict] = []

    def _reply(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        type(self).seen.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})
        if self.path == "/stream.bin":
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for part in (b"frame-1", b"frame-2"):
                self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")
            return
        out = b'{"upstream":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("WWW-Authenticate", 'Basic realm="x"')
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_POST = _reply

    def log_message(self, *args) -> None:
        pass


class ServerSecurityTests(unittest.TestCase):
    screen = {"phase": "running"}

    @classmethod
    def setUpClass(cls) -> None:
        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), _Upstream)
        threading.Thread(target=cls.upstream.serve_forever, daemon=True).start()
        cls.window_calls: list[tuple] = []
        cls.patches = [
            patch.object(srv, "STREAM_PORT", cls.upstream.server_address[1]),
            # The proxy only forwards while Pane's screen server is running.
            patch.object(srv, "screen_status", lambda: dict(cls.screen)),
            patch.object(srv, "snapshot", lambda: {"devices": []}),
            patch.object(srv, "wifi_paired_udids", lambda: []),
            patch.object(srv, "airplay_status", lambda: {"available": False}),
            patch.object(srv, "start_screen", lambda udid, transport: {"phase": "starting", "transport": transport}),
            patch.object(srv, "restart_screen", lambda udid: {"phase": "idle"}),
            patch.object(srv, "clipboard_to_device", lambda text: {"ok": True, "text": text}),
            patch.object(srv, "clipboard_from_device", lambda: {"ok": True}),
            patch.object(srv, "pair_for_wifi", lambda udid: {"ok": True}),
            patch.object(srv, "window_action", lambda *a: cls.window_calls.append(a) or True),
        ]
        for p in cls.patches:
            p.start()
        cls.server = srv.SingleServer(("127.0.0.1", 0), srv.Handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.host = f"127.0.0.1:{cls.port}"
        cls.origin = f"http://{cls.host}"
        status, headers, _ = cls.request("GET", f"/bootstrap?t={security.issue_bootstrap()}")
        assert status == 303, status
        cls.cookie = headers["Set-Cookie"].split(";", 1)[0]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.upstream.shutdown()
        for p in cls.patches:
            p.stop()

    def setUp(self) -> None:
        _Upstream.seen.clear()
        type(self).screen = {"phase": "running"}

    # ----- helpers -----

    @classmethod
    def request(cls, method, path, headers=None, body=None, host="default"):
        conn = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=10)
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        if host == "default":
            conn.putheader("Host", f"127.0.0.1:{cls.port}")
        for key, value in headers or []:
            conn.putheader(key, value)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        response = conn.getresponse()
        data = response.read()
        result = response.status, {k: v for k, v in response.getheaders()}, data
        conn.close()
        return result

    def raw(self, payload: bytes) -> bytes:
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(payload)
            sock.shutdown(socket.SHUT_WR)
            out = b""
            while chunk := sock.recv(65536):
                out += chunk
        return out

    def signed(self, *extra):
        return [("Cookie", self.cookie), *extra]

    def post_json(self, path, payload, extra=()):
        return self.request(
            "POST", path, self.signed(("Origin", self.origin), ("Content-Type", "application/json"), *extra),
            json.dumps(payload).encode(),
        )

    # ----- 1. Host -----

    def test_valid_hosts(self) -> None:
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"LOCALHOST:{self.port}"):
            status, _, _ = self.request("GET", "/api/screen", [("Host", host), *self.signed()], host=None)
            self.assertEqual(status, 200, host)

    def test_foreign_hosts_refused(self) -> None:
        for host in ("attacker.example", f"attacker.example:{self.port}", "127.0.0.1", f"127.0.0.1.attacker.example:{self.port}",
                     f"[::1]:{self.port}", f"127.0.0.1:{self.port + 1}"):
            for path in ("/", "/api/screen", "/mirror/codec", f"/bootstrap?t={security.issue_bootstrap()}"):
                status, _, _ = self.request("GET", path, [("Host", host), *self.signed()], host=None)
                self.assertEqual(status, 403, (host, path))
        self.assertEqual(_Upstream.seen, [])

    def test_missing_and_duplicate_host(self) -> None:
        status, _, _ = self.request("GET", "/api/screen", self.signed(), host=None)
        self.assertEqual(status, 403)
        status, _, _ = self.request("GET", "/api/screen", [("Host", "attacker.example"), *self.signed()])
        self.assertEqual(status, 403)

    # ----- 2. Origin / Sec-Fetch-Site -----

    def test_origin_rules(self) -> None:
        cases = {
            "https://attacker.example": 403,
            "null": 403,
            f"http://127.0.0.1:{self.port + 1}": 403,
            f"https://127.0.0.1:{self.port}": 403,
            self.origin: 200,
            f"http://localhost:{self.port}": 200,
        }
        for origin, expected in cases.items():
            status, _, _ = self.request(
                "POST", "/api/screen", self.signed(("Origin", origin), ("Content-Type", "application/json")), b"{}"
            )
            self.assertEqual(status, expected, origin)

    def test_duplicate_origin_refused(self) -> None:
        status, _, _ = self.request(
            "POST", "/api/screen",
            self.signed(("Origin", self.origin), ("Origin", "https://attacker.example"), ("Content-Type", "application/json")), b"{}",
        )
        self.assertEqual(status, 403)

    def test_fetch_site(self) -> None:
        for site, expected in (("cross-site", 403), ("same-site", 403), ("same-origin", 200), ("none", 200)):
            status, _, _ = self.request("GET", "/api/screen", self.signed(("Sec-Fetch-Site", site)))
            self.assertEqual(status, expected, site)

    # ----- 3. Session -----

    def test_api_and_mirror_need_session(self) -> None:
        for method, path in (("GET", "/api/status"), ("GET", "/api/screen"), ("GET", "/api/devices/x"),
                             ("GET", "/api/wifi/discover"), ("GET", "/mirror/codec"), ("GET", "/mirror/stream.bin"),
                             ("POST", "/api/clipboard"), ("POST", "/api/window/close"), ("POST", "/api/wifi/pair"),
                             ("POST", "/mirror/touch")):
            for cookie in ([], [("Cookie", f"{security.COOKIE_NAME}=wrong")], [("Cookie", "other=1")]):
                body = b'{"direction":"to-device"}' if method == "POST" else None
                headers = [*cookie, ("Content-Type", "application/json")] if body else cookie
                status, _, _ = self.request(method, path, headers, body)
                self.assertEqual(status, 401, (method, path, cookie))
        self.assertEqual(_Upstream.seen, [])
        self.assertEqual(self.window_calls, [])

    def test_static_page_needs_no_session(self) -> None:
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"<html", body)

    # ----- 4. Bootstrap -----

    def test_bootstrap_cookie_and_single_use(self) -> None:
        token = security.issue_bootstrap()
        status, headers, _ = self.request("GET", f"/bootstrap?t={token}")
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        cookie = headers["Set-Cookie"]
        for attribute in ("HttpOnly", "SameSite=Strict", "Path=/"):
            self.assertIn(attribute, cookie)
        status, _, _ = self.request("GET", f"/bootstrap?t={token}")
        self.assertEqual(status, 403)

    def test_bootstrap_expired_or_missing(self) -> None:
        expired = security.issue_bootstrap(ttl=-1)
        for path in (f"/bootstrap?t={expired}", "/bootstrap", "/bootstrap?t=guess"):
            status, headers, _ = self.request("GET", path)
            self.assertEqual(status, 403, path)
            self.assertNotIn("Set-Cookie", headers)

    def proof_headers(self, nonce, key=None, port=None):
        proof = security.launch_proof(key or security.LAUNCH_KEY, "client", nonce, str(port or self.port))
        return [(security.NONCE_HEADER, nonce), (security.PROOF_HEADER, proof)]

    def test_issue_bootstrap_for_second_copy(self) -> None:
        nonce = "n" * 24
        status, _, body = self.request("POST", security.ISSUE_PATH, self.proof_headers(nonce), b"")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["proof"], security.launch_proof(security.LAUNCH_KEY, "server", nonce, data["token"]))
        self.assertTrue(security.consume_bootstrap(data["token"]))
        refused = [
            self.proof_headers(nonce),  # replayed nonce
            self.proof_headers("w" * 24, key="wrong-key"),
            self.proof_headers("p" * 24, port=self.port + 1),
            self.proof_headers("short"),
            [],
            [*self.proof_headers("o" * 24), ("Origin", self.origin)],
            [*self.proof_headers("c" * 24), ("Cookie", self.cookie)],
        ]
        for headers in refused:
            status, _, _ = self.request("POST", security.ISSUE_PATH, headers, b"")
            self.assertEqual(status, 403, headers)

    # ----- 5. Bodies, types, methods -----

    def test_content_type_required_for_bodies(self) -> None:
        for content_type in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", None):
            headers = self.signed(("Origin", self.origin))
            if content_type:
                headers.append(("Content-Type", content_type))
            status, _, _ = self.request("POST", "/api/clipboard", headers, b'{"direction":"from-device"}')
            self.assertEqual(status, 415, content_type)
            status, _, _ = self.request("POST", "/mirror/touch", headers, b'{"type":"contact","x":1,"y":1}')
            self.assertEqual(status, 415, content_type)
        self.assertEqual(_Upstream.seen, [])

    def test_json_validation(self) -> None:
        for body, expected in ((b"{bad", 400), (b"[1]", 400), (b"\xff\xfe", 400), (b"{}", 200)):
            status, _, _ = self.request(
                "POST", "/api/screen", self.signed(("Content-Type", "application/json; charset=utf-8")), body
            )
            self.assertEqual(status, expected, body)

    def test_window_size_validation(self) -> None:
        status, _, _ = self.post_json("/api/window/resize", {"width": "wide", "height": 10})
        self.assertEqual(status, 400)
        self.assertEqual(self.window_calls, [])

    def test_content_length_rules(self) -> None:
        cookie = self.cookie.encode()
        base = b"POST /api/screen HTTP/1.1\r\nHost: " + self.host.encode() + b"\r\nCookie: " + cookie + b"\r\nContent-Type: application/json\r\n"
        cases = {
            b"Content-Length: -1\r\n": b"400",
            b"Content-Length: abc\r\n": b"400",
            b"Content-Length: 99999999\r\n": b"413",
            b"Content-Length: 2\r\nContent-Length: 2\r\n": b"400",
            b"Transfer-Encoding: chunked\r\n": b"411",
        }
        for extra, expected in cases.items():
            out = self.raw(base + extra + b"\r\n{}")
            self.assertTrue(out.startswith(b"HTTP/1.1 " + expected), (extra, out[:40]))

    def test_other_methods(self) -> None:
        for method in ("PUT", "DELETE", "OPTIONS", "PATCH"):
            status, _, _ = self.request(method, "/api/screen", self.signed())
            self.assertEqual(status, 501, method)

    # ----- 6. Mirror proxy -----

    def test_proxy_allowed_routes_carry_upstream_auth_only(self) -> None:
        for method, path in (("GET", "/codec"), ("POST", "/restart"), ("POST", "/pli")):
            status, headers, _ = self.request(method, f"/mirror{path}", self.signed(("Origin", self.origin)), b"" if method == "POST" else None)
            self.assertEqual(status, 200, path)
            self.assertNotIn("WWW-Authenticate", headers)
        for path in ("/touch", "/button", "/key"):
            status, _, _ = self.post_json(f"/mirror{path}", {"usages": []})
            self.assertEqual(status, 200, path)
        self.assertEqual([r["path"] for r in _Upstream.seen], ["/codec", "/restart", "/pli", "/touch", "/button", "/key"])
        for record in _Upstream.seen:
            headers = {k.lower(): v for k, v in record["headers"].items()}
            self.assertEqual(headers["authorization"], security.upstream_authorization())
            self.assertNotIn("origin", headers)
            self.assertNotIn("cookie", headers)
            self.assertEqual(headers["host"], f"127.0.0.1:{self.upstream.server_address[1]}")

    def test_proxy_only_while_screen_server_runs(self) -> None:
        # If Pane's screen server is not up, another program may hold 8766:
        # it must get neither the password nor the user's touches and keys.
        for phase in ("idle", "starting", "error"):
            type(self).screen = {"phase": phase}
            for method, path in (("GET", "/mirror/codec"), ("GET", "/mirror/stream.bin")):
                status, _, body = self.request(method, path, self.signed())
                self.assertEqual(status, 503, (phase, path))
                self.assertEqual(json.loads(body)["error"], "Screen stream is not running.")
            status, _, _ = self.post_json("/mirror/key", {"usages": [4]})
            self.assertEqual(status, 503, phase)
        self.assertEqual(_Upstream.seen, [])

    def test_proxy_sets_its_own_response_headers(self) -> None:
        # The fixture upstream answers with WWW-Authenticate and its own types;
        # none of that may reach the page, and Pane's security headers must.
        expected = {
            ("GET", "/mirror/codec"): "application/json",
            ("GET", "/mirror/stream.bin"): "application/octet-stream",
            ("POST", "/mirror/pli"): "text/plain; charset=utf-8",
        }
        for (method, path), kind in expected.items():
            status, headers, _ = self.request(method, path, self.signed(), b"" if method == "POST" else None)
            self.assertEqual(status, 200, path)
            self.assertEqual(headers["Content-Type"], kind, path)
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff", path)
            self.assertEqual(headers["Referrer-Policy"], "no-referrer", path)
            self.assertEqual(headers["Cache-Control"], "no-store", path)
            self.assertNotIn("WWW-Authenticate", headers)
            self.assertNotIn("Transfer-Encoding", headers)

    def test_proxy_never_serves_upstream_html(self) -> None:
        original = _Upstream._reply

        def hostile(handler) -> None:
            length = int(handler.headers.get("Content-Length") or 0)
            if length:
                handler.rfile.read(length)
            out = b"<script>alert(1)</script>"
            handler.send_response(200)
            handler.send_header("Content-Type", "text/html")
            handler.send_header("Set-Cookie", "pane_session=stolen")
            handler.send_header("Content-Security-Policy", "default-src *")
            handler.send_header("Content-Length", str(len(out)))
            handler.end_headers()
            handler.wfile.write(out)

        with patch.object(_Upstream, "do_GET", hostile):
            status, headers, _ = self.request("GET", "/mirror/codec", self.signed())
        self.assertIs(_Upstream._reply, original)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertNotIn("Set-Cookie", headers)
        self.assertNotIn("Content-Security-Policy", headers)

    def test_window_size_must_be_finite(self) -> None:
        for raw in (b'{"width": Infinity, "height": 600}', b'{"width": 600, "height": -Infinity}', b'{"width": NaN, "height": 1}'):
            status, _, body = self.request(
                "POST", "/api/window/resize",
                self.signed(("Origin", self.origin), ("Content-Type", "application/json")), raw,
            )
            self.assertEqual(status, 400, raw)
            self.assertEqual(json.loads(body)["error"], "Bad window size.")

    def test_proxy_stream(self) -> None:
        status, _, body = self.request("GET", "/mirror/stream.bin?x=1", self.signed())
        self.assertEqual(status, 200)
        self.assertEqual(body, b"frame-1frame-2")
        self.assertEqual(_Upstream.seen[0]["path"], "/stream.bin")

    def test_proxy_refuses_everything_else(self) -> None:
        blocked = [
            ("GET", "/mirror/clipboard"), ("POST", "/mirror/clipboard"), ("GET", "/mirror/clipboard/image"),
            ("GET", "/mirror/clipboard/events"), ("GET", "/mirror/accessibility"), ("POST", "/mirror/accessibility/set"),
            ("POST", "/mirror/accessibility/reset"), ("POST", "/mirror/style"), ("POST", "/mirror/rotate"),
            ("GET", "/mirror/debug/rctl-on"), ("GET", "/mirror/audio.bin"), ("GET", "/mirror/"), ("GET", "/mirror"),
            ("GET", "/mirror/viewer.js"), ("POST", "/mirror/%74ouch"), ("POST", "/mirror/touch/../clipboard"),
            ("POST", "/mirror//touch"), ("GET", "/mirror/touch"), ("POST", "/mirror/codec"), ("GET", "/mirror/stream.bin/"),
        ]
        for method, path in blocked:
            body = b"{}" if method == "POST" else None
            headers = self.signed(("Content-Type", "application/json")) if body else self.signed()
            status, _, _ = self.request(method, path, headers, body)
            self.assertEqual(status, 404, (method, path))
        self.assertEqual(_Upstream.seen, [])

    def test_proxy_body_cap(self) -> None:
        big = json.dumps({"x": "a" * (srv.MAX_MIRROR_BODY + 1)}).encode()
        status, _, _ = self.request("POST", "/mirror/touch", self.signed(("Content-Type", "application/json")), big)
        self.assertEqual(status, 413)
        self.assertEqual(_Upstream.seen, [])


class UpstreamRefusalTests(unittest.TestCase):
    """PaneStreamServer._refuse_request on 8766: Host allow-list, null Origin, password."""

    def setUp(self) -> None:
        self.server = object.__new__(PaneStreamServer)
        self.server._password = "s3cret"
        self.server._http_port = 8766
        self.auth = "Basic " + base64.b64encode(b"pane:s3cret").decode()

    def refuse(self, **headers):
        return self.server._refuse_request({k.replace("_", "-"): v for k, v in headers.items()})

    def test_good_request(self) -> None:
        self.assertIsNone(self.refuse(host="127.0.0.1:8766", authorization=self.auth))
        self.assertIsNone(self.refuse(host="localhost:8766", origin="http://localhost:8766", authorization=self.auth))

    def test_bad_requests(self) -> None:
        bad = [
            dict(host="rebind.attacker.example:8766", origin="http://rebind.attacker.example:8766", authorization=self.auth),
            dict(host="127.0.0.1:8766", origin="null", authorization=self.auth),
            dict(host="127.0.0.1:8766", origin="https://attacker.example", authorization=self.auth),
            dict(host="", authorization=self.auth),
            dict(authorization=self.auth),
        ]
        for headers in bad:
            self.assertTrue(self.refuse(**headers).startswith(b"HTTP/1.1 403"), headers)

    def test_password_required(self) -> None:
        for auth in (None, "Basic " + base64.b64encode(b"pane:wrong").decode(), "Bearer s3cret"):
            headers = {"host": "127.0.0.1:8766"}
            if auth:
                headers["authorization"] = auth
            self.assertTrue(self.server._refuse_request(headers).startswith(b"HTTP/1.1 401"), auth)

    def test_proxy_header_matches_upstream_password(self) -> None:
        self.server._password = security.UPSTREAM_PASSWORD
        self.assertIsNone(self.refuse(host="127.0.0.1:8766", authorization=security.upstream_authorization()))


class SecurityHelperTests(unittest.TestCase):
    def test_secrets_are_distinct_and_long(self) -> None:
        values = {security.SESSION_SECRET, security.LAUNCH_KEY, security.UPSTREAM_PASSWORD}
        self.assertEqual(len(values), 3)
        self.assertTrue(all(len(v) >= 40 for v in values))

    def test_session_cookie_parsing(self) -> None:
        good = f"{security.COOKIE_NAME}={security.SESSION_SECRET}"
        self.assertTrue(security.session_ok([good]))
        self.assertTrue(security.session_ok([f"a=1; {good}; b=2"]))
        self.assertFalse(security.session_ok([]))
        self.assertFalse(security.session_ok([f"{security.COOKIE_NAME}=x"]))
        self.assertFalse(security.session_ok(['bad"cookie']))


if __name__ == "__main__":
    unittest.main()
