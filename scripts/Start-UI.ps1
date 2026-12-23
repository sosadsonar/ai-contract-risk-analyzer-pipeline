# Start local ACRA17 Vite frontend pointing to backend http://127.0.0.1:8138
$ErrorActionPreference = "Stop"
Set-Location D:\ACRA17\Scratch\N6_Final_Local\frontend
$env:VITE_API_PROXY_TARGET = "http://127.0.0.1:8138"
Write-Host "Starting ACRA17 UI on http://127.0.0.1:5138 (proxy -> $env:VITE_API_PROXY_TARGET) ..." -ForegroundColor Green
npx vite --mode draft --host 127.0.0.1 --port 5138 --strictPort
