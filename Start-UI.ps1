$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot/frontend"
$env:VITE_API_PROXY_TARGET='http://127.0.0.1:8138'
$env:VITE_USE_MOCK='false'
& node node_modules/vite/bin/vite.js preview --mode draft --host 127.0.0.1 --port 5138 --strictPort
