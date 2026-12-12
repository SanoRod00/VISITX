# Runs the VisitX cloud on https://localhost:8787 with the settings in
# cloud/.env, using a mkcert certificate for localhost in cloud/certs/
# (gitignored). The Studio page is https, so the cloud must be too.
#   .\dev.ps1 cert   makes the certificate (once; needs mkcert)
#   .\dev.ps1        serves
#   .\dev.ps1 tunnel serves, and ALSO plain http on 127.0.0.1:8788 (local
#                    only) for a tunnel such as ngrok to forward to:
#                    ngrok http 8788
#   .\dev.ps1 tunnel-forever
#                    as tunnel, and starts it again within 2 s whenever it
#                    stops (a crash, a closed port). Ctrl+C twice, or close
#                    the window, to stop it for good.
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
    $serve = @("-m", "app.serve", "--port", "8787", "--cert", $cert, "--key", $key)
    if ($what -eq "tunnel" -or $what -eq "tunnel-forever") { $serve += @("--tunnel-port", "8788") }
    if ($what -eq "tunnel-forever") {
        $host.UI.RawUI.WindowTitle = "VisitX cloud (tunnel-forever)"
        while ($true) {
            & $python @serve
            Write-Host "VisitX cloud stopped (exit $LASTEXITCODE) at $(Get-Date -Format HH:mm:ss); starting again in 1 s. Close this window to stop."
            Start-Sleep -Seconds 1
        }
    }
    & $python @serve
}
