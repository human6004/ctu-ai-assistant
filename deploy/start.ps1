param([switch]$AI)
$ErrorActionPreference = 'Stop'
$directory = if ($env:CTU_SECRET_DIR) { $env:CTU_SECRET_DIR } else { '../.secrets' }
$secrets = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $directory))
New-Item -ItemType Directory -Path $secrets -Force | Out-Null
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $names = 'pg_password', 'api_password', 'admin_password', 'message_key', 'session_key'
    if ($AI) { $names += 'blue_auth', 'green_auth', 'builder_password', 'model_key' }
    foreach ($name in $names) {
        $file = Join-Path $secrets $name
        if (-not (Test-Path -LiteralPath $file)) {
            $bytes = New-Object byte[] 32
            $random.GetBytes($bytes)
            $value = [Convert]::ToBase64String($bytes)
            if ($name.EndsWith('_auth')) { $value = 'neo4j/' + [BitConverter]::ToString($bytes).Replace('-', '') }
            [IO.File]::WriteAllText($file, $value)
        }
    }
} finally {
    $random.Dispose()
}

$compose = @('-f', (Join-Path $PSScriptRoot 'compose.yaml'))
if ($AI) {
    $compose += @('-f', (Join-Path $PSScriptRoot 'ai.yaml'), '--env-file', (Join-Path $secrets 'ai.env'))
}
docker compose @compose up --build --detach --wait
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed.' }
$port = if ($env:CTU_PORT) { $env:CTU_PORT } else { '8443' }
Write-Output "https://localhost:$port"
