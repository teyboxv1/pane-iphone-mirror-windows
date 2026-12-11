"""Mirror the source archives used by the pinned PyAV Windows FFmpeg build."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import pathlib
import subprocess

# By full path, so a curl.exe in the current folder is never run instead.
CURL = pathlib.Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "curl.exe"


def fetch(package: dict, out: pathlib.Path) -> None:
    target = out / package["filename"]
    if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != package["sha256"]:
        print(f"Downloading {package['name']} from {package['url']}", flush=True)
        subprocess.run(
            [str(CURL), "--fail", "--location", "--silent", "--show-error", "--ssl-no-revoke", "--connect-timeout", "30", "--max-time", "300", "--retry", "2", "--output", str(target), package["url"]],
            check=True,
        )
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != package["sha256"]:
        raise RuntimeError(f"Source hash mismatch for {package['name']}: {actual}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = pathlib.Path(args.out) / "pyav-ffmpeg"
    out.mkdir(parents=True, exist_ok=True)
    packaging = pathlib.Path(__file__).parent.parent / "packaging"
    manifest = json.loads((packaging / "pyav-ffmpeg-sources.json").read_text())
    if f"av=={manifest['pyav']}" not in (packaging / "requirements-release.txt").read_text().splitlines():
        raise RuntimeError("PyAV source manifest does not match the release lock")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [pool.submit(fetch, package, out) for package in manifest["packages"]]
        errors = [str(error) for result in results if (error := result.exception())]
    if errors:
        raise RuntimeError("Source download failed:\n" + "\n".join(errors))
    (out / "SOURCE-MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
