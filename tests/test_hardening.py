"""P1 hardening tests: limits, headers, second launch, executable lookup (stdlib only)."""

from __future__ import annotations

import asyncio
import http.client
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from handset import airplay, app, device, security
from handset import server as srv
from handset.stream import HID_QUEUE_LIMIT, _DroppingQueue


def _serve(server) -> None:
    threading.Thread(target=server.serve_forever, daemon=True).start()


def _signed_in_cookie(port: int) -> str:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", f"/bootstrap?t={security.issue_bootstrap()}", headers={"Host": f"127.0.0.1:{port}"})
    response = conn.getresponse()
    response.read()
    conn.close()
    return response.getheader("Set-Cookie").split(";", 1)[0]


def _get(port: int, path: str, cookie: str | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": f"127.0.0.1:{port}"}
    if cookie:
        headers["Cookie"] = cookie
    conn.request("GET", path, headers=headers)
    response = conn.getresponse()
    body = response.read()
    conn.close()
    return response.status, response, body


class ServerLimitsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = srv.SingleServer(("127.0.0.1", 0), srv.Handler)
        self.port = self.server.server_address[1]
        _serve(self.server)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_security_headers(self) -> None:
        status, response, _ = _get(self.port, "/")
        self.assertEqual(status, 200)
        csp = response.getheader("Content-Security-Policy")
        for directive in ("default-src 'self'", "frame-ancestors 'self'", "object-src 'none'", "base-uri 'none'"):
            self.assertIn(directive, csp)
        self.assertEqual(response.getheader("X-Frame-Options"), "SAMEORIGIN")
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.getheader("Referrer-Policy"), "no-referrer")
        status, response, _ = _get(self.port, "/app.js")
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertIsNone(response.getheader("Content-Security-Policy"))
        status, response, _ = _get(self.port, "/api/screen")
        self.assertEqual(status, 401)
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")

    def test_pages_have_no_inline_script_or_style(self) -> None:
        # The CSP allows only 'self' scripts and styles; inline ones would break the UI.
        for page in Path(srv.ROOT).glob("*.html"):
            text = page.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"<script(?![^>]*\bsrc=)", page.name)
            self.assertNotIn("<style", text, page.name)
            self.assertNotIn("style=", text, page.name)
            self.assertNotRegex(text, r"\son[a-z]+=", page.name)

    def test_idle_connection_is_closed(self) -> None:
        with patch.object(srv.Handler, "timeout", 0.5):
            with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
                time.sleep(1.2)
                self.assertEqual(sock.recv(1), b"")

    def test_exclusive_bind(self) -> None:
        if not hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.skipTest("Windows only")
        with socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            with self.assertRaises(OSError):
                other.bind(("127.0.0.1", self.port))


class ConnectionCapTests(unittest.TestCase):
    def test_extra_connections_are_dropped_then_slots_return(self) -> None:
        with patch.object(srv, "MAX_CONNECTIONS", 2), patch.object(srv.Handler, "timeout", 5):
            server = srv.SingleServer(("127.0.0.1", 0), srv.Handler)
        port = server.server_address[1]
        _serve(server)
        try:
            held = [socket.create_connection(("127.0.0.1", port), timeout=5) for _ in range(2)]
            time.sleep(0.3)
            with socket.create_connection(("127.0.0.1", port), timeout=5) as extra:
                try:
                    self.assertEqual(extra.recv(1), b"")
                except ConnectionResetError:
                    pass
            for sock in held:
                sock.close()
            time.sleep(0.5)
            status, _, _ = _get(port, "/")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()


class WifiDiscoverTests(unittest.TestCase):
    def setUp(self) -> None:
        srv._DISCOVER_CACHE.update(at=0.0, result=None)
        self.calls = 0

    async def _slow_probe(self):
        self.calls += 1
        await asyncio.sleep(0.5)
        return {"localAddresses": [], "multicastBlocked": False, "remotepairingAdvertisements": 0}

    def test_one_probe_at_a_time_then_cached(self) -> None:
        with patch.object(srv, "wifi_discovery_snapshot", self._slow_probe):
            results: list = []
            first = threading.Thread(target=lambda: results.append(srv._wifi_discover()))
            first.start()
            time.sleep(0.1)
            self.assertEqual(srv._wifi_discover()[0], 429)
            first.join()
            self.assertEqual(results[0][0], 200)
            self.assertEqual(srv._wifi_discover()[0], 200)
        self.assertEqual(self.calls, 1)


