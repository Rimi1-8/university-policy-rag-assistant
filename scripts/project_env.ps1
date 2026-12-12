$projectRoot = Split-Path -Parent $PSScriptRoot
$env:RAG_PROJECT_ROOT = $projectRoot
$env:TEMP = Join-Path $projectRoot 'runtime\tmp'
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $projectRoot 'cache\pip'
$env:HF_HOME = Join-Path $projectRoot 'cache\huggingface'
$env:HF_HUB_CACHE = Join-Path $env:HF_HOME 'hub'
$env:TORCH_HOME = Join-Path $projectRoot 'cache\torch'
$env:PYTHONPYCACHEPREFIX = Join-Path $projectRoot 'cache\pycache'
$env:XDG_CACHE_HOME = Join-Path $projectRoot 'cache'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:ANONYMIZED_TELEMETRY = 'False'
$env:RAGAS_DO_NOT_TRACK = 'true'
$env:DO_NOT_TRACK = '1'
$env:TOKENIZERS_PARALLELISM = 'false'

$projectDirectories = @('runtime\tmp','runtime\home','runtime\logs','cache\pip','cache\huggingface','cache\torch','cache\pycache','downloads','models\ollama','models\embeddings','models\tokenizers','data\uploads','data\indexes')
foreach ($projectDirectory in $projectDirectories) {
    New-Item -ItemType Directory -Path (Join-Path $projectRoot $projectDirectory) -Force | Out-Null
}
