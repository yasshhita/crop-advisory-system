# Windows: builds the website, installs the backend and starts everything on http://localhost:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed" } }

python -c "import sys; sys.exit(sys.version_info < (3, 11))"; Check "Python 3.11 or newer is required. The version check"

Push-Location frontend
npm ci; Check "npm ci"
npm run build; Check "Frontend build"
Pop-Location
if (Test-Path backend\static) { Remove-Item backend\static -Recurse }
Copy-Item frontend\dist backend\static -Recurse

Set-Location backend
if (-not (Test-Path .venv)) { python -m venv .venv; Check "Creating the Python environment" }
.\.venv\Scripts\python -m pip install -q -r requirements-dev.txt; Check "pip install"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
