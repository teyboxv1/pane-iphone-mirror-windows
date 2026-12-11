# Licence compliance

How Pane stays free software, what each release must ship, and what you may do with
Pane. Background and findings: [docs/compliance/AUDIT-2026-11-29.md](docs/compliance/AUDIT-2026-11-29.md).

This is project policy, not legal advice.

## Licence in one paragraph

Pane's own code is licensed under the **GNU General Public License, version 3 only**
(`GPL-3.0-only`, text in [LICENSE](LICENSE)). Releases 1.0.0 to 1.0.2 were shipped as
GPL-3.0-or-later and stay that way. `Pane.exe` also contains third-party software under
GPL-3.0-or-later, GPL-2.0-or-later, LGPL, MPL-2.0 and permissive licences, listed in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). Since the combined program includes
GPL v3 code, anyone who distributes `Pane.exe` or a modified version must do so under
GPL v3, with source.

## Corresponding source

GPLv3 section 6 requires that whoever conveys `Pane.exe` also offers its Corresponding
Source. For each release, the Pane project puts the following **on the same GitHub
release page as `Pane.exe`** (section 6(d): "equivalent access ... from the same place"):

| Release file | Contents |
| --- | --- |
| `Pane-<v>-source.zip` | `git archive` of the release tag: all of Pane's code, the PyInstaller spec, build scripts and `packaging/requirements-release.txt`, which records the exact dependency versions. |
| `Pane-<v>-third-party-source.zip` | Source distributions of every GPL, LGPL and MPL Python package in the exe, plus `SOURCE-MANIFEST.txt`. For 1.4.0, the pinned PyAV FFmpeg and codec sources and build scripts are included in `pyav-ffmpeg/`. |
| `Pane-<v>-licenses.zip` | Licence and copyright files of every bundled package, Pane's LICENSE, COPYRIGHT.md and THIRD_PARTY_LICENSES.md. The same files are inside the exe in `licenses\`. |
| `Pane-<v>.cdx.json` | CycloneDX 1.5 SBOM of the bundled packages. |
| `SHA256SUMS.txt` | SHA-256 of every file above. |

The project keeps these files on the release page for as long as it offers that
`Pane.exe` there, as section 6(d) requires.

**FFmpeg and its codec libraries.** The PyAV wheel bundles FFmpeg built with libx264 and
libx265 (GPL-2.0-or-later). For 1.4.0, `packaging/pyav-ffmpeg-sources.json` records
the archives and hashes from PyAV 19.0.2's FFmpeg build configuration. The release
script mirrors these archives and the matching `pyav-ffmpeg` build scripts into the
third-party source zip. For later releases, update that manifest against the PyAV tag
and inspect the bundled DLLs before publishing. Mirror the source tarballs; upstream
links can disappear and the obligation is Pane's.

**Releases 1.0.0 to 1.0.2** were published without these files. To fix this, check out
each tag, rebuild the environment as closely as possible, and attach the source and
licence zips to those releases. Where the exact dependency versions can't be recovered,
say so in the release notes and attach the source for the versions in
`packaging/requirements-release.txt`. **[Maintainer decision]**

## Pinned dependencies

- `requirements.txt` keeps version ranges for people running from source.
- `packaging/requirements-release.txt` pins every package that goes into `Pane.exe`,
  plus the build tools. Release builds use it.
- To change a dependency (PR 11, for example, raises pymobiledevice3 to `>=11.57,<12`):

  ```powershell
  python -m pip install -r requirements.txt pyinstaller pillow
  python tools/license_check.py freeze --out packaging/requirements-release.txt
  python tools/license_check.py check
  ```

  Commit both files together and update the table in THIRD_PARTY_LICENSES.md from the
  `check` output. The CI check fails with "regenerate packaging/requirements-release.txt"
  if `requirements.txt` asks for a version the lock doesn't have.
- PR 11's `handset/stream.py` subclasses pymobiledevice3 internals. An upper bound
  (`<12`) is sensible for that reason. Internals can change in a minor release, so pin
  exactly in the lock and test before every bump.

## Automated check

`.github/workflows/license-check.yml` runs on every pull request and every push to
`main`, on Windows:

1. Every commit in a pull request must have a `Signed-off-by` line (DCO).
2. It installs the lock with `--no-deps` and runs `python tools/license_check.py check`,
   which fails if:
   - `LICENSE` is not the verbatim GPLv3 text,
   - a source file declares an SPDX licence other than `GPL-3.0-only`, or the UI claims
     MIT,
   - a runtime dependency has an unknown licence or one known to be incompatible or
     non-free (GPL-2.0-only, SSPL, BUSL, "non-commercial", proprietary, and so on),
   - `requirements.txt` no longer matches the lock.

