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
$repository = (Resolve-Path (Join-Path $projectRoot '../../../..')).Path
$restoreConfig = Join-Path $repository 'nuget.config'
$payload = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($StageDirectory)
if (Test-Path -LiteralPath $payload) { throw 'The staging directory must be new.' }

$adapters = [ordered] @{
    DevCredentialBridge                      = 'bin/git-credential-devcred-bridge'
    'DevCredentialBridge.Run'                = 'bin/dev-credential-bridge'
    'DevCredentialBridge.Keyring'            = 'libexec/keyring/keyring'
    'CredentialProvider.DevCredentialBridge' = 'libexec/nuget/CredentialProvider.DevCredentialBridge.dll'
}

function Copy-Text([string] $Source, [string] $Target) {
    $text = [IO.File]::ReadAllText($Source).Replace("`r`n", "`n")
    [IO.File]::WriteAllText((Join-Path $payload $Target), $text)
}

$work = New-Item -ItemType Directory -Path (Join-Path (Split-Path -Parent $payload) ([IO.Path]::GetRandomFileName()))
Push-Location $projectRoot
try {
    $revision = git rev-parse HEAD
    if ($revision -cne $ExpectedRevision) { throw 'Unexpected checkout.' }
    foreach ($adapter in $adapters.GetEnumerator()) {
        $name = $adapter.Key
        $published = Join-Path $work.FullName $name
        $project = Join-Path $projectRoot "$name/$name.csproj"
        $entry = Join-Path $payload $adapter.Value
        $isPlugin = $adapter.Value.EndsWith('.dll', [StringComparison]::Ordinal)
        # The native Linux SDK supplies the default apphost through the locked restore.
        $useAppHost = if ($isPlugin) { 'false' } else { 'true' }
        $properties = (dotnet publish $project -c Release --no-self-contained `
                --artifacts-path (Join-Path $work.FullName 'build') --output $published `
                "-p:RestoreConfigFile=$restoreConfig" -p:RestoreLockedMode=true "-p:UseAppHost=$useAppHost" `
                '-getProperty:AssemblyInformationalVersion,GitCommitId,NuGetPackageVersion,NuGetPackageRoot' |
                ConvertFrom-Json).Properties
        if ($properties.NuGetPackageVersion -cne $ExpectedVersion -or
            $properties.GitCommitId -cne $ExpectedRevision -or
            $properties.AssemblyInformationalVersion -cne $ExpectedInformationalVersion) {
            throw "Unexpected version or revision in $name."
        }

        $target = Split-Path -Parent $entry
        $null = New-Item -ItemType Directory -Path $target -Force
        # Linux uses the assemblies at the publish root. The NuGet dependencies
        # also contain a Windows-specific PKCS assembly below runtimes/win.
        foreach ($file in Get-ChildItem -LiteralPath $published -File -Exclude '*.pdb') {
            $destination = Join-Path $target $file.Name
            if (Test-Path -LiteralPath $destination) {
                if ((Get-FileHash -LiteralPath $file.FullName).Hash -cne
                    (Get-FileHash -LiteralPath $destination).Hash) {
                    throw "Bundle inputs disagree on $destination."
                }
            }
            else {
                Copy-Item -LiteralPath $file.FullName -Destination $destination
            }
        }
        if (-not (Test-Path -LiteralPath $entry -PathType Leaf)) { throw "Missing $entry." }
        if ($isPlugin) {
            $deps = Get-Content -Raw (Join-Path $target "$name.deps.json") | ConvertFrom-Json -AsHashtable
            $packages = $properties.NuGetPackageRoot
        }
    }

    $null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/python')
    $null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/licenses')
    Copy-Text (Join-Path $projectRoot 'docs/wsl-bundle.md') 'README.md'
    Copy-Text (Join-Path $projectRoot 'python/dev_credential_bridge_keyring.py') 'share/python/dev_credential_bridge_keyring.py'
    Copy-Text (Join-Path $repository 'COPYING') 'share/licenses/COPYING'
    Copy-Text (Join-Path $repository 'COPYING.LESSER') 'share/licenses/COPYING.LESSER'
    Copy-Text (Join-Path $repository 'LICENSES/LGPL-3.0-linking-exception.txt') 'share/licenses/LGPL-3.0-linking-exception.txt'
    Copy-Text (Join-Path $projectRoot 'packaging/windows/LICENSE.APACHE.txt') 'share/licenses/LICENSE.APACHE.txt'
    $notices = foreach ($library in $deps.libraries.Keys) {
        $id, $version = $library -split '/'
        $package = Join-Path $packages "$($id.ToLowerInvariant())/$version"
        if ($id -like 'NuGet.*') {
            "$library - Copyright Microsoft Corporation. Apache-2.0 (LICENSE.APACHE.txt)"
        }
        elseif ($id -eq 'Newtonsoft.Json') {
            Copy-Text (Join-Path $package 'LICENSE.md') 'share/licenses/Newtonsoft.Json.md'
            "$library - see Newtonsoft.Json.md"
        }
        elseif ($id -in 'System.Security.Cryptography.Pkcs', 'System.Security.Cryptography.ProtectedData') {
            if ($id -eq 'System.Security.Cryptography.ProtectedData') {
                Copy-Text (Join-Path $package 'LICENSE.TXT') 'share/licenses/DotNet-MIT.txt'
            }
            Copy-Text (Join-Path $package 'THIRD-PARTY-NOTICES.TXT') "share/licenses/$id-NOTICES.txt"
            "$library - see DotNet-MIT.txt and $id-NOTICES.txt"
        }
        elseif ($deps.libraries[$library].type -ne 'project') {
            throw "Review notices for $library."
        }
    }
    [IO.File]::WriteAllText((Join-Path $payload 'share/licenses/THIRD-PARTY-NOTICES.txt'),
        ($notices -join "`n") + "`n")
}
finally {
    Pop-Location
    Remove-Item -LiteralPath $work.FullName -Recurse -Force
}
