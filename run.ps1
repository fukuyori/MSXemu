[CmdletBinding()]
param(
    [string]$Sigma = 'sigma',
    [string]$Cart,
    [string]$Bios,
    [ValidateSet('msx1','msx2','msx2+')][string]$Machine = 'msx1',
    [ValidateSet('international','jp')][string]$Region = 'international',
    [ValidateSet('auto','normal','ascii8','ascii16','konami')][string]$Mapper = 'auto',
    [string]$State,
    [string]$LoadState,
    [switch]$SwapButtons,
    [switch]$Basic,
    [switch]$Mute,
    [switch]$Headless,
    [ValidateRange(0,2147483646)][int]$Frames = 0,
    [switch]$Help
)
$ErrorActionPreference = 'Stop'
$executable = (Get-Command $Sigma -ErrorAction Stop).Source
$options = [System.Collections.Generic.List[string]]::new()
if ($Help) { $options.Add('--help') }
foreach ($entry in @(@('--cart',$Cart), @('--bios',$Bios), @('--state',$State), @('--load-state',$LoadState))) {
    if ($entry[1]) {
        $options.Add($entry[0])
        $options.Add($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($entry[1]))
    }
}
$options.Add('--mapper'); $options.Add($Mapper)
$options.Add('--machine'); $options.Add($Machine.ToLowerInvariant())
$options.Add('--region'); $options.Add($Region.ToLowerInvariant())
if ($SwapButtons) { $options.Add('--swap-buttons') }
if ($Basic) { $options.Add('--basic') }
if ($Mute) { $options.Add('--mute') }
if ($Headless) { $options.Add('--headless') }
if ($Frames) { $options.Add('--frames'); $options.Add([string]$Frames) }
Push-Location $PSScriptRoot
try {
    & $executable 'play.fs' @options
    $runExitCode = $LASTEXITCODE
    if ($runExitCode -ne 0) { throw "Sigma MSX1 failed (exit $runExitCode)." }
} finally { Pop-Location }
