param([switch]$AI, [switch]$Ollama, [switch]$Android, [string]$Avd, [switch]$NoBuild)
$ErrorActionPreference = 'Stop'
$project = if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { 'ctu-ai-assistant' }
$directory = if ($env:CTU_SECRET_DIR) { $env:CTU_SECRET_DIR } else { '../.secrets' }
$secrets = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $directory))
$config = Join-Path $secrets 'ai.env'
$volumes = @(docker volume ls -q)
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop is not ready.' }

# The migrated installation has separate external volumes. Never fall back to the old database.
$daily = $volumes -like "${project}_daily_*"
if ($daily) {
    foreach ($name in 'pgdata', 'certs', 'deletions', 'sources', 'blue', 'green') {
        if ("${project}_daily_$name" -notin $daily) { throw "Missing external volume: ${project}_daily_$name" }
    }
}
$existing = $daily -or "${project}_pgdata" -in $volumes
$graph = $daily -or "${project}_blue" -in $volumes -or "${project}_green" -in $volumes
$AI = $AI -or $Ollama -or $graph -or (Test-Path -LiteralPath $config)
$names = 'pg_password', 'api_password', 'admin_password', 'message_key', 'session_key'
$aiKeys = 'blue_auth', 'green_auth', 'builder_password', 'model_key'
$required = @()
if ($existing) { $required += $names }
if ($graph) { $required += $aiKeys + 'ai.env' }
foreach ($name in $required) {
    if (!(Test-Path -LiteralPath (Join-Path $secrets $name) -PathType Leaf)) {
        throw "Missing $name for existing volumes. Restore the matching secrets before starting."
    }
}
New-Item -ItemType Directory -Path $secrets -Force | Out-Null
if ($AI) {
    $names += $aiKeys
    if (!(Test-Path -LiteralPath $config)) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'ai.env.example') -Destination $config
        Write-Warning 'AI access is disabled by default. Review ai.env before enabling trusted endpoints.'
    }
}
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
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

if ($Ollama) {
    if (!(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue)) {
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        $env:OLLAMA_NO_CLOUD = '1'
        $env:OLLAMA_CONTEXT_LENGTH = '8192'
        Start-Process -FilePath (Get-Command ollama).Source -ArgumentList serve -WindowStyle Hidden
    }
}
$compose = @('-p', $project, '-f', (Join-Path $PSScriptRoot 'compose.yaml'))
if ($AI) { $compose += @('-f', (Join-Path $PSScriptRoot 'ai.yaml'), '--env-file', $config) }
if ($daily) { $compose += @('-f', (Join-Path $PSScriptRoot 'daily.yaml')) }
$build = if ($NoBuild) { '--no-build' } else { '--build' }
docker compose @compose up $build --detach --wait
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed.' }
$binding = docker compose @compose port proxy 443
if ($LASTEXITCODE -ne 0 -or $binding -notmatch '^127\.0\.0\.1:(\d+)$') { throw 'Missing local HTTPS port.' }
$port = $Matches[1]
Write-Output "https://localhost:$port"

if ($Android -or $Avd) {
    $sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
    $adb = Join-Path $sdk 'platform-tools\adb.exe'
    $devices = & $adb devices
    if ($LASTEXITCODE -ne 0) { throw 'ADB is not ready.' }
    $running = @($devices -match '^emulator-\d+\s')
    if ($running.Count -gt 1) { throw 'Leave only one Android emulator running.' }
    if (!$running) {
        $emulator = Join-Path $sdk 'emulator\emulator.exe'
        if (!$Avd) {
            $avds = @(& $emulator -list-avds)
            if ($LASTEXITCODE -ne 0 -or $avds.Count -ne 1) { throw 'Select an Android emulator with -Avd NAME.' }
            $Avd = $avds[0]
        }
        if ($Avd -notmatch '^[\w.-]+$') { throw 'Invalid AVD name.' }
        $env:ANDROID_HOME = $sdk
        Start-Process -FilePath $emulator -ArgumentList "-avd $Avd -no-snapshot"
    }
    $end = (Get-Date).AddMinutes(3)
    do {
        Start-Sleep -Seconds 2
        $boot = & $adb -e shell getprop sys.boot_completed 2>$null
        if ($LASTEXITCODE -eq 0 -and $boot -eq '1') { break }
        if ((Get-Date) -gt $end) { throw 'Expected one running Android emulator.' }
    } while ($true)
    if ($Avd) {
        $current = & $adb -e emu avd name
        if ($LASTEXITCODE -ne 0 -or $current[0].Trim() -ne $Avd) { throw "Expected emulator $Avd." }
    }
    & $adb -e reverse "tcp:$port" "tcp:$port"
    if ($LASTEXITCODE -ne 0) { throw 'ADB reverse failed.' }
    & $adb -e shell am start -W -n vn.edu.ctu.assistant/.MainActivity
    if ($LASTEXITCODE -ne 0) { throw 'Install the CTU Android app first.' }
}