A new dependency with missing metadata fails as `REVIEW`. Read its licence file and
add it to `REVIEWED` in `tools/license_check.py` with the real licence.

## Release checklist

Copy this into the release issue or pull request.

```
Release vX.Y.Z

Before tagging
[ ] CHANGELOG.md has the release entry
[ ] packaging/version.txt FileVersion/ProductVersion = X.Y.Z
[ ] packaging/requirements-release.txt regenerated if any dependency changed
[ ] THIRD_PARTY_LICENSES.md table matches `python tools/license_check.py check`
[ ] license-check workflow is green on main
[ ] Every merged PR since the last release has DCO sign-offs
[ ] New contributors added to COPYRIGHT.md
[ ] handset/bin/shairport.exe: absent, OR its exact source is added to the third-party source zip

Build (GitHub Actions, .github/workflows/release.yml)
[ ] Tag the merged commit on main and push the tag: git tag -s vX.Y.Z; git push origin vX.Y.Z
[ ] The release workflow is green: tests, lock, licences, build, provenance
[ ] Read SOURCE-MANIFEST.txt in the workflow's release-X.Y.Z artifact; add any "NO SDIST"
    source to the draft's third-party source zip (and update SHA256SUMS.txt if you do)
[ ] Verify the pinned PyAV FFmpeg source manifest matches the bundled DLLs

Publish
[ ] Review the draft release the workflow created; edit the notes from CHANGELOG.md
[ ] gh attestation verify Pane.exe --repo teyboxv1/pane-iphone-mirror-windows
[ ] Publish the draft
[ ] Download Pane.exe from the release page and compare its SHA-256 with SHA256SUMS.txt
```

The workflow refuses a tag that is not `vX.Y.Z`, is not on `main`, or does not match
`packaging/version.txt`. It waits for approval in the `release` environment.
Its build job has read-only repository access; only the `draft` job, which runs no
project code, can create the release, and it creates a draft, never a published release.

To build locally instead (for testing, or if Actions is unavailable), check out the tag
and run `powershell -ExecutionPolicy Bypass -File packaging\release_compliance.ps1 -Version X.Y.Z`
after `python -m pip install --no-deps -r packaging/requirements-release.txt`. A local
build has no provenance attestation; say so in the release notes.

## Repository settings (maintainer action)

These can only be set in GitHub; nothing in this repository changes them.

- **Branch protection for `main`**: require a pull request, require the `license-check`
  status check, block force-pushes and deletion. Keep "Allow administrators to bypass"
  on if you push release commits directly, or turn it off and use pull requests too.
