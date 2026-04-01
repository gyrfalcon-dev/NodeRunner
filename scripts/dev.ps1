$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$apiPath = Join-Path $repoRoot "apps\api"
$webPath = Join-Path $repoRoot "apps\web"
$venvPath = Join-Path $apiPath ".venv"
$pythonExe = Join-Path $venvPath "Scripts\python.exe"
$pipExe = Join-Path $venvPath "Scripts\pip.exe"

function Ensure-File {
    param(
        [string]$Target,
        [string]$Template
    )

    if (-not (Test-Path $Target)) {
        Copy-Item $Template $Target
    }
}

Write-Host "Preparing NodeRunner..."

if (-not (Test-Path $venvPath)) {
    Write-Host "Creating backend virtual environment..."
    Push-Location $apiPath
    python -m venv .venv
    Pop-Location
}

Ensure-File -Target (Join-Path $apiPath ".env") -Template (Join-Path $apiPath ".env.example")
Ensure-File -Target (Join-Path $webPath ".env.local") -Template (Join-Path $webPath ".env.example")

if (-not (Test-Path $pythonExe)) {
    throw "Backend virtual environment is missing Python at $pythonExe"
}

Write-Host "Installing backend dependencies..."
& $pipExe install -e $apiPath

if (-not (Test-Path (Join-Path $webPath "node_modules"))) {
    Write-Host "Installing frontend dependencies..."
    Push-Location $webPath
    npm install
    Pop-Location
}

$backendCommand = "Set-Location '$apiPath'; & '$pythonExe' -m uvicorn app.main:app --reload"
$frontendCommand = "Set-Location '$webPath'; npm run dev"

Write-Host "Starting backend on http://localhost:8000"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand | Out-Null

Write-Host "Starting frontend on http://localhost:3000"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand | Out-Null

Write-Host "NodeRunner is launching in two terminal windows."
