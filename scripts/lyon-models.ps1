$base = 'https://dataset-dl.liris.cnrs.fr/three-d-tiles-lyon-metropolis/2018'
foreach ($layer in 'Lyon_2018','Lyon_2018_Bridges_TileSet') {
  $dir = ".geo/$layer"
  New-Item -ItemType Directory -Force $dir | Out-Null
  if (!(Test-Path "$dir.json")) { curl.exe -fsSL --retry 3 "$base/$layer/tileset.json" -o "$dir.json" }
  (Get-Content "$dir.json" -Raw | ConvertFrom-Json).root.children | ForEach-Object -ThrottleLimit 3 -Parallel {
    $uri = $_.content.uri
    $file = Join-Path $using:dir (Split-Path -Leaf $uri)
    if (!(Test-Path $file)) {
      curl.exe -fsSL --retry 3 "$using:base/$using:layer/$uri" -o "$file.part"
      if ($LASTEXITCODE) { throw $uri }
      Move-Item -LiteralPath "$file.part" -Destination $file
    }
  }
}
