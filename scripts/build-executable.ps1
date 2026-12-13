[CmdletBinding()]
param([string]$Sigma='sigma', [string]$OutputRoot, [switch]$Sign)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'sign.ps1')
$signing = if ($Sign) { Get-CodeSignSettings } else { $null }
$sigmaExe = (Get-Command $Sigma -CommandType Application -ErrorAction Stop).Source
$sigmaDirectory = Split-Path -Parent $sigmaExe
$output = if ($OutputRoot) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot) } else { Join-Path $root 'dist' }
$destination = Join-Path $output 'standalone'
if (Test-Path -LiteralPath $destination) {
    if (-not (Test-Path -LiteralPath $destination -PathType Container) -or @(Get-ChildItem -LiteralPath $destination -Force).Count) {
        throw "Standalone output already exists and is not empty: $destination. Specify a new -OutputRoot."
    }
}
$sdl = Join-Path $sigmaDirectory 'SDL3.dll'
if (-not (Test-Path -LiteralPath $sdl -PathType Leaf)) { throw "SDL3.dll was not found beside Sigma: $sigmaDirectory" }
foreach ($pair in @(
    @('LICENSE','ForthSigma-runtime.txt'),
    @('THIRD_PARTY_NOTICES.md','ForthSigma-runtime-third-party-notices.md'),
    @('SDL3-LICENSE.txt','SDL3.txt')
)) {
    $original = Join-Path $sigmaDirectory $pair[0]
    $notice = Join-Path $root ('licenses/' + $pair[1])
    if ((Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $notice -Algorithm SHA256).Hash) {
        throw "Runtime license differs from the reviewed notice: $original. Review licenses before building."
    }
}
$manifest = Get-Content -LiteralPath (Join-Path $root 'firmware/cbios/manifest.json') -Raw | ConvertFrom-Json
$roms = @($manifest.files.PSObject.Properties)
foreach ($rom in $roms) {
    $file = Join-Path $root "firmware/cbios/$($rom.Name)"
    if ((Get-Item -LiteralPath $file).Length -ne $rom.Value.size -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $rom.Value.sha256) {
        throw "Bundled C-BIOS does not match its manifest: $($rom.Name)"
    }
}
$relativeBuild = 'build/savesys-' + [guid]::NewGuid().ToString('N')
$work = Join-Path $root $relativeBuild
New-Item -ItemType Directory -Force -Path $work | Out-Null
$forth = [System.Text.StringBuilder]::new()
[void]$forth.AppendLine(@'
INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS
: EMBED-ROM { a n target size | file count code -- }
 a n R/O BIN OPEN-FILE THROW TO file
 target size file READ-FILE TO code TO count
 file CLOSE-FILE THROW code THROW count size <> IF -1 THROW THEN ;
'@)
$symbols = @{}
for ($i = 0; $i -lt $roms.Count; $i++) {
    $rom = $roms[$i]
    $symbol = "SAVED-ROM-$i"
    $symbols[$rom.Name] = $symbol
    [void]$forth.AppendLine("CREATE $symbol $($rom.Value.size) ALLOT")
    [void]$forth.AppendLine("S`" firmware/cbios/$($rom.Name)`" $symbol $($rom.Value.size) EMBED-ROM")
}
[void]$forth.AppendLine(': SAVED-MAIN-ROM MACHINE @ CASE')
foreach ($machine in 0..2) {
    $name = @('msx1','msx2','msx2+')[$machine]
    [void]$forth.AppendLine("$machine OF REGION @ IF $($symbols["cbios_main_${name}_jp.rom"]) ELSE $($symbols["cbios_main_${name}.rom"]) THEN ENDOF")
}
[void]$forth.AppendLine('0 SWAP ENDCASE ;')
[void]$forth.AppendLine(': SAVED-LOGO-ROM MACHINE @ CASE')
foreach ($machine in 0..2) {
    $name = @('msx1','msx2','msx2+')[$machine]
    [void]$forth.AppendLine("$machine OF $($symbols["cbios_logo_${name}.rom"]) ENDOF")
}
[void]$forth.AppendLine('0 SWAP ENDCASE ;')
[void]$forth.AppendLine(@"
: LOAD-CBIOS
 SAVED-MAIN-ROM BIOS 32768 MOVE
 SAVED-LOGO-ROM BIOS 32768 + 16384 MOVE 49152 BIOS# !
 CBIOS-MAIN DUP BIOS-PATH# ! BIOS-PATH SWAP MOVE
 MACHINE @ IF $($symbols['cbios_sub.rom']) SUBROM 16384 MOVE THEN
 MACHINE @ 2 = IF $($symbols['cbios_music.rom']) MUSICROM 16384 MOVE THEN ;
PREVIOUS PREVIOUS DEFINITIONS
"@)
$player = [IO.File]::ReadAllText((Join-Path $root 'src/player.fs'))
if ($player -notmatch '\AINCLUDE src/msx\.fs\r?\n') { throw 'Unexpected player source: review the SAVESYS adapter.' }
$player = $player -replace '\AINCLUDE src/msx\.fs\r?\n', ''
if (-not $player.Contains('Usage: sigma play.fs')) { throw 'Player usage text changed: review the SAVESYS adapter.' }
[void]$forth.AppendLine($player.Replace('Usage: sigma play.fs', 'Usage: sigma-msx1.exe'))
[void]$forth.AppendLine(@"
ALSO MSX DEFINITIONS
: SAVED-MSX-MAIN START ;
' SAVED-MSX-MAIN APP-ENTRY!
SAVESYS $relativeBuild/image.exe
BYE
"@)
[IO.File]::WriteAllText((Join-Path $work 'build.fs'), $forth.ToString(), [Text.UTF8Encoding]::new($false))
Push-Location $root
try {
    $buildText = & $sigmaExe "$relativeBuild/build.fs" 2>&1 | Out-String
    $buildText | Set-Content -LiteralPath (Join-Path $work 'build.log') -Encoding utf8
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $work 'image.exe'))) { throw "SAVESYS failed: $buildText" }
} finally { Pop-Location }
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$exe = Join-Path $destination 'sigma-msx1.exe'
Move-Item -LiteralPath (Join-Path $work 'image.exe') -Destination $exe
Copy-Item -LiteralPath $sdl -Destination $destination
foreach ($item in @('VERSION','README.md','LICENSE','THIRD_PARTY_NOTICES.md','licenses')) {
    Copy-Item -LiteralPath (Join-Path $root $item) -Destination $destination -Recurse
}
New-Item -ItemType Directory -Path (Join-Path $destination 'docs') | Out-Null
Copy-Item -LiteralPath (Join-Path $root 'docs/README.en.md') -Destination (Join-Path $destination 'docs')
$vendorOutput = Join-Path $destination 'vendor/forth-sigma'
New-Item -ItemType Directory -Force -Path $vendorOutput | Out-Null
foreach ($item in @('LICENSE','ORIGIN.md')) {
    Copy-Item -LiteralPath (Join-Path $root "vendor/forth-sigma/$item") -Destination $vendorOutput
}
Copy-Item -LiteralPath (Join-Path $root 'firmware/cbios/manifest.json') -Destination (Join-Path $destination 'firmware-manifest.json')
@{
    sigma_sha256 = (Get-FileHash -LiteralPath $sigmaExe -Algorithm SHA256).Hash.ToLowerInvariant()
    sdl3_sha256 = (Get-FileHash -LiteralPath $sdl -Algorithm SHA256).Hash.ToLowerInvariant()
    firmware = 'C-BIOS 0.33; embedded; see firmware-manifest.json'
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $destination 'build-runtime.json') -Encoding utf8
if ($Sign) { Invoke-CodeSign -Path $exe -Settings $signing }
$helpText = & $exe --help 2>&1 | Out-String
$helpText | Set-Content -LiteralPath (Join-Path $work 'help.log') -Encoding utf8
$version = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -Raw).Trim()
if ($LASTEXITCODE -ne 0 -or $helpText -notmatch "Sigma MSX1 $([regex]::Escape($version))" -or $helpText -notmatch 'Usage: sigma-msx1.exe') { throw "Standalone --help failed: $helpText" }
$hashes = foreach ($file in Get-ChildItem -LiteralPath $destination -File -Recurse | Sort-Object FullName) {
    '{0}  {1}' -f (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $file.FullName.Substring($destination.Length+1).Replace('\','/')
}
$hashes | Set-Content -LiteralPath (Join-Path $destination 'SHA256SUMS.txt') -Encoding utf8
Write-Output $exe
