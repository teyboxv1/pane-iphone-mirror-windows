"""P2 tests: AirPlay opt-in and process ownership, window identity, logging (stdlib only)."""

from __future__ import annotations

import hashlib
import http.client
import json
import logging
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from handset import airplay, app, logs, security, window
from handset import server as srv


class RedactionTests(unittest.TestCase):
    def test_bodies_are_redacted(self) -> None:
        cases = {
            "queued HID dispatch failed: /key body=b'{\"usages\": [4, 5]}'": "queued HID dispatch failed: /key body=<redacted>",
            "enqueue /touch body=b'{\"x\":1}' conn=keep-alive": "enqueue /touch body=<redacted> conn=keep-alive",
            "clipboard POST: bad body b'{\"text\": \"it\\'s secret\"}' (err)": "clipboard POST: bad body <redacted> (err)",
            'style POST: bad body "dark" (x)': "style POST: bad body <redacted> (x)",
            "nothing to hide here": "nothing to hide here",
            "somebody=1": "somebody=1",
        }
        for message, expected in cases.items():
            self.assertEqual(logs.redact(message), expected, message)

    def test_filter_rewrites_formatted_records(self) -> None:
        record = logging.LogRecord(
            "pymobiledevice3.remote.core_device.screen_stream", logging.ERROR, __file__, 1,
            "queued HID dispatch failed: %s body=%r", ("/key", b'{"usages":[30,31]}'), None,
        )
        self.assertTrue(logs.RedactBodies().filter(record))
        self.assertEqual(record.getMessage(), "queued HID dispatch failed: /key body=<redacted>")
        self.assertNotIn("30", record.getMessage())

    def test_log_rotates_and_redacts_on_disk(self) -> None:
        root = logging.getLogger()
        saved = (root.handlers[:], root.level)
        with tempfile.TemporaryDirectory() as tmp, patch.object(logs, "MAX_BYTES", 2000):
            handler = logs.setup(Path(tmp))
            try:
                log = logging.getLogger("pymobiledevice3.test")
                log.error("queued HID dispatch failed: %s body=%r", "/key", b"secret-keys")
                # About 4.5 KB: past one 2 KB file, well inside 5 files, so nothing is lost yet.
                for _ in range(30):
                    log.info("x" * 100)
                handler.flush()
                files = sorted(p.name for p in Path(tmp).glob("pane.log*"))
                self.assertIn("pane.log.1", files)
                self.assertLessEqual(len(files), logs.BACKUPS + 1)
                text = "".join(p.read_text(encoding="utf-8") for p in Path(tmp).glob("pane.log*"))
                self.assertNotIn("secret-keys", text)
                self.assertIn("body=<redacted>", text)
            finally:
                handler.close()
                root.handlers[:] = saved[0]
                root.setLevel(saved[1])

    def test_console_writer_logs_lines_without_looping(self) -> None:
        log = logging.getLogger("pane.test.writer")
        with patch.object(log, "log") as record:
            writer = logs._LogWriter(log, logging.ERROR)
            writer.write("Traceback line 1\nline 2")
            writer.flush()
        self.assertEqual([c.args[1] for c in record.call_args_list], ["Traceback line 1", "line 2"])
        writer = logs._LogWriter(log, logging.ERROR)
        with patch.object(log, "log", side_effect=lambda *a: writer.write("again\n")) as record:
            writer.write("once\n")
        self.assertEqual(record.call_count, 1)


class AirPlaySettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.tmp.cleanup()

    def test_off_until_enabled_and_remembered(self) -> None:
        self.assertFalse(airplay.airplay_enabled())
        settings = Path(self.tmp.name) / "Pane" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"other": 1}), encoding="utf-8")
        with (
            patch.object(airplay, "airplay_available", return_value=True),
            patch.object(airplay, "start_airplay_receiver") as start,
            patch.object(airplay, "airplay_status", return_value={"enabled": True}),
        ):
            airplay.enable_airplay()
        start.assert_called_once()
        self.assertTrue(airplay.airplay_enabled())
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"other": 1, "airplay": True})

    def test_not_enabled_without_binary(self) -> None:
        with patch.object(airplay, "airplay_available", return_value=False), patch.object(airplay, "start_airplay_receiver") as start:
            airplay.enable_airplay()
        start.assert_not_called()
        self.assertFalse(airplay.airplay_enabled())

    def test_corrupt_settings_mean_off(self) -> None:
        settings = Path(self.tmp.name) / "Pane" / "settings.json"
        settings.parent.mkdir(parents=True)
        for text in ("{not json", "[1]", '{"airplay": "yes"}'):
            settings.write_text(text, encoding="utf-8")
            self.assertFalse(airplay.airplay_enabled(), text)


class AirPlayProcessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.exe = Path(self.tmp.name) / "shairport.exe"
        self.exe.write_bytes(b"MZ-test")
        self.digest = hashlib.sha256(b"MZ-test").hexdigest()
        airplay._STOP.clear()
        self.patches = [
            patch.object(airplay, "_find_shairport_bin", return_value=self.exe),
            patch.object(airplay, "configure_registry"),
            patch.object(airplay, "_hide_later"),
            patch.object(airplay, "_PROCESS", None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self) -> None:
        for p in self.patches:
            p.stop()
        airplay._STOP.clear()
        self.tmp.cleanup()

    def test_unknown_hash_is_refused(self) -> None:
        with (
            patch.object(airplay, "SHAIRPORT_SHA256", frozenset({"0" * 64})),
            patch.object(airplay, "_foreign_pid", return_value=None),
            patch.object(airplay.subprocess, "Popen", side_effect=AssertionError("launched")),
        ):
            self.assertFalse(airplay._launch())

    def test_known_hash_starts(self) -> None:
        with (
            patch.object(airplay, "SHAIRPORT_SHA256", frozenset({self.digest})),
            patch.object(airplay, "_foreign_pid", return_value=None),
            patch.object(airplay.subprocess, "Popen", return_value=SimpleNamespace(pid=1234, poll=lambda: None)) as popen,
        ):
            self.assertTrue(airplay._launch())
        self.assertEqual(popen.call_args.args[0], [str(self.exe)])

    def test_foreign_receiver_is_left_alone(self) -> None:
        with (
            patch.object(airplay, "_foreign_pid", return_value=999),
            patch.object(airplay.subprocess, "Popen", side_effect=AssertionError("launched")),
        ):
            self.assertTrue(airplay._launch())
        self.assertIsNone(airplay._running_pid())

    def test_stop_only_touches_its_own_process(self) -> None:
        import psutil

        own = MagicMock()
        own.poll.return_value = None
        with (
            patch.object(airplay, "_PROCESS", own),
            patch.object(psutil, "process_iter", side_effect=AssertionError("scanned other processes")),
        ):
            airplay.stop_airplay_receiver()
        own.terminate.assert_called_once()


class WindowIdentityTests(unittest.TestCase):
    def tearDown(self) -> None:
        window._profile_dir = None
        window._pid_cache.update(at=0.0, pids=frozenset())

    def test_no_profile_means_no_window(self) -> None:
        window._profile_dir = None
        window._pid_cache.update(at=0.0, pids=frozenset())
        self.assertIsNone(window.find_pane_hwnd())
        self.assertFalse(window.window_action("minimize"))

    def test_only_browsers_running_pane_profile_match(self) -> None:
        import psutil

        profile = r"C:\Users\x\AppData\Local\Pane\window"
        window.set_profile_dir(profile)
        procs = [
            SimpleNamespace(pid=1, info={"name": "chrome.exe", "cmdline": ["chrome.exe", f"--user-data-dir={profile}", "--app=x"]}),
            SimpleNamespace(pid=2, info={"name": "msedge.exe", "cmdline": ["msedge.exe", f"--user-data-dir={profile.upper()}"]}),
            SimpleNamespace(pid=3, info={"name": "chrome.exe", "cmdline": ["chrome.exe"]}),
            SimpleNamespace(pid=4, info={"name": "evil.exe", "cmdline": ["evil.exe", f"--user-data-dir={profile}"]}),
            SimpleNamespace(pid=5, info={"name": "chrome.exe", "cmdline": ["chrome.exe", f"--user-data-dir={profile}-other"]}),
            SimpleNamespace(pid=6, info={"name": "chrome.exe", "cmdline": None}),
        ]
        with patch.object(psutil, "process_iter", return_value=procs):
            self.assertEqual(window._scan_profile_pids(), frozenset({1, 2}))

    def test_title_alone_is_not_enough(self) -> None:
        # A visible "Pane" window owned by a process outside Pane's profile is ignored.
        with patch.object(window, "_window_pid", return_value=4242):
            self.assertIsNone(window._find_hwnd(frozenset({1})))


class ServerP2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            cls.dead_port = probe.getsockname()[1]
        cls.patches = [
            patch.object(srv, "STREAM_PORT", cls.dead_port),
            patch.object(srv, "enable_airplay", return_value={"available": True, "enabled": True}),
        ]
        for p in cls.patches:
            p.start()
        cls.server = srv.SingleServer(("127.0.0.1", 0), srv.Handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        conn = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=5)
        conn.request("GET", f"/bootstrap?t={security.issue_bootstrap()}", headers={"Host": f"127.0.0.1:{cls.port}"})
        cls.cookie = conn.getresponse().getheader("Set-Cookie").split(";", 1)[0]
        conn.close()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        for p in cls.patches:
            p.stop()

    def request(self, method, path, cookie=True, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": f"127.0.0.1:{self.port}"}
        if cookie:
            headers["Cookie"] = self.cookie
        if body is not None:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        result = response.status, json.loads(response.read() or b"{}")
        conn.close()
        return result

    def test_airplay_enable_needs_session(self) -> None:
        self.assertEqual(self.request("POST", "/api/airplay/enable", cookie=False, body=b"{}")[0], 401)
        status, body = self.request("POST", "/api/airplay/enable", body=b"{}")
        self.assertEqual((status, body["enabled"]), (200, True))

    def test_stream_errors_are_generic(self) -> None:
        for method, path, body in (("GET", "/mirror/codec", None), ("GET", "/mirror/stream.bin", None), ("POST", "/mirror/pli", b"")):
            status, payload = self.request(method, path, body=body)
            self.assertEqual(status, 503, path)
            self.assertEqual(payload["error"], "Screen stream is not running.", path)


class LaunchTests(unittest.TestCase):
    def test_airplay_not_started_unless_enabled(self) -> None:
        for enabled in (False, True):
            with (
                patch.object(app, "_setup_logging"),
                patch.object(app, "set_profile_dir"),
                patch.object(app, "_already_running", return_value=False),
                patch.object(app, "SingleServer"),
                patch.object(app.threading, "Thread"),
                patch.object(app, "_write_launch_key"),
                patch.object(app, "_remove_launch_key"),
                patch.object(app, "_local_window_url", return_value="http://x"),
                patch.object(app, "_open_window", return_value=MagicMock()),
                patch.object(app, "airplay_enabled", return_value=enabled),
                patch.object(app, "start_airplay_receiver") as start,
                patch.object(app, "stop_airplay_receiver"),
                patch.object(app.os, "_exit"),
            ):
                app.main()
            self.assertEqual(start.called, enabled)


class ScreenRestartTests(unittest.TestCase):
    def test_restart_sends_password_only_to_a_running_screen_server(self) -> None:
        from handset import screen

        for phase, expected_posts in (("idle", []), ("error", []), ("starting", []), ("running", ["/restart", "/pli"])):
            posts = []

            class Conn:
                def __init__(self, *args, **kwargs) -> None:
                    pass

                def request(self, method, path, body=None, headers=None) -> None:
                    posts.append(path)

                def getresponse(self):
                    return SimpleNamespace(read=lambda: b"ok")

                def close(self) -> None:
                    pass

            state = dict(screen._STATE, phase=phase, udid="u")
            with (
                patch.dict(screen._STATE, state),
                patch("http.client.HTTPConnection", Conn),
                patch.object(screen, "start_screen", return_value={}),
                patch.object(screen, "_set", return_value={}),
            ):
                screen.restart_screen("u")
            self.assertEqual(posts, expected_posts, phase)


if __name__ == "__main__":
    unittest.main()
