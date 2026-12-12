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
$restoreConfig = Join-Path $repository 'nuget.config'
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

function Copy-Text([string] $Source, [string] $Target) {
    $text = [IO.File]::ReadAllText($Source).Replace("`r`n", "`n")
    [IO.File]::WriteAllText((Join-Path $payload $Target), $text)
}

$adapters = [ordered] @{
    DevCredentialBridge                      = 'bin/git-credential-devcred-bridge.exe'
    'DevCredentialBridge.Run'                = 'bin/dev-credential-bridge.exe'
    'DevCredentialBridge.Keyring'            = 'libexec/keyring/keyring.exe'
    'CredentialProvider.DevCredentialBridge' = 'libexec/nuget/CredentialProvider.DevCredentialBridge.dll'
}

$null = New-Item -ItemType Directory -Path $work
Push-Location $projectRoot
try {
    $null = New-Item -ItemType Directory -Path $payload
    $revision = git rev-parse HEAD
    if ($ExpectedRevision -and $revision -cne $ExpectedRevision) { throw 'Unexpected checkout.' }
    foreach ($adapter in $adapters.GetEnumerator()) {
        $name = $adapter.Key
        $published = Join-Path $work $name
        $project = Join-Path $projectRoot "$name/$name.csproj"
        $errors = Join-Path $work "$name.errors"
        try {
            $properties = (dotnet publish $project -c Release -r win-x64 --self-contained true `
                    --artifacts-path (Join-Path $work 'build') --output $published `
                    "-p:RestoreConfigFile=$restoreConfig" -p:RestoreLockedMode=true `
                    "-flp:LogFile=$errors;ErrorsOnly" `
                    '-getProperty:AssemblyInformationalVersion,GitCommitId,NuGetPackageVersion,NuGetPackageRoot' |
                    ConvertFrom-Json).Properties
        }
        catch {
            if (Test-Path -LiteralPath $errors) {
                foreach ($line in Get-Content -LiteralPath $errors -TotalCount 5) {
                    [Console]::Error.WriteLine($line)
                }
            }
            throw
        }
        # The local entry point uses the product's SemVer2 package projection.
        if (-not $ExpectedVersion) { $ExpectedVersion = $properties.NuGetPackageVersion }
        if (-not $ExpectedInformationalVersion) {
            $ExpectedInformationalVersion = $properties.AssemblyInformationalVersion
        }
        if ($ExpectedVersion -cnotmatch '^[A-Za-z0-9.-]+$' -or
            $properties.NuGetPackageVersion -cne $ExpectedVersion -or
            $properties.GitCommitId -cne $revision -or
            -not $ExpectedInformationalVersion -or
            $properties.AssemblyInformationalVersion -cne $ExpectedInformationalVersion) {
            throw "Unexpected version or revision in $name."
        }
        $entry = Join-Path $payload $adapter.Value
        $target = Split-Path -Parent $entry
        $null = New-Item -ItemType Directory -Path $target -Force
        if ($adapter.Value.EndsWith('.exe')) {
            $files = @(Get-ChildItem -LiteralPath $published -Exclude '*.pdb')
            if ($files.Count -ne 1 -or $files[0].Name -cne (Split-Path -Leaf $entry)) {
                throw "Expected a single-file executable for $name."
            }
            Copy-Item -LiteralPath $files[0].FullName -Destination $entry
        }
        else {
            # NuGet launches the managed DLL and needs the adjacent runtime and dependencies.
            Get-ChildItem -LiteralPath $published -Exclude '*.pdb' |
                Copy-Item -Destination $target -Recurse
            if (-not (Test-Path -LiteralPath $entry -PathType Leaf)) { throw "Missing $entry." }
            $deps = Get-Content -Raw (Join-Path $target "$name.deps.json") | ConvertFrom-Json -AsHashtable
            $packages = $properties.NuGetPackageRoot
        }
    }

    $null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/python')
    $null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/licenses')
    Copy-Text (Join-Path $projectRoot 'docs/windows-bundle.md') 'README.md'
    Copy-Text (Join-Path $projectRoot 'python/dev_credential_bridge_keyring.py') 'share/python/dev_credential_bridge_keyring.py'
    Copy-Text (Join-Path $repository 'COPYING') 'share/licenses/COPYING'
    Copy-Text (Join-Path $repository 'COPYING.LESSER') 'share/licenses/COPYING.LESSER'
    Copy-Text (Join-Path $repository 'LICENSES/LGPL-3.0-linking-exception.txt') 'share/licenses/LGPL-3.0-linking-exception.txt'
    Copy-Text (Join-Path $PSScriptRoot 'LICENSE.APACHE.txt') 'share/licenses/LICENSE.APACHE.txt'
    $notices = foreach ($library in $deps.libraries.Keys) {
        $id, $version = $library -split '/'
        if ($id -like 'NuGet.*') {
            "$library - Copyright Microsoft Corporation. Apache-2.0 (LICENSE.APACHE.txt)"
        }
        elseif ($id -eq 'Newtonsoft.Json') {
            Copy-Text (Join-Path $packages "newtonsoft.json/$version/LICENSE.md") 'share/licenses/Newtonsoft.Json.md'
            "$library - see Newtonsoft.Json.md"
        }
        elseif ($id -like 'runtimepack.*' -or $id -like 'System.*') {
            $id = $id.Replace('runtimepack.', '')
            $package = Join-Path $packages "$($id.ToLowerInvariant())/$version"
            if ($id -like 'Microsoft.NETCore.App.Runtime.*') {
                Copy-Text (Join-Path $package 'LICENSE.TXT') 'share/licenses/DotNet-MIT.txt'
            }
            Copy-Text (Join-Path $package 'THIRD-PARTY-NOTICES.TXT') "share/licenses/$id-NOTICES.txt"
            "$id/$version - see DotNet-MIT.txt and $id-NOTICES.txt"
        }
        elseif ($deps.libraries[$library].type -ne 'project') {
            throw "Review notices for $library."
        }
    }
    [IO.File]::WriteAllText((Join-Path $payload 'share/licenses/THIRD-PARTY-NOTICES.txt'),
        ($notices -join "`n") + "`n")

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
