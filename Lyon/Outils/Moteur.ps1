[CmdletBinding()]
param([ValidateSet("compiler","editeur","jeu","matiere","chauffe","test","capture","commandes","verifier")][string]$Mode="jeu",[string[]]$Options=@(),[string]$Script="")
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$prj=Join-Path $root 'Jeu\Lyon.uproject'
$install=$env:LYON_UNREAL
if(!$install){ $install = @("$HOME\Epic Games\UE_5.9","$env:ProgramFiles\Epic Games\UE_5.9") | Where-Object {Test-Path "$_\Engine\Binaries\Win64\UnrealEditor.exe"} | Select-Object -First 1 }
if(-not $install){ throw "Definir LYON_UNREAL vers le dossier UE_5.9" }
$engine=Join-Path $install 'Engine'
$cli=Join-Path $engine 'Binaries\Win64\UnrealEditor-Cmd.exe'
$window=Join-Path $engine 'Binaries\Win64\UnrealEditor.exe'
if(!(Test-Path $prj)){throw $prj}
$env:PYTHONUTF8='1'
Set-Location $root
if($Mode -eq "verifier") { Write-Output $prj,$cli; return }
if($Mode -eq "compiler" -or !(Test-Path "$root\Jeu\Binaries\Win64\UnrealEditor-Rives.dll")) {
  & "$engine\Build\BatchFiles\Build.bat" LyonEditor Win64 Development "-Project=$prj" -WaitMutex -MaxParallelActions=5 -NoHotReloadFromIDE -NoUBA
  if ($LASTEXITCODE -ne 0){throw "Echec de la compilation ($LASTEXITCODE)"}
  if ($Mode -eq 'compiler'){return}
}
$base=@('-NoSplash','-NoP4','-NoLiveCoding','-NoAnalytics','-NoRestoreOpenAssetTabs')
if ($Mode -eq 'editeur') {
    if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains 18590){throw "Port 18590 deja utilise par un autre editeur"}
    & $window $prj @base -ModelContextProtocolStartServer -ModelContextProtocolPort=18590 @Options
    return
}
if ($Mode -eq 'jeu') { & $window $prj -game @base @Options; return }
$common=@('-Unattended','-NoSound','-stdout','-FullStdOutLogOutput')
if ($Mode -eq 'matiere') {
    if(!$Script){ $Script = Join-Path $root 'Outils\ville\matieres_ue.py' }
    & $cli $prj @base @common -run=pythonscript "-script=$Script" -AllowCommandletRendering -RenderOffscreen @Options
}
elseif ($Mode -eq 'test') { & $cli $prj -game @base @common -NullRHI -LyonTest @Options }
else {
    $largeur=if ($env:LYON_LARGEUR) { [int]$env:LYON_LARGEUR } else {1600}
    $hauteur=if ($env:LYON_HAUTEUR) { [int]$env:LYON_HAUTEUR } else {900}
    $offscreen=@('-RenderOffscreen','-Windowed',"-ResX=$largeur","-ResY=$hauteur")
    if ($Mode -eq 'chauffe'){ $offscreen+='-LyonWarm' }
    if ($Mode -eq 'commandes'){ $offscreen+=@('-LyonCommandes','-UseFixedTimeStep','-FPS=60') }
    & $cli $prj -game @base @common @offscreen @Options
}
if ($LASTEXITCODE -ne 0){ throw "Unreal a renvoye le code $LASTEXITCODE" }