- **DCO enforcement**: the workflow's sign-off step is enough. Alternatively install the
  [DCO GitHub App](https://github.com/apps/dco). Don't run both.
- **Private vulnerability reporting**: enable it (Settings → Code security) so the link
  in SECURITY.md works.
- **Release environment**: the release workflow's `build` job uses the `release`
  environment, which GitHub creates on its first run. Add yourself as a required
  reviewer there (Settings → Environments → release) so nothing is built, signed or
  drafted without your approval, and limit it to `v*` tags.
- **Tag protection**: add a ruleset for `v*` tags that only maintainers can create,
  update or delete.
- **Code signing** (optional): to sign `Pane.exe` in the workflow, add the secrets
  `PANE_SIGN_PFX_BASE64` (the .pfx file, base64) and `PANE_SIGN_PFX_PASSWORD` to the
  `release` environment, not the repository, so only approved release runs see them.
- **Two-factor authentication** for everyone with write access.

## Redistributing Pane and forking it

You may use, study, share, modify, fork and sell Pane. Under GPL v3, if you give
anyone a copy of `Pane.exe`, modified or not, you must:

1. **License it under GPL v3**, with the LICENSE text, and keep every copyright and
   licence notice, including the third-party ones in `licenses\`.
2. **Offer the complete corresponding source** for the exact build you ship: Pane's code
   with your changes, the build scripts, and the source of the GPL/LGPL/MPL components
   inside it. The easiest way is to put it next to your download.
3. **Mark your changes**, with a date (section 5(a)), for example in a CHANGELOG.
4. **Add no further restrictions**: no extra EULA terms, no ban on reverse engineering,
   no DRM that stops users exercising GPL rights (sections 3 and 10).
5. Follow [TRADEMARKS.md](TRADEMARKS.md): call a modified build something other than
   plain "Pane", or label it clearly as unofficial.

You do **not** need permission, and you may charge for copies. A fork that stays private
(no copies given to anyone) has no obligations. Running Pane yourself is never limited.

**What the GPL does not allow**: shipping Pane, or a program that includes Pane's code,
as closed source, under a licence that removes these freedoms, or without source.
Linking Pane's code into a larger program makes that program a GPL work too.

## Reporting a GPL violation

If you find someone distributing Pane, or code taken from it, without source, without
the licence, or under other terms:

1. **Collect facts**: where it is distributed (URLs, store listings), dates, a copy or
   hash of the binary, screenshots of the licence terms, and what shows that it
   contains Pane code (strings, file names, behaviour).
2. **Report it privately** to the maintainer through
   [the private reporting form](https://github.com/teyboxv1/pane-iphone-mirror-windows/security/advisories/new)
   (title it "GPL compliance") or, if that is unavailable, an issue that says only
   "possible GPL violation, please contact me" without naming anyone.
3. Please don't contact the distributor yourself in the project's name.

What the maintainer does, following the
[Principles of Community-Oriented GPL Enforcement](https://sfconservancy.org/copyleft-compliance/principles.html):

1. Confirms the facts and which copyright holders' code is involved. Only copyright
   holders can enforce, so contributors whose code is affected are told.
2. Contacts the distributor privately and asks for compliance, not money. Compliance
   means publishing the corresponding source and fixing the licence terms.
3. Gives reasonable time. Under GPLv3 section 8, a first-time violator who fixes the
   problem within 30 days of notice gets their licence back automatically.
4. Only if that fails, considers escalation: a DMCA notice to the host for copied
   code, help from the [Software Freedom Conservancy](https://sfconservancy.org/) or the
   [FSF](https://www.fsf.org/licensing/compliance), or a lawyer.
5. Keeps a private record of each case.

The goal is source in users' hands, not punishment.

## Open items for the maintainer

These need a decision or an action that this repository can't make on its own.

1. **GPL-3.0-only or GPL-3.0-or-later.** This change set uses `-only`, which is lawful
   for the maintainer's code. `-or-later` matches releases 1.0.0 to 1.0.2, every GPL
   dependency and Shairport4w, and needs no contributor follow-up. To switch, replace
   `GPL-3.0-only` in the SPDX headers, COPYRIGHT.md, CONTRIBUTING.md, this file,
   `packaging/version.txt` and `tools/license_check.py`.
2. **Contributor confirmation.** Ask `estelledc` (PR 10) to confirm in a comment that
   their change may be distributed under GPL-3.0-only, then add an SPDX header to
   `handset/wifi.py` and `tests/test_handset.py`. Ask `liuyyx` to sign off PR 11's
   commits before it is merged.
3. **Copyright holder name.** COPYRIGHT.md names the maintainer by GitHub handle. Use a
   legal name only if you want to, and confirm that the `ABDULRAHMAN ALI` web-UI commits
   are yours.
4. **Original authorship.** Confirm that no file was copied or ported from another
   project (for example `mux.py`, `keys.js`, the logo). If any was, its notice must be
   kept and listed.
5. **Wintun.** `wintun.dll` is non-free and has no source. Pane's code doesn't use it.
   Consider excluding `pytun_pmd3\wintun\bin` in `pane.spec`, after testing USB and
   Wi-Fi without it. Until then, it is shipped unmodified under its own licence, as
   pymobiledevice3 does. **[Legal uncertainty]**
6. **FFmpeg source.** Mirror the exact source for each release (see above). Check
   whether Pane needs PyAV at runtime; if not, excluding `av` would remove the FFmpeg,
   x264 and x265 obligations altogether. That is a packaging change to test first.
7. **Past releases.** Attach source and licence zips to 1.0.0, 1.0.1 and 1.0.2.
8. **Code of Conduct contact.** Fill in the contact method in CODE_OF_CONDUCT.md.
9. **Repository settings.** Branch protection, private vulnerability reporting and 2FA,
   as listed above.
10. **Shairport4w.** Its licence (GPL-3.0-or-later per NOTICE.txt) was not checked
    against upstream. Check it before shipping the binary in a release.
11. **AI-assisted code.** Many commits are co-authored by an AI tool. That doesn't stop
    GPL distribution, but those parts may carry weaker copyright, which matters only
    for enforcement.
