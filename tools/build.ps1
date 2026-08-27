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

# Excluded from the release: byte caches, and the two things Anki writes into an
# installed add-on's folder (the user's config and their data).
$excluded = '__pycache__', 'meta.json', 'user_files'

$files = Get-ChildItem $source -Recurse -File | Where-Object {
    $relative = $_.FullName.Substring($source.Length + 1)
    $parts = $relative -split '\\'
    -not ($parts | Where-Object { $excluded -contains $_ })
}

# Written entry by entry rather than with Compress-Archive, which names entries
# with the OS separator: a backslash in a zip entry is a literal character on
# macOS and Linux, so `core\cloze.py` would extract as one long filename there.
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$stream = [System.IO.File]::Open($output, [System.IO.FileMode]::CreateNew)
try {
    $archive = New-Object System.IO.Compression.ZipArchive(
        $stream, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($file in $files) {
            $name = $file.FullName.Substring($source.Length + 1).Replace('\', '/')
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $archive, $file.FullName, $name) | Out-Null
        }
    }
    finally {
        $archive.Dispose()
    }
}
finally {
    $stream.Dispose()
}

Write-Output "Built $output ($($files.Count) files)"
