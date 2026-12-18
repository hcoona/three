#Requires -Version 7.4

[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Payload,
    [Parameter(Mandatory)] [string] $Work,
    [Parameter(Mandatory)] [ValidateSet('win-x64', 'linux-x64')] [string] $Rid,
    [Parameter(Mandatory)] [string] $Revision,
    [string] $ExpectedVersion,
    [string] $ExpectedInformationalVersion
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$repository = (Resolve-Path (Join-Path $projectRoot '../../../..')).Path
$restoreConfig = Join-Path $repository 'nuget.config'
$extension = if ($Rid -eq 'win-x64') { '.exe' } else { '' }
$guide = if ($Rid -eq 'win-x64') { 'windows' } else { 'wsl' }

function Copy-Text([string] $Source, [string] $Target) {
    $text = [IO.File]::ReadAllText($Source).Replace("`r`n", "`n")
    [IO.File]::WriteAllText((Join-Path $payload $Target), $text)
}

$adapters = [ordered] @{
    DevCredentialBridge                      = 'bin/git-credential-devcred-bridge'
    'DevCredentialBridge.Run'                = 'bin/dev-credential-bridge'
    'DevCredentialBridge.Keyring'            = 'libexec/keyring/keyring'
    'CredentialProvider.DevCredentialBridge' = 'libexec/nuget/nuget-plugin-dev-credential-bridge'
}

foreach ($adapter in $adapters.GetEnumerator()) {
    $name = $adapter.Key
    $published = Join-Path $work $name
    $project = Join-Path $projectRoot "$name/$name.csproj"
    $errors = Join-Path $work "$name.errors"
    try {
        $properties = (dotnet publish $project -c Release -r $Rid --self-contained true `
                --artifacts-path (Join-Path $work 'build') --output $published `
                "-p:RestoreConfigFile=$restoreConfig" -p:RestoreLockedMode=true `
                "-flp:LogFile=$errors;ErrorsOnly" `
                '-getProperty:AssemblyInformationalVersion,GitCommitId,NuGetPackageVersion,NuGetPackageRoot,ProjectDepsFilePath,NativeIntermediateOutputPath,TargetName,PublishAot' |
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
    $entry = Join-Path $payload ($adapter.Value + $extension)
    $target = Split-Path -Parent $entry
    $null = New-Item -ItemType Directory -Path $target -Force
    $files = @(Get-ChildItem -LiteralPath $published -Exclude '*.pdb', '*.dbg')
    if ($properties.PublishAot -ne 'true' -or $files.Count -ne 1 -or
        $files[0].PSIsContainer -or $files[0].Name -cne ($properties.TargetName + $extension)) {
        throw "Expected one Native AOT executable for $name."
    }
    Copy-Item -LiteralPath $files[0].FullName -Destination $entry
    if ($name -eq 'CredentialProvider.DevCredentialBridge') {
        # Inspect build inputs; never ship managed intermediates in the bundle.
        $deps = Get-Content -Raw $properties.ProjectDepsFilePath | ConvertFrom-Json -AsHashtable
        $packages = $properties.NuGetPackageRoot
        $response = Join-Path $properties.NativeIntermediateOutputPath "$name.ilc.rsp"
        $switch = @(Get-Content -LiteralPath $response |
                Where-Object { $_ -like '--feature:NuGet.UseSystemTextJsonDeserialization=*' })
        if ($switch.Count -ne 1 -or $switch[0] -cne '--feature:NuGet.UseSystemTextJsonDeserialization=true' -or
            -not $deps.libraries.Contains('NuGet.Protocol/8.0.1')) {
            throw 'Recheck the NuGet typed payload exception before packaging.'
        }
    }
}

$null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/python')
$null = New-Item -ItemType Directory -Path (Join-Path $payload 'share/licenses')
Copy-Text (Join-Path $projectRoot "docs/$guide-bundle.md") 'README.md'
Copy-Text (Join-Path $projectRoot 'python/dev_credential_bridge_keyring.py') 'share/python/dev_credential_bridge_keyring.py'
Copy-Text (Join-Path $repository 'COPYING') 'share/licenses/COPYING'
Copy-Text (Join-Path $repository 'COPYING.LESSER') 'share/licenses/COPYING.LESSER'
Copy-Text (Join-Path $repository 'LICENSES/LGPL-3.0-linking-exception.txt') 'share/licenses/LGPL-3.0-linking-exception.txt'
Copy-Text (Join-Path $PSScriptRoot 'windows/LICENSE.APACHE.txt') 'share/licenses/LICENSE.APACHE.txt'
$notices = foreach ($library in $deps.libraries.Keys) {
    $id, $version = $library -split '/'
    if ($id -like 'NuGet.*') {
        "$library - Copyright Microsoft Corporation. Apache-2.0 (LICENSE.APACHE.txt)"
    }
    elseif ($id -eq 'Newtonsoft.Json') {
        Copy-Text (Join-Path $packages "newtonsoft.json/$version/LICENSE.md") 'share/licenses/Newtonsoft.Json.md'
        "$library - see Newtonsoft.Json.md"
    }
    elseif ($id -eq 'Microsoft.SourceLink.GitHub') {
        # Build-only package in the intermediate dependency manifest.
        continue
    }
    elseif ($id -eq "runtimepack.Microsoft.NETCore.App.Runtime.$Rid" -or $id -like 'System.*') {
        if ($id -like 'runtimepack.*') { $id = "Microsoft.NETCore.App.Runtime.NativeAOT.$Rid" }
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

Write-Output $ExpectedVersion
