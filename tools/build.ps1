# Packages src/ into dist/<package>.ankiaddon.
# The zip must contain the add-on files at its root, not a wrapping folder.

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repoRoot 'src'
$package = (Get-Content (Join-Path $source 'manifest.json') -Raw | ConvertFrom-Json).package
$distDir = Join-Path $repoRoot 'dist'
$output = Join-Path $distDir "$package.ankiaddon"

if (-not (Test-Path $distDir)) {
    New-Item -ItemType Directory -Path $distDir | Out-Null
}
if (Test-Path $output) {
    Remove-Item $output -Force
}

# Stage a clean copy so caches and Anki runtime files stay out of the release.
$staging = Join-Path $env:TEMP "ankiaddon-build-$([guid]::NewGuid())"
New-Item -ItemType Directory -Path $staging | Out-Null
try {
    Copy-Item -Path (Join-Path $source '*') -Destination $staging -Recurse -Force
    Get-ChildItem $staging -Recurse -Force -Include '__pycache__', 'meta.json', 'user_files' |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    Compress-Archive -Path (Join-Path $staging '*') -DestinationPath $output
}
finally {
    Remove-Item $staging -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Output "Built $output"
