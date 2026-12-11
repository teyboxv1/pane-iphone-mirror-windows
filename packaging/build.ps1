# SPDX-License-Identifier: GPL-3.0-only
# Builds dist\Pane.exe from the repository root.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Refuse to build from packages that differ from the release lock.
python "$root\tools\license_check.py" verify-lock
if ($LASTEXITCODE -ne 0) { throw "Installed packages do not match packaging\requirements-release.txt" }

# Third-party licence texts to bundle; see COMPLIANCE.md.
if (Test-Path "$root\build\notices") { Remove-Item -Recurse -Force "$root\build\notices" }
python "$root\tools\license_check.py" notices --out "$root\build\notices"
if ($LASTEXITCODE -ne 0) { throw "Collecting licence notices failed" }

python -m PyInstaller --noconfirm --clean `
  --distpath "$root\dist" `
  --workpath "$root\build" `
  "$root\packaging\pane.spec"

Write-Host "Built $root\dist\Pane.exe"

# A purchased code-signing certificate. A self-signed certificate does not clear SmartScreen.
# Set PANE_SIGN_THUMBPRINT to the certificate thumbprint in the current user's store.
$thumb = $env:PANE_SIGN_THUMBPRINT
if ($thumb) {
  $signtool = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName
  if (-not $signtool) { throw "signtool.exe was not found. Install the Windows SDK." }
  & $signtool sign /sha1 $thumb /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 "$root\dist\Pane.exe"
  if ($LASTEXITCODE -ne 0) { throw "Signing Pane.exe failed" }
  Write-Host "Signed $root\dist\Pane.exe"
} else {
  Write-Host "Pane.exe is unsigned. Set PANE_SIGN_THUMBPRINT to sign it."
}
