[CmdletBinding()]
param([switch]$SansTrajet)
$ErrorActionPreference='Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$sortie = Join-Path $root 'Cache\dynamique'
$module = Join-Path $root 'Jeu\Source\Rives'
New-Item -ItemType Directory -Force -Path $sortie | Out-Null
if (!(Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $finder = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
    $vs = & $finder -products '*' -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (!$vs) {throw 'Installer les outils de compilation Visual C++ x64.'}
    & "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location $sortie
try {
    $routes = @()
    if (!$SansTrajet) {
        $reperes = [ordered]@{
            'Gambetta-Bellecour' = '..\voirie\route.json'
            'Guillotiere-Ouest' = '..\pont\route_inverse.json'
            'Guillotiere-Est' = '..\pont\route.json'
        }
        foreach ($nom in $reperes.Keys) {
            $fichier = $reperes[$nom]
            if (Test-Path -LiteralPath $fichier -PathType Leaf) {
                $routes += @($nom,$fichier)
            }
        }
    }
    & cl.exe /nologo /EHsc /permissive- /std:c++20 /utf-8 /O2 /W4 /WX /fp:precise "/I$module" "$module\Dynamique.cpp" "$PSScriptRoot\essai.cpp" "$PSScriptRoot\chaussees.cpp" /Fe:essai.exe
    if ($LASTEXITCODE -ne 0) {throw "Compilation du banc d'essai impossible."}
    & .\essai.exe @routes
    if ($LASTEXITCODE -ne 0) {throw "Le banc d'essai a détecté une régression."}
}
finally {
    Pop-Location
}
