[CmdletBinding()]
param([string]$Sigma='sigma', [switch]$Sign, [string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'sign.ps1')
if ($Sign) { $null = Get-CodeSignSettings }
$sigmaExe = (Get-Command $Sigma -ErrorAction Stop).Source
$output = if ($OutputRoot) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot) } else { Join-Path $root 'dist' }
$release = Join-Path $output 'release'
if (Test-Path -LiteralPath $release) {
    if (-not (Test-Path -LiteralPath $release -PathType Container) -or @(Get-ChildItem -LiteralPath $release -Force).Count -gt 0) {
        throw "Release output already exists and is not empty: $release. Specify a new -OutputRoot."
    }
}
New-Item -ItemType Directory -Force -Path (Join-Path $root 'build') | Out-Null
New-Item -ItemType Directory -Force -Path $release | Out-Null
$version = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid VERSION.' }
# Explicit inventory: no user BIOS, games, snapshots, tests or Sigma runtime.
foreach ($item in @('play.fs','run.ps1','VERSION','README.md','LICENSE','THIRD_PARTY_NOTICES.md','src','vendor','licenses','docs')) {
    Copy-Item -LiteralPath (Join-Path $root $item) -Destination $release -Recurse -Force
}
$firmwareSource = Join-Path $root 'firmware\cbios'
$firmwareOutput = Join-Path $release 'firmware\cbios'
New-Item -ItemType Directory -Force -Path $firmwareOutput | Out-Null
$firmwareManifest = Get-Content -LiteralPath (Join-Path $firmwareSource 'manifest.json') -Raw | ConvertFrom-Json
# Every ROM listed in the manifest (MSX1, MSX2, MSX2+, Sub and MSX-MUSIC) is verified and copied.
foreach ($name in $firmwareManifest.files.PSObject.Properties.Name) {
    $file = Join-Path $firmwareSource $name
    $expected = $firmwareManifest.files.$name
    if (-not $expected -or (Get-Item -LiteralPath $file).Length -ne $expected.size -or
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected.sha256) {
        throw "Bundled C-BIOS does not match its manifest: $name"
    }
    Copy-Item -LiteralPath $file -Destination $firmwareOutput -Force
}
Copy-Item -LiteralPath (Join-Path $firmwareSource 'manifest.json') -Destination $firmwareOutput -Force
Push-Location $release
try {
    $helpText = & $sigmaExe 'play.fs' '--help' 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $helpText -notmatch "Sigma MSX1 $([regex]::Escape($version))") { throw "Release --help failed: $helpText" }
    $helpText | Set-Content -LiteralPath (Join-Path $root 'build\release-help.txt') -Encoding utf8
    $files = Get-ChildItem -LiteralPath $release -Recurse -File |
        Where-Object { $_.Name -ne 'SHA256SUMS.txt' } | Sort-Object FullName
    $hashes = foreach ($file in $files) {
        '{0}  {1}' -f (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $file.FullName.Substring($release.Length+1).Replace('\','/')
    }
    $hashes | Set-Content -LiteralPath (Join-Path $release 'SHA256SUMS.txt') -Encoding utf8
} finally { Pop-Location }
# This distribution has no application EXE: the installed Sigma runs the Forth sources.
# The installer/uninstaller EXEs are signed by build-installer.ps1 -Sign.
Write-Output $release
