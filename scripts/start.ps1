param([int]$Port = 8201, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$venvPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    $pythonFound = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($version in @('-3.12','-3.11','-3.13','-3.14')) {
            try {
                & py $version -c 'import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] < (3,15) else 1)' 2>$null
            } catch { continue }
            if ($LASTEXITCODE -eq 0) {
                & py $version -m venv '.venv'
                if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
                $pythonFound = $true
                break
            }
        }
    }
    if (-not $pythonFound -and (Get-Command python -ErrorAction SilentlyContinue)) {
        & python -c 'import sys; assert (3,11) <= sys.version_info[:2] < (3,15)'
        if ($LASTEXITCODE -eq 0) {
            & python -m venv '.venv'
            if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
            $pythonFound = $true
        }
    }
    if (-not $pythonFound) { throw 'Install Python 3.11-3.14, then run again. https://www.python.org/downloads/' }
}
& $venvPython -c "import importlib.util,sys; sys.exit(0 if all(importlib.util.find_spec(x) for x in ['p201','fastapi','opentimelineio','imageio_ffmpeg']) else 1)"
if ($LASTEXITCODE -ne 0) {
    & $venvPython -m pip install -r requirements.lock
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check your internet connection.' }
    & $venvPython -m pip install --no-deps -e .
    if ($LASTEXITCODE -ne 0) { throw 'P201 installation failed.' }
}
$launchArgs = @('-m','p201','--port',"$Port")
if ($NoBrowser) { $launchArgs += '--no-browser' }
& $venvPython @launchArgs
exit $LASTEXITCODE
