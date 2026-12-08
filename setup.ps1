param([switch]$InstallOnly, [switch]$Diagnose, [switch]$InitDatabase, [switch]$SetupAdmin)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Không tạo được Python 3.11 venv.' }
}
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Cài dependencies thất bại.' }
if ($InstallOnly) { exit 0 }
if (-not (Test-Path -LiteralPath '.env')) { throw 'Missing .env. For fresh Docker storage run setup_docker_db.ps1 -CreateEnv -Initialize -Verify; otherwise configure .env with existing credentials.' }
if ($Diagnose) { & '.\.venv\Scripts\python.exe' -m src.main --diagnose }
elseif ($InitDatabase) { & '.\.venv\Scripts\python.exe' -m src.main --init-db --twice }
elseif ($SetupAdmin) { & '.\.venv\Scripts\python.exe' -m src.main --setup-admin }
else { & '.\.venv\Scripts\python.exe' -m src.main }
exit $LASTEXITCODE
