param()
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$buildPath=$env:PATH
try {
    # Native artifact tools (Poppler/libheif) can shadow Windows system DLL APIs.
    $env:PATH=($buildPath -split ';' | Where-Object { $_ -notmatch 'WindowsApps\\OpenAI\.|codex-primary-runtime|dependencies\\native' }) -join ';'
    & '.\.venv\Scripts\python.exe' -m PyInstaller --noconfirm EventTicketManagement.spec
} finally { $env:PATH=$buildPath }
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed' }
Copy-Item -LiteralPath '.env.example' -Destination 'dist\EventTicketManagement\.env.example'
Copy-Item -LiteralPath 'docs\gd5\INSTALL_WINDOWS.md' -Destination 'dist\EventTicketManagement\INSTALL_WINDOWS.md'
Write-Host 'Build ready: dist\EventTicketManagement. Configure external .env before login.'
