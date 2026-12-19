[CmdletBinding()]
param(
    [string]$Python = "",
    [string]$Blender = "",
    [switch]$Rendus,
    [switch]$VerifierBlender,
    [ValidateRange(1, 128)][int]$Threads = 4,
    [ValidateRange(1, 4096)][int]$Echantillons = 16,
    [ValidateRange(320, 8192)][int]$Largeur = 1920,
    [string[]]$Vues = @('avant', 'arriere', 'poste', 'virage', 'conduite', 'profil', 'roue', 'interieur', 'face', 'dos', 'chasse')
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$Cache = Join-Path $Root 'Cache\auto'
if (-not $Python) {
    $Geo = Join-Path (Split-Path -Parent $Root) 'NoHesi\Outils\geo\Scripts\python.exe'
    if (Test-Path -LiteralPath $Geo) { $Python = $Geo }
    else { $Python = (Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source }
}
& $Python -X utf8 (Join-Path $PSScriptRoot 'generer.py')
if ($LASTEXITCODE -ne 0) { throw 'Échec de la génération du véhicule.' }
& $Python -X utf8 (Join-Path $PSScriptRoot 'controle.py')
if ($LASTEXITCODE -ne 0) { throw 'Géométrie ou visibilité incorrecte.' }

if ($Rendus -or $VerifierBlender) {
    if (-not $Blender) {
        $Installation = Join-Path $env:ProgramFiles 'Blender Foundation\Blender 5.3\blender.exe'
        if (Test-Path -LiteralPath $Installation) { $Blender = $Installation }
        else { $Blender = (Get-Command blender -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source }
    }
    $BaseArgs = @('--background', '--factory-startup', '--threads', $Threads, '--python-exit-code', '1')
    if ($Rendus) {
        $Studio = Join-Path $PSScriptRoot 'studio.py'
        & $Blender @BaseArgs --python $Studio -- --save --width $Largeur --samples $Echantillons --views @Vues
        if ($LASTEXITCODE -ne 0) { throw 'Échec de la scène de contrôle.' }
    }
    $Scene = Join-Path $Cache 'Berline.blend'
    $Verifier = Join-Path $PSScriptRoot 'controle_studio.py'
    if (Test-Path -LiteralPath $Scene) { & $Blender @BaseArgs $Scene --python $Verifier }
    else { & $Blender @BaseArgs --python $Verifier }
    if ($LASTEXITCODE -ne 0) { throw 'Échec de la vérification des volumes mobiles.' }
}
