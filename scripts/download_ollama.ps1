$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'project_env.ps1')
$releaseFile = Join-Path $projectRoot 'downloads\ollama-release.json'
if (!(Test-Path -LiteralPath $releaseFile)) {
    Invoke-RestMethod -Uri 'https://api.github.com/repos/ollama/ollama/releases/latest' -Headers @{'User-Agent'='UniversityPolicyRAG'} |
        ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $releaseFile -Encoding utf8
}
$release = Get-Content -LiteralPath $releaseFile -Raw | ConvertFrom-Json
$asset = $release.assets | Where-Object name -EQ 'ollama-windows-amd64.zip'
$archivePath = Join-Path $projectRoot ('downloads\ollama-' + $release.tag_name + '-windows-amd64.zip')
& curl.exe --fail --location --retry 4 --continue-at - --output $archivePath $asset.browser_download_url
if ($LASTEXITCODE -ne 0) { throw 'Ollama download failed. Run this script again to resume.' }
if ($asset.digest -like 'sha256:*') {
    $expected = $asset.digest.Substring(7)
    $actual = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { throw 'Ollama archive checksum mismatch.' }
}
& (Join-Path $projectRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'extract_ollama.py') $archivePath
if ($LASTEXITCODE -ne 0) { throw 'Ollama extraction failed.' }
