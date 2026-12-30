# Run in a dedicated PowerShell process, with a fresh database and a disposable ADMIN.
$ErrorActionPreference = 'Stop'
$run = 'check-' + [guid]::NewGuid().ToString('N')
$env:COMPOSE_PROJECT_NAME = "ctu01-$run"
$env:CTU_PORT = '9443'
$env:VITE_UI_PREVIEW = '1'
$env:CTU_SECRET_DIR = "../.secrets/$run"
$env:ADMIN_EMAIL = 'admin@example.org'
# Four browser suites share one loopback IP, including repeated reloads in Ticket 52.
# API tests exercise the IP and account limits separately.
$env:IP_LIMIT = '600'
$env:ACCOUNT_LIMIT = '60'
$env:WINDOW_SECONDS = '60'
$env:FAILED_LIMIT = '5'
$env:LOCK_SECONDS = '300'
$compose = Join-Path $PSScriptRoot 'compose.yaml'
try {
    & (Join-Path $PSScriptRoot 'start.ps1')
    # Exercise the real API with the controllable inference port only in this disposable stack.
    docker compose -f $compose -f (Join-Path $PSScriptRoot '../tests/fakes/compose.yaml') up --detach --wait
    if ($LASTEXITCODE -ne 0) { throw 'Test adapter failed.' }
    npm.cmd --prefix (Join-Path $PSScriptRoot '../client') test
    if ($LASTEXITCODE -ne 0) { throw 'Playwright failed.' }
} finally {
    docker compose -f $compose down --volumes
    if ($LASTEXITCODE -ne 0) { throw 'Could not stop the test stack.' }
    $secrets = Join-Path $PSScriptRoot $env:CTU_SECRET_DIR
    foreach ($name in 'pg_password', 'api_password', 'admin_password', 'message_key', 'session_key') {
        $file = Join-Path $secrets $name
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
    if (Test-Path -LiteralPath $secrets) { Remove-Item -LiteralPath $secrets }
    docker image rm "ctu01-${run}-api" "ctu01-${run}-proxy"
}
