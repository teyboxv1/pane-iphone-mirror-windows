# Third-party licences

Pane's own code is GPL-3.0-only (see [COPYRIGHT.md](COPYRIGHT.md)). `Pane.exe` also
contains the third-party software below. Each component keeps its own copyright and
licence; Pane does not relicense any of it.

The **full licence texts and copyright notices** for every bundled Python package are
shipped:

- inside `Pane.exe`, in its `licenses` folder, and
- as `Pane-<version>-licenses.zip` on each GitHub release,

both produced by `python tools/license_check.py notices --out dist/licenses`.

The **corresponding source** for the GPL and LGPL parts is published with each release;
see [COMPLIANCE.md](COMPLIANCE.md#corresponding-source).

## Components that need special attention

| Component | Licence | Notes |
| --- | --- | --- |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) and its GPL helpers (developer_disk_image, ipsw-parser, opack2, pycrashreport, pygnuutils, pyiosbackup, pmd-pytcp, pmd-net-addr, pmd-net-proto) | GPL-3.0-or-later | The core device layer. It is why Pane as a whole must stay under GPL v3. |
| FFmpeg libraries in PyAV's wheel (`av.libs`: avcodec, avformat, avfilter, avdevice, avutil, swscale, swresample) with libx264, libx265, libvpx, libdav1d, libopus, SVT-AV1, libwebp, libvmaf, libvpl, libiconv, zlib | FFmpeg: GPL-2.0-or-later as built (it links x264 and x265, which are GPL-2.0-or-later); the other libraries are BSD-style, ISC, LGPL or zlib | Used under GPL v3, which GPL-2.0-or-later allows. Source: see COMPLIANCE.md. |
| [Wintun](https://www.wintun.net/) `wintun.dll`, shipped inside pytun-pmd3 | WireGuard LLC Prebuilt Binaries License (not open source) | Redistributed unmodified, alongside software that uses it only through its published API, as that licence allows. Pane's own code does not call it. Full text: `Wintun-LICENSE.txt` in the licences bundle. See the open item in COMPLIANCE.md. |
| PyInstaller bootloader | GPL-2.0-or-later with the PyInstaller bootloader exception | The exception lets the stub be combined with any program. |
| CPython 3.14 runtime and stdlib | PSF-2.0 | Includes OpenSSL 3 (Apache-2.0), libffi (MIT), SQLite (public domain), Expat (MIT), zlib, bzip2, xz/liblzma and mpdecimal, under their own licences. |
| GCC runtime DLLs from the FFmpeg build (libgcc_s_seh, libstdc++, libwinpthread) | GPL-3.0 with the GCC Runtime Library Exception; libwinpthread is MIT/BSD-style | The exception removes any copyleft obligation from linking. |
| Microsoft Visual C++ runtime (`VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`) | Microsoft redistributable | Treated as a System Library under GPLv3 section 1. |
| Shairport4w (`handset/bin/shairport.exe`, optional, **not** in the 1.0.x releases) | GPL-3.0-or-later per [handset/bin/NOTICE.txt](handset/bin/NOTICE.txt) | If a release ever includes it, its source must be offered as well. |
| bpylist2, enum-compat | MIT (from package metadata; the wheels ship no licence file) | Authors per metadata: Jenia Varavva (bpylist2), Jakub Stasiak (enum-compat). Full MIT text: https://opensource.org/license/mit |
| developer_disk_image | GPL-3.0-or-later (classifier; the wheel ships no licence file) | |

## Python packages in the 1.0.2 build environment

Versions match [packaging/requirements-release.txt](packaging/requirements-release.txt).
This list is the full dependency tree of `requirements.txt`. PyInstaller leaves a few of
these out of the exe (for example IPython and its helpers are excluded in `pane.spec`),
so it is a superset of what ships.

| Package | Version | Licence |
| --- | --- | --- |
| aiofiles | 25.1.0 | Apache-2.0 |
| annotated-doc | 0.0.5 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.15.1 | MIT |
| arrow | 1.4.0 | Apache-2.0 |
| ASGIMiddlewareStaticFile | 0.7.0 | MIT |
| asgiref | 3.12.1 | BSD-3-Clause |
| ASGIWebDAV | 2.0.2 | MIT |
| asn1 | 3.3.0 | MIT |
| asttokens | 3.0.2 | Apache 2.0 |
| av | 19.0.1 | BSD-3-Clause |
| bpylist2 | 4.1.1 | MIT |
| certifi | 2026.7.22 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| chardet | 7.6.0 | 0BSD |
| charset-normalizer | 3.5.2 | MIT |
| click | 8.5.0 | BSD-3-Clause |
| colorama | 0.4.6 | BSD-3-Clause |
| coloredlogs | 15.0.1 | MIT |
| construct | 2.10.70 | MIT |
| construct-typing | 0.8.1 | MIT |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause |
| daemonize | 2.5.0 | MIT |
| dataclass-wizard | 1.0.0 | Apache Software License |
| defusedxml | 0.7.1 | PSFL |
| developer_disk_image | 0.3.0 | GPL-3.0-or-later |
| enum-compat | 0.0.3 | MIT |
| executing | 2.3.0 | MIT |
| fastapi | 0.143.0 | MIT |
| h11 | 0.16.0 | MIT |
| humanfriendly | 10.0 | MIT |
| hyperframe | 6.1.0 | MIT License |
| idna | 3.20 | BSD-3-Clause |
| ifaddr | 0.2.0 | MIT |
| ipsw-parser | 1.8.2 | GPL-3.0-or-later |
| ipython | 9.17.1 | BSD-3-Clause |
| ipython_pygments_lexers | 1.1.1 | BSD License |
| jedi | 0.20.0 | MIT |
| markdown-it-py | 4.2.0 | MIT |
| matplotlib-inline | 0.2.2 | BSD-3-Clause |
| mdurl | 0.1.2 | MIT |
| opack2 | 0.0.1 | GPL-3.0-or-later |
| opentelemetry-api | 1.45.1 | Apache-2.0 |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause |
| parso | 0.8.7 | MIT |
| pillow | 12.3.0 | MIT-CMU |
| pmd-net-addr | 0.0.3 | GPL-3.0-or-later |
| pmd-net-proto | 0.0.3 | GPL-3.0-or-later |
| pmd-pytcp | 0.3.7 | GPL-3.0-or-later |
| prompt_toolkit | 3.0.53 | BSD-3-Clause |
| psutil | 7.2.2 | BSD-3-Clause |
| pure_eval | 0.2.4 | MIT |
| pycparser | 3.11 | BSD-3-Clause |
| pycrashreport | 2.0.0 | GPL-3.0-or-later |
| pycryptodome | 3.24.1 | BSD-2-Clause AND LicenseRef-Public-Domain |
| pydantic | 2.14.1 | MIT |
| pydantic_core | 2.50.1 | MIT |
| Pygments | 2.21.0 | BSD-2-Clause |
| pygnuutils | 0.1.1 | GPL-3.0-or-later |
| pyimg4 | 0.8.8 | MIT |
| pyiosbackup | 0.2.4 | GPL-3.0-or-later |
| pykdebugparser | 1.2.8 | MIT |
| pymobiledevice3 | 11.28.2 | GPL-3.0-or-later |
| pyreadline3 | 3.5.6 | BSD-3-Clause |
| python-dateutil | 2.9.0.post0 | Apache-2.0 AND BSD-3-Clause |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| python-pcapng | 2.1.1 | Apache-2.0 |
| pytun-pmd3 | 3.0.3 | MIT AND LicenseRef-Wintun-Prebuilt-Binaries |
| pyusb | 1.3.1 | BSD-3-Clause |
| pywin32 | 312 | PSF-2.0 |
| qh3 | 1.9.4 | BSD-3-Clause |
| questionary | 2.1.1 | MIT |
| remotezip2 | 0.0.2 | GPL-3.0-or-later OR MIT |
| requests | 2.34.2 | Apache-2.0 |
| rich | 15.0.0 | MIT |
| shellingham | 1.5.4 | ISC License |
| six | 1.17.0 | MIT |
| srptools | 1.0.1 | BSD 3-Clause License |
| stack-data | 0.6.3 | MIT |
| starlette | 1.7.0 | BSD-3-Clause |
| termcolor | 3.3.0 | MIT |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| traitlets | 5.16.1 | BSD License |
| typer | 0.27.3 | MIT |
| typer-injector | 0.3.0 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.4 | MIT |
| tzdata | 2026.4 | Apache-2.0 |
| urllib3 | 2.8.0 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |
| wcwidth | 0.9.2 | MIT |
| wsproto | 1.3.2 | MIT |
| xmltodict | 1.0.4 | MIT |
| xonsh | 0.24.2 | BSD 2-Clause License |

Regenerate this table with `python tools/license_check.py check` whenever
`packaging/requirements-release.txt` changes.
