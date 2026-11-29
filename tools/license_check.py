# SPDX-License-Identifier: GPL-3.0-only
"""Licence check, SBOM and notice collection for Pane's Python dependencies.

Walks the installed dependency tree of requirements.txt (Requires-Dist with markers
evaluated for this machine), so run it in the environment that builds Pane.exe.

    python tools/license_check.py check
    python tools/license_check.py freeze --out packaging/requirements-release.txt
    python tools/license_check.py sbom --out dist/Pane.cdx.json --version 1.0.2
    python tools/license_check.py notices --out dist/licenses
    python tools/license_check.py verify-lock
    python tools/license_check.py sources --out dist/third-party-source

Standard library only, plus `packaging`, which pymobiledevice3 already installs.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.metadata as md
import json
import platform
import re
import shutil
import sys
import uuid
from pathlib import Path

from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
GPL3_SHA256 = "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"
BUILD_TOOLS = ["pyinstaller", "pillow"]
# pyimg4 requires these compiled packages; on Windows Pane replaces them with
# handset/_shims and installs them with --no-deps tolerance, so absence is expected.
SHIMMED = {"pylzss", "lzfse"}

# Reviewed by hand where the metadata is missing or contradicts the licence file.
# Re-check an entry whenever that package's version changes.
REVIEWED = {
    "asgimiddlewarestaticfile": "MIT",
    "asgiwebdav": "MIT",
    "arrow": "Apache-2.0",
    "colorama": "BSD-3-Clause",
    "developer-disk-image": "GPL-3.0-or-later",
    "ipsw-parser": "GPL-3.0-or-later",
    "itsdangerous": "BSD-3-Clause",
    "markdown-it-py": "MIT",
    "mdurl": "MIT",
    "opack2": "GPL-3.0-or-later",
    "prompt-toolkit": "BSD-3-Clause",
    "pycrashreport": "GPL-3.0-or-later",
    "pycryptodome": "BSD-2-Clause AND LicenseRef-Public-Domain",
    "pygnuutils": "GPL-3.0-or-later",
    "pyimg4": "MIT",
    "pyiosbackup": "GPL-3.0-or-later",
    "pykdebugparser": "MIT",
    "pyreadline3": "BSD-3-Clause",
    "python-dateutil": "Apache-2.0 AND BSD-3-Clause",
    "pytun-pmd3": "MIT AND LicenseRef-Wintun-Prebuilt-Binaries",
    "pyusb": "BSD-3-Clause",
    "pywin32": "PSF-2.0",
    "qh3": "BSD-3-Clause",
    "remotezip2": "GPL-3.0-or-later OR MIT",
    "wcwidth": "MIT",
}

# Non-pip pieces that end up inside Pane.exe. Versions that cannot be read here are blank.
EXTRA_COMPONENTS = [
    ("CPython", platform.python_version(), "PSF-2.0", "Interpreter and stdlib bundled by PyInstaller."),
    ("PyInstaller bootloader", None, "GPL-2.0-or-later WITH Bootloader-exception", "Executable stub; see the pyinstaller entry."),
    ("FFmpeg (PyAV wheel)", None, "GPL-2.0-or-later", "av.libs DLLs, built with libx264 and libx265 (GPL-2.0-or-later)."),
    ("Wintun", None, "LicenseRef-Wintun-Prebuilt-Binaries", "wintun.dll via pytun_pmd3. Non-free; see COMPLIANCE.md."),
]

# Licence families that may ship inside a GPL-3.0 executable.
ALLOWED = re.compile(
    r"GPL-3\.0|GPLv3|GPL-2\.0-or-later|LGPL|MIT|BSD|Apache|ISC|PSF|Python Software Foundation|"
    r"MPL-2\.0|Mozilla Public License 2\.0|0BSD|Zlib|Unlicense|Public[- ]Domain|CC0|"
    r"LicenseRef-Wintun",
    re.I,
)
# Anything here fails the check even if an allowed family also matches.
DENIED = re.compile(
    r"non[- ]?commercial|proprietary|SSPL|BUSL|Business Source|Commons Clause|Elastic License|"
    r"GPL-2\.0-only|GPLv2 only|\bCC-BY-NC|EPL-1\.0|CDDL|JSON License",
    re.I,
)


def _requirements(path: Path) -> list[Requirement]:
    reqs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            reqs.append(Requirement(line))
    return reqs


def _wanted(req: Requirement, extras: set[str]) -> bool:
    if req.marker is None:
        return True
    return any(req.marker.evaluate({"extra": e}) for e in (extras or {""}))


def closure(roots: list[Requirement]) -> dict[str, md.Distribution]:
    """Installed distributions reachable from roots, keyed by canonical name."""
    found: dict[str, md.Distribution] = {}
    stack = [(r, set(r.extras)) for r in roots if _wanted(r, set())]
    while stack:
        req, extras = stack.pop()
        name = canonicalize_name(req.name)
        if name in found:
            continue
        try:
            dist = md.distribution(req.name)
        except md.PackageNotFoundError:
            if name in SHIMMED:
                continue
            sys.exit(f"error: {req.name} is required but not installed; pip install -r requirements.txt first")
        if not req.specifier.contains(dist.version, prereleases=True):
            sys.exit(
                f"error: {dist.metadata['Name']} {dist.version} is installed but {req} is required; "
                "regenerate packaging/requirements-release.txt (see COMPLIANCE.md)"
            )
        found[name] = dist
        for raw in dist.requires or []:
            child = Requirement(raw)
            if _wanted(child, extras):
                stack.append((child, set(child.extras)))
    return found


def license_of(dist: md.Distribution) -> tuple[str, str]:
    """(licence expression, where it came from)."""
    name = canonicalize_name(dist.metadata["Name"])
    if name in REVIEWED:
        return REVIEWED[name], "reviewed"
    meta = dist.metadata
    if meta.get("License-Expression"):
        return meta["License-Expression"], "License-Expression"
    lic = (meta.get("License") or "").strip()
    if lic and "\n" not in lic and len(lic) < 120:
        return lic, "License"
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if classifiers:
        return " AND ".join(classifiers), "Classifier"
    return "UNKNOWN", "none"


def verdict(expr: str) -> str:
    if DENIED.search(expr):
        return "DENIED"
    if ALLOWED.search(expr):
        return "ok"
    return "REVIEW"


def runtime_dists() -> dict[str, md.Distribution]:
    return closure(_requirements(ROOT / "requirements.txt"))


def cmd_check(_: argparse.Namespace) -> int:
    failures = 0
    digest = hashlib.sha256((ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != GPL3_SHA256:
        print("FAIL LICENSE is not the verbatim GPLv3 text")
        failures += 1
    for path in sorted((ROOT / "handset").rglob("*")) + sorted((ROOT / "tools").rglob("*.py")):
        if path.suffix not in {".py", ".js", ".css", ".html"} or not path.is_file():
            continue
        head = path.read_text(encoding="utf-8", errors="replace")[:400]
        m = re.search(r"SPDX-License-Identifier:\s*([^\s*>-]+(?:-[\w.]+)*)", head)
        if m and m.group(1) != "GPL-3.0-only":
            print(f"FAIL {path.relative_to(ROOT)} declares {m.group(1)}")
            failures += 1
        if re.search(r"Pane\s*·\s*MIT\b", path.read_text(encoding="utf-8", errors="replace")):
            print(f"FAIL {path.relative_to(ROOT)} claims Pane is MIT")
            failures += 1
    dists = runtime_dists()
    width = max(len(d.metadata["Name"]) for d in dists.values())
    for name in sorted(dists):
        dist = dists[name]
        expr, source = license_of(dist)
        v = verdict(expr)
        if v != "ok":
            failures += 1
        print(f"{v:6} {dist.metadata['Name']:<{width}} {dist.version:<14} {expr}  [{source}]")
    print(f"\n{len(dists)} runtime packages, {failures} problem(s).")
    if failures:
        print("Fix the dependency, or review its licence by hand and add it to REVIEWED in tools/license_check.py.")
    return 1 if failures else 0


def cmd_freeze(args: argparse.Namespace) -> int:
    runtime = runtime_dists()
    build = {k: v for k, v in closure([Requirement(t) for t in BUILD_TOOLS]).items() if k not in runtime}
    lines = [
        "# Exact versions for release builds of Pane.exe. Generated by:",
        "#   python tools/license_check.py freeze --out packaging/requirements-release.txt",
        f"# Python {platform.python_version()} on {platform.system()} {platform.machine()}.",
        "# Install with: pip install -r requirements.txt -r packaging/requirements-release.txt",
        "",
        "# Runtime (bundled into Pane.exe)",
    ]
    lines += [f"{d.metadata['Name']}=={d.version}" for _, d in sorted(runtime.items())]
    lines += ["", "# Build only"]
    lines += [f"{d.metadata['Name']}=={d.version}" for _, d in sorted(build.items())]
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(runtime)} runtime and {len(build)} build pins to {args.out}")
    return 0


def cmd_sbom(args: argparse.Namespace) -> int:
    def lic(expr: str) -> list[dict]:
        if re.fullmatch(r"[A-Za-z0-9.+\-]+", expr) and not expr.startswith("LicenseRef"):
            return [{"license": {"id": expr}}]
        if re.search(r" (AND|OR|WITH) ", expr):
            return [{"expression": expr}]
        return [{"license": {"name": expr}}]

    components = []
    for name, dist in sorted(runtime_dists().items()):
        expr, _ = license_of(dist)
        components.append({
            "type": "library",
            "bom-ref": f"pkg:pypi/{name}@{dist.version}",
            "name": dist.metadata["Name"],
            "version": dist.version,
            "purl": f"pkg:pypi/{name}@{dist.version}",
            "licenses": lic(expr),
        })
    for title, version, expr, note in EXTRA_COMPONENTS:
        item = {"type": "library", "name": title, "licenses": lic(expr), "description": note}
        if version:
            item["version"] = version
        components.append(item)
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
            "tools": [{"name": "tools/license_check.py"}],
            "component": {
                "type": "application",
                "name": "Pane",
                "version": args.version,
                "licenses": [{"license": {"id": "GPL-3.0-only"}}],
                "externalReferences": [{"type": "vcs", "url": "https://github.com/teyboxv1/pane-iphone-mirror-windows"}],
            },
        },
        "components": components,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote CycloneDX SBOM with {len(components)} components to {args.out}")
    return 0


def cmd_notices(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    missing = []
    for name, dist in sorted(runtime_dists().items()):
        files = []
        for f in dist.files or []:
            posix = str(f).replace("\\", "/")
            named = re.match(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", f.name, re.I)
            in_dir = ".dist-info/licenses/" in posix and "__pycache__" not in posix
            if (named or in_dir) and f.suffix not in {".py", ".pyc"}:
                src = Path(dist.locate_file(f))
                if src.is_file():
                    files.append(src)
        if not files:
            missing.append(dist.metadata["Name"])
            continue
        target = out / f"{dist.metadata['Name']}-{dist.version}"
        target.mkdir(exist_ok=True)
        for src in files:
            shutil.copyfile(src, target / src.name)
    # Licence texts that live inside a package rather than in its metadata.
    for package, inner, title in (("pytun-pmd3", "pytun_pmd3/wintun/LICENSE.txt", "Wintun-LICENSE.txt"),):
        try:
            src = Path(md.distribution(package).locate_file(inner))
        except md.PackageNotFoundError:
            continue
        if src.is_file():
            shutil.copyfile(src, out / title)
    for extra in ("LICENSE", "COPYRIGHT.md", "THIRD_PARTY_LICENSES.md", "handset/bin/NOTICE.txt"):
        src = ROOT / extra
        if src.is_file():
            shutil.copyfile(src, out / ("Pane-" + src.name if extra == "LICENSE" else src.name))
    print(f"Collected licence files into {out}")
    if missing:
        print("No licence file shipped in metadata (cover these in THIRD_PARTY_LICENSES.md): " + ", ".join(missing))
    return 0


def _lock(path: Path) -> list[tuple[str, str]]:
    pins = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            pins.append((name.strip(), version.strip()))
    return pins


def cmd_verify_lock(args: argparse.Namespace) -> int:
    bad = []
    for name, version in _lock(Path(args.lock)):
        try:
            have = md.version(name)
        except md.PackageNotFoundError:
            have = "missing"
        if have != version:
            bad.append(f"{name}: lock {version}, installed {have}")
    for line in bad:
        print("MISMATCH " + line)
    print("Installed packages match the lock." if not bad else f"{len(bad)} mismatch(es).")
    return 1 if bad else 0


def cmd_sources(args: argparse.Namespace) -> int:
    """Download source distributions for every copyleft runtime package."""
    import subprocess

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = ["# Corresponding source for copyleft Python packages in Pane.exe", ""]
    failed = 0
    for name, dist in sorted(runtime_dists().items()):
        expr, _ = license_of(dist)
        if not re.search(r"GPL|MPL", expr):
            continue
        pin = f"{dist.metadata['Name']}=={dist.version}"
        result = subprocess.run(
            [sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--no-binary", ":all:", "-d", str(out), pin],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            manifest.append(f"{pin}  ({expr})  sdist included")
        else:
            failed += 1
            urls = dist.metadata.get_all("Project-URL") or [dist.metadata.get("Home-page") or "no URL in metadata"]
            manifest.append(f"{pin}  ({expr})  NO SDIST ON PyPI - add the tagged upstream source by hand: {'; '.join(urls)}")
    manifest += [
        "",
        "# Native components that must be added by hand (see COMPLIANCE.md)",
        "FFmpeg, libx264, libx265 and the other av.libs DLLs from the PyAV wheel: source for the exact build",
        "  PyAV uses (scripts/ffmpeg-*.json in the PyAV repository at the av tag in the lock).",
    ]
    (out / "SOURCE-MANIFEST.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    print(f"Wrote {out / 'SOURCE-MANIFEST.txt'}; {failed} package(s) need source added by hand.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(func=cmd_check)
    p = sub.add_parser("freeze")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_freeze)
    p = sub.add_parser("sbom")
    p.add_argument("--out", required=True)
    p.add_argument("--version", required=True)
    p.set_defaults(func=cmd_sbom)
    p = sub.add_parser("notices")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_notices)
    p = sub.add_parser("verify-lock")
    p.add_argument("--lock", default=str(ROOT / "packaging" / "requirements-release.txt"))
    p.set_defaults(func=cmd_verify_lock)
    p = sub.add_parser("sources")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_sources)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
