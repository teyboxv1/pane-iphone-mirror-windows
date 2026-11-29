# SPDX-License-Identifier: GPL-3.0-only
# Builds dist\Pane.exe from the repository root.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Third-party licence texts to bundle; see COMPLIANCE.md.
if (Test-Path "$root\build\notices") { Remove-Item -Recurse -Force "$root\build\notices" }
python "$root\tools\license_check.py" notices --out "$root\build\notices"
if ($LASTEXITCODE -ne 0) { throw "Collecting licence notices failed" }

python -m PyInstaller --noconfirm --clean `
  --distpath "$root\dist" `
  --workpath "$root\build" `
  "$root\packaging\pane.spec"

Write-Host "Built $root\dist\Pane.exe"