class DeviceTests(unittest.TestCase):
    def test_sc_runs_by_full_path(self) -> None:
        self.assertTrue(device.SC_EXE.is_absolute())
        self.assertEqual(device.SC_EXE.parts[-2:], ("System32", "sc.exe"))
        with patch.object(device.subprocess, "run") as run:
            run.return_value.stdout = "        STATE              : 4  RUNNING\n"
            self.assertEqual(device._service_state("x"), "RUNNING")
        self.assertEqual(run.call_args.args[0][0], str(device.SC_EXE))

    def test_driver_status_is_cached(self) -> None:
        device._DRIVER_CACHE.update(at=0.0, value=None)
        with patch.object(device, "_read_driver_status", return_value={"ready": True}) as read:
            device.driver_status()
            device.driver_status()
        self.assertEqual(read.call_count, 1)
        device._DRIVER_CACHE.update(at=0.0, value=None)


class ShairportLookupTests(unittest.TestCase):
    def test_ignores_exe_folder_and_current_folder(self) -> None:
        with tempfile.TemporaryDirectory() as planted, tempfile.TemporaryDirectory() as empty:
            bin_dir = Path(planted) / "handset" / "bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "shairport.exe").write_bytes(b"MZ")
            cwd = os.getcwd()
            os.chdir(planted)
            try:
                with (
                    patch.object(airplay.sys, "executable", str(Path(planted) / "Pane.exe")),
                    patch.object(airplay, "__file__", str(Path(empty) / "handset" / "airplay.py")),
                    patch.dict(os.environ, {"LOCALAPPDATA": empty}),
                ):
                    self.assertIsNone(airplay._find_shairport_bin())
                    user_copy = Path(empty) / "Pane" / "bin" / "shairport.exe"
                    user_copy.parent.mkdir(parents=True)
                    user_copy.write_bytes(b"MZ")
                    self.assertEqual(airplay._find_shairport_bin(), user_copy)
            finally:
                os.chdir(cwd)


class HidQueueTests(unittest.TestCase):
    def test_queue_drops_when_full(self) -> None:
        queue = _DroppingQueue(maxsize=2)
        for item in range(5):
            queue.put_nowait(item)
        self.assertEqual(queue.qsize(), 2)
        self.assertEqual(queue.dropped, 3)
        self.assertEqual(queue.get_nowait(), 0)
        self.assertGreaterEqual(HID_QUEUE_LIMIT, 64)


class _Impostor(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def do_POST(self) -> None:
        type(self).seen.append(dict(self.headers))
        body = json.dumps({"token": "t" * 20, "proof": "0" * 64}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


class SecondLaunchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.key_file = Path(self.tmp.name) / "launch.key"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_gets_a_link_from_the_real_pane(self) -> None:
        server = srv.SingleServer(("127.0.0.1", 0), srv.Handler)
        port = server.server_address[1]
        _serve(server)
        try:
            self.key_file.write_text(f"{port} {security.LAUNCH_KEY}", encoding="ascii")
            with patch.object(app, "LAUNCH_KEY_FILE", self.key_file), patch.object(app, "PORT", port):
                url = app._remote_window_url()
            self.assertTrue(url.startswith(f"http://127.0.0.1:{port}/bootstrap?t="))
            self.assertTrue(security.consume_bootstrap(url.split("t=", 1)[1]))
            # A key file holding the wrong key gets nothing.
            self.key_file.write_text(f"{port} not-the-key", encoding="ascii")
            with patch.object(app, "LAUNCH_KEY_FILE", self.key_file), patch.object(app, "PORT", port):
                self.assertIsNone(app._remote_window_url())
        finally:
            server.shutdown()
            server.server_close()

    def test_refuses_an_impostor_and_never_sends_the_key(self) -> None:
        _Impostor.seen.clear()
        impostor = ThreadingHTTPServer(("127.0.0.1", 0), _Impostor)
        port = impostor.server_address[1]
        _serve(impostor)
        try:
            self.key_file.write_text(f"{port} {security.LAUNCH_KEY}", encoding="ascii")
            with patch.object(app, "LAUNCH_KEY_FILE", self.key_file), patch.object(app, "PORT", port):
                self.assertIsNone(app._remote_window_url())
            self.assertEqual(len(_Impostor.seen), 1)
            self.assertNotIn(security.LAUNCH_KEY, json.dumps(_Impostor.seen))
        finally:
            impostor.shutdown()
            impostor.server_close()

    def test_no_key_file_means_no_window(self) -> None:
        with patch.object(app, "LAUNCH_KEY_FILE", self.key_file):
            self.assertIsNone(app._remote_window_url())

    def test_busy_port_tells_the_user_instead_of_opening_a_window(self) -> None:
        with (
            patch.object(app, "_setup_logging"),
            patch.object(app, "_already_running", return_value=True),
            patch.object(app, "_remote_window_url", return_value=None),
            patch.object(app, "_open_window") as open_window,
            patch.object(app, "_tell_user") as tell,
        ):
            app.main()
        open_window.assert_not_called()
        tell.assert_called_once()


if __name__ == "__main__":
    unittest.main()
