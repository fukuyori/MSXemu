# SignTool helper for installer and signed uninstaller. CODESIGN_CERT is a subject name.
function Get-CodeSignSettings {
    if ([string]::IsNullOrWhiteSpace($env:CODESIGN_CERT)) { throw 'Set CODESIGN_CERT to the certificate subject.' }
    $tool = Get-Command signtool.exe -ErrorAction SilentlyContinue
    $path = if ($tool) { $tool.Source } else {
        Get-ChildItem -LiteralPath (Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin') -Filter signtool.exe -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $_.DirectoryName -match '\\x64$' } | Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
    }
    if (-not $path) { throw 'signtool.exe was not found.' }
    $timestamp = if ($env:CODESIGN_TIMESTAMP_URL) { $env:CODESIGN_TIMESTAMP_URL } else { 'http://timestamp.digicert.com' }
    if ($env:CODESIGN_CERT -match '["\r\n]' -or $timestamp -match '[\s"]') { throw 'Invalid signing settings.' }
    return @{ Tool=$path; Subject=$env:CODESIGN_CERT; Timestamp=$timestamp }
}
function Invoke-CodeSign([string]$Path, [hashtable]$Settings) {
    & $Settings.Tool sign /n $Settings.Subject /fd SHA256 /tr $Settings.Timestamp /td SHA256 $Path
    if ($LASTEXITCODE -ne 0) { throw "Signing failed: $Path" }
    & $Settings.Tool verify /pa $Path
    if ($LASTEXITCODE -ne 0) { throw "Signature verification failed: $Path" }
}
