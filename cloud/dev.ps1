# Runs the VisitX cloud on http://127.0.0.1:8787 with the settings in cloud/.env.
# Tests: .\dev.ps1 test
param([string]$what = "serve")
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -m venv .venv
    & $python -m pip install -q -r requirements.txt
}
if ($what -eq "test") {
    $temp = Join-Path $env:TEMP "visitx-cloud-tests"
    & $python -m pytest -q -p no:cacheprovider --basetemp $temp
} else {
    & $python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8787
}
