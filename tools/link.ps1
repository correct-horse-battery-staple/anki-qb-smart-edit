# Symlinks src/ into the Anki add-ons folder so edits take effect on restart.
# Run with Anki closed. Symlink creation requires Windows Developer Mode or an
# elevated shell.

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repoRoot 'src'
$package = (Get-Content (Join-Path $source 'manifest.json') -Raw | ConvertFrom-Json).package
$addonsDir = Join-Path $env:APPDATA 'Anki2\addons21'

if (-not (Test-Path $addonsDir)) {
    throw "Anki add-ons folder not found at $addonsDir. Is Anki installed?"
}

$target = Join-Path $addonsDir $package

if (Test-Path $target) {
    $item = Get-Item $target -Force
    if ($item.LinkType -ne 'SymbolicLink' -and $item.LinkType -ne 'Junction') {
        throw "$target already exists and is not a link. Remove it manually first."
    }
    Remove-Item $target -Force
}

New-Item -ItemType SymbolicLink -Path $target -Value $source | Out-Null
Write-Output "Linked $target -> $source"
Write-Output "Restart Anki to load the add-on."
