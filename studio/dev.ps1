# Build and check the VisitX peg. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File studio\dev.ps1
# Adds the Python Scripts folder to this session's Path if workpeg is not found.

$ErrorActionPreference = 'Continue'
$scripts = 'C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\Scripts'
$failed = $false

Set-Location -Path $PSScriptRoot

if (-not (Get-Command workpeg -ErrorAction SilentlyContinue)) {
    if (Test-Path (Join-Path $scripts 'workpeg.exe')) {
        $env:Path = "$env:Path;$scripts"
        Write-Host "INFO  workpeg was not on Path; added $scripts for this session"
    } else {
        Write-Host "FAIL  workpeg.exe not found in $scripts"
        exit 1
    }
}
Write-Host ("OK    " + (workpeg --version))

Write-Host ""
Write-Host "---- workpeg ui build ui"
$build = workpeg ui build ui 2>&1 | ForEach-Object { "$_" }
$buildCode = $LASTEXITCODE
$build | ForEach-Object { Write-Host "      $_" }
if ($buildCode -eq 0 -and ($build -match '^Built to ')) {
    Write-Host "OK    build"
} else {
    Write-Host "FAIL  build (exit $buildCode)"
    $failed = $true
}

Write-Host ""
Write-Host "---- workpeg doctor ui --offline"
$doctor = workpeg doctor ui --offline 2>&1 | ForEach-Object { "$_" }
$doctorCode = $LASTEXITCODE
$doctor | ForEach-Object { Write-Host "      $_" }
if ($doctorCode -eq 0) {
    Write-Host "OK    doctor"
} else {
    Write-Host "FAIL  doctor (exit ${doctorCode}: 1 = problems, 2 = doctor itself failed)"
    $failed = $true
}

Write-Host ""
if ($failed) { Write-Host "FAIL  see above"; exit 1 }
Write-Host "OK    all checks passed"
exit 0
