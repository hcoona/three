#Requires -Version 7.4

[CmdletBinding()]
param(
    [string] $OutputDirectory
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$repository = (Resolve-Path (Join-Path $projectRoot '../../../..')).Path
$restoreConfig = Join-Path $repository 'nuget.config'
if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $repository 'artifacts/dev-credential-bridge'
}

$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$archive = Join-Path $output 'dev-credential-bridge-win-x64.zip'
if (Test-Path -LiteralPath $archive) {
    throw "Archive already exists: $archive"
}

$null = New-Item -ItemType Directory -Path $output -Force
$work = Join-Path $output ('.package-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $work
$payload = Join-Path $work 'payload'
$build = Join-Path $work 'build'

Push-Location $repository
try {
    dotnet publish (Join-Path $projectRoot 'DevCredentialBridge/DevCredentialBridge.csproj') `
        --configuration Release --runtime win-x64 --self-contained --artifacts-path $build `
        "-p:RestoreConfigFile=$restoreConfig" -p:RestoreLockedMode=true `
        --output (Join-Path $payload 'Git')

    dotnet publish (Join-Path $projectRoot 'CredentialProvider.DevCredentialBridge/CredentialProvider.DevCredentialBridge.csproj') `
        --configuration Release --runtime win-x64 --self-contained --artifacts-path $build `
        "-p:RestoreConfigFile=$restoreConfig" -p:RestoreLockedMode=true `
        --output (Join-Path $payload 'NuGet')

    foreach ($entryPoint in @('Git/git-credential-devcred-bridge.exe', 'NuGet/CredentialProvider.DevCredentialBridge.dll')) {
        if (-not (Test-Path -LiteralPath (Join-Path $payload $entryPoint) -PathType Leaf)) {
            throw "Missing published entry point: $entryPoint"
        }
    }

    Copy-Item -LiteralPath (Join-Path $projectRoot 'docs/windows-bundle.md') `
        -Destination (Join-Path $payload 'README.md')
    $pendingArchive = Join-Path $work 'package.zip'
    [IO.Compression.ZipFile]::CreateFromDirectory($payload, $pendingArchive)
    [IO.File]::Move($pendingArchive, $archive)
    Write-Output $archive
}
finally {
    Pop-Location
    Remove-Item -LiteralPath $work -Recurse -Force
}
