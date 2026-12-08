param(
    [switch]$CreateEnv,
    [switch]$CheckOnly,
    [switch]$Initialize,
    [switch]$Verify,
    [switch]$ReuseExistingData,
    [ValidateRange(5,600)][int]$TimeoutSeconds = 120
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Run setup.ps1 -InstallOnly first.' }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Linux Containers; software is not installed automatically.' }
docker --version
if ($LASTEXITCODE -ne 0) { throw 'Docker CLI unavailable.' }
docker compose version
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose unavailable.' }
$dockerInfoText = docker info --format '{{json .}}' 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Docker daemon unavailable. Start Docker Desktop with Linux Containers.' }
$dockerInfo = $dockerInfoText | ConvertFrom-Json
if ($dockerInfo.OSType -ne 'linux' -or $dockerInfo.Architecture -notin @('x86_64','amd64')) { throw 'SQL2022 image requires Linux x86-64 backend.' }
if ($dockerInfo.MemTotal -lt 2GB) { throw 'SQL Server requires at least 2 GB backend memory; 4+ GB recommended.' }
Write-Host "Docker Linux x64 ready. CPUs=$($dockerInfo.NCPU); memory GiB=$([math]::Round($dockerInfo.MemTotal/1GB,1))"

# Chỉ inspect metadata cần thiết, tuyệt đối không in Config.Env/secret.
$containerIds = @(docker ps -aq --filter 'name=^/eventticket_sqlserver$')
if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate containers.' }
$volumeNames = @(docker volume ls -q --filter 'name=^eventticketmanagement_sqlserver_data$')
if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate volumes.' }
$recognized = $false
if ($containerIds.Count -gt 0) {
    $containerText = docker inspect --format '{"Project":{{json (index .Config.Labels "com.docker.compose.project")}},"Service":{{json (index .Config.Labels "com.docker.compose.service")}},"Image":{{json .Config.Image}},"Mounts":{{json .Mounts}},"Ports":{{json .HostConfig.PortBindings}}}' $containerIds[0]
    if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect existing container.' }
    # Chỉ metadata; không lấy Config.Env chứa password.
    $container = $containerText | ConvertFrom-Json
    if ($container.Project -ne 'eventticketmanagement' -or $container.Service -ne 'sqlserver' -or
        $container.Image -ne 'mcr.microsoft.com/mssql/server:2022-latest') { throw 'Container name belongs to a different configuration; refusing to replace it.' }
    $mount = @($container.Mounts | Where-Object { $_.Destination -eq '/var/opt/mssql' })
    if ($mount.Count -ne 1 -or $mount[0].Type -ne 'volume' -or $mount[0].Name -ne 'eventticketmanagement_sqlserver_data') { throw 'Unexpected SQL data mount; manual assessment required.' }
    $port = $container.Ports.'1433/tcp'
    if (-not $port -or $port[0].HostIp -ne '127.0.0.1' -or $port[0].HostPort -ne '14333') { throw 'Existing SQL container has an unexpected port binding.' }
    $recognized = $true
    Write-Host 'Recognized existing project container and persistent volume; preserving data.'
}
if ($volumeNames.Count -gt 0 -and -not $recognized -and -not $ReuseExistingData) {
    throw 'Existing SQL volume without recognized container. Assess/backup it and use -ReuseExistingData only after review.'
}
if ($volumeNames.Count -gt 0) {
    $volumeProject = docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' 'eventticketmanagement_sqlserver_data'
    if ($LASTEXITCODE -ne 0 -or $volumeProject -ne 'eventticketmanagement') { throw 'Existing volume ownership is unrecognized; refuse automatic use.' }
}
$listeners = @(Get-NetTCPConnection -LocalPort 14333 -State Listen -ErrorAction SilentlyContinue)
if ($listeners.Count -gt 0 -and -not $recognized) { throw 'Local port 14333 is already in use; no existing project container was recognized.' }

if (-not (Test-Path -LiteralPath '.env')) {
    if (-not $CreateEnv) { throw 'Missing .env. Use -CreateEnv for fresh storage or configure .env manually.' }
    if ($volumeNames.Count -gt 0 -or $containerIds.Count -gt 0) { throw 'Cannot generate a new password for existing SQL storage. Supply its existing credential in .env.' }
    & $taskPython tools/docker_env.py
    if ($LASTEXITCODE -ne 0) { throw 'Cannot create .env.' }
}
& $taskPython -c "from src.config.settings import Settings; import pyodbc; s=Settings.load(); assert s.server == '127.0.0.1,14333' and not s.trusted_connection and s.username.lower() == 'sa', 'Docker config must use 127.0.0.1,14333 and SQL Auth sa'; assert len(s.password)>=16 and not s.password.startswith('<'), 'Set a strong local password'; assert s.driver in pyodbc.drivers(), 'Install Microsoft ODBC Driver 18 x64 on Windows host; Docker does not install it'; print('Application settings and ODBC18: PASS (secret redacted)')"
if ($LASTEXITCODE -ne 0) { throw 'Configuration/ODBC preflight failed. No software is installed automatically.' }
docker compose --env-file .env -f docker-compose.yml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
if ($CheckOnly) { Write-Host 'Preflight complete; no container started.'; exit 0 }
# Không recreate container đã đánh giá. Nếu cấu hình drift, kiểm tra và xử lý có chủ đích.
docker compose --env-file .env -f docker-compose.yml up -d --no-recreate sqlserver
if ($LASTEXITCODE -ne 0) { throw 'SQL container startup failed; no cleanup/reset performed.' }
& $taskPython -m src.main --wait-db --wait-timeout $TimeoutSeconds
if ($LASTEXITCODE -ne 0) { throw 'SQL readiness failed. Check Docker Desktop, memory, password and TLS configuration.' }
if ($Initialize) {
    & $taskPython -m src.main --init-db --twice
    if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed; existing data retained.' }
}
if ($Verify) {
    & $taskPython -m src.main --verify-db
    if ($LASTEXITCODE -ne 0) { throw 'Schema verification failed; no destructive correction applied.' }
}
if ($Initialize -or $Verify) {
    & $taskPython -m src.main --diagnose
    if ($LASTEXITCODE -ne 0) { throw 'Application database connectivity failed.' }
}
Write-Host 'Docker SQL Server/master ready on localhost:14333. Named volume retained.'
