# SPDX-License-Identifier: GPL-3.0-only
# Prepares the GPL compliance files for one Pane.exe release. Run from a clean checkout
# of the release tag, in the environment that builds Pane.exe. See COMPLIANCE.md.
#
#   powershell -ExecutionPolicy Bypass -File packaging\release_compliance.ps1 -Version 1.4.0
#
# Writes dist\release-<version>\ with Pane.exe, the source zips, licences, SBOM and
# SHA256SUMS.txt. It uploads nothing; the gh command to upload is printed at the end.
param(
  [Parameter(Mandatory = $true)][string]$Version,
  [switch]$SkipBuild
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$tag = "v$Version"
$out = "$root\dist\release-$Version"

function Invoke-Checked([string]$what, [scriptblock]$block) {
  & $block
  if ($LASTEXITCODE -ne 0) { throw "$what failed" }
}

# 1. The tree must be exactly the tag, or the source zip would not match the exe.
if (git status --porcelain) { throw "Working tree is not clean. Commit or stash first." }
$head = git rev-parse HEAD
$tagged = git rev-parse "$tag^{commit}" 2>$null
if ($LASTEXITCODE -ne 0 -or $head -ne $tagged) { throw "HEAD is not at tag $tag. Check out the tag first." }
$fileVersion = Select-String -Path "$root\packaging\version.txt" -Pattern 'StringStruct\("FileVersion", "([^"]+)"\)'
if ($fileVersion.Matches[0].Groups[1].Value -ne $Version) { throw "packaging\version.txt does not say $Version" }

# 2. The environment must match the lock, and every licence must pass.
Invoke-Checked "Lock check" { python tools\license_check.py verify-lock }
Invoke-Checked "Licence check" { python tools\license_check.py check }

if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Force $out | Out-Null

# 3. Build.
if (-not $SkipBuild) {
  Invoke-Checked "Build" { powershell -ExecutionPolicy Bypass -File "$root\packaging\build.ps1" }
}
Copy-Item "$root\dist\Pane.exe" "$out\Pane.exe"

# 4. Pane's own corresponding source: the tagged tree, plus the lock and build scripts it contains.
Invoke-Checked "git archive" { git archive --format=zip --prefix="pane-$Version/" -o "$out\Pane-$Version-source.zip" $tag }

# 5. Source for the copyleft third-party packages bundled in the exe.
$tps = "$root\build\third-party-source"
if (Test-Path $tps) { Remove-Item -Recurse -Force $tps }
Invoke-Checked "Third-party source download" { python tools\license_check.py sources --out $tps }
Invoke-Checked "PyAV FFmpeg source download" { python tools\pyav_ffmpeg_sources.py --out $tps }
Compress-Archive -Path "$tps\*" -DestinationPath "$out\Pane-$Version-third-party-source.zip"

# 6. Licence texts, SBOM.
Invoke-Checked "Notices" { python tools\license_check.py notices --out "$root\build\release-notices" }
Compress-Archive -Path "$root\build\release-notices\*" -DestinationPath "$out\Pane-$Version-licenses.zip" -Force
Invoke-Checked "SBOM" { python tools\license_check.py sbom --out "$out\Pane-$Version.cdx.json" --version $Version }

# 7. Checksums.
Get-ChildItem $out -File | Where-Object Name -ne "SHA256SUMS.txt" | Sort-Object Name | ForEach-Object {
  "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content -Encoding ascii "$out\SHA256SUMS.txt"

Write-Host ""
Write-Host "Release files are in $out"
Write-Host "Read $tps\SOURCE-MANIFEST.txt and resolve any source marked NO SDIST before uploading."
Write-Host "Then upload with:"
Write-Host "  gh release upload $tag `"$out\*`""
