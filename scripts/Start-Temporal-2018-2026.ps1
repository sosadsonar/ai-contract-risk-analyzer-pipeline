# Start ACRA17 backend with the 2018-2026 Multi-Era Central Legal Corpus (7,250 provisions, 53 docs)
# Automatically resolves contract signing/effective date & Venn legal scopes (TEMPORAL + VENN enabled)
$ErrorActionPreference = "Stop"
. D:\ACRA17\Env.ps1
Set-Location D:\ACRA17\Scratch\N6_Final_Local

$env:PYTHONPATH = "backend;.;$env:PYTHONPATH;D:\ACRA17\Work\Tu_B_review\main_refresh\n2c\packages"
$env:N6_ALLOW_CUSTOM_CORPUS = "1"
$env:N6_CORPUS_DIR = "D:\ACRA17\Scratch\N6_Final_Local\data\legal_corpus_2018_2026"
$env:N6_EMBEDDINGS = "D:\ACRA17\Scratch\N6_Final_Local\data\legal_corpus_2018_2026\legal.sqlite3"
$env:EMBEDDING_MODEL_DIR = "D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
$env:TEMPORAL_CONTRACT_DATE_ENABLED = "true"
$env:VENN_SCOPE_FILTER_ENABLED = "true"
if (-not $env:GEMINI_MODEL_ID) {
    $env:GEMINI_MODEL_ID = "google/gemini-3-flash-preview"
}
if (-not $env:OPENROUTER_API_KEY -and -not $env:GEMINI_API_KEY) {
    $k = Read-Host "Nhap OPENROUTER_API_KEY" -AsSecureString
    $env:OPENROUTER_API_KEY = [System.Net.NetworkCredential]::new("", $k).Password
}

Write-Host "Starting ACRA17 Multi-Era 2018-2026 + Venn Router backend (7,250 provisions, 53 docs + $env:GEMINI_MODEL_ID) on http://127.0.0.1:8138 ..." -ForegroundColor Green
& $Py17 scripts\local376.py
