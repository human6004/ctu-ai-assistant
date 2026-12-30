$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$port = if ($env:OCR_LAB_PORT) { $env:OCR_LAB_PORT } else { '8765' }
Write-Host "Khoi chay CTU OCR & Table Lab tai http://127.0.0.1:$port ..." -ForegroundColor Cyan
Start-Process "http://127.0.0.1:$port"
python "$here\server.py" $port
