# Runs the VisitX cloud on https://localhost:8787 with the settings in
# cloud/.env, using a mkcert certificate for localhost in cloud/certs/
# (gitignored). The Studio page is https, so the cloud must be too.
#   .\dev.ps1 cert   makes the certificate (once; needs mkcert)
#   .\dev.ps1        serves
#   .\dev.ps1 test   runs the tests
param([string]$what = "serve")
Set-Location $PSScriptRoot
$certs = Join-Path $PSScriptRoot "certs"
$cert = Join-Path $certs "localhost.pem"
$key = Join-Path $certs "localhost-key.pem"
if ($what -eq "cert") {
    if (-not (Get-Command mkcert -ErrorAction SilentlyContinue)) {
        Write-Error "mkcert is not installed. Install it (winget install FiloSottile.mkcert) and run this again."
        exit 1
    }
    New-Item -ItemType Directory -Force $certs | Out-Null
    mkcert -install
    mkcert -cert-file $cert -key-file $key localhost 127.0.0.1 ::1
    exit $LASTEXITCODE
}
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -m venv .venv
    & $python -m pip install -q -r requirements.txt
}
if ($what -eq "test") {
    $temp = Join-Path $env:TEMP "visitx-cloud-tests"
    & $python -m pytest -q -p no:cacheprovider --basetemp $temp
} else {
    if (-not ((Test-Path $cert) -and (Test-Path $key))) {
        Write-Error "No certificate in cloud/certs. Run .\dev.ps1 cert first."
        exit 1
    }
    & $python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8787 --ssl-certfile $cert --ssl-keyfile $key
}
