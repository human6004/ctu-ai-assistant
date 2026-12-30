$ErrorActionPreference = 'Stop'
$directory = if ($env:CTU_SECRET_DIR) { $env:CTU_SECRET_DIR } else { '../.secrets' }
$secrets = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $directory))
New-Item -ItemType Directory -Path $secrets -Force | Out-Null
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    foreach ($name in 'pg_password', 'api_password', 'admin_password', 'message_key', 'session_key') {
        $file = Join-Path $secrets $name
        if (-not (Test-Path -LiteralPath $file)) {
            $bytes = New-Object byte[] 32
            $random.GetBytes($bytes)
            [IO.File]::WriteAllText($file, [Convert]::ToBase64String($bytes))
        }
    }
} finally {
    $random.Dispose()
}

docker compose -f (Join-Path $PSScriptRoot 'compose.yaml') up --build --detach --wait
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed.' }
$port = if ($env:CTU_PORT) { $env:CTU_PORT } else { '8443' }
Write-Output "https://localhost:$port"
