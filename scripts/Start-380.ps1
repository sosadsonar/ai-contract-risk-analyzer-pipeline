# Start local upgraded ACRA17 backend (candidate380 + 21-label followup + draft templates)
$ErrorActionPreference = "Stop"
. D:\ACRA17\Env.ps1
Set-Location D:\ACRA17\Scratch\N6_Final_Local

$env:PYTHONPATH = "backend;.;$env:PYTHONPATH;D:\ACRA17\Work\Tu_B_review\main_refresh\n2c\packages"
$env:N6_ALLOW_CUSTOM_CORPUS = "1"
$env:N6_CORPUS_DIR = "D:\ACRA17\Return\Admin_N2delta372\n2_38\candidate380"
$env:N6_EMBEDDINGS = "D:\ACRA17\Return\Admin_N2delta372\n2_38\trial380.sqlite3"
$env:EMBEDDING_MODEL_DIR = "D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
if (-not $env:GEMINI_MODEL_ID) {
    $env:GEMINI_MODEL_ID = "google/gemini-3-flash-preview"
}
if (-not $env:OPENROUTER_API_KEY -and -not $env:GEMINI_API_KEY) {
    $k = Read-Host "Nhap OPENROUTER_API_KEY" -AsSecureString
    $env:OPENROUTER_API_KEY = [System.Net.NetworkCredential]::new("", $k).Password
}

Write-Host "Starting ACRA17 backend (candidate380 + $env:GEMINI_MODEL_ID) on http://127.0.0.1:8138 ..." -ForegroundColor Green
& $Py17 scripts\local376.py
