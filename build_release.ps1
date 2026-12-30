param(
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$Destination,
    [Parameter(Mandatory=$true)][string]$BuildRoot
)
$ErrorActionPreference = 'Stop'
& $Python -B (Join-Path $PSScriptRoot 'build_release.py') --runtime-root $RuntimeRoot --destination $Destination --build-root $BuildRoot
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
