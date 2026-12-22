$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-MusicCompose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose command failed: $args" }
}
Invoke-MusicCompose up -d --build
Invoke-MusicCompose ps -a
$base = 'http://127.0.0.1:8000'
$ready = $false
for ($i=0; $i -lt 60; $i++) {
    try {
        $health = Invoke-RestMethod "$base/health" -TimeoutSec 3
        if ($health.status -eq 'ok') { $ready=$true; break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (!$ready) { throw "API unavailable. Run docker compose logs --tail=80 api recommender" }
Invoke-MusicCompose exec -T api python -m unittest discover -s tests -v
Invoke-MusicCompose exec -T api python -m app.evaluate
$result = Invoke-RestMethod "$base/evaluation"
$result.params | Format-List
$result.mean_metrics.als | Format-List
if ($result.params.iterations -ne 4 -or $result.params.regularization -ne 3) { throw 'Unexpected model configuration' }
$code = "import urllib.request,json; print(json.load(urllib.request.urlopen('http://recommender:8001/health')))"
Invoke-MusicCompose exec -T api python -c $code
Invoke-MusicCompose exec -T api python scripts/smoke.py
Start-Process "$base/"
