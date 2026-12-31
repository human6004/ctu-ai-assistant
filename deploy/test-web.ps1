# Run in a dedicated PowerShell process, with a fresh database and a disposable ADMIN.
param([switch]$Production)
$ErrorActionPreference = 'Stop'
$run = 'check-' + [guid]::NewGuid().ToString('N')
$env:COMPOSE_PROJECT_NAME = "ctu01-$run"
$env:CTU_PORT = '9443'
$env:CTU_TEST_MODEL = if ($Production) { '0' } else { '1' }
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
    $client = Join-Path $PSScriptRoot '../client'
    if ($Production) {
        npm.cmd --prefix $client test -- production04.spec.ts shell.spec.ts accounts29.spec.ts audit38.spec.ts
    } else {
        docker compose -f $compose -f (Join-Path $PSScriptRoot '../tests/fakes/compose.yaml') up --detach --wait
        if ($LASTEXITCODE -ne 0) { throw 'Test adapter failed.' }
        npm.cmd --prefix $client test -- chat.spec.ts identity.spec.ts mobile.spec.ts models.spec.ts session29.spec.ts user.spec.ts
    }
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
    docker image rm "ctu01-$run-api" "ctu01-$run-proxy"
    if ($LASTEXITCODE -ne 0) { throw 'Could not remove the test images.' }
}
