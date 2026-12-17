#Requires -Version 7.4
<#
.SYNOPSIS
Builds the entra-auth-unofficial Windows x64 portable zip from a clean Git checkout.

.DESCRIPTION
Run on Windows x64 from a full Git clone (Nerdbank.GitVersioning needs the history)
with the .NET SDK that global.json selects and the pinned x64 MSVC toolset and Windows
SDK below. The script refuses a dirty worktree, restores in locked mode from the
repository's nuget.org-only configuration, publishes Native AOT, enforces the archive
content allowlist, checks that native imports resolve only to inbox System32 DLLs and
API sets, checks the executable's version resource, runs the packaged --version, and
writes the zip and its SHA-256. It also writes the publish output's symbol files, with the
same license and notices, into a separate symbols zip with its own SHA-256, beside the
package and never inside it. Packaged text files use LF line endings.

The script runs no authentication. It writes only under -OutputDirectory, the
repository's ignored obj and bin directories, and the NuGet package folder.

.PARAMETER OutputDirectory
Directory for the zips and checksums; created if missing. Default: artifacts\package.

.PARAMETER DisableNuGetAudit
Turns off NuGet audit for the restore, for hosts that cannot reach the audit source.
Locked mode still requires every package to match the committed lock files.

.PARAMETER AllowNonPublicRelease
Packages a non-public build whose version carries the commit-ID prerelease suffix
(so --version differs from the Win32 version resource). Use it for development
validation, CI dry runs, or an accepted non-public experiment protocol; packaged
releases and public-release package tests require a public-release build (locally
with main checked out, or in Workflow Delivery with refs/heads/main bound).
#>
[CmdletBinding()]
param(
    [string] $OutputDirectory,
    [switch] $DisableNuGetAudit,
    [switch] $AllowNonPublicRelease
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$InformationPreference = 'Continue'
$PSNativeCommandUseErrorActionPreference = $true

$CommandName = 'entra-auth-unofficial'
$MsvcVersion = '14.52.37025'
$WindowsSdkVersion = '10.0.26100.0'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Repository = (Resolve-Path (Join-Path $ProjectRoot '..\..\..\..')).Path
# Keep the source subdirectory short for the Native AOT linker in nested checkouts.
$Project = Join-Path $ProjectRoot 'Cli\Hcoona.EntraAuthUnofficial.Cli.csproj'

function Fail([string] $Message) { throw "package.ps1: $Message" }

if (-not $IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    Fail 'run on Windows x64.'
}

Push-Location $Repository
try {
    # A dirty worktree would build bytes that its version's commit does not identify.
    $status = git status --porcelain --untracked-files=normal
    if ($status) { Fail "the worktree is not clean:`n$($status -join "`n")" }
    if ((git rev-parse --is-shallow-repository) -eq 'true') { Fail 'the clone is shallow; version height needs full history.' }
    foreach ($directory in @('Cli\bin', 'Cli\obj', 'Core\bin', 'Core\obj', 'Windows\bin', 'Windows\obj')) {
        if (Test-Path -LiteralPath (Join-Path $ProjectRoot $directory)) {
            Fail "build output already exists at '$directory'; use a fresh checkout."
        }
    }

    $env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
    $env:DOTNET_NOLOGO = '1'

    # The entry project owns win-x64. A command-line RID would propagate to library locks.
    $configuration = 'Release'
    $configurationProperty = "-property:Configuration=$configuration"
    # Redirects can reuse previous linker output while the final publish directory is empty.
    # These names are MSBuild environment properties; Windows environment names ignore case.
    $outputOverrides = @('ArtifactsPath', 'UseArtifactsOutput', 'BaseOutputPath',
        'BaseIntermediateOutputPath', 'OutputPath', 'IntermediateOutputPath', 'OutDir',
        'MSBuildProjectExtensionsPath', 'NativeOutputPath', 'NativeIntermediateOutputPath',
        'NativeBinary', 'PublishDir', 'CustomBeforeMicrosoftCommonProps',
        'CustomAfterMicrosoftCommonProps', 'CustomBeforeMicrosoftCommonTargets',
        'CustomAfterMicrosoftCommonTargets', 'DirectoryBuildPropsPath', 'DirectoryBuildTargetsPath',
        'CustomBeforeDirectoryBuildProps', 'CustomAfterDirectoryBuildProps',
        'CustomBeforeDirectoryBuildTargets', 'CustomAfterDirectoryBuildTargets')
    foreach ($name in $outputOverrides) {
        if ([Environment]::GetEnvironmentVariable($name)) { Fail "ambient output override: $name" }
    }
    $buildProperties = @($configurationProperty,
        '-p:ImportUserLocationsByWildcardBeforeMicrosoftCommonProps=false',
        '-p:ImportUserLocationsByWildcardAfterMicrosoftCommonProps=false',
        '-p:ImportUserLocationsByWildcardBeforeMicrosoftCommonTargets=false',
        '-p:ImportUserLocationsByWildcardAfterMicrosoftCommonTargets=false')

    # Confirm evaluated paths are within the initially empty project-owned roots.
    # The package-imported Native AOT properties are available only after restore.
    function Assert-OutputLayout([string] $Part, [string[]] $Names, [string[]] $Properties) {
        $directory = Join-Path $ProjectRoot $Part
        $projectFile = Join-Path $directory "Hcoona.EntraAuthUnofficial.$Part.csproj"
        $pathsJson = dotnet msbuild $projectFile @Properties -nologo "-getProperty:$($Names -join ',')"
        $paths = ($pathsJson -join "`n" | ConvertFrom-Json).Properties
        foreach ($name in $Names) {
            $value = $paths.$name
            if (-not $value) { Fail "missing evaluated path '$Part/$name'." }
            $kind = if ($name -in @('OutputPath', 'NativeOutputPath')) { 'bin' } else { 'obj' }
            $root = (Join-Path $directory $kind) + '\'
            $path = [IO.Path]::GetFullPath($value, $directory).TrimEnd('\', '/') + '\'
            if (-not $path.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) {
                Fail "redirected evaluated path '$Part/$name'."
            }
        }
    }
    $managedPaths = @('OutputPath', 'IntermediateOutputPath', 'MSBuildProjectExtensionsPath')
    foreach ($part in @('Cli', 'Core', 'Windows')) {
        Assert-OutputLayout -Part $part -Names $managedPaths -Properties $buildProperties
    }
    $restore = @('restore', $Project, '--locked-mode', '--configfile', (Join-Path $Repository 'nuget.config'))
    if ($DisableNuGetAudit) { $restore += '-p:NuGetAudit=false' }
    dotnet @restore @buildProperties

    $versionJson = dotnet msbuild $Project @buildProperties -nologo -target:GetBuildVersion `
        -getProperty:NuGetPackageVersion -getProperty:GitCommitId -getProperty:PublicRelease `
        -getProperty:AssemblyInformationalVersion -getProperty:AssemblyFileVersion
    $build = ($versionJson -join "`n" | ConvertFrom-Json).Properties
    $publicRelease = $build.PublicRelease -eq 'True'
    if (-not $publicRelease -and -not $AllowNonPublicRelease) {
        Fail 'not a public-release build; check out main, or pass -AllowNonPublicRelease for a non-public build.'
    }
    $version = $build.NuGetPackageVersion
    $commitShort = $build.GitCommitId.Substring(0, 10)
    # The non-public package suffix may identify a path-filtered commit rather than HEAD.
    $versionPattern = if ($publicRelease) { '\A1\.0\.0\z' } else { '\A1\.0\.0-g[0-9a-f]{10}\z' }
    if ($version -cnotmatch $versionPattern) { Fail "unexpected version '$version'." }
    $full = "$version+$commitShort"
    Write-Information "Packaging $CommandName $full (public release: $publicRelease)"

    # Resolve the committed versions, not the runner's currently selected defaults.
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $installations = @(& $vswhere -all -prerelease -products * `
            -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
    $toolsets = @($installations | ForEach-Object { Join-Path $_ "VC\Tools\MSVC\$MsvcVersion" } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Container })
    if ($toolsets.Count -ne 1) { Fail "expected one installation of MSVC $MsvcVersion." }
    $toolset = $toolsets[0]
    $compiler = Join-Path $toolset 'bin\Hostx64\x64\cl.exe'
    $linker = Join-Path $toolset 'bin\Hostx64\x64\link.exe'
    $dumpbin = Join-Path $toolset 'bin\Hostx64\x64\dumpbin.exe'
    $sdk = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
    $libraries = @(
        (Join-Path $toolset 'lib\x64')
        (Join-Path $sdk "Lib\$WindowsSdkVersion\ucrt\x64")
        (Join-Path $sdk "Lib\$WindowsSdkVersion\um\x64")
    )
    $headers = @(
        (Join-Path $toolset 'include')
        (Join-Path $sdk "Include\$WindowsSdkVersion\ucrt")
        (Join-Path $sdk "Include\$WindowsSdkVersion\shared")
        (Join-Path $sdk "Include\$WindowsSdkVersion\um")
    )
    foreach ($tool in @($compiler, $linker, $dumpbin)) {
        if (-not (Test-Path -LiteralPath $tool -PathType Leaf)) { Fail "missing pinned tool: $tool" }
    }
    foreach ($directory in ($libraries + $headers)) {
        if (-not (Test-Path -LiteralPath $directory -PathType Container)) { Fail "missing pinned input: $directory" }
    }
    $linkerVersion = (Get-Item -LiteralPath $linker).VersionInfo.FileVersion
    $linkerHash = (Get-FileHash -LiteralPath $linker -Algorithm SHA256).Hash
    Write-Information "Native toolchain: MSVC $MsvcVersion; Windows SDK $WindowsSdkVersion; link.exe $linkerVersion SHA-256 $linkerHash."

    if (-not $OutputDirectory) { $OutputDirectory = Join-Path $Repository 'artifacts\package' }
    $OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
    $packageName = "$CommandName-$version-win-x64"
    $zip = Join-Path $OutputDirectory "$packageName.zip"
    $symbolsZip = Join-Path $OutputDirectory "$packageName-symbols.zip"
    $work = Join-Path $OutputDirectory $packageName
    foreach ($path in @($zip, "$zip.sha256", $symbolsZip, "$symbolsZip.sha256", $work)) {
        if (Test-Path -LiteralPath $path) { Fail "output already exists: $path" }
    }
    $publish = Join-Path $work 'publish'
    $stage = Join-Path $work 'stage'
    New-Item -ItemType Directory -Path $publish, $stage | Out-Null

    # Native AOT uses the supplied tools and LIB; do not inherit developer-shell
    # flags or permit its discovery step to select a different compiler or linker.
    $savedNativeEnvironment = @{}
    $nativeEnvironment = @{
        LIB     = ($libraries -join ';')
        INCLUDE = ($headers -join ';')
        LIBPATH = $null
        LINK    = $null
        _LINK_  = $null
        CL      = $null
        _CL_    = $null
    }
    try {
        foreach ($name in $nativeEnvironment.Keys) {
            $savedNativeEnvironment[$name] = [Environment]::GetEnvironmentVariable($name)
            [Environment]::SetEnvironmentVariable($name, $nativeEnvironment[$name])
        }
        $publishProperties = $buildProperties + @("-p:PublishDir=$publish", '-p:_IsPublishing=true',
            '-p:UseSharedCompilation=false', '-p:IlcUseEnvironmentalTools=true',
            "-p:CppCompiler=$compiler", "-p:CppLinker=$linker")
        foreach ($part in @('Cli', 'Core', 'Windows')) {
            Assert-OutputLayout -Part $part -Names $managedPaths -Properties $publishProperties
        }
        Assert-OutputLayout -Part 'Cli' -Names @('NativeOutputPath', 'NativeIntermediateOutputPath') `
            -Properties $publishProperties
        dotnet msbuild $Project @publishProperties -nologo -nodeReuse:false -target:Publish -verbosity:normal
    }
    finally {
        foreach ($name in $savedNativeEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($name, $savedNativeEnvironment[$name])
        }
    }

    # Archive content allowlist. The publish output may add only symbol files: the
    # native one and the managed ones of the project's own assemblies. They go into the
    # separate symbols zip, never into the package archive.
    $published = @(Get-ChildItem -LiteralPath $publish -Recurse -File | ForEach-Object {
            [IO.Path]::GetRelativePath($publish, $_.FullName) })
    $expected = @("$CommandName.exe", 'msalruntime.dll')
    $symbols = @("$CommandName.pdb", 'Hcoona.EntraAuthUnofficial.Core.pdb', 'Hcoona.EntraAuthUnofficial.Windows.pdb')
    $unexpected = @($published | Where-Object { $_ -notin $expected -and $_ -notin $symbols })
    if ($unexpected) { Fail "unexpected publish output: $($unexpected -join ', ')" }
    foreach ($name in $expected) {
        if ($name -notin $published) { Fail "missing publish output: $name" }
        Copy-Item -LiteralPath (Join-Path $publish $name) -Destination $stage
    }
    if ("$CommandName.pdb" -notin $published) { Fail "missing publish output: $CommandName.pdb" }
    $symbolFiles = @($published | Where-Object { $_ -in $symbols })

    # Native imports must resolve to System32 or API-set contracts, never to a DLL
    # found through the application directory, PATH or the working directory. The
    # Visual C++ redistributable also installs into System32 on development hosts but is
    # not part of Windows, so its DLLs are rejected by name.
    $redistributable = '^(vcruntime|msvcp|concrt|vccorlib|vcomp|ucrtbased)[0-9_a-z]*\.dll$'
    $system32 = [Environment]::GetFolderPath('System')
    foreach ($name in $expected) {
        $lines = & $dumpbin /nologo /dependents (Join-Path $stage $name)
        $imports = @($lines | ForEach-Object { $_.Trim() } | Where-Object { $_ -match '^[A-Za-z0-9_.-]+\.dll$' })
        if (-not $imports) { Fail "no imports were read from $name." }
        foreach ($import in $imports) {
            $apiSet = $import -match '^(api|ext)-ms-'
            if ($import -match $redistributable) {
                Fail "$name imports $import, a Visual C++ redistributable DLL that Windows does not include."
            }
            if (-not $apiSet -and -not (Test-Path -LiteralPath (Join-Path $system32 $import))) {
                Fail "$name imports $import, which is not a System32 DLL or an API set."
            }
        }
        Write-Information "$name imports $($imports.Count) System32 DLLs and API sets."
    }

    # The Win32 version resource carries the numeric file version and Nerdbank.GitVersioning's
    # informational version, which omits the commit-ID prerelease suffix of non-public builds.
    $resource = (Get-Item -LiteralPath (Join-Path $stage "$CommandName.exe")).VersionInfo
    $numeric = $build.AssemblyFileVersion
    $informational = $build.AssemblyInformationalVersion
    if ($resource.FileVersion -ne $numeric -or $resource.ProductVersion -ne $informational) {
        Fail "version resource is '$($resource.FileVersion)' / '$($resource.ProductVersion)', expected '$numeric' / '$informational'."
    }

    # The packaged executable reports the computed version from its own directory, with
    # PATH limited to System32. This runs no authentication.
    $savedPath = $env:PATH
    try {
        $env:PATH = $system32
        Push-Location $stage
        try { $reported = & (Join-Path $stage "$CommandName.exe") --version } finally { Pop-Location }
    }
    finally { $env:PATH = $savedPath }
    if ($reported -ne "$CommandName $full") { Fail "packaged --version reported '$reported', expected '$CommandName $full'." }

    # Packaged text files use LF line endings whatever the checkout's Git configuration.
    function Write-LfText([string] $Text, [string] $Destination) {
        $lf = $Text.Replace("`r`n", "`n").Replace("`r", "`n")
        [IO.File]::WriteAllText($Destination, $lf, [Text.UTF8Encoding]::new($false))
    }
    function Copy-LfText([string] $Source, [string] $Destination) {
        Write-LfText ([IO.File]::ReadAllText($Source)) $Destination
    }

    New-Item -ItemType Directory -Path (Join-Path $stage 'profiles') | Out-Null
    Copy-LfText (Join-Path $PSScriptRoot 'profiles\visual-studio-legacy-wam.json') (Join-Path $stage 'profiles\visual-studio-legacy-wam.json')
    Copy-LfText (Join-Path $PSScriptRoot 'README.md') (Join-Path $stage 'README.md')
    Copy-LfText (Join-Path $Repository 'COPYING') (Join-Path $stage 'COPYING')
    Copy-LfText (Join-Path $Repository 'COPYING.LESSER') (Join-Path $stage 'COPYING.LESSER')
    Copy-LfText (Join-Path $Repository 'LICENSES\LGPL-3.0-linking-exception.txt') (Join-Path $stage 'LGPL-3.0-linking-exception.txt')

    # Third-party notices: the fixed header, then the .NET runtime notices from the
    # ILCompiler runtime package that the lock file pins.
    $lock = Get-Content -Raw -LiteralPath (Join-Path $ProjectRoot 'Cli\packages.lock.json') | ConvertFrom-Json -AsHashtable
    $ilcPackage = 'runtime.win-x64.Microsoft.DotNet.ILCompiler'
    $ilcEntries = @($lock.dependencies.GetEnumerator() | Where-Object {
            $_.Key -like '*/win-x64' -and $_.Value.ContainsKey($ilcPackage)
        })
    if ($ilcEntries.Count -ne 1) { Fail "expected one win-x64 ILCompiler lock entry, found $($ilcEntries.Count)." }
    $ilc = $ilcEntries[0].Value[$ilcPackage]['resolved']
    if (-not $ilc) { Fail 'win-x64 ILCompiler lock entry has no resolved version.' }
    $packages = $env:NUGET_PACKAGES
    if (-not $packages) {
        $packages = ((dotnet nuget locals global-packages --list) -replace '^global-packages:\s*', '').Trim()
    }
    $runtimeNotices = Join-Path $packages "$($ilcPackage.ToLowerInvariant())\$ilc\THIRD-PARTY-NOTICES.TXT"
    if (-not (Test-Path -LiteralPath $runtimeNotices)) { Fail "runtime notices not found: $runtimeNotices" }
    $header = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'THIRD-PARTY-NOTICES.header.txt')
    $notices = $header.Replace('@RUNTIME_VERSION@', $ilc) +
    (Get-Content -Raw -LiteralPath $runtimeNotices)
    Write-LfText $notices (Join-Path $stage 'THIRD-PARTY-NOTICES.txt')

    $licenseFiles = @('COPYING', 'COPYING.LESSER', 'LGPL-3.0-linking-exception.txt')
    $archive = @(Get-ChildItem -LiteralPath $stage -Recurse -File | ForEach-Object {
            [IO.Path]::GetRelativePath($stage, $_.FullName) } | Sort-Object)
    $allowed = (@("$CommandName.exe", 'README.md', 'THIRD-PARTY-NOTICES.txt', 'msalruntime.dll',
            'profiles\visual-studio-legacy-wam.json') + $licenseFiles) | Sort-Object
    if (Compare-Object $archive $allowed) { Fail "archive content differs from the allowlist: $($archive -join ', ')" }
    $textFiles = $licenseFiles + @('README.md', 'THIRD-PARTY-NOTICES.txt', 'profiles\visual-studio-legacy-wam.json')
    foreach ($name in $textFiles) {
        if ([IO.File]::ReadAllBytes((Join-Path $stage $name)) -contains 13) { Fail "$name contains a carriage return." }
    }

    # The symbols zip holds the symbol files and the same license and notices.
    $symbolsStage = Join-Path $work 'symbols'
    New-Item -ItemType Directory -Path $symbolsStage | Out-Null
    foreach ($name in $symbolFiles) { Copy-Item -LiteralPath (Join-Path $publish $name) -Destination $symbolsStage }
    foreach ($name in ($licenseFiles + @('THIRD-PARTY-NOTICES.txt'))) {
        Copy-Item -LiteralPath (Join-Path $stage $name) -Destination $symbolsStage
    }

    function Write-DeterministicZip([string] $Source, [string] $Destination) {
        [string[]] $names = @(Get-ChildItem -LiteralPath $Source -Recurse -File | ForEach-Object {
                [IO.Path]::GetRelativePath($Source, $_.FullName).Replace('\', '/') })
        [Array]::Sort($names, [StringComparer]::Ordinal)
        $time = [DateTimeOffset]::new(1980, 1, 1, 0, 0, 0, [TimeSpan]::Zero)
        $archive = [IO.Compression.ZipFile]::Open($Destination, [IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($name in $names) {
                $entry = $archive.CreateEntry($name, [IO.Compression.CompressionLevel]::Optimal)
                $entry.LastWriteTime = $time
                $sourcePath = Join-Path $Source $name
                $inputStream = [IO.File]::OpenRead($sourcePath)
                try {
                    $outputStream = $entry.Open()
                    try { $inputStream.CopyTo($outputStream) }
                    finally { $outputStream.Dispose() }
                }
                finally { $inputStream.Dispose() }
            }
        }
        finally { $archive.Dispose() }
    }

    Write-DeterministicZip $stage $zip
    $hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText("$zip.sha256", "$hash  $packageName.zip`n", [Text.UTF8Encoding]::new($false))

    Write-DeterministicZip $symbolsStage $symbolsZip
    $symbolsHash = (Get-FileHash -LiteralPath $symbolsZip -Algorithm SHA256).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText("$symbolsZip.sha256", "$symbolsHash  $packageName-symbols.zip`n",
        [Text.UTF8Encoding]::new($false))
    Remove-Item -LiteralPath $work -Recurse -Force

    Write-Information "Wrote $zip"
    Write-Information "SHA-256 $hash"
    Write-Information "Wrote $symbolsZip ($(($symbolFiles + $licenseFiles + 'THIRD-PARTY-NOTICES.txt') -join ', '))"
    Write-Information "SHA-256 $symbolsHash"
}
finally {
    Pop-Location
}
