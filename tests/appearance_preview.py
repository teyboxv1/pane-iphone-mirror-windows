"""Local visual fixture for reviewing Pane's frame styles without a device.

Usage: python tests/appearance_preview.py [--output artifacts/appearance-review]
It starts a short-lived loopback server and uses installed Chrome in headless mode.
No requests reach Pane's normal server or a connected phone.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import threading
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

MIRROR = """<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>
<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#091529;color:#fff;font:16px Segoe UI,Arial}
body{background:radial-gradient(circle at 20% 10%,#557cb5 0,transparent 38%),linear-gradient(145deg,#131d38,#0c4962 54%,#0e1a36)}
.clock{padding:13% 9% 4%;font-size:clamp(22px,8vw,70px);font-weight:200;letter-spacing:-.07em}
.date{margin-left:10%;font-size:12px;opacity:.75}.glass{position:absolute;left:9%;right:9%;bottom:13%;height:27%;border:1px solid #ffffff45;border-radius:18px;background:#ffffff18;backdrop-filter:blur(16px);padding:7%;box-sizing:border-box}
.glass b{display:block;font-size:13px;font-weight:600}.glass span{display:block;margin-top:11px;font-size:11px;opacity:.75}
.orb{position:absolute;right:-14%;top:24%;width:70%;aspect-ratio:1;border-radius:50%;background:radial-gradient(circle at 30% 32%,#9bcbea,#456e9c 48%,#1b345a 75%,transparent 76%);opacity:.65}
.cutout{display:none;position:absolute;z-index:2;top:1.5%;left:50%;width:30%;height:3.5%;transform:translateX(-50%);border-radius:100px;background:#030406}
body.modern .cutout,body.classic .cutout,body.compact .cutout{display:block}
body.classic .cutout{top:0;width:39%;height:5%;border-radius:0 0 16px 16px}
body.compact .cutout{top:0;width:24%;height:4%;border-radius:0 0 12px 12px}
body.landscape .cutout{top:50%;left:0;width:3.5%;height:30%;transform:translateY(-50%)}
body.landscape.classic .cutout{width:5%;height:39%;border-radius:0 16px 16px 0}
body.landscape.compact .cutout{width:4%;height:24%;border-radius:0 12px 12px 0}
body.landscape.right .cutout{left:auto;right:0;border-radius:16px 0 0 16px}
</style></head><body><div class='orb'></div><div class='clock'>9:41</div><div class='date'>FRIDAY · DECEMBER 12</div><div class='glass'><b>Pane preview</b><span>Live screen geometry fixture</span></div>
<div class='cutout'></div><script>const q=new URLSearchParams(top.location.search);const landscape=q.get('orient')==='landscape';
document.body.classList.add(q.get('frame')||'none');if(landscape)document.body.classList.add('landscape');if(q.get('side')==='right')document.body.classList.add('right');
const send=()=>parent.postMessage({source:'handset-mirror',landscape,width:landscape?2556:1179,height:landscape?1179:2556,side:q.get('side')==='right'?'right':'left'},location.origin);
send();setTimeout(send,200);setTimeout(send,600);setTimeout(send,1000);</script>
</body></html>"""


def server_for(root: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if path == "/api/status":
                body = json.dumps({
                    "devices": [{"udid": "fixture-device", "connection": "USB"}],
                    "screen": {"phase": "running", "transport": "usb", "iosMajor": 27},
                    "driver": {"ready": True, "service": "RUNNING", "paths": []},
                    "wifi": {"paired": []}, "library": {"ready": True}, "error": None,
                }).encode()
                kind = "application/json"
            elif path == "/api/devices/fixture-device":
                body = json.dumps({"udid": "fixture-device", "paired": True,
                    "info": {"DeviceName": "Preview iPhone", "ProductType": "iPhone18,3"}}).encode()
                kind = "application/json"
            elif path == "/mirror.html":
                body = MIRROR.encode()
                kind = "text/html"
            else:
                file = (root / path.lstrip("/")).resolve()
                if path == "/":
                    file = root / "index.html"
                if not file.is_relative_to(root.resolve()) or not file.is_file():
                    self.send_error(404)
                    return
                body = file.read_bytes()
                kind = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png"}.get(file.suffix, "application/octet-stream")
                if file.name == "index.html":
                    hook = """<script>setTimeout(()=>{const q=new URLSearchParams(location.search);const style=q.get('frame');
if(window.PaneAppearance && style){PaneAppearance.setPreference('style',style);PaneAppearance.setPreference('material',q.get('finish')||'graphite');PaneAppearance.setDisplay(q.get('orient')==='landscape'?2556:1179,q.get('orient')==='landscape'?1179:2556,q.get('side')==='right'?'right':'left')}
else if(q.get('orient')==='landscape')document.getElementById('phone-shell').classList.add('is-landscape');},80)</script>"""
                    hook = hook.replace("</script>", ";setTimeout(()=>{if(new URLSearchParams(location.search).has('settings'))document.querySelector('#pane-dock [data-action=display]')?.click()},450)</script>")
                    hook = hook.replace("</script>", ";setTimeout(()=>{if(new URLSearchParams(location.search).has('settings')){const p=document.querySelector('#pane-popover-display');p.style.animation='none'}},900)</script>")
                    body = body.replace(b"</body>", hook.encode() + b"</body>")
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def screenshot(server, label: str, query: str, width: int, height: int, output: Path, scale: float = 1):
    with tempfile.TemporaryDirectory(prefix="pane-preview-chrome-") as profile:
        cmd = [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", f"--user-data-dir={profile}", f"--window-size={width},{height}",
            f"--force-device-scale-factor={scale}", "--virtual-time-budget=2500",
            f"--screenshot={output / (label + '.png')}",
            f"http://127.0.0.1:{server.server_port}/?{query}"]
        result = subprocess.run(cmd, capture_output=True, timeout=45)
        if result.returncode or not (output / (label + ".png")).is_file():
            raise RuntimeError(f"Chrome preview {label} failed: exit {result.returncode}; {result.stderr[-500:]!r}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "appearance-review")
    parser.add_argument("--case", help="Capture one named case")
    args = parser.parse_args()
    if not CHROME.is_file():
        raise SystemExit("Chrome is not installed at the usual Windows path")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pane-preview-baseline-") as old:
        archive = Path(old) / "before.zip"
        subprocess.run(["git", "archive", "--format=zip", f"--output={archive}", "HEAD", "handset/web"], cwd=ROOT, check=True)
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(old)
        baseline = server_for(Path(old) / "handset" / "web")
        current = server_for(ROOT / "handset" / "web")
        try:
            cases = [("before-portrait", baseline, "", 920, 780),
                ("before-landscape", baseline, "orient=landscape", 920, 620),
                ("modern-portrait", current, "frame=modern", 920, 780),
                ("modern-landscape", current, "frame=modern&orient=landscape", 920, 620),
                ("modern-landscape-right", current, "frame=modern&orient=landscape&side=right", 920, 620),
                ("classic-portrait", current, "frame=classic", 920, 780),
                ("classic-landscape", current, "frame=classic&orient=landscape", 920, 620),
                ("minimal", current, "frame=minimal", 920, 780),
                ("tablet", current, "frame=tablet", 920, 780),
                ("home", current, "frame=home", 920, 780),
                ("screen-only", current, "frame=screen", 920, 780),
                ("small", current, "frame=modern", 500, 650),
                ("large", current, "frame=modern", 1280, 900),
                ("settings", current, "frame=modern&settings", 920, 780)]
            cases += [(f"finish-{finish}", current, f"frame=modern&finish={finish}", 920, 780)
                for finish in ("graphite", "black", "silver", "titanium", "blue")]
            if args.case:
                cases = [case for case in cases if case[0] == args.case]
                if not cases and not args.case.startswith("modern-scale-"):
                    raise ValueError(f"Unknown case: {args.case}")
            for label, server, query, width, height in cases:
                screenshot(server, label, query, width, height, out)
                print(out / (label + ".png"), flush=True)
            for scale in (1.25, 1.5, 2):
                label = f"modern-scale-{scale}"
                if args.case and label != args.case:
                    continue
                screenshot(current, label, "frame=modern", 920, 780, out, scale)
                print(out / (label + ".png"), flush=True)
        finally:
            current.shutdown()
            baseline.shutdown()


if __name__ == "__main__":
    main()
