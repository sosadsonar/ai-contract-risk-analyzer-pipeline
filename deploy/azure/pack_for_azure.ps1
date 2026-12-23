# Pack a clean, minimal deployment archive (~50 MB) for uploading to Azure VM via scp.
# Excludes node_modules, raw_sources, tests, .git, and the 2.26 GB ONNX weights (auto-downloaded on VM).
$ErrorActionPreference = "Stop"
$Repo = "D:\ACRA17\Scratch\N6_Final_Local"
$Stage = "D:\ACRA17\Scratch\_azure_stage"
$OutTar = "D:\ACRA17\Scratch\acra_azure_bundle.tar.gz"

if (Test-Path $Stage) { Remove-Item $Stage -Recurse -Force }
if (Test-Path $OutTar) { Remove-Item $OutTar -Force }

New-Item -ItemType Directory -Force "$Stage\deploy\hf_space", "$Stage\deploy\azure", "$Stage\data\legal_corpus_2018_2026" | Out-Null

Copy-Item "$Repo\Dockerfile" "$Stage\Dockerfile"
Copy-Item "$Repo\.dockerignore" "$Stage\.dockerignore"
Copy-Item "$Repo\deploy\hf_space\start_hf.py" "$Stage\deploy\hf_space\start_hf.py"
Copy-Item "$Repo\deploy\azure\docker-compose.yml" "$Stage\deploy\azure\docker-compose.yml"
Copy-Item "$Repo\deploy\azure\Caddyfile" "$Stage\deploy\azure\Caddyfile"
Copy-Item "$Repo\deploy\azure\setup_vm.sh" "$Stage\deploy\azure\setup_vm.sh"

Copy-Item "$Repo\backend" "$Stage\backend" -Recurse
Get-ChildItem "$Stage\backend" -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

Copy-Item "$Repo\frontend" "$Stage\frontend" -Recurse
Remove-Item "$Stage\frontend\node_modules", "$Stage\frontend\dist" -Recurse -Force -ErrorAction SilentlyContinue

foreach ($f in @("manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml", "legal.sqlite3")) {
    Copy-Item "$Repo\data\legal_corpus_2018_2026\$f" "$Stage\data\legal_corpus_2018_2026\$f"
}

tar -czf $OutTar -C $Stage .
Remove-Item $Stage -Recurse -Force

$sizeMb = [math]::Round((Get-Item $OutTar).Length / 1MB, 1)
Write-Host "Packed cleanly -> $OutTar ($sizeMb MB)" -ForegroundColor Green
