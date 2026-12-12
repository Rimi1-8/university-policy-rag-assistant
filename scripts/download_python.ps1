$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'project_env.ps1')
$releaseFile = Join-Path $projectRoot 'downloads\python-release.json'
if (Test-Path -LiteralPath $releaseFile) {
    $release = Get-Content -LiteralPath $releaseFile -Raw | ConvertFrom-Json
} else {
    $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest' -Headers @{'User-Agent'='UniversityPolicyRAG'}
    $release | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $releaseFile -Encoding utf8
}
$asset = $release.assets | Where-Object name -Match '^cpython-3\.11\..*-x86_64-pc-windows-msvc-install_only_stripped\.tar\.gz$' | Select-Object -First 1
if (!$asset) { throw 'Portable Python 3.11 asset not found.' }
$archivePath = Join-Path $projectRoot ('downloads\' + $asset.name)
& curl.exe --fail --location --retry 3 --continue-at - --output $archivePath $asset.browser_download_url
if ($LASTEXITCODE -ne 0) { throw 'Portable Python download failed.' }
if ($asset.digest -like 'sha256:*') {
    $actual = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $asset.digest.Substring(7)) { throw 'Portable Python checksum mismatch.' }
}
& tar.exe -xzf $archivePath -C (Join-Path $projectRoot 'runtime')
if ($LASTEXITCODE -ne 0) { throw 'Portable Python extraction failed.' }
