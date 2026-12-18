#Requires -Version 7.4

[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $StageDirectory,
    [Parameter(Mandatory)] [string] $ExpectedVersion,
    [Parameter(Mandatory)] [string] $ExpectedRevision,
    [Parameter(Mandatory)] [string] $ExpectedInformationalVersion
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

if (-not $IsLinux -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64') {
    throw 'The WSL bundle must be built on Linux x64.'
}
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$payload = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($StageDirectory)
if (Test-Path -LiteralPath $payload) { throw 'The staging directory must be new.' }

$work = New-Item -ItemType Directory -Path (Join-Path (Split-Path -Parent $payload) ([IO.Path]::GetRandomFileName()))
Push-Location $projectRoot
try {
    $revision = git rev-parse HEAD
    if ($revision -cne $ExpectedRevision) { throw 'Unexpected checkout.' }
    $null = & (Join-Path $PSScriptRoot '../stage-native.ps1') `
        -Payload $payload -Work $work.FullName -Rid linux-x64 -Revision $revision `
        -ExpectedVersion $ExpectedVersion -ExpectedInformationalVersion $ExpectedInformationalVersion
}
finally {
    Pop-Location
    Remove-Item -LiteralPath $work.FullName -Recurse -Force
}
