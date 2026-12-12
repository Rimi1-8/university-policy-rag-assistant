$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'project_env.ps1')
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    $portablePython = Join-Path $projectRoot 'runtime\python\python.exe'
    if (!(Test-Path -LiteralPath $portablePython)) {
        & (Join-Path $PSScriptRoot 'download_python.ps1')
    }
    & $portablePython -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed.' }
}
& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip setup failed.' }
& $python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU PyTorch installation failed.' }
$lockFile = Join-Path $projectRoot 'requirements.lock.windows.txt'
$dependencyFile = if (Test-Path -LiteralPath $lockFile) { $lockFile } else { Join-Path $projectRoot 'requirements.in' }
& $python -m pip install -r $dependencyFile
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
if (!(Test-Path -LiteralPath (Join-Path $projectRoot 'runtime\ollama\ollama.exe'))) {
    & (Join-Path $PSScriptRoot 'download_ollama.ps1')
}
& $python (Join-Path $PSScriptRoot 'download_models.py')
if ($LASTEXITCODE -ne 0) { throw 'Model download failed; rerun setup to resume.' }
& $python (Join-Path $PSScriptRoot 'manage.py') start
