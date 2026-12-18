#Requires -Version 7.4

[CmdletBinding()]
param(
    [string] $OutputDirectory,
    [string] $StageDirectory,
    [string] $ExpectedVersion,
    [string] $ExpectedRevision,
    [string] $ExpectedInformationalVersion
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$repository = (Resolve-Path (Join-Path $projectRoot '../../../..')).Path
if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $repository 'artifacts/dev-credential-bridge'
}
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$null = New-Item -ItemType Directory -Path $output -Force
$work = Join-Path $output ([IO.Path]::GetRandomFileName())
$payload = if ($StageDirectory) {
    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($StageDirectory)
}
else { Join-Path $work 'payload' }

$null = New-Item -ItemType Directory -Path $work
Push-Location $projectRoot
try {
    $null = New-Item -ItemType Directory -Path $payload
    $revision = git rev-parse HEAD
    if ($ExpectedRevision -and $revision -cne $ExpectedRevision) { throw 'Unexpected checkout.' }
    $ExpectedVersion = & (Join-Path $PSScriptRoot '../stage-native.ps1') `
        -Payload $payload -Work $work -Rid win-x64 -Revision $revision `
        -ExpectedVersion $ExpectedVersion -ExpectedInformationalVersion $ExpectedInformationalVersion

    $archive = Join-Path $output "dev-credential-bridge-$ExpectedVersion-win-x64.zip"
    $pending = Join-Path $work 'package.zip'
    [string[]] $names = Get-ChildItem -LiteralPath $payload -Recurse -File | ForEach-Object {
        [IO.Path]::GetRelativePath($payload, $_.FullName).Replace('\', '/')
    }
    [Array]::Sort($names, [StringComparer]::Ordinal)
    $zip = [IO.Compression.ZipFile]::Open($pending, [IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($name in $names) {
            $entry = $zip.CreateEntry($name)
            $entry.LastWriteTime = [DateTimeOffset]::new(1980, 1, 1, 0, 0, 0, [TimeSpan]::Zero)
            $source = [IO.File]::OpenRead((Join-Path $payload $name))
            try {
                $stream = $entry.Open()
                try { $source.CopyTo($stream) } finally { $stream.Dispose() }
            }
            finally { $source.Dispose() }
        }
    }
    finally { $zip.Dispose() }
    [IO.File]::Move($pending, $archive)
    Write-Output $archive
}
finally {
    Pop-Location
    Remove-Item -LiteralPath $work -Recurse -Force
}
