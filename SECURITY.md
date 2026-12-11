# Security policy

## Supported versions

Only the [latest release](https://github.com/teyboxv1/pane-iphone-mirror-windows/releases/latest)
gets security fixes.

## Reporting a vulnerability

Please **do not** open a public issue.

Report it privately through GitHub:
[Report a vulnerability](https://github.com/teyboxv1/pane-iphone-mirror-windows/security/advisories/new).

Include the Pane version, the Windows version, the steps to reproduce and what an
attacker gains. The maintainer aims to reply within 7 days. Once a fix is released, the advisory
is published, with credit if you want it.

## What is in scope

- Pane's local server (it should accept connections only from `127.0.0.1`).
- Anything that lets another program or web page drive the paired iPhone through Pane.
- Handling of pairing records and the Wi-Fi tunnel.
- The release build: a `Pane.exe` that does not match its tagged source, or a tampered
  download.

Bugs in pymobiledevice3, PyAV or other dependencies should go to those projects. Tell
Pane as well if Pane needs to change a pin.

## Checking a download

Each release lists the SHA-256 of `Pane.exe` in `SHA256SUMS.txt`. Compare it with:

```powershell
Get-FileHash .\Pane.exe -Algorithm SHA256
```

Releases from 1.4.1 on are built by GitHub Actions from the tagged commit
([release.yml](.github/workflows/release.yml)), which records a signed build-provenance
attestation for every release file. With the [GitHub CLI](https://cli.github.com/):

```powershell
gh attestation verify .\Pane.exe --repo teyboxv1/pane-iphone-mirror-windows
```

It succeeds only if the file is byte-for-byte what that workflow built, and names the
tag and commit it was built from. Releases before 1.4.1 were built by hand and have no
attestation.

`Pane.exe` is not code-signed yet, so Windows SmartScreen may warn.
