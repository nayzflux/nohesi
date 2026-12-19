[CmdletBinding()]
param(
    [switch]$Fetch,
    [switch]$Comptages,
    [switch]$Mobilites,
    [switch]$Ville,
    [switch]$Tests,
    [string]$Python = $env:LYON_PYTHON
)

$ErrorActionPreference = 'Stop'
if (-not $Python) {
    $choices = @(
        (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
        (Join-Path $PSScriptRoot '..\geo\Scripts\python.exe'),
        (Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe'),
        (Join-Path $PSScriptRoot '..\..\..\NoHesi\Outils\geo\Scripts\python.exe')
    )
    $Python = $choices | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (-not $Python) {
    $Python = (Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
}
$mode = @()
if ($Fetch) { $mode += '--fetch' }
$extra = @()
if ($Ville) { $extra += '--ville' }
if ($Mobilites) { $extra += '--mobilites' }
& $Python -X utf8 (Join-Path $PSScriptRoot 'actualiser.py') @mode @extra
if ($LASTEXITCODE -ne 0) { throw "Echec de la collecte. Code $LASTEXITCODE." }
if ($Comptages) {
    & $Python -X utf8 (Join-Path $PSScriptRoot 'comptages.py') @mode
    if ($LASTEXITCODE -ne 0) { throw "Echec de l'extraction ODbL. Code $LASTEXITCODE." }
}
if ($Tests) {
    & $Python -X utf8 (Join-Path $PSScriptRoot 'test_direct.py')
    if ($LASTEXITCODE -ne 0) { throw "Echec des controles. Code $LASTEXITCODE." }
}
