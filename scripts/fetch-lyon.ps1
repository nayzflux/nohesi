# Run from the repository root with PowerShell 7, curl and 7-Zip.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force .geo | Out-Null
function Get-MapFile($url, $name) {
  if (Test-Path ".geo/$name") { return }
  curl.exe -fsSL --retry 3 $url -o ".geo/$name.part"
  if ($LASTEXITCODE) { throw $url }
  Move-Item -LiteralPath ".geo/$name.part" -Destination ".geo/$name"
}
Get-MapFile 'https://download.bbbike.org/osm/bbbike/Lyon/Lyon.osm.pbf' 'lyon.osm.pbf'
Get-MapFile 'https://data.grandlyon.com/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=metropole-de-lyon:abr_arbres_alignement.abrarbre&outputFormat=application/json&srsName=EPSG:4326&bbox=4.75,45.68,4.93,45.81,CRS:84&propertyname=the_geom,hauteurtotale_m,diametrecouronne_m,genre&count=100000' 'trees.json'
foreach ($edition in 'RGEALTI_2-0_5M_ASC_LAMB93-IGN69_D069_2023-08-10','BDTOPO_3-5_TOUSTHEMES_SHP_LAMB93_D069_2026-09-15') {
  $set = $edition.Split('_')[0]
  Get-MapFile "https://data.geopf.fr/telechargement/download/$set/$edition/$edition.7z" "$set.7z"
}
$zip = "$env:ProgramFiles/7-Zip/7z.exe"
if (!(Test-Path .geo/BATIMENT.shp)) { & $zip e .geo/BDTOPO.7z '-o.geo' -r 'BATIMENT.*' 'TRONCON_DE_ROUTE.*' -y }
if (!(Test-Path .geo/RGEALTI_FXX_0840_6520_MNT_LAMB93_IGN69.asc)) {
  & $zip e .geo/RGEALTI.7z '-o.geo' -r 'RGEALTI_FXX_08??_65??_MNT*.asc' -y
}
