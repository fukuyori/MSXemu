[CmdletBinding()]
param([string]$Sigma='sigma', [switch]$Sign, [string]$OutputRoot, [string]$Compiler='ISCC.exe')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'sign.ps1')
$version = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid VERSION.' }
$settings = if ($Sign) { Get-CodeSignSettings } else { $null }
$innoCompiler = Get-Command $Compiler -ErrorAction Stop
$output = if ($OutputRoot) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot) } else { Join-Path $root 'dist' }
$release = Join-Path $output 'release'
$installerOutput = Join-Path $output 'installer'
& (Join-Path $PSScriptRoot 'build-release.ps1') -Sigma $Sigma -Sign:$Sign -OutputRoot $output
$parameters = @("/DAppVersion=$version", "/DReleaseDir=$release", "/O$installerOutput")
if ($Sign) {
    $command = '$q{0}$q sign /n $q{1}$q /fd SHA256 /tr {2} /td SHA256 $f' -f $settings.Tool,$settings.Subject,$settings.Timestamp
    $parameters += @("/Smsx1=$command",'/DEnableSigning')
}
$parameters += (Join-Path $root 'installer\msx1.iss')
& $innoCompiler.Source @parameters
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup compilation failed.' }
$installer = Join-Path $installerOutput "sigma-msx1-$version-setup.exe"
if ($Sign) {
    & $settings.Tool verify /pa $installer
    if ($LASTEXITCODE -ne 0) { throw 'Installer signature verification failed.' }
}
Write-Output $installer
